"""Loaders for the small real datasets shipped with the package (Permian Basin clips).

See ``flarewatch/data/README.md`` for sources, licences and the attribution to use.

* :func:`wb_flares_2019` - World Bank GGFR site-level flared-volume estimates for 2019,
  derived from VIIRS Nightfire by the Earth Observation Group (Colorado School of Mines).
  One row per flare, with annual volume in billion m³ (BCM). CC BY 4.0.
* :func:`noaa_oilgas_anomalies` - NOAA NESDIS persistent thermal-anomaly polygons of
  type Oil/gas (gas-flaring facilities) from the "Fire - Global Persistent Anomalies"
  layer. CC0 1.0.
"""
from __future__ import annotations

import pathlib

import pandas as pd

DATA = pathlib.Path(__file__).resolve().parent / "data"
WB_2019 = DATA / "wb_ggfr_flares_2019_permian.csv"
NOAA_PA = DATA / "noaa_persistent_anomalies_oilgas_permian.geojson"

WB_ATTRIBUTION = ("Flare volumes 2019: World Bank Global Gas Flaring Reduction Partnership / "
                  "Earth Observation Group, Colorado School of Mines (VIIRS Nightfire), CC BY 4.0")
NOAA_ATTRIBUTION = "Persistent anomaly polygons: NOAA NESDIS, CC0 1.0"
NE_ATTRIBUTION = "Basemap: Natural Earth (public domain); basin outlines: U.S. EIA"


def wb_flares_2019(as_gdf: bool = True):
    """World Bank 2019 flare list for the Permian Basin clip (1,382 sites, ~8.0 BCM).

    Columns: ``catalog_id, site_no, iso3, lat, lon, bcm_2019`` (billion m³ flared in 2019),
    ``avg_temp_k``, ``ellipticity``, ``detection_freq_pct`` (per cent of cloud-free
    overpasses with a detection), ``clear_obs`` (cloud-free overpasses in the year) and
    ``flare_type`` (upstream / refinery)."""
    df = pd.read_csv(WB_2019)
    if not as_gdf:
        return df
    import geopandas as gpd
    return gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.lon, df.lat), crs="EPSG:4326")


def noaa_oilgas_anomalies():
    """NOAA Oil/gas persistent-anomaly polygons inside the Permian clip (EPSG:4326).

    ``source`` is NOAA (visual or automated mapping on high-resolution imagery) or
    "Liu et al 2018" (persistent VIIRS Nightfire heat sources); ``year_mapped`` is the
    approximate year the site was mapped."""
    import geopandas as gpd
    return gpd.read_file(NOAA_PA)
