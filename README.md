# flaring-methane-watch

Monitors oil and gas flaring with VIIRS Nightfire data. It separates flares from other hot spots, builds a catalogue of persistent flare sites, estimates flared volume, CO₂ and methane slip, and checks sites against routine-flaring rules.

![CI](https://github.com/mvittorio-dev/flaring-methane-watch/actions/workflows/ci.yml/badge.svg)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

![demo](docs/figures/flaring.png)

## Background

Flaring burns roughly 150 billion m³ of gas a year worldwide (151 bcm in 2024 per the World Bank's Global Gas Flaring Tracker). That wastes energy and emits CO₂, black carbon and unburned methane. Policies such as the World Bank's Zero Routine Flaring by 2030, the EU Methane Regulation and US EPA methane rules all need independent, verifiable monitoring. Self-reported data is often incomplete. VIIRS sees every site every night, and the data is free.

The demo highlights one finding. Moving from the regulatory 98% destruction-efficiency assumption to the ~91% observed in field studies raises 20-year climate impact by roughly 80%. That is why assumptions like this are parameters you set, not constants buried in the code.

## Pipeline

```
VNF detections ─▶ temperature classification (flare vs. biomass fire)
               ─▶ haversine DBSCAN → persistent sites (persistence, first/last seen)
               ─▶ radiant heat → volume → CO₂, CH₄ slip, CO₂e (GWP100 / GWP20)
               ─▶ Theil–Sen trends + routine-flaring flags for policy tracking
```

| Function | Purpose |
|---|---|
| `classify_detections` | Planck-temperature screen (flares ≈ 1600–2000 K, vegetation fires ≈ 1000–1300 K) |
| `cluster_sites`, `site_catalog` | Site catalogue with persistence and total radiant heat |
| `estimate_emissions`, `EmissionFactors` | Volume and emissions with every factor documented and overridable |
| `theil_sen_trend` | Robust trend with CI and Kendall p-value, for basins, countries or operators |
| `routine_flaring_flags` | Sites flaring on a high share of recent nights |

## Quick start

```bash
pip install -e ".[dev]"
python examples/demo.py
```

## Real data

- **VIIRS Nightfire (VNF)** nightly detections and annual flare-volume estimates: Earth Observation Group, Colorado School of Mines (eogdata.mines.edu). Free registration required.
- **World Bank Global Gas Flaring Tracker**: country and field-level volumes, for calibrating `bcm_per_mw_night`
- **Methane plumes** for cross-checking: Carbon Mapper, IMEO MARS, TROPOMI / Sentinel-5P
- **Infrastructure:** state oil and gas well databases and Global Energy Monitor, to attribute sites to operators

## Responsible use

Emission factors here are screening defaults from the literature. Calibrate them against reported volumes for your basin, and publish the factors you use. Attribution of a site to an operator needs independent confirmation.

## Maps and GIS files

`python examples/gis_outputs.py` writes the results as standard GIS files and draws the map below. Copies are in [`docs/sample_outputs/`](docs/sample_outputs/) (synthetic detections around a made-up basin centre in West Texas, EPSG:4326).

![map](docs/figures/flare_sites_map.png)

| File | Contents |
|---|---|
| [`flare_sites.gpkg`](docs/sample_outputs/flare_sites.gpkg) | layer flare_sites: one point per persistent site with volume, CO2, CH4 slip and the routine-flaring flag; layer detections: every night-time detection |
| [`flare_density.tif`](docs/sample_outputs/flare_density.tif) | radiant heat summed on a 0.01° grid (MW-nights) |

GeoTIFFs are tiled and compressed with overviews, and every band is named. GeoPackages can hold several layers. Both open directly in ArcGIS Pro (drag into the map or Add Data), QGIS (Layer > Add Layer, or drag and drop) and GeoLibre, and in Python:

```python
import rasterio
with rasterio.open("docs/sample_outputs/flare_density.tif") as src:
    print(src.crs, src.descriptions)
    band1 = src.read(1)
import geopandas as gpd
print(gpd.list_layers("docs/sample_outputs/flare_sites.gpkg"))
gdf = gpd.read_file("docs/sample_outputs/flare_sites.gpkg")
```

The writers are in `flarewatch.geoout` (`write_geotiff`, `write_vector`, `polygons_from_labels`) if you want the same outputs from your own data. They need `pip install ".[gis]"` (rasterio, geopandas, pyarrow).

## References

- Elvidge, C. D., Zhizhin, M., Hsu, F.-C., & Baugh, K. E. (2013). VIIRS Nightfire: Satellite pyrometry at night. *Remote Sensing*, 5(9), 4423–4449. https://doi.org/10.3390/rs5094423
  The VIIRS Nightfire algorithm that produces the flare detections, temperatures and radiant heat ingested by `detections.py`.
- Elvidge, C. D., Zhizhin, M., Baugh, K., Hsu, F.-C., & Ghosh, T. (2016). Methods for global survey of natural gas flaring from Visible Infrared Imaging Radiometer Suite data. *Energies*, 9(1), 14. https://doi.org/10.3390/en9010014
  Calibrates radiant heat to flared gas volume; the basis of the volume estimates.
- Plant, G., et al. (2022). Inefficient and unlit natural gas flares both emit large quantities of methane. *Science*, 377(6614), 1566–1571. https://doi.org/10.1126/science.abq0385
  Field measurements of flare destruction efficiency and unlit flares; the default methane-slip factors in `emissions.py`.
- IPCC (2021). *Climate Change 2021: The Physical Science Basis*, Working Group I, Chapter 7, Table 7.15 (GWP of fossil methane: 82.5 over 20 years, 29.8 over 100 years). Cambridge University Press. https://doi.org/10.1017/9781009157896
  Source of the methane global warming potentials used to convert methane to CO₂-equivalent.
- World Bank (2026). *Global Gas Flaring Tracker Report, June 2026*. Global Flaring and Methane Reduction Partnership. https://doi.org/10.1596/45260
  Official country flaring volumes for benchmarking results and the context for Zero Routine Flaring 2030.

## Citation and license

See [`CITATION.cff`](CITATION.cff). MIT-licensed.

---
Maintained by Michele Vittorio.
