"""Fetch and clip the small real datasets shipped in src/flarewatch/data.

Run once by the maintainer; the results are committed, so the demos work offline.

    python scripts/fetch_permian_data.py [--ne-dir DIR]

Sources (see src/flarewatch/data/README.md for licences and attribution):
  * World Bank GGFR, global gas flaring 2019, site-level VIIRS estimates (ArcGIS Online
    feature service published by the World Bank), clipped to the Permian Basin.
  * NOAA NESDIS "Fire - Global Persistent Anomalies", Oil/gas polygons (CC0 1.0).
  * U.S. EIA tight-oil play boundaries for the Delaware and Midland basins (public domain).
  * Natural Earth 1:10m vectors (public domain) from github.com/nvkelso/natural-earth-vector.
"""
import argparse
import json
import pathlib
import urllib.parse
import urllib.request

import geopandas as gpd
import pandas as pd
from shapely.geometry import box

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "src" / "flarewatch" / "data"
AOI = (-105.0, 30.3, -100.3, 33.8)          # analysis area, lon/lat
CONTEXT = (-106.2, 29.4, -99.2, 34.6)        # basemap clip, a little larger

WB = ("https://services.arcgis.com/iQ1dY19aHwbSDYIF/arcgis/rest/services/"
      "Global_gas_flaring/FeatureServer/0/query")
NOAA = ("https://services2.arcgis.com/C8EMgrsFcRFL6LrL/arcgis/rest/services/"
        "Global_Persistent_Anomalies_Mask_View/FeatureServer/0/query")
EIA = "https://services7.arcgis.com/FGr1D95XCGALKXqM/arcgis/rest/services/{}/FeatureServer/0/query"
EIA_PLAYS = {"Delaware Basin": "ShalePlay_Delaware_Boundary_EIA_Aug2015_v2",
             "Midland Basin": "ShalePlay_Midland_SpraberryLower_Boundary_EIA_202111"}
NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/{}.geojson"


def get(url, **params):
    q = url + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(q, timeout=120) as r:
        return r.read()


def envelope(b):
    return dict(geometry=",".join(map(str, b)), geometryType="esriGeometryEnvelope", inSR=4326,
                spatialRel="esriSpatialRelIntersects")


def fetch_wb():
    d = json.loads(get(WB, where="1=1", outFields="*", returnGeometry="false", f="json", **envelope(AOI)))
    assert not d.get("exceededTransferLimit")
    df = pd.DataFrame([f["attributes"] for f in d["features"]])
    df = df.rename(columns={"Catalog_ID": "catalog_id", "id__": "site_no", "Latitude": "lat",
                            "Longitude": "lon", "BCM_2019": "bcm_2019", "Avg__temp": "avg_temp_k",
                            "Ellipticity": "ellipticity", "Detection_freq_": "detection_freq_pct",
                            "Clear_obs_": "clear_obs", "Type": "flare_type", "ISO_Code": "iso3"})
    df = df[["catalog_id", "site_no", "iso3", "lat", "lon", "bcm_2019", "avg_temp_k", "ellipticity",
             "detection_freq_pct", "clear_obs", "flare_type"]].sort_values("catalog_id")
    df.to_csv(DATA / "wb_ggfr_flares_2019_permian.csv", index=False, float_format="%.6g")
    print("World Bank 2019 sites:", len(df), "total bcm", round(df.bcm_2019.sum(), 3))


def fetch_noaa():
    raw = get(NOAA, where="Type='Oil/gas'", outFields="OBJECTID,Type,Source,Method,Year", outSR=4326,
              f="geojson", **envelope(AOI))
    g = gpd.read_file(raw.decode())
    area = g.to_crs(3083).area / 1e6
    g = g[area < 500].copy()                  # drops one basin-wide visual mask (~58,000 km2)
    g = gpd.clip(g, box(*AOI)).explode(index_parts=False)
    g = g[g.geom_type == "Polygon"]
    g = g.rename(columns={"OBJECTID": "noaa_id", "Type": "type", "Source": "source",
                          "Method": "method", "Year": "year_mapped"})
    g.to_file(DATA / "noaa_persistent_anomalies_oilgas_permian.geojson", driver="GeoJSON",
              COORDINATE_PRECISION=5)
    print("NOAA oil/gas polygons:", len(g))


def fetch_eia():
    parts = []
    for name, svc in EIA_PLAYS.items():
        g = gpd.read_file(get(EIA.format(svc), where="1=1", outFields="Shale_play", outSR=4326,
                              maxAllowableOffset=0.003, f="geojson").decode())
        parts.append(gpd.GeoDataFrame({"basin": [name], "eia_play": [g.Shale_play.iloc[0]],
                                       "eia_layer": [svc]}, geometry=[g.union_all()], crs=4326))
    out = pd.concat(parts, ignore_index=True)
    out.to_file(DATA / "eia_permian_subbasins.geojson", driver="GeoJSON", COORDINATE_PRECISION=4)


def fetch_ne(ne_dir=None):
    clip = box(*CONTEXT)

    def load(name):
        src = pathlib.Path(ne_dir) / f"{name}.geojson" if ne_dir else NE.format(name)
        return gpd.read_file(src, bbox=CONTEXT)

    st = load("ne_10m_admin_1_states_provinces")
    st = gpd.clip(st[["name", "postal", "admin", "geometry"]], clip)
    st.to_file(DATA / "ne10m_states_permian.geojson", driver="GeoJSON", COORDINATE_PRECISION=4)
    pl = load("ne_10m_populated_places_simple")
    pl = pl[(pl.adm0_a3 == "USA") & (pl.pop_max >= 5000)][["name", "pop_max", "geometry"]]
    pl = gpd.clip(pl, clip)
    pl.to_file(DATA / "ne10m_places_permian.geojson", driver="GeoJSON", COORDINATE_PRECISION=4)
    rv = load("ne_10m_rivers_lake_centerlines")
    rv = gpd.clip(rv[["name", "geometry"]], clip)
    rv.to_file(DATA / "ne10m_rivers_permian.geojson", driver="GeoJSON", COORDINATE_PRECISION=4)
    rd = load("ne_10m_roads")
    rd = rd[rd["type"] == "Major Highway"]
    rd = gpd.clip(rd[["name", "label", "type", "geometry"]], clip)
    rd.to_file(DATA / "ne10m_roads_permian.geojson", driver="GeoJSON", COORDINATE_PRECISION=4)
    print("Natural Earth:", len(st), "states,", len(pl), "places,", len(rv), "rivers,", len(rd), "roads")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ne-dir", help="folder with already downloaded Natural Earth GeoJSON files")
    a = ap.parse_args()
    DATA.mkdir(parents=True, exist_ok=True)
    fetch_wb(); fetch_noaa(); fetch_eia(); fetch_ne(a.ne_dir)
