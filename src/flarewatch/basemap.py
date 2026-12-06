"""Basemap and reference layers for the Permian Basin demo.

The context layers in ``flarewatch/data`` are small clips of public, openly licensed
data (see ``data/README.md``):

* Natural Earth 1:10m states, populated places, rivers and major highways (public domain).
  At 1:10m the state lines are generalised to roughly a kilometre; fine for an overview
  map, not for deciding which side of the Texas-New Mexico line a flare is on.
* U.S. EIA play boundaries used here as outlines of the Delaware and Midland basins
  (public domain, U.S. federal government work).

Maps are drawn in :data:`MAP_CRS`, NAD83 / Texas Centric Albers Equal Area (EPSG:3083),
so a grid cell has the same ground area everywhere and axes can be labelled in km.
Grid north differs from true north by up to about 2.5 degrees at the western edge of
the area, which is too small to matter on these maps.
"""
from __future__ import annotations

import pathlib

import numpy as np

DATA = pathlib.Path(__file__).resolve().parent / "data"

#: Analysis area (lon_min, lat_min, lon_max, lat_max), EPSG:4326. Covers the Delaware and
#: Midland basins of West Texas and south-east New Mexico.
AOI_LONLAT = (-105.0, 30.3, -100.3, 33.8)
#: Projected CRS for grids and maps (metres, equal area).
MAP_CRS = "EPSG:3083"

FILES = {
    "states": "ne10m_states_permian.geojson",
    "places": "ne10m_places_permian.geojson",
    "rivers": "ne10m_rivers_permian.geojson",
    "roads": "ne10m_roads_permian.geojson",
    "basins": "eia_permian_subbasins.geojson",
}
LABEL_PLACES = ["Midland", "Odessa", "Carlsbad", "Hobbs", "Pecos", "Fort Stockton", "Big Spring"]
#: Where to write the basin names (lon, lat): outside the busiest parts of each outline.
BASIN_LABELS = {"Delaware Basin": (-103.75, 32.98), "Midland Basin": (-101.55, 30.95)}


def layer(name: str, crs: str | None = MAP_CRS):
    """Load one context layer (states, places, rivers, roads, basins), reprojected to ``crs``."""
    import geopandas as gpd
    g = gpd.read_file(DATA / FILES[name])
    return g.to_crs(crs) if crs else g


def aoi_bounds(crs: str = MAP_CRS, pad_m: float = 0.0):
    """AOI bounds (xmin, ymin, xmax, ymax) in ``crs``, from the densified lon/lat box."""
    import geopandas as gpd
    from shapely.geometry import box
    g = gpd.GeoSeries([box(*AOI_LONLAT).segmentize(0.05)], crs="EPSG:4326").to_crs(crs)
    x0, y0, x1, y1 = g.total_bounds
    return (x0 - pad_m, y0 - pad_m, x1 + pad_m, y1 + pad_m)


def draw_basemap(ax, extent_m=None, crs: str = MAP_CRS, km: bool = True, labels: bool = True,
                 basins: bool = True, land_color="#f4f2ee", zorder: float = 0):
    """Draw states, rivers, highways, basin outlines and town labels on ``ax``.

    Coordinates are plotted in km of ``crs`` when ``km`` is True (the default), so
    rasters drawn with :func:`raster_extent_km` line up. Returns the axis limits used.
    """
    s = 1e-3 if km else 1.0
    x0, y0, x1, y1 = extent_m or aoi_bounds(crs)

    def plot(g, **kw):
        g = g.copy()
        g.geometry = g.geometry.scale(s, s, origin=(0, 0))
        g.plot(ax=ax, **kw)

    st = layer("states", crs)
    plot(st, color=land_color, edgecolor="none", zorder=zorder)
    plot(layer("rivers", crs), color="#7fa7c9", lw=0.8, zorder=zorder + 0.2)
    plot(layer("roads", crs), color="#b9b2a6", lw=0.7, zorder=zorder + 0.3)
    _lines(ax, st.boundary, s, color="0.35", lw=1.0, ls=(0, (4, 2)), zorder=zorder + 0.5)
    if basins:
        _lines(ax, layer("basins", crs).boundary, s, color="#5a5a5a", lw=0.9, zorder=zorder + 0.6)
    if labels:
        pl = layer("places", crs)
        pl = pl[pl["name"].isin(LABEL_PLACES)]
        for _, r in pl.iterrows():
            x, y = r.geometry.x * s, r.geometry.y * s
            if x0 * s < x < x1 * s and y0 * s < y < y1 * s:
                ax.plot(x, y, "s", ms=3.5, color="0.1", zorder=zorder + 5)
                ax.annotate(r["name"], (x, y), xytext=(4, 3), textcoords="offset points",
                            fontsize=7.5, color="0.1", zorder=zorder + 5,
                            path_effects=_halo())
        for n, pos in _state_label_pos(st, s).items():
            ax.text(*pos, n, fontsize=8, color="0.4", style="italic", ha="center", zorder=zorder + 5)
    ax.set_xlim(x0 * s, x1 * s)
    ax.set_ylim(y0 * s, y1 * s)
    ax.set_aspect("equal")
    unit = "km" if km else "m"
    ax.set_xlabel(f"easting ({unit}, EPSG:3083)", fontsize=8)
    ax.set_ylabel(f"northing ({unit})", fontsize=8)
    ax.tick_params(labelsize=7)
    return ax.get_xlim(), ax.get_ylim()


