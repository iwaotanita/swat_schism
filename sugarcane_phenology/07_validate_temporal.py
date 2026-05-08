#!/usr/bin/env python3
"""
07_validate_temporal.py — Temporal validation: render the classified-fude
overlay on a Sentinel-2 RGB scene at multiple dates across the data window,
so the user can visually verify whether each parcel's *seasonal NDVI
pattern* matches its assigned class.

For each target date:
  1. STAC-search the lowest-cloud S2 L2A item within ±21 days
  2. Load B04/B03/B02 at 10 m, clip to parcel bbox
  3. Overlay every parcel as a 1-pixel outline colored by cycle_type_dominant
  4. Annotate scene date + cloud-cover %

Output:
  output/validation_fude/strat750_temporal/<YYYYMMDD>.png   — one per date
  output/validation_fude/strat750_temporal/grid_all.png     — packed overview
"""
from __future__ import annotations

import argparse
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import planetary_computer
import pystac_client
import stackstac

STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
COLLECTION = "sentinel-2-l2a"
EPSG_TARGET = 32651
RESOLUTION_M = 10

CLASS_COLORS = {
    "春植え":                       "#2ca02c",
    "夏植え":                       "#ff7f0e",
    "株出し":                       "#1f77b4",
    "春植え_or_株出し-unresolved":  "#9467bd",
    "non-sugarcane":                "#d62728",
    "off-calendar":                 "#7f7f7f",
}
CLASS_LABEL = {
    "春植え":                       "spring-plant",
    "夏植え":                       "summer-plant",
    "株出し":                       "ratoon",
    "春植え_or_株出し-unresolved":  "unresolved",
    "non-sugarcane":                "non-sugarcane",
    "off-calendar":                 "off-calendar",
}

DEFAULT_DATES = [
    "2022-01-15", "2022-04-15", "2022-07-15", "2022-10-15",
    "2023-01-15", "2023-04-15", "2023-07-15", "2023-10-15",
    "2024-01-15", "2024-04-15", "2024-07-15", "2024-10-15",
]


def find_scene_set(bbox_lonlat, target_date: str, max_cloud: float = 30.0,
                   window_days: int = 21):
    """Return a list of S2 items that together cover the bbox.

    Ishigaki straddles three MGRS tiles (51RWH, 51RXH, 51QXG). For full-
    island RGB at any date we need one item per tile, mosaicked. Strategy:
    pick the lowest-cloud item from each MGRS tile within ±window_days.
    """
    target = pd.Timestamp(target_date)
    win_start = (target - pd.Timedelta(days=window_days)).strftime("%Y-%m-%d")
    win_end   = (target + pd.Timedelta(days=window_days)).strftime("%Y-%m-%d")
    cat = pystac_client.Client.open(STAC_URL,
                                     modifier=planetary_computer.sign_inplace)
    search = cat.search(collections=[COLLECTION],
                        bbox=bbox_lonlat,
                        datetime=f"{win_start}/{win_end}")
    items = [it for it in search.items()
             if it.properties.get("eo:cloud_cover", 100) < max_cloud]
    if not items:
        return []
    # Group by MGRS tile and pick the lowest-cloud per tile
    by_tile: dict[str, list] = {}
    for it in items:
        tile = it.properties.get("s2:mgrs_tile") or it.id.split("_")[5]
        by_tile.setdefault(tile, []).append(it)
    picked = []
    for tile, group in by_tile.items():
        group.sort(key=lambda it: it.properties.get("eo:cloud_cover", 100))
        picked.append(group[0])
    return picked


def load_rgb(items, bbox_lonlat):
    """Load + mosaic RGB from multiple items into one full-bbox raster."""
    items = [planetary_computer.sign(it) for it in items]
    stack = stackstac.stack(items,
                            assets=["B04", "B03", "B02"],
                            bounds_latlon=bbox_lonlat,
                            epsg=EPSG_TARGET,
                            resolution=RESOLUTION_M,
                            rescale=False)
    # Mosaic across time: at each pixel, take the first non-nan reading.
    # stackstac arranges items along the 'time' dim even if same date.
    arr = stack.compute().values  # (T, 3, H, W)
    rgb = np.full(arr.shape[1:], np.nan)  # (3, H, W)
    for t in range(arr.shape[0]):
        layer = arr[t]
        mask = np.isnan(rgb[0]) & ~np.isnan(layer[0])
        for b in range(3):
            rgb[b][mask] = layer[b][mask]
    rgb = np.clip(rgb / 3000.0, 0, 1)
    rgb = np.transpose(rgb, (1, 2, 0))
    xs, ys = stack.x.values, stack.y.values
    extent = (xs.min(), xs.max(), ys.min(), ys.max())
    return rgb, extent


