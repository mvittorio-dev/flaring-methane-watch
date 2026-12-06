"""Write the flare-site catalogue and detections as GIS files and draw a map.

    python examples/gis_outputs.py            # files in docs/sample_outputs, map in docs/figures
    python examples/gis_outputs.py --quick    # small run into a temp folder

Outputs (synthetic detections around a made-up basin centre in West Texas, EPSG:4326):
  flare_sites.gpkg     layer flare_sites: one point per persistent site with volume, CO2, CH4 slip
                       and the routine-flaring flag; layer detections: every night-time detection
  flare_density.tif    radiant heat summed on a 0.01° grid (MW-nights)
"""
import argparse
import pathlib
import tempfile

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--quick", action="store_true", help="small run into a temp folder (CI)")
args = ap.parse_args()
ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = pathlib.Path(tempfile.mkdtemp()) if args.quick else ROOT / "docs" / "sample_outputs"
FIG = OUT if args.quick else ROOT / "docs" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
TAGS = {"synthetic": "true", "source": ROOT.name, "note": "synthetic demo data with a made-up location"}

import pandas as pd

from flarewatch import (classify_detections, cluster_sites, estimate_emissions, make_detections,
                        routine_flaring_flags, site_catalog)
from flarewatch.geoout import grid_transform, points, write_geotiff, write_vector

raw = make_detections(n_sites=15 if args.quick else 40, days=365 if args.quick else 730, seed=1)
df = classify_detections(raw)
flares = cluster_sites(df[df.source == "flare"])
df = df.merge(flares[["site_id"]], left_index=True, right_index=True, how="left").fillna({"site_id": -1})
cat = site_catalog(flares, n_nights=raw["date"].nunique())
sites = estimate_emissions(cat)
flags = routine_flaring_flags(df.assign(site_id=df.site_id.astype(int)))
sites["routine_flag"] = sites.index.isin(flags.index)
sites = sites.reset_index().rename(columns={"index": "site_id"})
for c in ("first_seen", "last_seen"):
    sites[c] = pd.to_datetime(sites[c]).dt.strftime("%Y-%m-%d")
write_vector(points(sites), OUT / "flare_sites.gpkg", "flare_sites")
det = df.assign(date=pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d"))[["date", "lat", "lon", "temp_k", "rh_mw", "source", "site_id"]]
write_vector(points(det), OUT / "flare_sites.gpkg", "detections")

res = 0.01
x0, y1 = np.floor(df.lon.min() / res) * res, np.ceil(df.lat.max() / res) * res
nx = int(np.ceil((df.lon.max() - x0) / res)) + 1
ny = int(np.ceil((y1 - df.lat.min()) / res)) + 1
grid = np.zeros((ny, nx), "float32")
fl = df[df.source == "flare"]
np.add.at(grid, (((y1 - fl.lat) / res).astype(int), ((fl.lon - x0) / res).astype(int)), fl.rh_mw)
T = grid_transform(x0, y1, res)
write_geotiff(OUT / "flare_density.tif", grid, T, "EPSG:4326", band_names=["radiant_heat_mw_nights"], tags=TAGS)

fig, ax = plt.subplots(figsize=(9, 7))
o = df[df.source == "other"]
ax.imshow(np.log1p(grid), extent=(x0, x0 + nx * res, y1 - ny * res, y1), cmap="Greys", alpha=0.6)
ax.scatter(o.lon, o.lat, s=3, c="#8fb3d9", label="other hot spots (< 1400 K)")
sc = ax.scatter(sites.lon, sites.lat, s=12 + 4 * sites.volume_mm3, c=sites.co2e20_kt, cmap="inferno_r",
                edgecolor="k", lw=0.4, label="flare sites (size = volume)", zorder=3)
r = sites[sites.routine_flag]
ax.scatter(r.lon, r.lat, s=12 + 4 * r.volume_mm3, facecolors="none", edgecolors="red", lw=1.6,
           label="routine-flaring flag", zorder=4)
plt.colorbar(sc, ax=ax, shrink=0.8, label="CO₂e (GWP20), kt")
ax.set_aspect(1 / np.cos(np.radians(sites.lat.mean())))
ax.set_xlabel("longitude"); ax.set_ylabel("latitude"); ax.legend(loc="lower left", fontsize=8)
ax.set_title("Synthetic flare-site catalogue (grey: radiant-heat density)", fontsize=11)
fig.tight_layout(); fig.savefig(FIG / "flare_sites_map.png", dpi=120)
print("wrote", sorted(p.name for p in OUT.iterdir()))