def _lines(ax, geoms, s, **kw):
    """Plot (multi)line geometries one part at a time so dash patterns render evenly.

    Shared borders (e.g. Texas / New Mexico appear in both state outlines) are merged
    first, otherwise two offset dash patterns overlap and look like a solid line."""
    import shapely
    merged = shapely.line_merge(shapely.union_all(list(geoms)))
    for g in [merged]:
        for part in getattr(g, "geoms", [g]):
            x, y = np.asarray(part.xy)
            ax.plot(x * s, y * s, **kw)


def state_lines(ax, crs=MAP_CRS, km=True, **kw):
    """Only the dashed state boundaries (for small multiples)."""
    style = dict(color="0.35", lw=0.8, ls=(0, (4, 2)))
    _lines(ax, layer("states", crs).boundary, 1e-3 if km else 1.0, **{**style, **kw})


def _state_label_pos(st, s):
    """Fixed label spots for the two states, placed away from the basin interiors."""
    import geopandas as gpd
    pts = gpd.GeoSeries.from_xy([-104.6, -100.95], [33.6, 33.6], crs="EPSG:4326").to_crs(st.crs)
    return {"NEW MEXICO": (pts.iloc[0].x * s, pts.iloc[0].y * s),
            "TEXAS": (pts.iloc[1].x * s, pts.iloc[1].y * s)}


def _halo(width=2.2):
    import matplotlib.patheffects as pe
    return [pe.withStroke(linewidth=width, foreground="white")]


def label_basins(ax, km=True, crs=MAP_CRS, fontsize=8):
    """Write 'Delaware Basin' / 'Midland Basin' at :data:`BASIN_LABELS`."""
    import geopandas as gpd
    s = 1e-3 if km else 1.0
    names = list(BASIN_LABELS)
    lon, lat = np.array([BASIN_LABELS[n] for n in names]).T
    pts = gpd.GeoSeries.from_xy(lon, lat, crs="EPSG:4326").to_crs(crs)
    for n, p in zip(names, pts):
        ax.text(p.x * s, p.y * s, n, fontsize=fontsize, color="0.2", ha="center", zorder=6,
                fontweight="bold", path_effects=_halo())


def legend_handles():
    """Legend entries for the basemap line work."""
    from matplotlib.lines import Line2D
    return [Line2D([], [], color="0.35", lw=1.0, ls=(0, (4, 2)), label="state line"),
            Line2D([], [], color="#5a5a5a", lw=0.9, label="basin outline (EIA)"),
            Line2D([], [], color="#b9b2a6", lw=0.9, label="major highway"),
            Line2D([], [], color="#7fa7c9", lw=0.9, label="river")]


def scale_bar(ax, length_km=50, x=0.05, y=0.05, color="0.15"):
    """Scale bar for an axis whose data units are km."""
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    sx = x0 + x * (x1 - x0); sy = y0 + y * (y1 - y0)
    ax.plot([sx, sx + length_km], [sy, sy], color=color, lw=3, solid_capstyle="butt", zorder=20)
    ax.text(sx + length_km / 2, sy + 0.015 * (y1 - y0), f"{length_km:g} km", ha="center",
            va="bottom", fontsize=7.5, color=color, zorder=20, path_effects=_halo())


def north_arrow(ax, x=0.95, y=0.84, color="0.15"):
    """North arrow in axes coordinates (grid north; within ~2.5 degrees of true north here)."""
    ax.annotate("N", xy=(x, y + 0.09), xytext=(x, y), xycoords="axes fraction", ha="center",
                va="center", fontsize=9, color=color, zorder=20,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=1.4))


def raster_extent_km(transform, shape):
    """imshow ``extent`` in km for a raster on a metric grid."""
    rows, cols = shape[-2:]
    a = transform
    return tuple(np.array([a.c, a.c + cols * a.a, a.f + rows * a.e, a.f]) / 1000.0)
