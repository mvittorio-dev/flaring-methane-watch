"""Gridded products from flare detections: monthly radiant-heat stacks, annual means,
persistence, change between years, per-site trends and site footprints.

All grids are north-up rasters in a projected CRS (metres), so every cell has a known
ground size and the outputs can be written with :func:`flarewatch.geoout.write_geotiff`.
Values are sums of VIIRS Nightfire radiant heat (MW) over the nights in each period,
i.e. MW-nights. A cell with no detection is 0, which means "nothing hot seen on
cloud-free overpasses", not "no flaring": cloudy nights are not observed at all.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .trends import theil_sen_trend


@dataclass
class Grid:
    """A north-up raster grid: affine ``transform``, ``shape`` (rows, cols) and ``crs``."""
    transform: object
    shape: tuple
    crs: str

    @property
    def res(self) -> float:
        return float(self.transform.a)

    @property
    def cell_area_km2(self) -> float:
        return abs(self.transform.a * self.transform.e) / 1e6

    @property
    def bounds(self):
        a, (r, c) = self.transform, self.shape
        return (a.c, a.f + r * a.e, a.c + c * a.a, a.f)

    def index(self, x, y):
        """(row, col, inside) for projected coordinates."""
        a = self.transform
        col = np.floor((np.asarray(x, float) - a.c) / a.a).astype(int)
        row = np.floor((np.asarray(y, float) - a.f) / a.e).astype(int)
        inside = (row >= 0) & (row < self.shape[0]) & (col >= 0) & (col < self.shape[1])
        return row, col, inside


def make_grid(bounds, res: float, crs: str) -> Grid:
    """Grid covering ``bounds`` (xmin, ymin, xmax, ymax) with square cells of ``res`` metres,
    snapped to multiples of ``res`` so grids built for different years line up exactly."""
    from rasterio.transform import from_origin
    x0 = np.floor(bounds[0] / res) * res
    y1 = np.ceil(bounds[3] / res) * res
    cols = int(np.ceil((bounds[2] - x0) / res))
    rows = int(np.ceil((y1 - bounds[1]) / res))
    return Grid(from_origin(x0, y1, res, res), (rows, cols), crs)


def project(df: pd.DataFrame, crs: str, lon="lon", lat="lat") -> pd.DataFrame:
    """Copy of ``df`` with projected ``x``, ``y`` columns (metres) added."""
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    x, y = t.transform(df[lon].to_numpy(), df[lat].to_numpy())
    return df.assign(x=x, y=y)


def accumulate(grid: Grid, x, y, values=None) -> np.ndarray:
    """Sum ``values`` (or count points) into grid cells; points outside the grid are dropped."""
    r, c, ok = grid.index(x, y)
    v = np.ones(len(r)) if values is None else np.asarray(values, float)
    out = np.zeros(grid.shape, "float64")
    np.add.at(out, (r[ok], c[ok]), v[ok])
    return out.astype("float32")


def _xy(df, grid: Grid):
    """``df`` with projected x, y (assumed to be in the grid's CRS if already present)."""
    return df if {"x", "y"} <= set(df.columns) else project(df, grid.crs)


def monthly_stack(df: pd.DataFrame, grid: Grid, value="rh_mw", start=None, end=None):
    """Radiant heat summed per cell and calendar month.

    Returns ``(stack, labels)``: a float32 array (months, rows, cols) in MW-nights and
    the band labels ``"YYYY-MM"``. Months with no detections are kept (all zero), so
    band *i* is always month *i* of the period.
    """
    d = _xy(df, grid)
    dates = pd.to_datetime(d["date"])
    months = pd.period_range(start or dates.min(), end or dates.max(), freq="M")
    per = dates.dt.to_period("M")
    stack = np.zeros((len(months), *grid.shape), "float32")
    for i, m in enumerate(months):
        sel = (per == m).to_numpy()
        if sel.any():
            stack[i] = accumulate(grid, d["x"].to_numpy()[sel], d["y"].to_numpy()[sel],
                                  d[value].to_numpy()[sel])
    return stack, [str(m) for m in months]


def annual_means(stack: np.ndarray, labels) -> dict:
    """Mean of the monthly bands for each year: {year: 2-D array, MW-nights per month}."""
    years = np.array([int(lab[:4]) for lab in labels])
    return {int(y): stack[years == y].mean(axis=0) for y in np.unique(years)}


def persistence(df: pd.DataFrame, grid: Grid, n_nights: int | None = None) -> np.ndarray:
    """Share of nights (0-1) on which a cell had at least one flare detection.

    ``n_nights`` defaults to the number of distinct dates in ``df``; pass the length of
    the period when some nights had no detections anywhere.
    """
    d = _xy(df, grid)
    r, c, ok = grid.index(d["x"], d["y"])
    cells = pd.DataFrame({"date": pd.to_datetime(d["date"]).to_numpy()[ok], "r": r[ok], "c": c[ok]})
    nights = cells.drop_duplicates().groupby(["r", "c"]).size()
    out = np.zeros(grid.shape, "float32")
    n = n_nights or pd.to_datetime(d["date"]).dt.normalize().nunique()
    out[nights.index.get_level_values(0), nights.index.get_level_values(1)] = nights.to_numpy() / n
    return out


def change(before: np.ndarray, after: np.ndarray, min_level: float = 0.0):
    """Absolute change ``after - before`` and relative change (after/before - 1).

    Relative change is NaN where ``before`` is at or below ``min_level`` (new sites have
    no meaningful percentage change)."""
    diff = (after - before).astype("float32")
    with np.errstate(divide="ignore", invalid="ignore"):
        rel = np.where(before > min_level, after / before - 1.0, np.nan).astype("float32")
    return diff, rel


def site_monthly(df: pd.DataFrame, site_col="site_id", value="rh_mw", start=None, end=None):
    """Wide table: rows = months, columns = sites, MW-nights (0 where nothing was seen)."""
    d = df[df[site_col] >= 0]
    dates = pd.to_datetime(d["date"])
    months = pd.period_range(start or pd.to_datetime(df["date"]).min(),
                             end or pd.to_datetime(df["date"]).max(), freq="M")
    t = d.assign(m=dates.dt.to_period("M")).pivot_table(index="m", columns=site_col, values=value,
                                                       aggfunc="sum")
    return t.reindex(months).fillna(0.0)


def site_trends(df: pd.DataFrame, site_col="site_id", value="rh_mw", alpha=0.05,
                start=None, end=None) -> pd.DataFrame:
    """Theil-Sen trend of monthly radiant heat for every site.

    Columns: ``slope_mwn_per_month`` with 95 % CI, ``p_value`` (Kendall), ``mean_mwn_month``,
    ``rel_slope_pct_per_year`` (slope x 12 / mean) and ``trend`` = declining / increasing /
    no clear trend (CI excludes zero and p < ``alpha``).
    """
    wide = site_monthly(df, site_col, value, start, end)
    rows = []
    for sid in wide.columns:
        s = wide[sid]
        t = theil_sen_trend(s.reset_index(drop=True))
        mean = float(s.mean())
        if t["ci_high"] < 0 and t["p_value"] < alpha:
            cls = "declining"
        elif t["ci_low"] > 0 and t["p_value"] < alpha:
            cls = "increasing"
        else:
            cls = "no clear trend"
        rows.append({site_col: sid, "slope_mwn_per_month": t["slope"], "ci_low": t["ci_low"],
                     "ci_high": t["ci_high"], "p_value": t["p_value"], "mean_mwn_month": mean,
                     "rel_slope_pct_per_year": 100 * 12 * t["slope"] / mean if mean > 0 else np.nan,
                     "months": len(s), "trend": cls})
    return pd.DataFrame(rows).set_index(site_col)


def site_footprints(df: pd.DataFrame, crs: str, site_col="site_id", buffer_m: float = 375.0):
    """One polygon per site: convex hull of its detections, buffered by ``buffer_m``
    (default half a VIIRS M-band pixel, 375 m). Area is in km²."""
    import geopandas as gpd
    from shapely.geometry import MultiPoint
    d = df[df[site_col] >= 0]
    d = d if {"x", "y"} <= set(d.columns) else project(d, crs)
    rows = []
    for sid, g in d.groupby(site_col):
        hull = MultiPoint(np.c_[g["x"], g["y"]]).convex_hull.buffer(buffer_m)
        rows.append({site_col: sid, "n_detections": len(g), "area_km2": hull.area / 1e6,
                     "geometry": hull})
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=crs)
