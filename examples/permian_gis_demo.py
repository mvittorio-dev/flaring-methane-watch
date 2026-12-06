"""Raster and GIS demo for the Permian Basin (West Texas / south-east New Mexico).

    python examples/permian_gis_demo.py           # files in docs/sample_outputs/permian, maps in docs/figures
    python examples/permian_gis_demo.py --quick   # fewer sites, temp folder (CI)

Part 1 uses REAL data shipped with the package (see src/flarewatch/data/README.md):
  * World Bank GGFR / EOG site-level flared volumes for 2019 (CC BY 4.0)
  * NOAA NESDIS persistent thermal-anomaly polygons of type Oil/gas (CC0)
Part 2 uses SYNTHETIC nightly detections placed at real 2019 flare locations, because
nightly VIIRS Nightfire detections are not openly redistributable. Its dates (2023-2024)
label a scenario, not observations.

Outputs (EPSG:3083, NAD83 / Texas Centric Albers Equal Area, metres):
  real_2019_flares.gpkg                 wb2019_flares (points), noaa_oilgas_sites (polygons + joined volume)
  real_2019_flared_volume_5km.tif       World Bank 2019 volume summed per 5 km cell (million m3)
  synthetic_monthly_radiant_heat_3km.tif  24 bands, one per month (MW-nights)
  synthetic_annual_mean_radiant_heat_3km.tif  2 bands: mean monthly radiant heat 2023, 2024
  synthetic_change_2024_vs_2023_3km.tif   2 bands: difference (MW-nights/month), relative change (%)
  synthetic_persistence_3km.tif           2 bands: share of nights with a flare, 2023 and 2024
  synthetic_flare_sites.gpkg              sites (points) and site_footprints (polygons) with
                                          emissions, persistence and Theil-Sen trend
"""
import argparse
import pathlib
import tempfile

import matplotlib

matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from flarewatch import (classify_detections, cluster_sites, estimate_emissions, site_catalog)
from flarewatch.basemap import (MAP_CRS, aoi_bounds, draw_basemap, label_basins, legend_handles,
                                north_arrow, raster_extent_km, scale_bar, state_lines)
from flarewatch.emissions import emissions_from_volume
from flarewatch.geoout import write_geotiff, write_vector
from flarewatch.rasters import (accumulate, annual_means, change, make_grid, monthly_stack,
                                persistence, project, site_footprints, site_monthly, site_trends)
from flarewatch.realdata import (NE_ATTRIBUTION, NOAA_ATTRIBUTION, WB_ATTRIBUTION,
                                 noaa_oilgas_anomalies, wb_flares_2019)
from flarewatch.synthetic import make_permian_detections

ap = argparse.ArgumentParser()
ap.add_argument("--quick", action="store_true", help="small run into a temp folder (CI)")
args = ap.parse_args()
ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = pathlib.Path(tempfile.mkdtemp()) if args.quick else ROOT / "docs" / "sample_outputs" / "permian"
FIG = OUT if args.quick else ROOT / "docs" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
DPI = 80 if args.quick else 130
EXT = aoi_bounds(MAP_CRS)

# ----------------------------------------------------------------------------- part 1: real
wb = wb_flares_2019().to_crs(MAP_CRS)
wb = emissions_from_volume(wb, "bcm_2019")
noaa = noaa_oilgas_anomalies().to_crs(MAP_CRS)
noaa["area_km2"] = noaa.area / 1e6

# Which World Bank flares fall in (or within 400 m of) a NOAA polygon? VIIRS positions
# carry a few hundred metres of error, so an exact point-in-polygon test is too strict.
import geopandas as gpd

buf = noaa[["noaa_id", "geometry"]].copy()
buf["geometry"] = buf.buffer(400)
hit = gpd.sjoin(wb[["catalog_id", "bcm_2019", "geometry"]], buf, predicate="within", how="left")
hit = hit.sort_values("noaa_id").drop_duplicates("catalog_id")       # one polygon per flare
wb["noaa_id"] = wb["catalog_id"].map(hit.set_index("catalog_id")["noaa_id"])
agg = wb.dropna(subset=["noaa_id"]).groupby("noaa_id").agg(
    wb_flares_2019=("catalog_id", "size"), bcm_2019=("bcm_2019", "sum"))
