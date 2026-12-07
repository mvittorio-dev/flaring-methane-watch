"""From nightly VIIRS Nightfire (VNF) detections to a catalogue of flare sites.

Expected columns: ``date, lat, lon, temp_k, rh_mw`` (radiant heat, MW). These are
present in EOG VNF CSV/KMZ products (column names vary by version; rename on load).
"""
import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN

EARTH_KM = 6371.0088


def classify_detections(df, flare_min_k=1400, flare_max_k=2400):
    """Label each detection 'flare' or 'other' (biomass fire, industrial) by Planck
    temperature. Gas flares burn ~1600–2000 K; vegetation fires ~1000–1300 K
    (Elvidge et al., 2013)."""
    out = df.copy()
    out["source"] = np.where(out["temp_k"].between(flare_min_k, flare_max_k), "flare", "other")
    return out


def cluster_sites(df, eps_km=0.75, min_samples=5):
    """Group repeated detections into persistent sites using haversine DBSCAN.
    Returns df with integer ``site_id`` (-1 = transient / noise)."""
    out = df.copy()
    if out.empty:
        out["site_id"] = pd.Series(dtype=int)
        return out
    X = np.radians(out[["lat", "lon"]].to_numpy())
    labels = DBSCAN(eps=eps_km / EARTH_KM, min_samples=min_samples, metric="haversine",
                    algorithm="ball_tree").fit_predict(X)
    out["site_id"] = labels
    return out


def site_catalog(df, n_nights=None):
    """Per-site summary: location, first/last seen, detection nights, persistence, mean temp, total RH."""
    d = df[df["site_id"] >= 0]
    n_nights = n_nights or df["date"].nunique()
    g = d.groupby("site_id")
    cat = pd.DataFrame({
        "lat": g["lat"].median(), "lon": g["lon"].median(),
        "first_seen": g["date"].min(), "last_seen": g["date"].max(),
        "nights": g["date"].nunique(), "mean_temp_k": g["temp_k"].mean(),
        "total_rh_mw_nights": g["rh_mw"].sum(),
    })
    cat["persistence"] = cat["nights"] / n_nights
    return cat.sort_values("total_rh_mw_nights", ascending=False)
