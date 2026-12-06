# Data shipped with flarewatch

Small clips of real, openly licensed data for the Permian Basin (West Texas and
south-east New Mexico, lon -105.0 to -100.3, lat 30.3 to 33.8). They were fetched on
5 December 2026 with [`scripts/fetch_permian_data.py`](../../../scripts/fetch_permian_data.py),
which also documents every filter applied. Total size is about 1.1 MB.

Everything here is real data. The synthetic detections used in the demos are generated
in code (`flarewatch.synthetic`) and are never stored in this folder.

| File | What it is | Source | Licence |
|---|---|---|---|
| `wb_ggfr_flares_2019_permian.csv` | 1,382 flares with their estimated 2019 flared volume (7.99 BCM in total) | World Bank GGFR, from VIIRS Nightfire processing by the Earth Observation Group | CC BY 4.0 |
| `noaa_persistent_anomalies_oilgas_permian.geojson` | 1,716 polygons of known gas-flaring heat sources | NOAA NESDIS | CC0 1.0 |
| `eia_permian_subbasins.geojson` | outlines of the Delaware and Midland basins | U.S. EIA | public domain |
| `ne10m_states_permian.geojson`, `ne10m_places_permian.geojson`, `ne10m_rivers_permian.geojson`, `ne10m_roads_permian.geojson` | basemap: states, towns over 5,000 people, rivers, major highways | Natural Earth 1:10m | public domain |

## World Bank 2019 flare list

- What: one row per flare detected by VIIRS Nightfire in 2019, with the annual flared
  volume estimated by the Earth Observation Group (Colorado School of Mines) for the
  World Bank's Global Gas Flaring Reduction Partnership (GGFR, now GFMR).
- Retrieved from: the World Bank's ArcGIS Online layer "Global gas flaring" (layer
  "Global flaring 2019", item `1ea9e5b60438496cb8deca48f358adcf`, published by a World
  Bank account), clipped to the box above.
- Licence: the World Bank Data Catalog lists the same product, the "Global Gas Flaring
  Database" (dataset 0037743, which includes the 2019 file
  `viirs_global_flaring_d.7_slope_0.029353_2019_web_v20201114-3.xlsx`), under
  Creative Commons Attribution 4.0. The ArcGIS item itself has no licence field; we
  rely on the Data Catalog entry and did not compare the layer against the xlsx cell by
  cell (the catalog download host is not reachable from our build machine).
- Attribution to use: "Flare volumes 2019: World Bank Global Gas Flaring Reduction
  Partnership / Earth Observation Group, Colorado School of Mines (VIIRS Nightfire),
  CC BY 4.0."
- Columns (renamed from the source): `catalog_id`, `site_no`, `iso3`, `lat`, `lon`,
  `bcm_2019` (billion m³ flared in 2019), `avg_temp_k` (mean Planck temperature, K),
  `ellipticity` (geometry correction factor from the source), `detection_freq_pct`
  (per cent of cloud-free overpasses with a detection), `clear_obs` (cloud-free
  overpasses in the year), `flare_type` (upstream or refinery).
- Limits: volumes come from a calibration of radiant heat against reported national
  volumes, so a single site can be off by a large factor even when basin totals are
  reasonable. Flares closer than about 1 km can be merged into one record.

## NOAA persistent thermal anomalies (Oil/gas)

- What: polygons from the layer "Fire - Global Persistent Anomalies" (NOAA NESDIS
  Satellite Analysis Branch, ArcGIS item `f1cd8d0207f945d48e6ded01f8a9eeec`), filtered to
  `Type = 'Oil/gas'`. NOAA uses it to mask industrial heat sources out of fire products.
  Polygons come either from NOAA analysts (visual or automated mapping on
  high-resolution imagery) or from the persistent VIIRS Nightfire heat sources of
  Liu et al. (2018).
- Filters: one NOAA visual polygon of about 58,000 km² (a basin-wide mask, not a site)
  was dropped; the rest were clipped to the box above.
- Licence (from the item): produced by NOAA, not subject to copyright in the United
  States; NOAA waives rights worldwide under CC0 1.0. Credit: "NOAA NESDIS".
- Columns: `noaa_id`, `type`, `source`, `method`, `year_mapped`.
- Limits: the layer says outright that its accuracy and completeness are not
  guaranteed. Polygons mark where heat has been seen, not whether a flare is lit today.

## U.S. EIA basin outlines

- What: the EIA tight-oil play boundaries "Delaware Play Extent"
  (`ShalePlay_Delaware_Boundary_EIA_Aug2015_v2`) and "Midland Spraberry Lower"
  (`ShalePlay_Midland_SpraberryLower_Boundary_EIA_202111`), simplified to about 300 m,
  used only as outlines of the two sub-basins. They are play extents, not the formal
  geologic basin boundaries.
- Licence: U.S. federal government work, public domain. EIA's disclaimer applies: the
  data are not legal documents and come with no warranty.

## Natural Earth

- What: `ne_10m_admin_1_states_provinces`, `ne_10m_populated_places_simple` (USA,
  population at least 5,000), `ne_10m_rivers_lake_centerlines` and `ne_10m_roads`
  (major highways), clipped to lon -106.2 to -99.2, lat 29.4 to 34.6. Downloaded from
  <https://github.com/nvkelso/natural-earth-vector>.
- Licence: public domain. Credit "Made with Natural Earth" is appreciated.
- Limits: 1:10m lines are generalised to roughly a kilometre.

## Data we looked at but do not ship

- EOG's current VIIRS Nightfire flaring release (MYC25Q4, annual site records 2012-2025
  and monthly series; Zhizhin et al., 2026, Zenodo, https://doi.org/10.5281/zenodo.23091822)
  is licensed CC BY-NC 4.0. Non-commercial terms do not fit an MIT-licensed repository that
  others may reuse commercially, so it is not included. Use it directly if your use is
  non-commercial; the loaders here accept the same kind of site table.
- Nightly VNF detections are available from EOG by subscription (academic access on
  request) and cannot be redistributed. That is why the raster demo uses synthetic
  nightly detections.
- Elvidge, C. D., & Zhizhin, M. (2021). *Global Gas Flare Survey by Infrared Imaging,
  VIIRS Nightfire, 2012-2019*. ORNL DAAC. https://doi.org/10.3334/ORNLDAAC/1874 lists
  annual site volumes for 2012-2019 as a U.S. government work, but downloading it requires
  a NASA Earthdata login, which our build machine does not have. It is the best
  open source for a real multi-year comparison; see the main README for how to load it.