noaa = noaa.merge(agg, left_on="noaa_id", right_index=True, how="left").fillna(
    {"wb_flares_2019": 0, "bcm_2019": 0.0})
noaa = emissions_from_volume(noaa, "bcm_2019")
share_vol = wb.loc[wb.noaa_id.notna(), "bcm_2019"].sum() / wb.bcm_2019.sum()
share_poly = (noaa.wb_flares_2019 > 0).mean()
print(f"[real] {len(wb)} World Bank 2019 flares, {wb.bcm_2019.sum():.2f} BCM; "
      f"CO2 {wb.co2_kt.sum() / 1000:.1f} Mt at 98 % destruction (screening factors)")
print(f"[real] {share_vol:.0%} of 2019 volume lies within 400 m of a NOAA oil/gas polygon; "
      f"{share_poly:.0%} of the {len(noaa)} NOAA polygons hold a 2019 flare")

write_vector(wb, OUT / "real_2019_flares.gpkg", "wb2019_flares")
write_vector(noaa, OUT / "real_2019_flares.gpkg", "noaa_oilgas_sites")
g5 = make_grid(EXT, 5000, MAP_CRS)
vol5 = accumulate(g5, wb.geometry.x, wb.geometry.y, wb["volume_mm3"])
write_geotiff(OUT / "real_2019_flared_volume_5km.tif", vol5, g5.transform, MAP_CRS,
              band_names=["flared_volume_2019_million_m3"],
              tags={"units": "million m3 per 5 km cell", "source": WB_ATTRIBUTION,
                    "synthetic": "false"})

# ------------------------------------------------------------------------ part 2: synthetic
raw, true_sites = make_permian_detections(n_sites=40 if args.quick else 350, seed=3)
df = classify_detections(raw)
fl = cluster_sites(df[df.source == "flare"])
fl = project(fl, MAP_CRS)
nights = {y: 365 for y in (2023, 2024)}
cat = site_catalog(fl, n_nights=sum(nights.values()))
sites = estimate_emissions(cat)
tr = site_trends(fl, start="2023-01", end="2024-12")
sites = sites.join(tr)
for y in (2023, 2024):
    sub = fl[pd.to_datetime(fl.date).dt.year == y]
    sites[f"persistence_{y}"] = sub[sub.site_id >= 0].groupby("site_id").date.nunique() / nights[y]
    sites[f"rh_{y}_mwn"] = sub[sub.site_id >= 0].groupby("site_id").rh_mw.sum()
sites = sites.fillna({"persistence_2023": 0, "persistence_2024": 0, "rh_2023_mwn": 0, "rh_2024_mwn": 0})
# Theil-Sen misses step changes (a site that starts or stops mid-period has a median slope
# near zero), so flag those from first / last detection as well.
end = pd.Timestamp("2024-12-31")
sites["status"] = np.select(
    [pd.to_datetime(sites.first_seen) > pd.Timestamp("2024-01-31"),
     pd.to_datetime(sites.last_seen) < end - pd.Timedelta("90D")],
    ["new in 2024", "no detection in last 90 days"], "active")
sites["yoy_change_pct"] = np.where(sites.rh_2023_mwn > 0,
                                   100 * (sites.rh_2024_mwn / sites.rh_2023_mwn - 1), np.nan)
# truth, for checking the method on synthetic data only
truth = fl[fl.site_id >= 0].groupby("site_id").behaviour.agg(lambda s: s.mode().iloc[0])
sites["true_behaviour_synthetic"] = truth
sites = sites.reset_index().rename(columns={"index": "site_id"})
for c in ("first_seen", "last_seen"):
    sites[c] = pd.to_datetime(sites[c]).dt.strftime("%Y-%m-%d")
