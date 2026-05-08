#!/usr/bin/env python3
"""
08_flatten_to_yearstate.py — Convert the per-cycle classification output
into a per-(parcel, year) crop-state table.

A single fude polygon can change phenology over the 19-year production
window for several reasons (rotation cane↔pineapple, cycle-type sequence
within continuous cane like 春植え → 株出し → 株出し → 春植え, conversion
to permanent orchard, fallow). The cycles CSV captures this as one row
per (polygon_uu, cycle_idx) with cycle_start/cycle_end dates, but the
per-parcel `cycle_type_dominant` mode-aggregation throws the time
information away.

This script flattens cycles back into time. For every calendar year in
the data window:
  - find every cycle that overlaps that year on this parcel
  - assign the year to whichever cycle has the largest overlap (in days)
  - emit one row per (polygon_uu, year, cycle_type, crop_state)

`crop_state` is a human-readable mapping of cycle_type, intended as the
join key for pesticide-application schedules (Tier-A herbicides differ
by crop class — Diuron on cane, Bromacil on pineapple, etc.).

Inputs (default = strat750 PoC):
  output/cycles_fude_strat750.csv          per-cycle classification
  data/fude_h28_cane_strat750.shp          parcel polygons (for area + sc_id)

Output:
  output/cycles_year_state_strat750.csv    one row per (polygon_uu, year)
"""
from __future__ import annotations

import argparse
from pathlib import Path

import geopandas as gpd
import pandas as pd

# Map classifier output → human-readable crop_state for downstream join
CROP_STATE = {
    "春植え":                      "sugarcane-spring-plant",
    "夏植え":                      "sugarcane-summer-plant",
    "株出し":                      "sugarcane-ratoon",
    "春植え_or_株出し-unresolved": "sugarcane-subtype-unresolved",
    "non-sugarcane":               "rotated-or-other-crop",
    "off-calendar":                "ambiguous-off-calendar",
}


def overlap_days(cs: pd.Timestamp, ce: pd.Timestamp,
                 ys: pd.Timestamp, ye: pd.Timestamp) -> int:
    """Days of overlap between [cs, ce] and [ys, ye]."""
    a = max(cs, ys)
    b = min(ce, ye)
    return max(0, (b - a).days + 1)


def flatten_one_parcel(parcel_cycles: pd.DataFrame,
                       year_min: int, year_max: int) -> list[dict]:
    """For each year in [year_min, year_max], pick the dominant cycle by
    overlap_days. Years with no overlapping cycle are emitted with
    cycle_type='gap' (parcel had no fitted cycle that year)."""
    rows = []
    for year in range(year_min, year_max + 1):
        ys = pd.Timestamp(year=year, month=1, day=1)
        ye = pd.Timestamp(year=year, month=12, day=31)
        candidates = []
        for _, c in parcel_cycles.iterrows():
            cs = pd.to_datetime(c["cycle_start"])
            ce = pd.to_datetime(c["cycle_end"])
            ov = overlap_days(cs, ce, ys, ye)
            if ov > 0:
                candidates.append((ov, c))
        if not candidates:
            rows.append({"polygon_uu": parcel_cycles["polygon_uu"].iloc[0],
                         "year": year,
                         "cycle_type": "gap",
                         "crop_state": "no-cycle-fitted",
                         "overlap_days": 0,
                         "cycle_idx": None,
                         "cycle_start": None,
                         "cycle_end": None})
            continue
        candidates.sort(key=lambda x: -x[0])
        ov, c = candidates[0]
        rows.append({"polygon_uu":   c["polygon_uu"],
                     "year":         year,
                     "cycle_type":   c["cycle_type"],
                     "crop_state":   CROP_STATE.get(c["cycle_type"], c["cycle_type"]),
                     "overlap_days": ov,
                     "cycle_idx":    int(c["cycle_idx"]),
                     "cycle_start":  c["cycle_start"],
                     "cycle_end":    c["cycle_end"]})
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cycles-csv",
                    default="sugarcane_phenology/output/cycles_fude_strat750.csv")
    ap.add_argument("--parcels",
                    default="sugarcane_phenology/data/fude_h28_cane_strat750.shp")
    ap.add_argument("--id-field", default="polygon_uu")
    ap.add_argument("--out-csv",
                    default="sugarcane_phenology/output/cycles_year_state_strat750.csv")
    ap.add_argument("--year-min", type=int, default=None,
                    help="Default = min cycle_start year (data-driven)")
    ap.add_argument("--year-max", type=int, default=None,
                    help="Default = max cycle_end year (data-driven)")
    args = ap.parse_args()

    cycles = pd.read_csv(args.cycles_csv)
    cycles["cycle_start"] = pd.to_datetime(cycles["cycle_start"])
    cycles["cycle_end"]   = pd.to_datetime(cycles["cycle_end"])
    print(f"Cycles: {len(cycles)} from {args.cycles_csv}")

    if args.year_min is None:
        args.year_min = int(cycles["cycle_start"].dt.year.min())
    if args.year_max is None:
        args.year_max = int(cycles["cycle_end"].dt.year.max())
    print(f"Year window: {args.year_min} → {args.year_max} "
          f"({args.year_max - args.year_min + 1} years)")

    rows = []
    for _, group in cycles.groupby(args.id_field):
        rows.extend(flatten_one_parcel(group, args.year_min, args.year_max))
    df = pd.DataFrame(rows)
    print(f"Year-state rows: {len(df)} "
          f"({df['polygon_uu'].nunique()} parcels × "
          f"{args.year_max - args.year_min + 1} years)")
    print()
    print("Year × cycle_type cross-tab:")
    ct = pd.crosstab(df["year"], df["cycle_type"], margins=True, margins_name="all")
    print(ct.to_string())
    print()
    print("crop_state distribution (all years pooled):")
    print(df["crop_state"].value_counts())

    # Sanity check: list parcels with state changes (cane → non-cane or vice versa)
    cane_states = {"sugarcane-spring-plant", "sugarcane-summer-plant",
                   "sugarcane-ratoon", "sugarcane-subtype-unresolved"}
    df["is_cane"] = df["crop_state"].isin(cane_states)
    flips = (df.sort_values(["polygon_uu", "year"])
               .groupby("polygon_uu")["is_cane"]
               .agg(lambda s: (s.diff().fillna(0) != 0).sum()))
    n_changing = (flips > 0).sum()
    print(f"\nParcels with at least one cane↔non-cane transition: "
          f"{n_changing} / {len(flips)} ({n_changing / len(flips) * 100:.1f}%)")
    print(f"Parcels with multiple transitions (rotation): "
          f"{(flips > 1).sum()} / {len(flips)}")

    df = df.drop(columns=["is_cane"])
    out_path = Path(args.out_csv)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)
    print(f"\n  → {out_path}  ({len(df)} rows)")


if __name__ == "__main__":
    main()
