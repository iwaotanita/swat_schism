#!/usr/bin/env python3
"""11_summary_plots_hybrid.py — diagnostics for the hybrid (H28-identity +
phenology-timing) crop assignment.

Produces five PNGs:
  01_swat_code_distribution.png    — bar chart of SWAT_CODE counts (H28-based)
  02_h28_crop_map.png              — Ishigaki map coloured by SWAT_CODE
  03_phenology_coverage_by_year.png — for cane fude only: fraction of fude
                                     with a fitted cycle per year (2007-2026)
  04_cane_subtype_by_year.png      — stacked composition of subtype per year
                                     (cane fude only)
  05_review_flag_map.png           — map of the 344 review-flagged parcels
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


SWAT_CODE_COLOR = {
    "SUGC": "#2ca02c",  # sugarcane — green
    "PAST": "#bcbd22",  # pasture — olive
    "RNGE": "#dbdb8d",  # wild grass — pale yellow
    "PINE": "#ff7f0e",  # pineapple — orange
    "AGRL": "#9467bd",  # generic agriculture — purple
    "RICE": "#1f77b4",  # paddy — blue (none in upland set)
    "ORCD": "#8c564b",  # orchard — brown
    "FRSE": "#17becf",  # forest evergreen — teal
    "FRST": "#17becf",
    "PALM": "#17becf",
    "GRHS": "#7f7f7f",  # greenhouse — grey
    "BARN": "#666666",
    "BARR": "#aaaaaa",
    "URLD": "#d62728",
    "INST": "#e377c2",
    "RNWY": "#444444",
    "WATR": "#aec7e8",
    "PARK": "#98df8a",
    "UIND": "#ff9896",
    "GOLF": "#c5b0d5",
}
SUBTYPE_COLOR = {
    "spring-plant":      "#2ca02c",
    "summer-plant":      "#1f77b4",
    "ratoon":            "#9467bd",
    "unresolved":        "#bcbd22",
    "cycle-not-fitted":  "#cccccc",
}
FLAG_COLOR = {
    "stable":                       "#dddddd",
    "persistent_switch_to_cane":    "#d62728",
    "persistent_switch_to_noncane": "#1f77b4",
}


def plot_swat_code_distribution(per_parcel: pd.DataFrame, out: Path):
    counts = per_parcel["swat_crop_code"].value_counts()
    fig, ax = plt.subplots(figsize=(11, 5))
    colors = [SWAT_CODE_COLOR.get(c, "#888888") for c in counts.index]
    ax.bar(range(len(counts)), counts.values, color=colors,
           edgecolor="white", linewidth=0.5)
    ax.set_xticks(range(len(counts)))
    ax.set_xticklabels([f"{c}\n(n={v})" for c, v in counts.items()],
                       fontsize=8)
    ax.set_ylabel("# fude")
    ax.set_title("SWAT_CODE distribution — Ishigaki upland fude (n=9,886, H28-derived)")
    ax.set_yscale("log")
    ax.grid(axis="y", alpha=0.3)
    for i, v in enumerate(counts.values):
        ax.text(i, v * 1.05, str(v), ha="center", fontsize=7)
    fig.tight_layout()
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)


def plot_h28_crop_map(per_parcel: pd.DataFrame, parcels: gpd.GeoDataFrame,
                      out: Path):
    g = parcels.merge(per_parcel[["polygon_uu", "swat_crop_code"]],
                      on="polygon_uu").to_crs(32651)
    fig, ax = plt.subplots(figsize=(12, 9))
    # Order so big groups draw first, rare groups on top
    code_order = (g["swat_crop_code"].value_counts().index.tolist())
    for code in code_order:
        sub = g[g["swat_crop_code"] == code]
        sub.plot(ax=ax, color=SWAT_CODE_COLOR.get(code, "#888888"),
                 edgecolor="none",
                 label=f"{code} (n={len(sub)})")
    ax.set_xlabel("Easting (m, UTM 51N)")
    ax.set_ylabel("Northing (m, UTM 51N)")
    ax.set_title("Hybrid crop assignment — H28-derived SWAT_CODE per fude")
    ax.legend(loc="lower right", fontsize=8, framealpha=0.92, ncol=2)
    ax.set_aspect("equal")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)


def plot_phenology_coverage_by_year(df: pd.DataFrame, out: Path):
    cane = df[df["is_cane"]].copy()
    cane["has_fit"] = cane["cane_subtype"] != "cycle-not-fitted"
    by_year = (cane.groupby("year")
               .agg(n_cane=("polygon_uu", "size"),
                    n_fit=("has_fit", "sum")))
    by_year["fit_pct"] = by_year["n_fit"] / by_year["n_cane"] * 100

    fig, (a1, a2) = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    a1.bar(by_year.index, by_year["n_fit"], color="#2ca02c",
           label="cane × year with fitted phenology cycle",
           edgecolor="white", linewidth=0.3)
    a1.bar(by_year.index, by_year["n_cane"] - by_year["n_fit"],
           bottom=by_year["n_fit"], color="#dddddd",
           label="cane × year without fitted cycle (use Okinawa calendar)",
           edgecolor="white", linewidth=0.3)
    a1.set_ylabel("# cane × year rows")
    a1.set_title("Phenology timing coverage on H28-cane fude (n=5,070 cane parcels)")
    a1.legend(loc="upper left", fontsize=8)
    a1.grid(axis="y", alpha=0.3)

    a2.plot(by_year.index, by_year["fit_pct"], "o-", color="#2ca02c", lw=2)
    a2.fill_between(by_year.index, 0, by_year["fit_pct"], color="#2ca02c",
                    alpha=0.18)
    a2.set_ylim(0, 100)
    a2.set_ylabel("% with fitted cycle")
    a2.set_xlabel("Year")
    a2.set_xticks(by_year.index)
    a2.grid(alpha=0.3)
    plt.setp(a2.get_xticklabels(), rotation=0)
    fig.tight_layout()
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)


def plot_cane_subtype_by_year(df: pd.DataFrame, out: Path):
    cane = df[df["is_cane"]].copy()
    order = ["spring-plant", "summer-plant", "ratoon", "unresolved",
             "cycle-not-fitted"]
    pivot = (cane.groupby(["year", "cane_subtype"]).size().unstack(fill_value=0)
             .reindex(columns=order, fill_value=0))
    pct = pivot.div(pivot.sum(axis=1), axis=0) * 100
    colors = [SUBTYPE_COLOR[c] for c in order]

    fig, (a1, a2) = plt.subplots(2, 1, figsize=(12, 7), sharex=True)
    pivot.plot(kind="bar", stacked=True, ax=a1, color=colors, width=0.92,
               edgecolor="white", linewidth=0.3, legend=False)
    a1.set_ylabel("# cane × year rows")
    a1.set_title("Cane subtype composition by year (H28-cane fude only)")
    a1.grid(axis="y", alpha=0.3)
    pct.plot(kind="bar", stacked=True, ax=a2, color=colors, width=0.92,
             edgecolor="white", linewidth=0.3, legend=False)
    a2.set_ylim(0, 100)
    a2.set_ylabel("% of cane fude")
    a2.set_xlabel("Year")
    a2.legend(order, loc="upper center", bbox_to_anchor=(0.5, -0.18),
              ncol=5, fontsize=8)
    plt.setp(a1.get_xticklabels() + a2.get_xticklabels(), rotation=0)
    fig.tight_layout()
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)


def plot_review_flag_map(per_parcel: pd.DataFrame, parcels: gpd.GeoDataFrame,
                         out: Path):
    import matplotlib.patches as mpatches
    g = parcels.merge(per_parcel[["polygon_uu", "review_flag"]],
                      on="polygon_uu").to_crs(32651)
    fig, ax = plt.subplots(figsize=(12, 9))
    g_stable = g[g["review_flag"] == "stable"]
    g_stable.plot(ax=ax, color="#eeeeee", edgecolor="none")
    handles = [mpatches.Patch(facecolor="#eeeeee", edgecolor="none",
                              label=f"stable  (n={len(g_stable):,})")]
    for flag, color in [("persistent_switch_to_cane",    "#d62728"),
                        ("persistent_switch_to_noncane", "#1f77b4")]:
        sub = g[g["review_flag"] == flag]
        if sub.empty:
            continue
        sub.plot(ax=ax, color=color, edgecolor="black", linewidth=0.4)
        handles.append(mpatches.Patch(facecolor=color, edgecolor="black",
                                      label=f"{flag}  (n={len(sub):,})"))
    ax.set_xlabel("Easting (m, UTM 51N)")
    ax.set_ylabel("Northing (m, UTM 51N)")
    ax.set_title("Hybrid review-flag map — fude where phenology disagrees "
                 "persistently with H28\n(2017–2020 H28-match → 2022–2026 "
                 "flip; candidates for field-campaign verification)")
    ax.legend(handles=handles, loc="lower right", fontsize=9, framealpha=0.92)
    ax.set_aspect("equal")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hybrid-csv",
                    default="sugarcane_phenology/output/hybrid_crop_assignment.csv")
    ap.add_argument("--parcels",
                    default="sugarcane_phenology/data/fude_full_upland_with_h28.shp")
    ap.add_argument("--out-dir",
                    default="sugarcane_phenology/output/plots_hybrid_summary")
    args = ap.parse_args()

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    print("Loading hybrid CSV ...")
    df = pd.read_csv(args.hybrid_csv)
    parcels = gpd.read_file(args.parcels)
    per_parcel = df.drop_duplicates("polygon_uu")
    print(f"  rows:        {len(df):,}")
    print(f"  parcels:     {len(per_parcel):,}")
    print(f"  cane:        {per_parcel['is_cane'].sum():,}")
    print(f"  flagged:     {(per_parcel['review_flag'] != 'stable').sum():,}")
    print()

    print("Plot 1/5 — SWAT_CODE distribution bar ...")
    plot_swat_code_distribution(per_parcel, out / "01_swat_code_distribution.png")
    print("Plot 2/5 — H28 crop map ...")
    plot_h28_crop_map(per_parcel, parcels, out / "02_h28_crop_map.png")
    print("Plot 3/5 — phenology coverage by year ...")
    plot_phenology_coverage_by_year(df, out / "03_phenology_coverage_by_year.png")
    print("Plot 4/5 — cane subtype by year ...")
    plot_cane_subtype_by_year(df, out / "04_cane_subtype_by_year.png")
    print("Plot 5/5 — review flag map ...")
    plot_review_flag_map(per_parcel, parcels, out / "05_review_flag_map.png")
    print(f"\nDone → {out}")


if __name__ == "__main__":
    main()