pts = gpd.GeoDataFrame(sites, geometry=gpd.points_from_xy(sites.lon, sites.lat), crs=4326).to_crs(MAP_CRS)
fp = site_footprints(fl, MAP_CRS).merge(sites.drop(columns=["lat", "lon"]), on="site_id")
write_vector(pts, OUT / "synthetic_flare_sites.gpkg", "sites")
write_vector(fp, OUT / "synthetic_flare_sites.gpkg", "site_footprints")
print(f"[synthetic] {len(raw)} detections -> {len(sites)} sites (true {len(true_sites)})")
print("[synthetic] trend class vs simulated behaviour:")
print(pd.crosstab(sites.true_behaviour_synthetic, [sites.trend, sites.status]).to_string())

g2 = make_grid(EXT, 3000, MAP_CRS)
stack, labels = monthly_stack(fl, g2, start="2023-01", end="2024-12")
means = annual_means(stack, labels)
diff, rel = change(means[2023], means[2024], min_level=1.0)
pers = np.stack([persistence(fl[pd.to_datetime(fl.date).dt.year == y], g2, nights[y]) for y in (2023, 2024)])
TAGS = {"synthetic": "true", "note": "synthetic detections at real World Bank 2019 flare locations; "
        "dates label a scenario", "crs_note": "EPSG:3083 NAD83 Texas Centric Albers Equal Area"}
write_geotiff(OUT / "synthetic_monthly_radiant_heat_3km.tif", stack, g2.transform, MAP_CRS,
              band_names=[f"rh_mw_nights_{m}" for m in labels], tags={**TAGS, "units": "MW-nights per cell per month"})
write_geotiff(OUT / "synthetic_annual_mean_radiant_heat_3km.tif", np.stack([means[2023], means[2024]]),
              g2.transform, MAP_CRS, band_names=["mean_monthly_rh_2023", "mean_monthly_rh_2024"],
              tags={**TAGS, "units": "MW-nights per cell per month"})
write_geotiff(OUT / "synthetic_change_2024_vs_2023_3km.tif", np.stack([diff, 100 * rel]), g2.transform,
              MAP_CRS, nodata=np.nan, band_names=["diff_mw_nights_per_month", "rel_change_pct"],
              tags={**TAGS, "units": "band1 MW-nights/month; band2 percent (NaN where 2023 mean < 1)"})
write_geotiff(OUT / "synthetic_persistence_3km.tif", pers, g2.transform, MAP_CRS,
              band_names=["persistence_2023", "persistence_2024"],
              tags={**TAGS, "units": "share of nights with at least one flare detection (0-1)"})
print("[synthetic] basin radiant heat 2023 -> 2024: "
      f"{means[2023].sum() * 12:,.0f} -> {means[2024].sum() * 12:,.0f} MW-nights "
      f"({means[2024].sum() / means[2023].sum() - 1:+.0%})")

# ---------------------------------------------------------------------------------- figures
km = lambda g: g.set_geometry(g.geometry.scale(1e-3, 1e-3, origin=(0, 0)))  # noqa: E731


def finish(ax, bar=50, basins_lbl=True):
    if basins_lbl:
        label_basins(ax)
    scale_bar(ax, bar)
    north_arrow(ax)


# Figure 1: real 2019 data, basin overview + zoom with NOAA polygons
fig, axs = plt.subplots(1, 2, figsize=(14, 6.6), gridspec_kw={"width_ratios": [1.25, 1]})
ax = axs[0]
draw_basemap(ax, EXT)
v = np.where(vol5 > 0, vol5, np.nan)
im = ax.imshow(v, extent=raster_extent_km(g5.transform, vol5.shape), cmap="magma_r",
               norm=mcolors.LogNorm(vmin=1, vmax=np.nanpercentile(v, 99.5)), zorder=2, alpha=0.9,
               interpolation="nearest")
