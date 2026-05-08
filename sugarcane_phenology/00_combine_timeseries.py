#!/usr/bin/env python3
"""
00_combine_timeseries.py — Merge S2 + Landsat per-parcel NDVI CSVs into a
single combined per-parcel CSV that 02_smooth_fit.py can consume.

Both fetchers (01_fetch_timeseries.py for S2, 01b_fetch_landsat.py for
Landsat) emit per-parcel CSVs with `date,ndvi_mean,n_clear_pixels[,sensor]`.
Landsat NDVI is already harmonised to S2 scale at fetch time (Roy 2016 /
Claverie 2018 inside 01b_), so this step just concatenates rows, sorts by
date, and deduplicates same-day collisions (preferring S2 when both exist
on the same day, which is rare given the sensors' separate orbital cadences).

Usage:
    python 00_combine_timeseries.py \\
        --s2-dir       output/ndvi_timeseries_fude_strat750 \\
        --landsat-dir  output/ndvi_timeseries_landsat_strat750 \\
        --out-dir      output/ndvi_timeseries_combined_strat750
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def combine_one(s2_csv: Path | None, ls_csv: Path | None, out_csv: Path) -> dict:
    frames = []
    n_s2, n_ls = 0, 0
    if s2_csv and s2_csv.exists():
        df = pd.read_csv(s2_csv)
        if "sensor" not in df.columns:
            df["sensor"] = "sentinel-2"
        frames.append(df)
        n_s2 = len(df)
    if ls_csv and ls_csv.exists():
        df = pd.read_csv(ls_csv)
        if "sensor" not in df.columns:
            df["sensor"] = "landsat"
        frames.append(df)
        n_ls = len(df)
    if not frames:
        return {"n_s2": 0, "n_ls": 0, "n_total": 0}
    merged = pd.concat(frames, ignore_index=True)
    merged["date"] = pd.to_datetime(merged["date"])
    merged = merged.sort_values(["date", "sensor"])
    # Same-day collision: prefer Sentinel-2 over Landsat (S2 NDVI is the
    # reference scale; Landsat is harmonised to it but with ε noise)
    merged["sensor_rank"] = merged["sensor"].apply(
        lambda s: 0 if "sentinel-2" in str(s).lower() else 1)
    merged = (merged.sort_values(["date", "sensor_rank"])
                    .drop_duplicates(subset=["date"], keep="first")
                    .drop(columns=["sensor_rank"]))
    merged["date"] = merged["date"].dt.strftime("%Y-%m-%d")
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    merged.to_csv(out_csv, index=False)
    return {"n_s2": n_s2, "n_ls": n_ls, "n_total": len(merged)}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--s2-dir", required=True)
    ap.add_argument("--landsat-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    s2_dir = Path(args.s2_dir)
    ls_dir = Path(args.landsat_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    pids = (set(p.stem for p in s2_dir.glob("*.csv")) |
            set(p.stem for p in ls_dir.glob("*.csv")))
    print(f"Combining {len(pids)} parcel CSVs:")
    print(f"  S2  source: {s2_dir} ({len(list(s2_dir.glob('*.csv')))} files)")
    print(f"  L   source: {ls_dir} ({len(list(ls_dir.glob('*.csv')))} files)")

    n_total_s2, n_total_ls, n_total_combined = 0, 0, 0
    for pid in sorted(pids):
        stats = combine_one(s2_dir / f"{pid}.csv",
                             ls_dir / f"{pid}.csv",
                             out_dir / f"{pid}.csv")
        n_total_s2  += stats["n_s2"]
        n_total_ls  += stats["n_ls"]
        n_total_combined += stats["n_total"]
    print(f"\nDone. {len(pids)} parcels:")
    print(f"  S2 obs:        {n_total_s2}")
    print(f"  Landsat obs:   {n_total_ls}")
    print(f"  combined obs:  {n_total_combined} "
          f"(after same-day dedup: removed {n_total_s2 + n_total_ls - n_total_combined})")
    print(f"  → {out_dir}")


if __name__ == "__main__":
    main()
