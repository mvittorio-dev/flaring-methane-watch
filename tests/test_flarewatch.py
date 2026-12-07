import numpy as np
import pandas as pd
from flarewatch import (EmissionFactors, classify_detections, cluster_sites, estimate_emissions,
                        make_detections, routine_flaring_flags, site_catalog, theil_sen_trend)


def _pipeline(seed=0):
    raw = make_detections(n_sites=12, days=365, seed=seed)
    df = classify_detections(raw)
    fl = cluster_sites(df[df.source == "flare"])
    return raw, df, fl, site_catalog(fl, n_nights=raw.date.nunique())


def test_temperature_classification():
    raw, df, *_ = _pipeline()
    acc = ((df.source == "flare") == (raw.true_site >= 0)).mean()
    assert acc > 0.95


def test_site_count_recovered():
    raw, _, fl, cat = _pipeline()
    assert abs(len(cat) - 12) <= 1


def test_emissions_monotonic_in_efficiency():
    *_, cat = _pipeline()
    a = estimate_emissions(cat, EmissionFactors(destruction_efficiency=0.98))
    b = estimate_emissions(cat, EmissionFactors(destruction_efficiency=0.91))
    assert b.ch4_slip_t.sum() > 4 * a.ch4_slip_t.sum()
    assert (a.co2e20_kt >= a.co2e100_kt).all()


def test_trend_detects_decline():
    s = pd.Series(100 - 2 * np.arange(24) + np.random.default_rng(0).normal(0, 3, 24))
    t = theil_sen_trend(s)
    assert t["ci_high"] < 0 and t["p_value"] < 0.01


def test_routine_flags():
    raw, df, fl, _ = _pipeline()
    df = df.join(fl["site_id"]).fillna({"site_id": -1})
    flags = routine_flaring_flags(df.assign(site_id=df.site_id.astype(int)), min_persistence=0.2)
    assert len(flags) > 0 and flags.max() <= 1


def test_cluster_sites_on_no_detections():
    import pandas as pd
    from flarewatch.detections import cluster_sites
    out = cluster_sites(pd.DataFrame({"lat": [], "lon": []}))
    assert out.empty and "site_id" in out