fig.colorbar(im, ax=ax, shrink=0.75, label="flared volume 2019, million m³ per 5 km cell (log)")
finish(ax)
ax.legend(handles=legend_handles(), loc="lower right", fontsize=7, framealpha=0.9)
ZX, ZY = -103.75, 31.6                      # zoom centre (lon, lat) in the Delaware Basin core
zc = gpd.GeoSeries.from_xy([ZX], [ZY], crs=4326).to_crs(MAP_CRS).iloc[0]
zext = (zc.x - 22000, zc.y - 22000, zc.x + 22000, zc.y + 22000)
ax.add_patch(plt.Rectangle((zext[0] / 1e3, zext[1] / 1e3), 44, 44, fill=False, ec="#1f77b4", lw=1.6, zorder=8))
ax.set_title("World Bank / EOG flare volumes, 2019 (real data)", fontsize=11)
ax = axs[1]
draw_basemap(ax, zext, labels=False, basins=False)
km(noaa).plot(ax=ax, facecolor="#c6dbef", edgecolor="#2b6ca3", lw=0.6, zorder=2)
z = wb.cx[zext[0]:zext[2], zext[1]:zext[3]]
sc = ax.scatter(z.geometry.x / 1e3, z.geometry.y / 1e3, s=8 + 900 * z.bcm_2019, c=z.bcm_2019 * 1000,
                cmap="magma_r", norm=mcolors.LogNorm(vmin=0.3, vmax=60), edgecolor="k", lw=0.3, zorder=4)
fig.colorbar(sc, ax=ax, shrink=0.75, label="flared volume per flare, million m³ (log; size too)")
scale_bar(ax, 10); north_arrow(ax)
ax.set_title("Zoom: flares (dots) and NOAA oil/gas heat-source polygons (blue)", fontsize=10)
fig.text(0.01, 0.01, f"{WB_ATTRIBUTION}. {NOAA_ATTRIBUTION}. {NE_ATTRIBUTION}.", fontsize=7, color="0.35")
fig.tight_layout(rect=(0, 0.025, 1, 1))
fig.savefig(FIG / "permian_real_2019.png", dpi=DPI)
plt.close(fig)

# Figure 2: monthly stack, quarterly months of both years, cropped to where the sites are
show = [lab for lab in labels if lab[5:] in ("01", "04", "07", "10")]
cx0, cy0, cx1, cy1 = (fl.x.min() - 15000, fl.y.min() - 15000, fl.x.max() + 15000, fl.y.max() + 15000)
fig, axs = plt.subplots(2, 4, figsize=(15, 6.6), layout="constrained")
vmax = np.percentile(stack[stack > 0], 99.5)
norm = mcolors.LogNorm(vmin=5, vmax=vmax)
for ax, lab in zip(axs.flat, show):
    a = stack[labels.index(lab)]
    ax.set_facecolor("#f4f2ee")
    im = ax.imshow(np.where(a > 0, a, np.nan), extent=raster_extent_km(g2.transform, a.shape),
                   cmap="magma_r", norm=norm, interpolation="nearest")
    state_lines(ax)
    ax.set_xlim(cx0 / 1e3, cx1 / 1e3); ax.set_ylim(cy0 / 1e3, cy1 / 1e3)
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{lab}  (band {labels.index(lab) + 1} of {len(labels)})", fontsize=9)
scale_bar(axs[1, 0], 100)
north_arrow(axs[0, 3], x=0.93, y=0.78)
fig.colorbar(im, ax=axs, shrink=0.75, label="radiant heat, MW-nights per 3 km cell per month (log)")
fig.suptitle("SYNTHETIC monthly radiant-heat stack: every third band of 24. Detections are simulated "
             "at real 2019 flare locations; dashed line = Texas / New Mexico border.", fontsize=10.5)
fig.savefig(FIG / "permian_monthly_stack.png", dpi=DPI)
plt.close(fig)

# Figure 3: annual means and change
fig, axs = plt.subplots(1, 3, figsize=(18, 6.2), layout="constrained")
vmax = np.percentile(np.r_[means[2023][means[2023] > 0], means[2024][means[2024] > 0]], 99.5)
for ax, y in zip(axs[:2], (2023, 2024)):
    draw_basemap(ax, EXT, labels=(y == 2023))
    a = means[y]
    im = ax.imshow(np.where(a > 0.5, a, np.nan), extent=raster_extent_km(g2.transform, a.shape),
                   cmap="magma_r", norm=mcolors.LogNorm(vmin=1, vmax=vmax), zorder=2, interpolation="nearest")
    ax.set_title(f"Mean monthly radiant heat, {y} (synthetic)", fontsize=10)
    finish(ax, basins_lbl=(y == 2023))
