#!/usr/bin/env python3
"""
06_validate_classification.py — Per-class diagnostic that lets a human
verify whether the cycle-type label assigned by 03_classify_cycle.py is
supported by the NDVI curve shape.

For each cycle-type (春植え / 夏植え / 株出し / unresolved / non-sugarcane /
off-calendar), produce one figure with a panel per cycle in that class.
Every panel shows:

  - raw S2 NDVI observations + Sav-Gol smoothed curve
  - the fitted double-logistic curve for that cycle (highlighted)
  - Yang Points A, B, E, F drawn as markers and labelled
  - the cycle window shaded
  - calendar bands for 春植え-month {3,4,5,6,7} and 夏植え-month {8,9,10}
    drawn under Point A so you can see whether A falls in the right band
  - reference line at vmax_obs = 0.40
  - title with vmax_obs, amplitude, cycle length, month(A), τ_bare

This is the third leg of validation (visual = cluster50_overview/perclass,
recovery = cycles CSV, classification = THIS).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.patches as mpatches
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

CLASS_COLORS = {
    "春植え":                      "#2ca02c",
    "夏植え":                      "#ff7f0e",
    "株出し":                      "#1f77b4",
    "春植え_or_株出し-unresolved": "#9467bd",
    "non-sugarcane":               "#d62728",
    "off-calendar":                "#7f7f7f",
}
CLASS_LABEL = {
    "春植え":                      "spring-plant",
    "夏植え":                      "summer-plant",
    "株出し":                      "ratoon",
    "春植え_or_株出し-unresolved": "unresolved",
    "non-sugarcane":               "non-sugarcane",
    "off-calendar":                "off-calendar",
}
CLASS_RULE = {
    "春植え":          "Rule 0 PASS · Rule 1 month(A)∈{3-7} · Rule 2 τ_bare≥35d",
    "夏植え":          "Rule 0 PASS · Rule 1 month(A)∈{8-10}",
    "株出し":          "Rule 0 PASS · Rule 1 month(A)∈{3-7} · Rule 2 τ_bare<35d",
    "春植え_or_株出し-unresolved":
                       "Rule 0 PASS · Rule 1 month(A)∈{3-7} · Rule 2 no prev cycle",
    "non-sugarcane":   "Rule 0 FAIL (cycle<240d OR amp<0.20 OR vmax_obs<0.40)",
    "off-calendar":    "Rule 0 PASS · Rule 1 month(A)∉{3-10}",
}

HARU_MONTHS = {3, 4, 5, 6, 7}
NATSU_MONTHS = {8, 9, 10}


def smooth_one_parcel(csv_path: Path, min_clear_pixels: int = 5,
                      sg_window: int = 31, sg_order: int = 2):
    """Recompute smoothed NDVI series from raw CSV (mirrors 02_smooth_fit)."""
    df = pd.read_csv(csv_path)
    df = df.dropna(subset=["ndvi_mean"])
    if df.empty:
        return None
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").drop_duplicates("date").reset_index(drop=True)
    qual = (df["n_clear_pixels"] >= min_clear_pixels
            if "n_clear_pixels" in df.columns
            else pd.Series(True, index=df.index))
    df_q = df[qual].reset_index(drop=True)
    if len(df_q) < 5:
        return None
    t0 = df_q["date"].iloc[0]
    days = (df_q["date"] - t0).dt.days.to_numpy()
    ndvi = df_q["ndvi_mean"].to_numpy(dtype=float)
    keep = sf.bise_filter(days, ndvi)
    days_k, ndvi_k = days[keep], ndvi[keep]
    if len(days_k) < sg_window:
        return {"raw_dates": df["date"], "raw_ndvi": df["ndvi_mean"],
                "kept_dates": df_q["date"][keep], "kept_ndvi": ndvi_k,
                "smoothed_dates": [], "smoothed_ndvi": np.array([])}
    grid = np.arange(int(days_k[0]), int(days_k[-1]) + 1)
    ndvi_grid = np.interp(grid, days_k, ndvi_k)
    smoothed = savgol_filter(ndvi_grid, sg_window, sg_order)
    smoothed_dates = [t0 + pd.Timedelta(days=int(d)) for d in grid]
    return {"raw_dates": df["date"], "raw_ndvi": df["ndvi_mean"],
            "kept_dates": df_q["date"][keep], "kept_ndvi": ndvi_k,
            "smoothed_dates": smoothed_dates, "smoothed_ndvi": smoothed}


def render_class_grid(class_name: str, cycles: list[dict], out_path: Path):
    n = len(cycles)
    if n == 0:
        return
    color = CLASS_COLORS[class_name]
    cols = min(4, n)
    rows = (n + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(5.2 * cols, 3.6 * rows),
                             squeeze=False)

    for i, c in enumerate(cycles):
        ax = axes[i // cols, i % cols]
        sm = c["smoothed"]
        if sm is not None:
            ax.scatter(sm["raw_dates"], sm["raw_ndvi"],
                       c="lightgray", s=10, zorder=1, label="raw NDVI")
            ax.scatter(sm["kept_dates"], sm["kept_ndvi"],
                       c="black", s=14, zorder=2, label="BISE-kept")
            if len(sm["smoothed_ndvi"]) > 0:
                ax.plot(sm["smoothed_dates"], sm["smoothed_ndvi"],
                        color="tab:orange", lw=1.3, alpha=0.8, zorder=3,
                        label="S-G smoothed")

        cs = pd.to_datetime(c["cycle_start"])
        ce = pd.to_datetime(c["cycle_end"])
        ax.axvspan(cs, ce, color=color, alpha=0.07, zorder=0)
        ax.axvline(cs, color="gray", ls="--", lw=0.6, alpha=0.6)
        ax.axvline(ce, color="gray", ls="--", lw=0.6, alpha=0.6)

        # Double-logistic fit curve
        p = c["params"]
        ts = np.linspace(0, (ce - cs).days, 240)
        fit = sf.double_logistic(ts, p["vmin_a"], p["vmin_b"], p["vmax"],
                                  p["ta"], p["tb"], p["sa"], p["sb"])
        fit_dates = [cs + pd.Timedelta(days=float(t)) for t in ts]
        ax.plot(fit_dates, fit, color=color, lw=2.0, alpha=0.9, zorder=5,
                label="double-logistic fit")

        # Yang Points
        for pt_name, pt_color, pt_marker in [
                ("A", "#2ca02c", "^"),
                ("B", "#1f77b4", "o"),
                ("E", "#d62728", "s"),
                ("F", "#9467bd", "v")]:
            try:
                d = pd.to_datetime(c["yang_points"][pt_name])
            except Exception:
                continue
            t_off = (d - cs).days
            if 0 <= t_off <= (ce - cs).days:
                y = sf.double_logistic(np.array([t_off]),
                                        p["vmin_a"], p["vmin_b"], p["vmax"],
                                        p["ta"], p["tb"], p["sa"], p["sb"])[0]
            else:
                y = c.get("vmax_obs", p["vmax"]) * 0.5
            ax.plot(d, y, marker=pt_marker, color=pt_color, markersize=10,
                    markeredgecolor="black", markeredgewidth=0.6, zorder=8)
            ax.annotate(pt_name, xy=(d, y), xytext=(0, 8),
                        textcoords="offset points", ha="center",
                        fontsize=8, fontweight="bold", color=pt_color)

        # Calendar bands under Point A — show the spring vs summer windows
        a_date = pd.to_datetime(c["yang_points"]["A"])
        a_year = a_date.year
        for m in HARU_MONTHS:
            start = pd.Timestamp(year=a_year, month=m, day=1)
            end = (start + pd.offsets.MonthEnd(0))
            ax.axvspan(start, end, ymin=0, ymax=0.04,
                       color="#2ca02c", alpha=0.45, zorder=4)
        for m in NATSU_MONTHS:
            start = pd.Timestamp(year=a_year, month=m, day=1)
            end = (start + pd.offsets.MonthEnd(0))
            ax.axvspan(start, end, ymin=0, ymax=0.04,
                       color="#ff7f0e", alpha=0.45, zorder=4)

        # Plausibility threshold line
        ax.axhline(0.40, color="lightgreen", ls=":", lw=0.7, zorder=2)

        # Title with the metrics that drove the decision
        vmax_obs = c.get("vmax_obs", float("nan"))
        ampl = c["amplitude"]
        clen = c["cycle_length_days"]
        ma = pd.to_datetime(c["yang_points"]["A"]).month
        tau = c.get("tau_bare_days")
        tau_str = f"τ_bare={int(tau)}d" if tau is not None and not pd.isna(tau) else "τ_bare=—"
        title = (f"{c['polygon_uu']} cyc{c['cycle_idx']}  "
                 f"vmax_obs={vmax_obs:.2f} amp={ampl:.2f} len={clen}d\n"
                 f"month(A)={ma}  {tau_str}")
        ax.set_title(title, fontsize=8.5, color=color, fontweight="bold")

        ax.set_ylim(-0.05, 1.05)
        ax.grid(True, alpha=0.3)
        ax.xaxis.set_major_locator(mdates.MonthLocator(interval=4))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
        plt.setp(ax.xaxis.get_majorticklabels(), rotation=40, ha="right",
                 fontsize=7)
        ax.tick_params(axis="y", labelsize=7)

    # Hide leftover axes
    for j in range(n, rows * cols):
        axes[j // cols, j % cols].axis("off")

    # Single shared legend
    legend_handles = [
        mpatches.Patch(color="#2ca02c", alpha=0.45,
                       label="春植え-month band {3-7} on x-axis"),
        mpatches.Patch(color="#ff7f0e", alpha=0.45,
                       label="夏植え-month band {8-10} on x-axis"),
        mpatches.Patch(color=color, alpha=0.2,
                       label=f"this cycle's data window"),
    ]
    fig.legend(handles=legend_handles, loc="lower center", ncol=3,
               fontsize=9, frameon=False, bbox_to_anchor=(0.5, -0.01))

    fig.suptitle(
        f"Class: {CLASS_LABEL[class_name]}  (n={n} cycles)\n"
        f"{CLASS_RULE[class_name]}",
        fontsize=12, color=color, fontweight="bold")
    fig.tight_layout(rect=(0, 0.03, 1, 0.96))
    fig.savefig(out_path, dpi=120, bbox_inches="tight")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cycles-csv",
                    default="sugarcane_phenology/output/cycles_fude_n50.csv")
    ap.add_argument("--csv-dir",
                    default="sugarcane_phenology/output/ndvi_timeseries_fude_n50")
    ap.add_argument("--fits-dir",
                    default="sugarcane_phenology/output/fits_fude_n50")
    ap.add_argument("--out-dir",
                    default="sugarcane_phenology/output/validation_fude/"
                            "cluster50_classification")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(args.cycles_csv)
    print(f"Cycles: {len(df)} from {args.cycles_csv}")
    print(df["cycle_type"].value_counts())

    # Cache smoothed series per parcel (used by every cycle in that parcel)
    smooth_cache: dict[str, dict] = {}

    # Build cycle records grouped by class
    by_class: dict[str, list[dict]] = {k: [] for k in CLASS_COLORS}
    fits_dir = Path(args.fits_dir)
    csv_dir = Path(args.csv_dir)
    for _, row in df.iterrows():
        uu = row["polygon_uu"]
        idx = int(row["cycle_idx"])
        fit_file = fits_dir / f"{uu}.json"
        if not fit_file.exists():
            continue
        fit = json.loads(fit_file.read_text())
        cycles = fit.get("cycles", [])
        if idx >= len(cycles):
            continue
        c = dict(cycles[idx])  # copy
        c["polygon_uu"] = uu
        c["cycle_idx"] = idx
        c["tau_bare_days"] = (None if pd.isna(row["tau_bare_days"])
                              else float(row["tau_bare_days"]))
        if uu not in smooth_cache:
            smooth_cache[uu] = smooth_one_parcel(csv_dir / f"{uu}.csv")
        c["smoothed"] = smooth_cache[uu]
        by_class[row["cycle_type"]].append(c)

    for class_name, cycles in by_class.items():
        if not cycles:
            print(f"  {CLASS_LABEL[class_name]}: 0 cycles, skip")
            continue
        out = out_dir / f"class_{CLASS_LABEL[class_name]}.png"
        render_class_grid(class_name, cycles, out)
        print(f"  → {out}  ({len(cycles)} cycles)")


if __name__ == "__main__":
    main()
