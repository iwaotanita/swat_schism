"""Render a preview PNG of the WBT watershed outputs for visual QA."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import LightSource

ROOT = Path("/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model")
DEM = ROOT / "swat_plus/data/dem/ishigaki_5m_utm51n.tif"
OUT = ROOT / "swat_plus/data/watersheds"


def main() -> None:
    # Hillshade (downsampled for speed)
    step = 4
    with rasterio.open(DEM) as r:
        dem = r.read(1)[::step, ::step]
        left, bottom, right, top = r.bounds
    dem = np.where(np.isnan(dem), np.nan, dem)
    valid = ~np.isnan(dem)
    ls = LightSource(azdeg=315, altdeg=45)
    filled = np.where(valid, dem, 0)
    hs = ls.hillshade(filled, vert_exag=2.0, dx=5 * step, dy=5 * step)
    hs = np.where(valid, hs, np.nan)

    streams = gpd.read_file(OUT / "streams.geojson")
    catchments = gpd.read_file(OUT / "catchments.geojson")
    outlets = gpd.read_file(OUT / "outlets.geojson")
    ponds = gpd.read_file(OUT / "ponds.geojson")
    island = gpd.read_file(OUT / "island_outline.geojson")
    gaps = gpd.read_file(OUT / "dem_gap_zones.geojson")

    fig, ax = plt.subplots(figsize=(12, 14), dpi=160)
    # Neutral ocean background
    ax.set_facecolor("#e8f0f5")
    ax.imshow(hs, cmap="gray", extent=(left, right, bottom, top), origin="upper",
              alpha=1.0, interpolation="bilinear")
    # True island outline (from land-use footprint)
    island.plot(ax=ax, facecolor="none", edgecolor="black", linewidth=1.0, zorder=1)

    # Catchments: stream-fed = random pastel fill; hillslope_direct = light gray
    rng = np.random.default_rng(42)
    stream_fed = catchments[catchments["kind"] == "stream"]
    hill = catchments[catchments["kind"] == "hillslope_direct"]
    colors = rng.random((len(stream_fed), 3)) * 0.4 + 0.5
    stream_fed.plot(ax=ax, color=colors, alpha=0.40, edgecolor="black", linewidth=0.25)
    if len(hill):
        hill.plot(ax=ax, color="#dddddd", alpha=0.45, edgecolor="#555555", linewidth=0.2,
                  label=f"hillslope_direct (n={len(hill)})")

    # Streams in blue
    streams.plot(ax=ax, color="#1f4dbf", linewidth=0.4)

    # DEM-gap zones: hatched red (inside island but DEM missing — excluded from analysis)
    if len(gaps):
        gaps.plot(ax=ax, facecolor="none", edgecolor="#cc2222", hatch="///",
                  linewidth=0.4, alpha=0.8,
                  label=f"DEM gaps (n={len(gaps)}, {gaps.area_m2.sum()/1e6:.1f} km²)")

    # Ponds by class (circles drawn larger than polygon so small ponds are visible)
    pond_style = {
        "major_dam":      dict(color="#0080ff", marker="o", size=140, edge="#003366"),
        "sediment_basin": dict(color="#ffa500", marker="s", size=80, edge="#803400"),
        "perched_pond":   dict(color="#c0c0ff", marker="^", size=50, edge="#333366"),
    }
    for cls, sty in pond_style.items():
        sub = ponds[ponds["class"] == cls]
        if len(sub):
            c = sub.geometry.centroid
            ax.scatter(c.x, c.y, s=sty["size"], c=sty["color"], marker=sty["marker"],
                       edgecolors=sty["edge"], linewidths=0.6, alpha=0.95,
                       label=f"{cls} (n={len(sub)})")
            # Also draw actual polygon
            sub.plot(ax=ax, facecolor=sty["color"], edgecolor=sty["edge"],
                     linewidth=0.4, alpha=0.6)

    # Outlets: mouths = red X, dams = yellow star
    m = outlets[outlets["src"] == "mouth"]
    d = outlets[outlets["src"] == "dam"]
    ax.scatter(m.geometry.x, m.geometry.y, s=8, c="red", marker="x", linewidths=0.5,
               label=f"Stream mouths (n={len(m)})")
    ax.scatter(d.geometry.x, d.geometry.y, s=30, c="yellow", marker="*",
               edgecolors="black", linewidths=0.4,
               label=f"Pond pour points (n={len(d)})")

    ax.set_xlim(left, right)
    ax.set_ylim(bottom, top)
    ax.set_aspect("equal")
    covered_km2 = catchments.geometry.area.sum() / 1e6
    island_km2 = island.geometry.area.sum() / 1e6
    gap_km2 = gaps.area_m2.sum() / 1e6 if len(gaps) else 0.0
    ax.set_title(
        f"Ishigaki watershed delineation (WBT)\n"
        f"island {island_km2:.1f} km² · covered {covered_km2:.1f} km² · DEM gaps {gap_km2:.1f} km²\n"
        f"{len(catchments)} sub-basins ({len(catchments[catchments['kind']=='stream'])} stream-fed + "
        f"{len(catchments[catchments['kind']=='hillslope_direct'])} hillslope-direct), "
        f"{len(streams)} stream segments, {len(outlets)} pour points "
        f"({len(m)} coastal mouths + {len(d)} dam outlets)",
        fontsize=10,
    )
    ax.legend(loc="lower left", fontsize=9, framealpha=0.9)
    ax.set_xlabel("Easting (m, UTM 51N)")
    ax.set_ylabel("Northing (m, UTM 51N)")

    out_png = OUT / "preview.png"
    fig.tight_layout()
    fig.savefig(out_png, dpi=160, bbox_inches="tight")
    print(f"preview saved: {out_png}")


if __name__ == "__main__":
    main()