axs[0].legend(handles=legend_handles(), loc="lower right", fontsize=7, framealpha=0.9)
fig.colorbar(im, ax=axs[:2], shrink=0.7, label="MW-nights per 3 km cell per month (log)")
ax = axs[2]
draw_basemap(ax, EXT, labels=False)
lim = np.percentile(np.abs(diff[diff != 0]), 98)
d = np.where(np.abs(diff) > 0.5, diff, np.nan)
im = ax.imshow(d, extent=raster_extent_km(g2.transform, d.shape), cmap="RdBu_r",
               norm=mcolors.TwoSlopeNorm(0, -lim, lim), zorder=2, interpolation="nearest")
fig.colorbar(im, ax=ax, shrink=0.7, extend="both", label="2024 minus 2023, MW-nights per month")
ax.set_title("Change, 2024 vs 2023 (red = more flaring, blue = less)", fontsize=10)
finish(ax, basins_lbl=False)
fig.savefig(FIG / "permian_change.png", dpi=DPI)
plt.close(fig)

# Figure 4: persistence raster + per-site trends + example series
fig = plt.figure(figsize=(15, 10), layout="constrained")
gs = fig.add_gridspec(2, 2, height_ratios=[2.2, 1])
ax = fig.add_subplot(gs[0, 0])
draw_basemap(ax, EXT, labels=False)
p = pers[1]
im = ax.imshow(np.where(p > 0, p, np.nan), extent=raster_extent_km(g2.transform, p.shape),
               cmap="YlGnBu", vmin=0, vmax=min(1, np.percentile(p[p > 0], 99.5)), zorder=2,
               interpolation="nearest")
fig.colorbar(im, ax=ax, shrink=0.8, label="share of 2024 nights with a flare detection in the cell")
ax.set_title("Persistence, 2024 (synthetic)", fontsize=10)
finish(ax)
ax = fig.add_subplot(gs[0, 1])
draw_basemap(ax, EXT)
pts["map_class"] = np.where(pts.status != "active", pts.status, pts.trend)
style = {"declining": ("#2166ac", "v"), "increasing": ("#b2182b", "^"),
         "new in 2024": ("#e08214", "D"), "no detection in last 90 days": ("#222222", "X"),
         "no clear trend": ("#9a9a9a", "o")}
for cls, (col, mk) in style.items():
    s_ = pts[pts.map_class == cls]
    ax.scatter(s_.geometry.x / 1e3, s_.geometry.y / 1e3, s=10 + 0.25 * s_.mean_mwn_month, c=col,
               marker=mk, edgecolor="white", lw=0.4, zorder=4 if cls == "no clear trend" else 5,
               label=f"{cls} ({len(s_)})")
ax.legend(loc="lower right", fontsize=7.5, title="site class (Theil-Sen trend or status)",
          title_fontsize=7.5, framealpha=0.92)
ax.set_title("Per-site trend 2023-2024 (synthetic; marker size = mean monthly radiant heat)", fontsize=10)
scale_bar(ax, 50); north_arrow(ax)
wide = site_monthly(fl, start="2023-01", end="2024-12")
ax = fig.add_subplot(gs[1, :])
x = wide.index.to_timestamp()
for cls in style:
    ids = pts.loc[pts.map_class == cls].sort_values("mean_mwn_month", ascending=False).site_id
    if len(ids):
        sid = ids.iloc[0]
        ax.plot(x, wide[sid], color=style[cls][0], lw=2, marker=style[cls][1], ms=5,
                label=f"site {sid}: {cls}")
ax.set_ylabel("MW-nights per month"); ax.legend(fontsize=8, loc="upper left", ncol=5)
ax.set_title("Monthly radiant heat of the largest site in each class (synthetic)", fontsize=10)
ax.grid(alpha=0.3); ax.set_ylim(bottom=0)
fig.savefig(FIG / "permian_persistence_trends.png", dpi=DPI)
plt.close(fig)
print("wrote", sorted(p.name for p in OUT.iterdir() if p.suffix in (".tif", ".gpkg", ".png")))
