import numpy as np
import pandas as pd
import pytest

pytest.importorskip("rasterio")
gpd = pytest.importorskip("geopandas")

from flarewatch import classify_detections, cluster_sites
from flarewatch.basemap import MAP_CRS, aoi_bounds, layer
from flarewatch.emissions import EmissionFactors, emissions_from_volume, estimate_emissions
from flarewatch.geoout import write_geotiff
from flarewatch.rasters import (accumulate, annual_means, change, make_grid, monthly_stack,
                                persistence, project, site_footprints, site_trends)
from flarewatch.realdata import noaa_oilgas_anomalies, wb_flares_2019
from flarewatch.synthetic import make_permian_detections, thin_sites


@pytest.fixture(scope="module")
def synth():
    raw, sites = make_permian_detections(n_sites=25, seed=5)
    df = classify_detections(raw)
    fl = project(cluster_sites(df[df.source == "flare"]), MAP_CRS)
    return raw, sites, fl


def test_real_data_shipped_and_sane():
    wb = wb_flares_2019()
    assert len(wb) == 1382 and wb.crs.to_epsg() == 4326
    assert 7.9 < wb.bcm_2019.sum() < 8.1                   # ~8 BCM flared in the clip in 2019
    assert wb.avg_temp_k.between(1400, 2400).mean() > 0.95  # flare temperatures
    noaa = noaa_oilgas_anomalies()
    assert len(noaa) > 1000 and set(noaa["type"]) == {"Oil/gas"}
    assert (noaa.to_crs(MAP_CRS).area / 1e6).max() < 500
    for name in ("states", "places", "rivers", "roads", "basins"):
        assert len(layer(name)) > 0


def test_grid_snapping_and_accumulate():
    g = make_grid((1001.0, 2003.0, 9999.0, 12001.0), 1000, MAP_CRS)
    assert g.transform.c == 1000 and g.transform.f == 13000 and g.shape == (11, 9)
    a = accumulate(g, [1500, 1500, 9500, 50000], [12500, 12500, 2500, 0], [1.0, 2.0, 4.0, 99.0])
    assert a[0, 0] == 3.0 and a[10, 8] == 4.0 and a.sum() == 7.0   # outside point dropped


def test_monthly_stack_conserves_radiant_heat(synth):
    _, _, fl = synth
    g = make_grid(aoi_bounds(), 3000, MAP_CRS)
    stack, labels = monthly_stack(fl, g, start="2023-01", end="2024-12")
    assert stack.shape[0] == 24 and labels[0] == "2023-01" and labels[-1] == "2024-12"
    np.testing.assert_allclose(stack.sum(), fl.rh_mw.sum(), rtol=1e-4)
    m = annual_means(stack, labels)
    np.testing.assert_allclose(m[2023] * 12, stack[:12].sum(0), rtol=1e-5)
    diff, rel = change(m[2023], m[2024])
    assert np.isnan(rel[m[2023] == 0]).all()
    np.testing.assert_allclose(diff, m[2024] - m[2023], atol=1e-4)


def test_persistence_bounds(synth):
    _, _, fl = synth
    g = make_grid(aoi_bounds(), 3000, MAP_CRS)
    p = persistence(fl, g, n_nights=730)
    assert p.min() >= 0 and p.max() <= 1 and (p > 0).sum() >= 20


def test_site_trends_find_declines(synth):
    _, _, fl = synth
    tr = site_trends(fl[fl.site_id >= 0], start="2023-01", end="2024-12")
    truth = fl[fl.site_id >= 0].groupby("site_id").behaviour.first()
    dec = tr.join(truth)
    d = dec[dec.behaviour == "declining"]
    s = dec[dec.behaviour == "steady"]
    assert len(d) and (d.trend == "declining").mean() >= 0.8
    assert (s.trend == "no clear trend").mean() >= 0.8


def test_footprints_are_polygons(synth):
    _, _, fl = synth
    fp = site_footprints(fl, MAP_CRS)
    assert (fp.geom_type == "Polygon").all() and (fp.area_km2 > 0.4).all()


def test_thin_sites_spacing():
    s = thin_sites(wb_flares_2019(as_gdf=False), 50, min_km=3)
    xy = project(s, MAP_CRS)[["x", "y"]].to_numpy()
    d = np.sqrt(((xy[:, None] - xy[None]) ** 2).sum(-1)) + np.eye(len(xy)) * 1e9
    assert len(s) == 50 and d.min() > 2800


def test_emissions_from_volume_matches_rh_route():
    f = EmissionFactors()
    cat = pd.DataFrame({"total_rh_mw_nights": [1000.0, 50.0]})
    a = estimate_emissions(cat, f)
    b = emissions_from_volume(pd.DataFrame({"bcm": cat.total_rh_mw_nights * f.bcm_per_mw_night}), "bcm", f)
    np.testing.assert_allclose(a.co2e20_kt, b.co2e20_kt)


def test_multiband_geotiff_roundtrip(tmp_path, synth):
    import rasterio
    _, _, fl = synth
    g = make_grid(aoi_bounds(), 5000, MAP_CRS)
    stack, labels = monthly_stack(fl, g, start="2023-01", end="2024-12")
    path = write_geotiff(tmp_path / "s.tif", stack, g.transform, MAP_CRS, band_names=labels)
    with rasterio.open(path) as src:
        assert src.count == 24 and src.crs.to_epsg() == 3083
        assert src.descriptions[5] == "2023-06"
        np.testing.assert_allclose(src.read(6), stack[5])


def test_calibrate_volume_factor():
    from flarewatch.emissions import calibrate_bcm_per_mw_night
    import pytest
    assert calibrate_bcm_per_mw_night([1e5, 2e5], [1.0, 2.0]) == pytest.approx(1e-5)
    with pytest.raises(ValueError):
        calibrate_bcm_per_mw_night([0], [1])
