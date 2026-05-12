#!/usr/bin/env python3
"""09_summary_plots.py — island-wide phenology summaries.

Reads:
  --cycles-csv     long-form cycles table (one row per fitted cycle)
  --year-state-csv flat (parcel × year) crop_state table
  --parcels        fude shapefile with polygon_uu + geometry + land_type + h28_majori

Writes a set of PNGs into --out-dir.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import geopandas as gpd


CROP_STATE_ORDER = [
    "sugarcane-spring-plant",
    "sugarcane-summer-plant",
    "sugarcane-ratoon",
    "sugarcane-subtype-unresolved",
    "rotated-or-other-crop",
    "ambiguous-off-calendar",
    "no-cycle-fitted",
]
CROP_STATE_COLORS = {
    "sugarcane-spring-plant":       "#2ca02c",
    "sugarcane-summer-plant":       "#1f77b4",
    "sugarcane-ratoon":             "#9467bd",
    "sugarcane-subtype-unresolved": "#bcbd22",
    "rotated-or-other-crop":        "#d62728",
    "ambiguous-off-calendar":       "#7f7f7f",
    "no-cycle-fitted":              "#cccccc",
}
CANE_STATES = {
    "sugarcane-spring-plant",
    "sugarcane-summer-plant",
    "sugarcane-ratoon",
    "sugarcane-subtype-unresolved",
}
CYCLE_TYPE_ROMAJI = {
    "春植え":                       "spring-plant",
    "夏植え":                       "summer-plant",
    "株出し":                       "ratoon",
    "春植え_or_株出し-unresolved":  "unresolved",
    "non-sugarcane":                "non-cane",
    "off-calendar":                 "off-calendar",
}
H28_ROMAJI = {
    "サトウキビ畑":   "sugarcane",
    "牧場・牧草地":   "pasture/grass",
    "普通畑":         "ordinary upland",
    "野草地":         "wild grass",
    "パイナップル畑": "pineapple",
    "温室":           "greenhouse",
    "広葉樹林":       "broadleaf forest",
    "その他の樹木畑": "other tree crop",
    "果樹園":         "orchard",
    "文教地区":       "educational",
    "道路":           "road",
    "田":             "paddy (rice)",
    "空地":           "vacant",
    "畜舎":           "livestock barn",
    "改変工事中の地域": "under construction",
    "(none)":         "(none)",
}


def plot_year_composition(ys: pd.DataFrame, out: Path):
    pivot = (ys.groupby(["year", "crop_state"]).size().unstack(fill_value=0)
             .reindex(columns=CROP_STATE_ORDER, fill_value=0))
    pct = pivot.div(pivot.sum(axis=1), axis=0) * 100

    fig, (a1, a2) = plt.subplots(2, 1, figsize=(13, 9), sharex=True)
    colors = [CROP_STATE_COLORS[c] for c in CROP_STATE_ORDER]
    pivot.plot(kind="bar", stacked=True, ax=a1, color=colors, width=0.92,
               edgecolor="white", linewidth=0.3, legend=False)
    a1.set_ylabel("# parcels")
    a1.set_title("Crop-state composition by year — all upland fude parcels (n=7,855)")
    a1.grid(axis="y", alpha=0.3)

    pct.plot(kind="bar", stacked=True, ax=a2, color=colors, width=0.92,
             edgecolor="white", linewidth=0.3, legend=False)
    a2.set_ylabel("% parcels")
    a2.set_xlabel("Year")
    a2.set_ylim(0, 100)
    a2.grid(axis="y", alpha=0.3)
    a2.legend(CROP_STATE_ORDER, loc="upper center",
              bbox_to_anchor=(0.5, -0.18), ncol=4, fontsize=8)
    plt.setp(a1.get_xticklabels() + a2.get_xticklabels(), rotation=0)
    fig.tight_layout()
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)


def plot_cane_share_by_year(ys: pd.DataFrame, out: Path):
    ys = ys.copy()
    ys["is_cane"]   = ys["crop_state"].isin(CANE_STATES)
    ys["is_fitted"] = ~ys["crop_state"].isin({"no-cycle-fitted"})

    by_year = ys.groupby("year").agg(
        n_total=("polygon_uu", "size"),
        n_fitted=("is_fitted", "sum"),
        n_cane=("is_cane", "sum"),
    )
    by_year["cane_share_all"]    = by_year["n_cane"] / by_year["n_total"] * 100
    by_year["cane_share_fitted"] = by_year["n_cane"] / by_year["n_fitted"] * 100

    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(by_year.index, by_year["cane_share_all"], "o-",
            color="#2ca02c", lw=2, label="cane share of all upland parcels")
    ax.plot(by_year.index, by_year["cane_share_fitted"], "s--",
            color="#1f77b4", lw=1.5,
            label="cane share of parcels with a fitted cycle")
    ax.set_ylim(0, 100)
    ax.set_ylabel("%")
    ax.set_xlabel("Year")
    ax.set_title("Sugarcane share over time (2007–2026)")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)


def plot_cycle_type_distribution(cycles: pd.DataFrame, out: Path):
    cycles = cycles.copy()
    cycles["cycle_type_en"] = cycles["cycle_type"].map(CYCLE_TYPE_ROMAJI).fillna(cycles["cycle_type"])
    cycles["start_year"]    = pd.to_datetime(cycles["cycle_start"]).dt.year

    type_year = (cycles.groupby(["start_year", "cycle_type_en"]).size()
                 .unstack(fill_value=0))
    cols = [c for c in ["spring-plant", "summer-plant", "ratoon",
                        "unresolved", "non-cane", "off-calendar"]
            if c in type_year.columns]
    type_year = type_year.reindex(columns=cols, fill_value=0)
    color_map = {"spring-plant": "#2ca02c", "summer-plant": "#1f77b4",
                 "ratoon": "#9467bd", "unresolved": "#bcbd22",
                 "non-cane": "#d62728", "off-calendar": "#7f7f7f"}
    fig, ax = plt.subplots(figsize=(12, 5))
    type_year.plot(kind="bar", stacked=True, ax=ax,
                   color=[color_map[c] for c in cols], width=0.9,
                   edgecolor="white", linewidth=0.3)
    ax.set_ylabel("# cycles starting that year")
    ax.set_xlabel("Cycle-start year")
    ax.set_title("Fitted phenology cycles by start-year and cycle-type")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(title="cycle_type", loc="upper left", fontsize=8)
    plt.setp(ax.get_xticklabels(), rotation=0)
    fig.tight_layout()
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)


def plot_cycle_length_vmax(cycles: pd.DataFrame, out: Path):
    cycles = cycles.copy()
    cycles["cycle_type_en"] = cycles["cycle_type"].map(CYCLE_TYPE_ROMAJI).fillna(cycles["cycle_type"])
    cane = cycles[cycles["cycle_type_en"].isin(
        ["spring-plant", "summer-plant", "ratoon", "unresolved"])]

    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(15, 4.5))
    type_color = {"spring-plant": "#2ca02c", "summer-plant": "#1f77b4",
                  "ratoon": "#9467bd", "unresolved": "#bcbd22"}
    for ct in ["spring-plant", "summer-plant", "ratoon", "unresolved"]:
        sub = cane[cane["cycle_type_en"] == ct]
        if sub.empty:
            continue
        a1.hist(sub["cycle_length_d"], bins=np.arange(60, 1500, 30),
                histtype="step", color=type_color[ct], lw=1.5,
                label=f"{ct} (n={len(sub)})")
        a2.hist(sub["vmax"].clip(0, 1.0), bins=np.arange(0.3, 1.02, 0.02),
                histtype="step", color=type_color[ct], lw=1.5)
        a3.hist(sub["amplitude"].clip(0, 1.0),
                bins=np.arange(0.0, 0.92, 0.02),
                histtype="step", color=type_color[ct], lw=1.5)
    a1.set_xlabel("cycle length (d)"); a1.set_ylabel("# cycles")
    a1.set_title("Cycle length")
    a2.set_xlabel("vmax (peak NDVI)"); a2.set_title("Peak NDVI")
    a3.set_xlabel("amplitude (vmax − vmin)"); a3.set_title("Amplitude")
    for a in (a1, a2, a3):
        a.grid(alpha=0.3)
    a1.legend(fontsize=8, loc="upper right")
    fig.suptitle("Sugarcane cycle distributions by cycle_type", y=1.02)
    fig.tight_layout()
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)


def plot_dominant_state_map(ys: pd.DataFrame, parcels: gpd.GeoDataFrame, out: Path):
    """Each parcel's dominant crop_state over fitted years (excluding no-cycle-fitted)."""
    fitted = ys[ys["crop_state"] != "no-cycle-fitted"].copy()
    if fitted.empty:
        return
    mode = (fitted.groupby(["polygon_uu", "crop_state"]).size()
            .reset_index(name="n")
            .sort_values(["polygon_uu", "n"], ascending=[True, False])
            .drop_duplicates("polygon_uu", keep="first"))

    g = parcels.merge(mode[["polygon_uu", "crop_state"]],
                      on="polygon_uu", how="left")
    g["crop_state"] = g["crop_state"].fillna("no-cycle-fitted")
    g_proj = g.to_crs(32651)

    fig, ax = plt.subplots(figsize=(12, 9))
    for state in CROP_STATE_ORDER:
        sub = g_proj[g_proj["crop_state"] == state]
        if sub.empty:
            continue
        sub.plot(ax=ax, color=CROP_STATE_COLORS[state],
                 edgecolor="none", label=f"{state} (n={len(sub)})")
    ax.set_xlabel("Easting (m, UTM 51N)")
    ax.set_ylabel("Northing (m, UTM 51N)")
    ax.set_title("Dominant crop_state per parcel — Ishigaki Island\n"
                 "(majority over 2007–2026 fitted years; ties broken first-state)")
    ax.legend(loc="lower right", fontsize=8, framealpha=0.92)
    ax.set_aspect("equal")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)


