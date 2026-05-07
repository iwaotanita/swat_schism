#!/usr/bin/env python3
"""
04_visualize.py — Per-parcel diagnostic plot showing every pipeline stage
for QA: raw S2 obs → quality filter → BISE outlier rejection → S-G smoothing
→ cycle decomposition → double-logistic fit → Yang Points → BBCH stages
→ final cycle-type classification.

One PNG per parcel under output/plots/{polygon_uu}.png.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

# Reuse smoothing/fit primitives from 02_smooth_fit.py
spec = importlib.util.spec_from_file_location(
    "smooth_fit", Path(__file__).parent / "02_smooth_fit.py"
)
sf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sf)


CYCLE_COLORS = ["#1f77b4", "#2ca02c", "#9467bd", "#ff7f0e", "#d62728", "#17becf"]
STAGE_COLORS = {
    "germination": "#8c564b",
    "tillering":   "#e377c2",
    "elongation":  "#7f7f7f",
    "maturity":    "#bcbd22",
}
# Romanize cycle-type labels for matplotlib (DejaVu Sans has no CJK glyphs).
# CSV / GeoJSON outputs keep the original Japanese labels.
CYCLE_TYPE_ROMAJI = {
    "春植え":                       "spring-plant",
    "夏植え":                       "summer-plant",
    "株出し":                       "ratoon",
    "春植え_or_株出し-unresolved":  "spring-plant_or_ratoon (unresolved)",
    "non-sugarcane":                "non-sugarcane",
    "off-calendar":                 "off-calendar",
}


def visualize_parcel(csv_path: Path, fit_path: Path,
                     classify_df: pd.DataFrame, out_path: Path,
                     min_clear_pixels: int = 5,
                     sg_window: int = 31, sg_order: int = 2) -> bool:
    df = pd.read_csv(csv_path)
    df = df.dropna(subset=["ndvi_mean"])
    if df.empty:
        return False
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").drop_duplicates("date").reset_index(drop=True)

    qual_pass = (df["n_clear_pixels"] >= min_clear_pixels
                 if "n_clear_pixels" in df.columns
                 else pd.Series(True, index=df.index))
    df_q = df[qual_pass].reset_index(drop=True)
    if len(df_q) < 5:
        return False

    t0 = df_q["date"].iloc[0]
    days_q = (df_q["date"] - t0).dt.days.to_numpy()
    ndvi_q = df_q["ndvi_mean"].to_numpy(dtype=float)
    keep_bise = sf.bise_filter(days_q, ndvi_q)

    days_kept = days_q[keep_bise]
    ndvi_kept = ndvi_q[keep_bise]
    if len(days_kept) >= sg_window:
        grid = np.arange(int(days_kept[0]), int(days_kept[-1]) + 1)
        ndvi_grid = np.interp(grid, days_kept, ndvi_kept)
        smoothed = savgol_filter(ndvi_grid, window_length=sg_window, polyorder=sg_order)
        smoothed_dates = [t0 + pd.Timedelta(days=int(d)) for d in grid]
    else:
        smoothed_dates = []
        smoothed = np.array([])

    fit = None
    if fit_path.exists():
        try:
            fit = json.loads(fit_path.read_text())
        except Exception:
            fit = None
    parcel_cycles = (classify_df[classify_df["polygon_uu"] == csv_path.stem]
                     .sort_values("cycle_idx")
                     if "polygon_uu" in classify_df.columns else pd.DataFrame())

    fig, ax = plt.subplots(1, 1, figsize=(15, 6.5))

    # 1. raw obs (light gray)
    ax.scatter(df["date"], df["ndvi_mean"], c="lightgray", s=14,
               label=f"raw S2 obs ({len(df)})", zorder=1)
    # 2. QA-rejected (low n_clear_pixels)
    qa_rej = df[~qual_pass]
    if not qa_rej.empty:
        ax.scatter(qa_rej["date"], qa_rej["ndvi_mean"], c="white", s=22,
                   edgecolor="orange", linewidth=0.7,
                   label=f"QA-rejected (<{min_clear_pixels} px) ({len(qa_rej)})", zorder=2)
    # 3. BISE-rejected (downward spikes)
    bise_rej = df_q[~keep_bise]
    if not bise_rej.empty:
        ax.scatter(bise_rej["date"], bise_rej["ndvi_mean"], c="red", s=30,
                   marker="x", label=f"BISE-rejected ({len(bise_rej)})", zorder=3)
    # 4. BISE-kept (final clean obs)
    bise_kept = df_q[keep_bise]
    ax.scatter(bise_kept["date"], bise_kept["ndvi_mean"], c="black", s=22,
               label=f"BISE-kept ({len(bise_kept)})", zorder=4)

    # 5. Smoothed curve
    if len(smoothed) > 0:
        ax.plot(smoothed_dates, smoothed, color="tab:orange", lw=1.6, alpha=0.85,
                label=f"S-G smoothed ({sg_window}d, order {sg_order})", zorder=5)

    # 6. Per-cycle fit + Yang Points + stage marks + classification label
    if fit and fit.get("cycles"):
        for ci, c in enumerate(fit["cycles"]):
            color = CYCLE_COLORS[ci % len(CYCLE_COLORS)]
            cs = pd.to_datetime(c["cycle_start"])
            ce = pd.to_datetime(c["cycle_end"])
            ax.axvline(cs, color="gray", linestyle="--", alpha=0.4, lw=0.7)
            ax.axvline(ce, color="gray", linestyle="--", alpha=0.4, lw=0.7)
            p = c["params"]
            ts = np.linspace(0, (ce - cs).days, 240)
            curve = sf.double_logistic(ts, p["vmin_a"], p["vmin_b"], p["vmax"],
                                       p["ta"], p["tb"], p["sa"], p["sb"])
            curve_dates = [cs + pd.Timedelta(days=float(t)) for t in ts]
            ax.plot(curve_dates, curve, color=color, lw=2.0, alpha=0.85, zorder=6)

            # Stage marks above the peak
            stage_y = max(min(p["vmax"] + 0.04, 0.96), 0.55)
            for stage, scolor in STAGE_COLORS.items():
                if stage in c["bbch_stage_dates"]:
                    sd = pd.to_datetime(c["bbch_stage_dates"][stage])
                    ax.plot(sd, stage_y, marker="v", color=scolor,
                            markersize=9, zorder=7)
                    ax.annotate(stage, xy=(sd, stage_y), xytext=(0, 7),
                                textcoords="offset points", ha="center",
                                fontsize=7, color=scolor, rotation=35)

            # Cycle classification label below
            ctype = ""
            if not parcel_cycles.empty and ci < len(parcel_cycles):
                ctype_jp = str(parcel_cycles.iloc[ci]["cycle_type"])
                ctype = CYCLE_TYPE_ROMAJI.get(ctype_jp, ctype_jp)
            tau = ""
            if not parcel_cycles.empty and ci < len(parcel_cycles):
                tau_v = parcel_cycles.iloc[ci]["tau_bare_days"]
                if pd.notna(tau_v):
                    tau = f"  τ_bare={int(tau_v)}d"
            mid = cs + (ce - cs) / 2
            ax.text(mid, 0.02,
                    f"cycle {ci+1}: {ctype}{tau}\nlen={c['cycle_length_days']}d  "
                    f"vmax={p['vmax']:.2f}  ampl={c['amplitude']:.2f}",
                    ha="center", va="bottom", fontsize=8, color=color,
                    fontweight="bold",
                    bbox=dict(boxstyle="round,pad=0.3", fc="white",
                              ec=color, alpha=0.9))

    # Sugarcane plausibility reference lines
    ax.axhline(0.40, color="lightgreen", linestyle=":", lw=0.6)
    ax.text(df["date"].iloc[0], 0.40, "  vmax>=0.40 (sugarcane plausibility)",
            fontsize=7, color="green", va="bottom")

    ax.set_ylabel("NDVI")
    ax.set_xlabel("Date")
    ax.set_ylim(-0.05, 1.05)
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper right", fontsize=8, framealpha=0.95)
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha="right")
    ax.set_title(f"Parcel {csv_path.stem}  "
                 f"({len(df)} raw → {len(df_q)} QA → {len(bise_kept)} BISE-kept)",
                 fontsize=11)
    fig.tight_layout()
    fig.savefig(out_path, dpi=110, bbox_inches="tight")
    plt.close(fig)
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv-dir",     default="sugarcane_phenology/output/ndvi_timeseries")
    ap.add_argument("--fits-dir",    default="sugarcane_phenology/output/fits")
    ap.add_argument("--cycles-csv",  default="sugarcane_phenology/output/cycles_v1.csv")
    ap.add_argument("--out-dir",     default="sugarcane_phenology/output/plots")
    ap.add_argument("--min-clear-pixels", type=int, default=5)
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    classify_df = (pd.read_csv(args.cycles_csv)
                   if Path(args.cycles_csv).exists() else pd.DataFrame())
    n_ok = 0
    for csv in sorted(Path(args.csv_dir).glob("*.csv")):
        fit = Path(args.fits_dir) / f"{csv.stem}.json"
        out = out_dir / f"{csv.stem}.png"
        try:
            ok = visualize_parcel(csv, fit, classify_df, out, args.min_clear_pixels)
            if ok:
                n_ok += 1
                print(f"  {csv.stem}: → {out}")
            else:
                print(f"  {csv.stem}: SKIP (insufficient data)")
        except Exception as exc:
            print(f"  {csv.stem}: ERR {exc}")
    print(f"Done. {n_ok} plots written to {out_dir}")


if __name__ == "__main__":
    main()
