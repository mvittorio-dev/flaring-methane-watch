# flaring-methane-watch

Monitors oil and gas flaring with VIIRS Nightfire data. It separates flares from other hot spots, builds a catalogue of persistent flare sites, estimates flared volume, CO₂ and methane slip, and checks sites against routine-flaring rules.

![CI](https://github.com/mvittorio-dev/flaring-methane-watch/actions/workflows/ci.yml/badge.svg)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

![demo](docs/figures/flaring.png)

## Background

Flaring burns roughly 150 billion m³ of gas a year worldwide (151 bcm in 2024 per the World Bank's Global Gas Flaring Tracker). That wastes energy and emits CO₂, black carbon and unburned methane. Policies such as the World Bank's Zero Routine Flaring by 2030, the EU Methane Regulation and US EPA methane rules all need independent, verifiable monitoring. Self-reported data is often incomplete. VIIRS passes over every site every night (it sees flares on cloud-free nights), and annual site-level flaring estimates are published openly.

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
| `rasters.monthly_stack`, `annual_means`, `change`, `persistence` | Gridded products: one band per month, yearly means, change between years, share of nights flaring |
| `rasters.site_trends`, `site_footprints` | Theil–Sen trend per site; site polygons from detection hulls |
| `emissions_from_volume` | Emissions from volumes estimated elsewhere (e.g. World Bank / EOG site volumes) |
| `realdata`, `basemap` | Shipped real Permian data and a Natural Earth / EIA basemap with scale bar and north arrow |

## Quick start

```bash
pip install -e ".[dev]"
python examples/demo.py               # pipeline on synthetic detections
python examples/permian_gis_demo.py   # rasters, GIS files and maps (real 2019 data + synthetic)
```

## Real data

Shipped with the package (Permian Basin clips, about 1.1 MB; sources, licences and
attribution in [`src/flarewatch/data/README.md`](src/flarewatch/data/README.md)):

- **World Bank GGFR 2019 flare list**: 1,382 flares with estimated 2019 volumes (CC BY 4.0), loaded with `flarewatch.realdata.wb_flares_2019()`
- **NOAA NESDIS persistent thermal anomalies, Oil/gas**: 1,716 polygons of known flaring sites (CC0), `noaa_oilgas_anomalies()`
- **Basemap**: Natural Earth 1:10m states, towns, rivers and highways, plus U.S. EIA outlines of the Delaware and Midland basins (all public domain)

Not shipped, but usable with the package:

- **VIIRS Nightfire (VNF)** nightly detections: Earth Observation Group, Colorado School of Mines (eogdata.mines.edu). Available by subscription, with academic access on request; not redistributable. Rename columns to `date, lat, lon, temp_k, rh_mw` and the whole pipeline runs on them.
- **EOG annual flare volumes 2012-2025** (MYC25Q4, Zenodo): CC BY-NC 4.0, fine for non-commercial work. The 2012-2019 survey at the ORNL DAAC (free NASA Earthdata login) is a U.S. government work and the best open source for a real year-to-year comparison.
- **World Bank Global Gas Flaring Tracker**: country and field-level volumes, for calibrating `bcm_per_mw_night`
- **Methane plumes** for cross-checking: Carbon Mapper, IMEO MARS, TROPOMI / Sentinel-5P
- **Infrastructure:** state oil and gas well databases and Global Energy Monitor, to attribute sites to operators

`python scripts/fetch_permian_data.py` re-downloads and re-clips the shipped files.

## Responsible use

Emission factors here are screening defaults from the literature. Calibrate them against reported volumes for your basin, and publish the factors you use. Attribution of a site to an operator needs independent confirmation.

## Raster and GIS demo: Permian Basin

```bash
pip install -e ".[gis]"
python examples/permian_gis_demo.py          # about 10 s; files in docs/sample_outputs/permian
```

The demo has two parts, and the figures say which is which.

1. **Real data, 2019.** The World Bank flare list and the NOAA oil/gas polygons, joined and
   gridded. Nothing simulated.
2. **Synthetic nightly detections, 2023-2024.** Nightly VNF detections cannot be
   redistributed, so the demo simulates them at 350 real 2019 flare locations (picked
   largest first, at least 2.5 km apart). Each site is given a behaviour: steady, declining
   (capture or shut-in), increasing, new in the second year, or stopped. Detection rates
   follow the real 2019 detection frequency, with a cloudier July-September monsoon. The
   years are scenario labels, not observations. Because the truth is known, the demo can
   check how well the trend and change outputs recover it.

All outputs use EPSG:3083 (NAD83 / Texas Centric Albers Equal Area, metres), so every
cell covers the same ground area. Map axes are in km of that projection; the northing
includes the projection's 6,000 km false northing.

### What the figures show

![Real 2019 data](docs/figures/permian_real_2019.png)

**Real 2019 flaring.** Left: World Bank / EOG flared volume summed in 5 km cells (log
scale). Flaring is concentrated in the Delaware Basin around and south of the Texas-New
Mexico line, with a second cluster in the northern Midland Basin. The 1,382 flares add up
to 7.99 billion m³, or about 21 Mt of CO₂ at the package's screening factors. Right: a
44 km zoom (blue box on the left) where each dot is one flare and the blue shapes are
NOAA's polygons of known oil and gas heat sources. 88 % of the 2019 volume lies within
400 m of a NOAA polygon. Only 43 % of the polygons hold a 2019 flare, because the
polygon layer accumulates sites mapped from 2016 onward, including some that have
stopped flaring. *Implication:* the two products agree on where the large flares are.
A polygon layer is a good inventory of places to watch, but it does not tell you which
of those places are flaring now.

![Monthly stack](docs/figures/permian_monthly_stack.png)

**Monthly radiant-heat stack (synthetic).** Eight of the 24 bands in
`synthetic_monthly_radiant_heat_3km.tif`. Each band is the radiant heat seen in a 3 km cell in one month, summed over
nights (MW-nights). Cells flicker on and off from month to month because a flare is only
seen on cloud-free overpasses when it is burning. *Implication:* one month of data says
little about a single site. Use the stack for seasonal patterns, for checking a
reported shut-in date, or as input to your own time-series tools.

![Annual means and change](docs/figures/permian_change.png)

**Annual means and change (synthetic).** Mean monthly radiant heat for each year, on
the same log colour scale, and their difference (2024 minus 2023, diverging colours,
red = more flaring). In the scenario, basin radiant heat falls 8 %, but the change
panel shows that the fall is the net of many cells going down and a smaller number going up
or appearing. *Implication:* a basin total can hide growth at particular operators or
pads. The change raster shows where to look.

![Persistence and trends](docs/figures/permian_persistence_trends.png)

**Persistence and per-site trends (synthetic).** Left: share of 2024 nights on which
each cell had a flare detection. Persistent cells are the ones a "routine flaring" rule
is aimed at. Right: each site classed by a Theil-Sen trend of its monthly radiant heat
(95 % CI excludes zero and p < 0.05) or by status (first seen after January 2024, or no
detection in the last 90 days). Bottom: the monthly series of the largest site in each
class. On the 350 simulated sites, 95 of 98 declining sites were flagged as declining,
and 181 of 188 steady sites showed no clear trend; the other 7 (4 %) were false trends, as
expected at p < 0.05. Of the 26 new sites, 17 were flagged as new and 7 as increasing.
11 of 14 stopped sites were flagged as having had no detection in the last 90 days.
*Implication:* a trend test alone misses
step changes (a pad that starts or stops). Report status flags next to trends, and
treat any single-site trend as a lead to check, not a finding.

### Output files

| File | Contents | Typical use |
|---|---|---|
| `real_2019_flares.gpkg` | layer `wb2019_flares`: 1,382 points with 2019 volume, CO₂, CH₄ slip, CO₂e and the NOAA polygon each falls in; layer `noaa_oilgas_sites`: 1,716 polygons with the number of 2019 flares and joined volume and emissions | inventory of flaring locations; select by attribute, buffer, join to well or permit layers |
| `real_2019_flared_volume_5km.tif` | 1 band, million m³ per 5 km cell | hot-spot map; zonal statistics by county or lease |
| `synthetic_monthly_radiant_heat_3km.tif` | 24 bands named `rh_mw_nights_YYYY-MM` | time slider, seasonal profiles, pixel time series |
| `synthetic_annual_mean_radiant_heat_3km.tif` | 2 bands: mean monthly radiant heat in 2023 and 2024 | side-by-side comparison of two years |
| `synthetic_change_2024_vs_2023_3km.tif` | band 1 difference (MW-nights per month), band 2 relative change (%; NaN where 2023 is near zero) | where flaring grew or fell |
| `synthetic_persistence_3km.tif` | 2 bands: share of nights with a flare, 2023 and 2024 | screening for routine flaring |
| `synthetic_flare_sites.gpkg` | layer `sites` (points) and `site_footprints` (detection hull buffered by 375 m), each with volume, emissions, persistence per year, Theil-Sen slope, CI, p-value, trend class, status, and the simulated truth | per-site follow-up list; join to operator data |

The older [`examples/gis_outputs.py`](examples/gis_outputs.py) writes a simpler set
(`flare_sites.gpkg`, `flare_density.tif`, EPSG:4326) from random synthetic sites around
Midland, Texas; its map is below.

![map](docs/figures/flare_sites_map.png)

### Using the files

All rasters are tiled, compressed GeoTIFFs with overviews and named bands; vectors are
GeoPackages with several layers. Every raster carries a `synthetic` tag, so a synthetic
layer can't pass as an observation.

- **ArcGIS Pro.** Add Data, or drag the files into a map. The 24 bands of the stack
  keep their month names; pick one in Symbology, pull months out with the *Extract
  Bands* raster function, or combine them with *Cell Statistics*. With the Explore
  tool, or a *Spectral Profile* chart on a pixel, you see its 24 monthly values.
  *Zonal Statistics as Table* with a county or lease layer gives volume or radiant heat
  per unit; *Spatial Join* links `wb2019_flares` to permits or well pads.
- **QGIS.** Layer > Add Layer, or drag and drop. Choose the band in Symbology
  (singleband pseudocolor), and use a diverging ramp centred on 0 for the change
  raster. In QGIS 3.38 or later, Layer Properties > Temporal > "Fixed range per band"
  lets the Temporal Controller step through the months. Raster > Zonal Statistics works
  on any band, and the Identify tool shows all 24 values of a pixel.
- **GeoLibre** and other OGC-compliant viewers open both formats directly.
- **Python:**

```python
import rasterio, geopandas as gpd
with rasterio.open("docs/sample_outputs/permian/synthetic_monthly_radiant_heat_3km.tif") as src:
    print(src.crs, src.count, src.descriptions[:3], src.tags()["synthetic"])
    stack = src.read()                         # (24, rows, cols), MW-nights
    row, col = src.index(1_130_000, 7_530_000) # a pixel in the Delaware Basin
    series = stack[:, row, col]                # its monthly time series
print(gpd.list_layers("docs/sample_outputs/permian/real_2019_flares.gpkg"))
flares = gpd.read_file("docs/sample_outputs/permian/real_2019_flares.gpkg", layer="wb2019_flares")
top = flares.nlargest(20, "bcm_2019")[["catalog_id", "lat", "lon", "bcm_2019", "co2e20_kt"]]
```

To run the same products on your own detections:

```python
from flarewatch.rasters import make_grid, monthly_stack, annual_means, change, persistence, site_trends
from flarewatch.basemap import MAP_CRS, aoi_bounds
from flarewatch.geoout import write_geotiff
grid = make_grid(aoi_bounds(), 3000, MAP_CRS)          # or any bounds / CRS of your own
stack, labels = monthly_stack(detections, grid)       # detections: date, lat, lon, rh_mw
write_geotiff("stack.tif", stack, grid.transform, grid.crs, band_names=labels)
```

### How an analyst or regulator might use this

- **Screening for routine flaring.** Rank cells or sites by persistence, then check the
  top of the list against permits and operator reports. A site that flares on most clear
  nights for months is the pattern routine-flaring rules target (World Bank Zero Routine
  Flaring by 2030, state flaring rules and permits, EPA methane rules).
- **Checking claimed reductions.** If an operator reports capture from a date, the
  monthly stack and the site's trend should show the drop after it.
- **Choosing where to send aircraft or OGI crews.** Combine the change raster with the
  NOAA polygons: new or growing heat at a known site, or heat where no site is mapped.
- **Basin reporting.** Sum the annual rasters by county or basin, and state the emission
  factors used (`EmissionFactors`).

### Limits

- Radiant heat is not gas volume. The default conversion (`bcm_per_mw_night`) is an
  uncalibrated placeholder used by the synthetic demo, and compared with real World Bank
  volumes it may be low by up to an order of magnitude. Before quoting volumes, fit it to
  reported data with `emissions.calibrate_bcm_per_mw_night` (a regression through the
  origin, the same form Elvidge et al. 2016 used). The World Bank
  volumes are themselves calibrated to national totals, not to metered sites.
- Clouds hide flares. A zero cell means nothing was seen on clear nights, not that no
  gas was flared. Persistence is counted over all nights, so it is lower in cloudy
  months. VIIRS sees each place once a night, around 01:30 local time, so flaring that happens
  only in daytime is missed.
- Unlit flares and venting emit methane without heat and are invisible to VIIRS. The
  destruction-efficiency setting covers part of this; plume detections (Carbon Mapper,
  TROPOMI) are needed for the rest.
- At about 750 m resolution, flares on neighbouring pads merge. Footprints and sites are
  clusters of detections, not facilities; linking them to an operator needs well or
  permit data and a person checking.
- The 2023-2024 part is synthetic. It shows what the outputs look like and how well the
  methods recover a known truth. It says nothing about actual flaring in those years.
- 1:10m basemap lines are generalised to about 1 km; do not use them to decide which
  state a flare near the border is in.

## Learning with this repo

If you are studying emissions monitoring, this repo doubles as a course module: how satellites see flares, the assumptions behind CO2 and methane estimates (destruction efficiency above all), and robust trends for policy. The questions and exercises are in [LEARNING.md](LEARNING.md), with answer sketches you can open after trying them. Corrections and better answers are welcome.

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

- Liu, Y., Hu, C., Zhan, W., Sun, C., Murch, B., & Ma, L. (2018). Identifying industrial heat sources using time-series of the VIIRS Nightfire product with an object-oriented approach. *Remote Sensing of Environment*, 204, 347–365. https://doi.org/10.1016/j.rse.2017.10.019
  Source of part of the NOAA persistent-anomaly polygons used in the Permian demo.
- Elvidge, C. D., & Zhizhin, M. (2021). *Global Gas Flare Survey by Infrared Imaging, VIIRS Nightfire, 2012-2019*. ORNL DAAC. https://doi.org/10.3334/ORNLDAAC/1874
  Open (U.S. government) annual site volumes for 2012-2019; the recommended real data for a multi-year version of the demo.
- Zhizhin, M., Ghosh, T., Gleason, G., Elvidge, C. D., & Bazilian, M. (2026). *VIIRS Nightfire upstream gas-flaring volumes, 2012–2025: annual site, country and global records and monthly series (MYC25Q4)* (Version 1.0) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.23091822
  EOG's current flaring release (CC BY-NC 4.0); cited to explain why it is not shipped.
- World Bank (2023). *Global Gas Flaring Database* (Data Catalog dataset 0037743, CC BY 4.0). https://datacatalog.worldbank.org/search/dataset/0037743
  Licence basis for the 2019 site-level volumes shipped in `src/flarewatch/data`.

## Citation and license

See [`CITATION.cff`](CITATION.cff). MIT-licensed.

---
Maintained by Michele Vittorio.