def plot_cane_fraction_map(ys: pd.DataFrame, parcels: gpd.GeoDataFrame, out: Path):
    fitted = ys[ys["crop_state"] != "no-cycle-fitted"].copy()
    fitted["is_cane"] = fitted["crop_state"].isin(CANE_STATES)
    frac = (fitted.groupby("polygon_uu")["is_cane"].mean()
            .reset_index(name="cane_fraction"))
    g = parcels.merge(frac, on="polygon_uu", how="left").to_crs(32651)

    fig, ax = plt.subplots(figsize=(12, 9))
    g.plot(ax=ax, column="cane_fraction", cmap="RdYlGn",
           vmin=0, vmax=1, edgecolor="none",
           legend=True, missing_kwds={"color": "#dddddd",
                                      "label": "no fitted years"})
    ax.set_xlabel("Easting (m, UTM 51N)")
    ax.set_ylabel("Northing (m, UTM 51N)")
    ax.set_title("Cane fraction per parcel\n"
                 "(years classified as any sugarcane / fitted years, 2007–2026)")
    ax.set_aspect("equal")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)


def plot_h28_confusion(ys: pd.DataFrame, parcels: gpd.GeoDataFrame, out: Path):
    """Cross-tab of fude-dominant state vs H28 majority TIMOKU."""
    fitted = ys[ys["crop_state"] != "no-cycle-fitted"]
    mode = (fitted.groupby(["polygon_uu", "crop_state"]).size()
            .reset_index(name="n")
            .sort_values(["polygon_uu", "n"], ascending=[True, False])
            .drop_duplicates("polygon_uu", keep="first"))
    j = parcels[["polygon_uu", "h28_majori"]].merge(mode, on="polygon_uu", how="left")
    j["crop_state"] = j["crop_state"].fillna("no-cycle-fitted")
    j["h28_majori"] = j["h28_majori"].fillna("(none)")

    top_h28 = j["h28_majori"].value_counts().head(10).index.tolist()
    j2 = j[j["h28_majori"].isin(top_h28)].copy()
    j2["h28_label"] = j2["h28_majori"].map(H28_ROMAJI).fillna(j2["h28_majori"])
    ct = pd.crosstab(j2["h28_label"], j2["crop_state"])
    ct = ct.reindex(columns=[c for c in CROP_STATE_ORDER if c in ct.columns],
                    fill_value=0)
    ct_pct = ct.div(ct.sum(axis=1), axis=0) * 100

    fig, ax = plt.subplots(figsize=(11, 6))
    im = ax.imshow(ct_pct.values, cmap="Blues", vmin=0, vmax=100, aspect="auto")
    ax.set_xticks(np.arange(len(ct_pct.columns)))
    ax.set_xticklabels(ct_pct.columns, rotation=30, ha="right", fontsize=9)
    ax.set_yticks(np.arange(len(ct_pct.index)))
    ax.set_yticklabels([f"{i} (n={ct.sum(axis=1)[i]})" for i in ct_pct.index],
                       fontsize=9)
    for i in range(ct_pct.shape[0]):
        for k in range(ct_pct.shape[1]):
            v = ct_pct.values[i, k]
            if v >= 1:
                ax.text(k, i, f"{v:.0f}", ha="center", va="center",
                        fontsize=8,
                        color="white" if v > 50 else "black")
    ax.set_xlabel("Dominant fude crop_state (this study)")
    ax.set_ylabel("H28 TIMOKU majority")
    ax.set_title("Phenology classification vs H28 land-use (% of H28 row)")
    fig.colorbar(im, ax=ax, label="% within H28 class")
    fig.tight_layout()
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cycles-csv",     required=True)
    ap.add_argument("--year-state-csv", required=True)
    ap.add_argument("--parcels",        required=True)
    ap.add_argument("--out-dir",        required=True)
    args = ap.parse_args()

    out = Path(args.out_dir); out.mkdir(parents=True, exist_ok=True)

    print("Loading inputs ...")
    cycles  = pd.read_csv(args.cycles_csv)
    ys      = pd.read_csv(args.year_state_csv)
    parcels = gpd.read_file(args.parcels)
    print(f"  cycles:        {len(cycles):>9,} (parcels={cycles.polygon_uu.nunique():,})")
    print(f"  year-state:    {len(ys):>9,} ({ys.polygon_uu.nunique():,} parcels × "
          f"{ys.year.nunique()} yrs)")
    print(f"  fude parcels:  {len(parcels):>9,}")

    print("Plot 1/6 — year-state composition by year ...")
    plot_year_composition(ys, out / "01_year_state_composition.png")
    print("Plot 2/6 — cane share by year ...")
    plot_cane_share_by_year(ys, out / "02_cane_share_by_year.png")
    print("Plot 3/6 — cycles by start-year × cycle-type ...")
    plot_cycle_type_distribution(cycles, out / "03_cycles_by_year_and_type.png")
    print("Plot 4/6 — cycle length / vmax / amplitude ...")
    plot_cycle_length_vmax(cycles, out / "04_cycle_metrics.png")
    print("Plot 5/6 — dominant crop_state map ...")
    plot_dominant_state_map(ys, parcels, out / "05_dominant_state_map.png")
    print("Plot 6/6 — cane fraction map ...")
    plot_cane_fraction_map(ys, parcels, out / "06_cane_fraction_map.png")
    print("Plot 7/7 — H28 × fude crop_state confusion ...")
    plot_h28_confusion(ys, parcels, out / "07_h28_confusion.png")

    print(f"Done → {out}")


if __name__ == "__main__":
    main()
