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

    # Catchments by outlet_type (drives SCHISM coupling treatment):
    #   stream       : random pastel — drains via stream mouth (point source)
    #   coast_direct : light gray   — drains as sheet flow to coast (line source)
    #   interior_gap : light red    — endorheic, no outlet (review for karst sinks)
    rng = np.random.default_rng(42)
    stream_fed = catchments[catchments["outlet_type"] == "stream"]
    coast = catchments[catchments["outlet_type"] == "coast_direct"]
    interior = catchments[catchments["outlet_type"] == "interior_gap"]
    colors = rng.random((len(stream_fed), 3)) * 0.4 + 0.5
    stream_fed.plot(ax=ax, color=colors, alpha=0.40, edgecolor="black", linewidth=0.25)
    if len(coast):
        coast.plot(ax=ax, color="#dddddd", alpha=0.45, edgecolor="#555555", linewidth=0.2)
    if len(interior):
        interior.plot(ax=ax, color="#f4c2c2", alpha=0.65, edgecolor="#a02020",
                      linewidth=0.6)

    # Streams in blue
    streams.plot(ax=ax, color="#1f4dbf", linewidth=0.4)

    # DEM-gap zones: hatched red (inside island but DEM missing — excluded from analysis)
    if len(gaps):
        gaps.plot(ax=ax, facecolor="none", edgecolor="#cc2222", hatch="///",
                  linewidth=0.4, alpha=0.8,
                  label=f"DEM gaps (n={len(gaps)}, {gaps.area_m2.sum()/1e6:.1f} km²)")

    # Ponds by class — draw actual polygons at scale, with a small pinpoint marker for
    # very small features that would otherwise be invisible at this map scale.
    # Reservoirs: polygon only (the romaji label below identifies them; no marker needed).
    res = ponds[ponds["class"] == "reservoir"]
    if len(res):
        res.plot(ax=ax, facecolor="#0050b0", edgecolor="#001f4d",
                 linewidth=1.0, alpha=0.95)
    # Ponds: small marker + polygon (most are <1 ha, hard to see at island scale).
    pnd = ponds[ponds["class"] == "pond"]
    if len(pnd):
        pnd.plot(ax=ax, facecolor="#ff8c00", edgecolor="#5a2d00",
                 linewidth=0.8, alpha=0.95)
        c = pnd.geometry.centroid
        ax.scatter(c.x, c.y, s=20, facecolors="#ff8c00", edgecolors="#5a2d00",
                   linewidths=0.5, alpha=0.9)

    # Reservoir name labels (KSJ-registered dams only) — romaji to avoid CJK font dependency
    ksj_romaji = {
        "底原": "Sokobaru", "名蔵": "Nagura", "真栄里": "Maezato",
        "大浦": "Oura", "石垣": "Ishigaki",
    }
    for _, r in ponds[ponds["class"] == "reservoir"].iterrows():
        if r.get("dam_name"):
            c = r.geometry.centroid
            label = ksj_romaji.get(r.dam_name, r.dam_name)
            ax.annotate(f"{label} Dam", (c.x, c.y),
                        xytext=(6, 6), textcoords="offset points",
                        fontsize=7, color="#001f4d", weight="bold",
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.7))

    # Outlets: stream mouths only (reservoir pour points are obvious from the polygon)
    m = outlets[outlets["src"] == "mouth"]
    ax.scatter(m.geometry.x, m.geometry.y, s=4, c="red", marker="x", linewidths=0.4,
               label=f"Stream mouths (n={len(m)})")

    ax.set_xlim(left, right)
    ax.set_ylim(bottom, top)
    ax.set_aspect("equal")
    covered_km2 = catchments.geometry.area.sum() / 1e6
    island_km2 = island.geometry.area.sum() / 1e6
    gap_km2 = gaps.area_m2.sum() / 1e6 if len(gaps) else 0.0
    n_res = (ponds["class"] == "reservoir").sum()
    n_pond = (ponds["class"] == "pond").sum()
    n_stream_b = (catchments["outlet_type"] == "stream").sum()
    n_coast_b = (catchments["outlet_type"] == "coast_direct").sum()
    n_interior = (catchments["outlet_type"] == "interior_gap").sum()
    ax.set_title(
        f"Ishigaki watershed delineation (WBT)\n"
        f"island {island_km2:.1f} km² · covered {covered_km2:.1f} km² · DEM gaps {gap_km2:.1f} km²\n"
        f"{len(catchments)} sub-basins: {n_stream_b} stream-fed (point source) + "
        f"{n_coast_b} coast_direct (line source) + {n_interior} interior_gap, "
        f"{len(streams)} stream segments\n"
        f"{n_res} KSJ reservoirs + {n_pond} agricultural ponds, {len(m)} coastal mouths",
        fontsize=10,
    )
    # Build a clean legend with proxy artists (matplotlib can't legend PatchCollections)
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    legend_handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#0050b0",
               markeredgecolor="#001f4d", markersize=8,
               label=f"KSJ reservoir (n={n_res})"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#ff8c00",
               markeredgecolor="#5a2d00", markersize=5,
               label=f"Agricultural pond (n={n_pond})"),
        Line2D([0], [0], marker="x", color="red", linestyle="",
               markersize=4, label=f"Stream mouths (n={len(m)})"),
        Line2D([0], [0], color="#1f4dbf", linewidth=1.0, label="Streams"),
        Patch(facecolor="#dddddd", edgecolor="#555555",
              label=f"Coast-direct basin (n={n_coast_b}, line source)"),
    ]
    if n_interior:
        legend_handles.append(Patch(facecolor="#f4c2c2", edgecolor="#a02020",
                                     label=f"Interior-gap basin (n={n_interior}, review)"))
    if len(gaps):
        legend_handles.append(Patch(facecolor="none", edgecolor="#cc2222", hatch="///",
                                     label=f"DEM gap ({gaps.area_m2.sum()/1e6:.1f} km²)"))
    ax.legend(handles=legend_handles, loc="lower left", fontsize=9, framealpha=0.9)
    ax.set_xlabel("Easting (m, UTM 51N)")
    ax.set_ylabel("Northing (m, UTM 51N)")

    out_png = OUT / "preview.png"
    fig.tight_layout()
    fig.savefig(out_png, dpi=160, bbox_inches="tight")
    print(f"preview saved: {out_png}")


if __name__ == "__main__":
    main()
