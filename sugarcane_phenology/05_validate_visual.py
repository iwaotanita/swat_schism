#!/usr/bin/env python3
"""
05_validate_visual.py — Render classified parcels on a Sentinel-2 RGB
basemap so the user can visually verify whether labeled-sugarcane parcels
actually look like sugarcane rows.

Outputs:
  output/validation/cluster50_overview.png    — full cluster bbox with all
      50 parcels color-coded by cycle_type_dominant + sc_id label
  output/validation/cluster50_perclass/<class>.png — one panel per class
      (zoomed parcel + RGB chip + cycle type label)

Picks the scene closest to a target date (default 2024-07-15 — mid-cane-
cycle when classes should look maximally different) with cloud-cover < 30%.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd
import planetary_computer
import pystac_client
import stackstac

STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
COLLECTION = "sentinel-2-l2a"
EPSG_TARGET = 32651
RESOLUTION_M = 10  # 10 m for sharper RGB

CLASS_COLORS = {
    "春植え":                       "#2ca02c",  # green — spring plant
    "夏植え":                       "#ff7f0e",  # orange — summer plant
    "株出し":                       "#1f77b4",  # blue — ratoon
    "春植え_or_株出し-unresolved":  "#9467bd",  # purple — unresolved
    "non-sugarcane":                "#d62728",  # red — rejected
    "off-calendar":                 "#7f7f7f",  # gray — off-calendar
}
CLASS_LABEL = {
    "春植え":                       "spring-plant",
    "夏植え":                       "summer-plant",
    "株出し":                       "ratoon",
    "春植え_or_株出し-unresolved":  "unresolved",
    "non-sugarcane":                "non-sugarcane",
    "off-calendar":                 "off-calendar",
}


def find_scene(bbox_lonlat, target_date: str, max_cloud: float = 30.0):
    """Pick the lowest-cloud S2 item within ±30 days of target_date."""
    target = pd.Timestamp(target_date)
    win_start = (target - pd.Timedelta(days=30)).strftime("%Y-%m-%d")
    win_end   = (target + pd.Timedelta(days=30)).strftime("%Y-%m-%d")
    cat = pystac_client.Client.open(STAC_URL,
                                     modifier=planetary_computer.sign_inplace)
    search = cat.search(
        collections=[COLLECTION],
        bbox=bbox_lonlat,
        datetime=f"{win_start}/{win_end}",
    )
    items = list(search.items())
    if not items:
        raise RuntimeError(f"No S2 items in window {win_start} to {win_end}")
    items = [it for it in items
             if it.properties.get("eo:cloud_cover", 100) < max_cloud]
    if not items:
        raise RuntimeError(f"No S2 items with cloud<{max_cloud}% in window")
    items.sort(key=lambda it: it.properties.get("eo:cloud_cover", 100))
    return items[0]


def load_rgb(item, bbox_lonlat):
    item = planetary_computer.sign(item)
    stack = stackstac.stack(
        [item],
        assets=["B04", "B03", "B02"],
        bounds_latlon=bbox_lonlat,
        epsg=EPSG_TARGET,
        resolution=RESOLUTION_M,
        rescale=False,
    ).squeeze("time", drop=True)
    rgb = stack.compute().values  # (3, H, W)
    rgb = np.clip(rgb / 3000.0, 0, 1)  # cap reflectance at 0.3 for display
    rgb = np.transpose(rgb, (1, 2, 0))
    # left/right & top/bottom in projected coords
    xs = stack.x.values
    ys = stack.y.values
    extent = (xs.min(), xs.max(), ys.min(), ys.max())
    return rgb, extent


def render_overview(parcels_utm: gpd.GeoDataFrame, rgb: np.ndarray,
                    extent: tuple, scene_date: str, out_path: Path):
    fig, ax = plt.subplots(1, 1, figsize=(14, 12))
    ax.imshow(rgb, extent=extent, origin="upper")
    # Polygons + labels
    for _, row in parcels_utm.iterrows():
        c = CLASS_COLORS.get(row["cycle_type_dominant"], "white")
        gpd.GeoSeries([row.geometry]).plot(ax=ax, facecolor="none",
                                            edgecolor=c, linewidth=1.6)
        cx, cy = row.geometry.centroid.x, row.geometry.centroid.y
        ax.annotate(row["sc_id"].replace("sc_", ""),
                    xy=(cx, cy), ha="center", va="center",
                    fontsize=6.5, color="white",
                    bbox=dict(boxstyle="round,pad=0.15", fc=c, ec="black",
                              lw=0.4, alpha=0.85))
    legend = [mpatches.Patch(color=col, label=f"{CLASS_LABEL[k]} "
                                              f"(n={(parcels_utm.cycle_type_dominant==k).sum()})")
              for k, col in CLASS_COLORS.items()
              if (parcels_utm.cycle_type_dominant == k).any()]
    ax.legend(handles=legend, loc="upper left", fontsize=9, framealpha=0.92)
    ax.set_title(f"H28 N=50 sugarcane validation — S2 RGB {scene_date}\n"
                 f"Parcels colored by classifier output (label = sc_id)",
                 fontsize=12)
    ax.set_xlabel("UTM 51N easting (m)")
    ax.set_ylabel("UTM 51N northing (m)")
    fig.tight_layout()
    fig.savefig(out_path, dpi=140, bbox_inches="tight")
    plt.close(fig)


def render_per_class(parcels_utm: gpd.GeoDataFrame, rgb: np.ndarray,
                     extent: tuple, scene_date: str, out_dir: Path):
    """One panel per cycle-type, showing all parcels of that class as
    individual zoomed RGB chips."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for ctype, color in CLASS_COLORS.items():
        sub = parcels_utm[parcels_utm.cycle_type_dominant == ctype]
        if len(sub) == 0:
            continue
        n = len(sub)
        cols = min(5, n)
        rows = (n + cols - 1) // cols
        fig, axes = plt.subplots(rows, cols, figsize=(3.2*cols, 3.2*rows),
                                 squeeze=False)
        for i, (_, parcel) in enumerate(sub.iterrows()):
            ax = axes[i // cols, i % cols]
            # Crop RGB to parcel bbox + 50 m buffer
            buf = 50.0
            minx, miny, maxx, maxy = parcel.geometry.bounds
            minx -= buf; maxx += buf; miny -= buf; maxy += buf
            xres = (extent[1] - extent[0]) / rgb.shape[1]
            yres = (extent[3] - extent[2]) / rgb.shape[0]
            x0 = int(max(0, (minx - extent[0]) / xres))
            x1 = int(min(rgb.shape[1], (maxx - extent[0]) / xres))
            y0 = int(max(0, (extent[3] - maxy) / yres))
            y1 = int(min(rgb.shape[0], (extent[3] - miny) / yres))
            chip = rgb[y0:y1, x0:x1]
            chip_extent = (
                extent[0] + x0*xres, extent[0] + x1*xres,
                extent[3] - y1*yres, extent[3] - y0*yres,
            )
            ax.imshow(chip, extent=chip_extent, origin="upper")
            gpd.GeoSeries([parcel.geometry]).plot(
                ax=ax, facecolor="none", edgecolor=color, linewidth=2.2)
            ax.set_title(
                f"{parcel['sc_id']}  ({CLASS_LABEL[ctype]})\n"
                f"n_cycles={int(parcel.get('n_cycles_detected', 0))}",
                fontsize=9, color=color, fontweight="bold")
            ax.set_xticks([]); ax.set_yticks([])
        # Hide leftover axes
        for i in range(n, rows*cols):
            axes[i // cols, i % cols].axis("off")
        fig.suptitle(f"Class: {CLASS_LABEL[ctype]} (n={n})  "
                     f"S2 RGB {scene_date}",
                     fontsize=12, color=color, fontweight="bold")
        fig.tight_layout()
        out_path = out_dir / f"class_{CLASS_LABEL[ctype]}.png"
        fig.savefig(out_path, dpi=130, bbox_inches="tight")
        plt.close(fig)
        print(f"  → {out_path}  ({n} parcels)")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--parcels-geojson",
                    default="sugarcane_phenology/output/cycles_h28_n50.geojson")
    ap.add_argument("--target-date", default="2024-07-15",
                    help="Pick S2 scene closest to this date (mid-cane is best)")
    ap.add_argument("--max-cloud", type=float, default=30.0)
    ap.add_argument("--out-dir",
                    default="sugarcane_phenology/output/validation")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    parcels = gpd.read_file(args.parcels_geojson)
    print(f"Parcels: {len(parcels)}")
    parcels_4326 = parcels.to_crs(4326) if parcels.crs.to_epsg() != 4326 else parcels
    bbox = list(parcels_4326.total_bounds)  # [minx, miny, maxx, maxy]
    print(f"Bbox lonlat: {bbox}")

    print(f"Searching S2 near {args.target_date}, cloud<{args.max_cloud}%...")
    item = find_scene(bbox, args.target_date, args.max_cloud)
    scene_date = item.datetime.strftime("%Y-%m-%d")
    cc = item.properties.get("eo:cloud_cover", -1)
    print(f"  → {item.id} on {scene_date}, cloud={cc:.1f}%")

    print("Loading RGB...")
    rgb, extent = load_rgb(item, bbox)
    print(f"  RGB shape: {rgb.shape}")

    parcels_utm = parcels.to_crs(EPSG_TARGET)
    print("Rendering overview...")
    render_overview(parcels_utm, rgb, extent, scene_date,
                    out_dir / "cluster50_overview.png")
    print(f"  → {out_dir / 'cluster50_overview.png'}")

    print("Rendering per-class chips...")
    render_per_class(parcels_utm, rgb, extent, scene_date,
                     out_dir / "cluster50_perclass")


if __name__ == "__main__":
    main()
