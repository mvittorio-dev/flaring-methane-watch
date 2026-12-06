"""Synthetic VNF-like detections: persistent flare sites (some declining under policy),
plus transient biomass fires."""
import numpy as np
import pandas as pd


def make_detections(n_sites=40, days=730, start="2023-01-01", seed=0, center=(31.9, -102.3)):
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start, periods=days, freq="D")
    rows = []
    for s in range(n_sites):
        lat = center[0] + rng.normal(0, 0.4); lon = center[1] + rng.normal(0, 0.5)
        size = rng.lognormal(1.0, 0.8)                     # MW
        p0 = rng.uniform(0.2, 0.8)
        decline = rng.random() < 0.4                       # operator adopts capture
        for i, d in enumerate(dates):
            p = p0 * (1 - 0.8 * i / days if decline else 1)
            if rng.random() < p * 0.7:                     # 0.7 = clear-sky probability
                rows.append((d, lat + rng.normal(0, 0.002), lon + rng.normal(0, 0.002),
                             rng.normal(1800, 120), size * rng.lognormal(0, 0.3), s, decline))
    for _ in range(int(days * 0.8)):                       # biomass/agricultural fires
        rows.append((dates[rng.integers(days)], center[0] + rng.normal(0, 1.2),
                     center[1] + rng.normal(0, 1.2), rng.normal(1150, 120),
                     rng.lognormal(0.5, 1.0), -1, False))
    df = pd.DataFrame(rows, columns=["date", "lat", "lon", "temp_k", "rh_mw", "true_site", "true_decline"])
    return df.sample(frac=1, random_state=seed).reset_index(drop=True)


BEHAVIOURS = ("steady", "declining", "increasing", "new", "stopped")


def thin_sites(sites: pd.DataFrame, n: int, min_km: float = 2.5, seed: int = 0) -> pd.DataFrame:
    """Pick up to ``n`` sites, largest volume first, at least ``min_km`` apart.

    Real Permian flares are often a few hundred metres apart; thinning keeps the
    synthetic demo's sites separable by DBSCAN so per-site trends can be checked."""
    from scipy.spatial import cKDTree
    s = sites.sort_values("bcm_2019", ascending=False).reset_index(drop=True)
    lat0 = np.radians(s["lat"].mean())
    xy = np.c_[s["lon"] * 111.32 * np.cos(lat0), s["lat"] * 110.57]
    keep = []
    for i in range(len(s)):
        if keep and cKDTree(xy[keep]).query(xy[i])[0] < min_km:
            continue
        keep.append(i)
        if len(keep) == n:
            break
    return s.iloc[keep].reset_index(drop=True)


def make_permian_detections(sites: pd.DataFrame | None = None, n_sites: int = 150,
                            start: str = "2023-01-01", years: int = 2, seed: int = 0,
                            shares=(0.55, 0.25, 0.07, 0.07, 0.06), fires_per_day: float = 0.8):
    """Synthetic nightly VIIRS-Nightfire-like detections at REAL flare locations.

    Site positions, relative size and detection frequency come from the World Bank 2019
    Permian flare list shipped with the package (``realdata.wb_flares_2019``); everything
    else is simulated: the nightly time series, the clear-sky pattern (cloudier in the
    July-September monsoon), radiant heat per detection (lognormal, typical VNF values of
    roughly 0.5-20 MW, larger for sites that flared more in 2019), and each site's
    behaviour over the period, drawn with probabilities ``shares`` from
    ``BEHAVIOURS`` = steady, declining (capture or shut-in: flaring falls to ~20 %),
    increasing (doubles), new (starts in the second half) and stopped (ends in the second
    half). Dates are labels for a scenario, not observations.

    Returns ``(detections, sites)``: one row per detection with ``date, lat, lon, temp_k,
    rh_mw`` plus the truth columns ``true_site`` (-1 for vegetation fires) and
    ``behaviour``; and the input sites with their ``true_site`` index and behaviour.
    Without ``sites``, :func:`thin_sites` picks ``n_sites`` real flares at least 2.5 km
    apart so DBSCAN can separate them.
    """
    rng = np.random.default_rng(seed)
    if sites is None:
        from .realdata import wb_flares_2019
        sites = thin_sites(wb_flares_2019(as_gdf=False), n_sites, seed=seed)
    dates = pd.date_range(start, periods=365 * years, freq="D")
    nd = len(dates)
    doy = dates.dayofyear.to_numpy()
    clear = 0.80 - 0.18 * np.exp(-0.5 * ((doy - 220) / 30.0) ** 2)   # monsoon dip
    t = np.arange(nd) / nd
    med = sites["bcm_2019"].median()
    beh = rng.choice(len(BEHAVIOURS), size=len(sites), p=np.asarray(shares) / np.sum(shares))
    lat0 = np.radians(sites["lat"].mean())
    rows = []
    for i, s in sites.reset_index(drop=True).iterrows():
        b = BEHAVIOURS[beh[i]]
        p0 = float(np.clip(s.get("detection_freq_pct", 20) / 100 * 1.5, 0.05, 0.95))
        size = float(np.clip(3.0 * np.sqrt(s["bcm_2019"] / med), 0.4, 25.0))
        if b == "steady":
            act = np.ones(nd)
        elif b == "declining":
            act = np.clip(1 - 0.8 * (t - 0.25) / 0.75, 0.2, 1.0)
        elif b == "increasing":
            act = 1 + np.clip((t - 0.25) / 0.75, 0, 1)
        elif b == "new":
            act = (t >= rng.uniform(0.5, 0.75)).astype(float)
        else:
            act = (t < rng.uniform(0.5, 0.75)).astype(float)
        p = np.clip(p0 * np.minimum(act, 1.0), 0, 1) * clear
        hit = rng.random(nd) < p
        k = int(hit.sum())
        if not k:
            continue
        scale = np.where(act > 1, act, 1.0)[hit]                 # increasing sites burn more
        jx = rng.normal(0, 0.25, k) / (111.32 * np.cos(lat0))     # ~250 m geolocation scatter
        jy = rng.normal(0, 0.25, k) / 110.57
        rows.append(pd.DataFrame({
            "date": dates[hit], "lat": s["lat"] + jy, "lon": s["lon"] + jx,
            "temp_k": rng.normal(1850, 110, k), "rh_mw": size * scale * rng.lognormal(0, 0.35, k),
            "true_site": i, "behaviour": b}))
    nf = rng.poisson(fires_per_day * nd)                           # grass / agricultural fires
    rows.append(pd.DataFrame({
        "date": dates[rng.integers(nd, size=nf)],
        "lat": rng.uniform(30.4, 33.7, nf), "lon": rng.uniform(-104.9, -100.4, nf),
        "temp_k": rng.normal(1150, 120, nf), "rh_mw": rng.lognormal(0.3, 0.9, nf),
        "true_site": -1, "behaviour": "vegetation fire"}))
    df = pd.concat(rows, ignore_index=True)
    return df.sample(frac=1, random_state=seed).reset_index(drop=True), sites.assign(
        true_site=np.arange(len(sites)), behaviour=[BEHAVIOURS[j] for j in beh])