def render_panel(ax, rgb, extent, parcels_utm, scene_date, cloud_cover,
                 lw: float = 0.6):
    ax.imshow(rgb, extent=extent, origin="upper")
    for cls, color in CLASS_COLORS.items():
        sub = parcels_utm[parcels_utm.cycle_type_dominant == cls]
        if len(sub) == 0:
            continue
        sub.boundary.plot(ax=ax, color=color, linewidth=lw)
    ax.set_xlim(extent[0], extent[1])
    ax.set_ylim(extent[2], extent[3])
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{scene_date}  cloud={cloud_cover:.0f}%",
                 fontsize=10, fontweight="bold")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--parcels-geojson",
                    default="sugarcane_phenology/output/cycles_fude_strat750.geojson")
    ap.add_argument("--out-dir",
                    default="sugarcane_phenology/output/validation_fude/strat750_temporal")
    ap.add_argument("--max-cloud", type=float, default=30.0)
    ap.add_argument("--window-days", type=int, default=21)
    ap.add_argument("--dates", nargs="*", default=DEFAULT_DATES,
                    help="Target dates (YYYY-MM-DD); pick the lowest-cloud "
                         "scene within ±window-days.")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    parcels = gpd.read_file(args.parcels_geojson)
    parcels_4326 = parcels.to_crs(4326)
    bbox = list(parcels_4326.total_bounds)
    parcels_utm = parcels.to_crs(EPSG_TARGET)
    print(f"Parcels: {len(parcels)}  bbox(lonlat)={bbox}")

    # Resolve each target date → set of items (one per MGRS tile)
    resolved = []
    for dstr in args.dates:
        items = find_scene_set(bbox, dstr, args.max_cloud, args.window_days)
        if not items:
            print(f"  {dstr}: no S2 within ±{args.window_days}d (cloud<{args.max_cloud}%)")
            continue
        actual = min(it.datetime for it in items).strftime("%Y-%m-%d")
        cc = float(np.mean([it.properties.get("eo:cloud_cover", -1)
                            for it in items]))
        tiles = ",".join(sorted({it.properties.get("s2:mgrs_tile",
                                                    it.id.split("_")[5])
                                 for it in items}))
        print(f"  {dstr} → {actual}  ({len(items)} tile{'s' if len(items)!=1 else ''} "
              f"[{tiles}], avg cloud={cc:.1f}%)")
        resolved.append((dstr, actual, cc, items))
    if not resolved:
        print("No scenes resolved. Exiting.")
        return

    # Per-date PNGs at S2 native 10 m resolution. figsize × dpi sized to
    # match the raster pixel count so matplotlib does not downsample.
    # No combined grid — at thumbnail size the class outlines are too
    # small to read; the per-date PNGs are the primary deliverable.
    NATIVE_DPI = 100  # 1 fig-inch ≈ 100 px ≈ 100 raster cells (10 m S2)
    for dstr, actual, cc, items in resolved:
        print(f"  Loading RGB for {actual} ({len(items)} tiles)...")
        rgb, extent = load_rgb(items, bbox)
        H, W = rgb.shape[:2]
        figsize = (W / NATIVE_DPI + 2.5, H / NATIVE_DPI + 1.5)  # +pad title/legend
        fig, ax = plt.subplots(1, 1, figsize=figsize, dpi=NATIVE_DPI)
        render_panel(ax, rgb, extent, parcels_utm, actual, cc, lw=0.7)
        legend = [mpatches.Patch(color=col,
                                 label=f"{CLASS_LABEL[k]} "
                                       f"(n={(parcels_utm.cycle_type_dominant == k).sum()})")
                  for k, col in CLASS_COLORS.items()
                  if (parcels_utm.cycle_type_dominant == k).any()]
        ax.legend(handles=legend, loc="upper left", fontsize=10, framealpha=0.92)
        ax.set_title(f"Fude PoC strat750 — S2 RGB {actual}, cloud={cc:.1f}%  "
                     f"(parcel outlines = classifier output)",
                     fontsize=12)
        fig.tight_layout()
        out_path = out_dir / f"{actual.replace('-', '')}.png"
        fig.savefig(out_path, dpi=NATIVE_DPI, bbox_inches="tight")
        plt.close(fig)
        print(f"    → {out_path}  ({W}x{H} raster)")


if __name__ == "__main__":
    main()
