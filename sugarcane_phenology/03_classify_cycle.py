#!/usr/bin/env python3
"""
03_classify_cycle.py — Classify detected cycles by planting type
(春植え / 夏植え / 株出し / non-sugarcane) and emit:

  - output/cycles_v1.csv      : one row per (parcel, cycle) with stage dates
  - output/cycles_v1.geojson  : parcel polygons + dominant-cycle-type column

Decision rules
--------------
For each cycle (sorted by cycle_start):

  Rule 0 (sugarcane plausibility filter):
    cycle_length_days >= 240   AND
    amplitude         >= 0.25  AND
    vmax              >= 0.55
  Otherwise → 'non-sugarcane'.

  Rule 1 (calendar-based):
    Planting proxy = Yang Point A of this cycle (start of green-up).
    month(A) in {2, 3, 4}      → 春植え-candidate (resolve with Rule 2)
    month(A) in {8, 9}         → 夏植え (plant cane assumed)
    otherwise                  → 'off-calendar'

  Rule 2 (bare-soil gap, only if Rule 1 = 春植え-candidate):
    tau_bare = (Point A this cycle) − (Point F previous cycle)
    tau_bare >= 35 days        → 春植え (plant cane)
    tau_bare <  35 days        → 株出し (ratoon)
    first-ever cycle (no prev) → '春植え_or_株出し-unresolved'

References
----------
  Yang et al. 2025, Agriculture 15:1578.
  Joshi et al. 2024, Remote Sens. 16:4244 (E_plant 45–50d vs E_ratoon 30d).
  Okinawa Pref. crop-calendar guidance (春植え Feb–Apr, 夏植え Aug–Sep).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import geopandas as gpd
import pandas as pd

# Sugarcane plausibility filter
# Thresholds calibrated against H28 N=50 known-cane cluster (cell 124,539,
# central Ishigaki, 2022–2024 S2 series): empirical q25 vmax = 0.40,
# q10 amplitude = 0.20. Parcel-mean NDVI is depressed below typical Brazilian
# / Indian cane (vmax ~0.7–0.8) by Kunigami-Maaji soil reflectance + narrow
# row spacing on Ishigaki.
MIN_CYCLE_DAYS = 240
MIN_AMPLITUDE  = 0.20
MIN_VMAX       = 0.40

# Calendar windows — calibrated from H28 N=50 Point A month distribution.
# Ishigaki harvest is Dec–Feb (earlier than main-island Okinawa); ratoon /
# spring-plant emergence runs Feb–Apr; NDVI green-up Point A lags emergence
# by ~30 d → observed mass in Mar–Jul. NATSU planting (Aug–Oct) is rare in
# the empirical sample (3/93 cycles) but kept for completeness.
HARU_MONTHS = {3, 4, 5, 6, 7}
NATSU_MONTHS = {8, 9, 10}

# Plant-cane vs ratoon threshold
TAU_BARE_THRESHOLD_DAYS = 35


def classify_cycles_for_parcel(cycles: list[dict]) -> list[dict]:
    """Add 'cycle_type' to each cycle dict in chronological order."""
    out = []
    prev_F = None  # Point F date of previous cycle (end of senescence)
    for c in cycles:
        rec = dict(c)
        # Rule 0: sugarcane plausibility — use vmax_obs (observed peak)
        # rather than fit param vmax, which can saturate to 1.0 on partial /
        # monotonic cycles where the asymptote is unconstrained.
        vmax_check = c.get("vmax_obs", c["params"]["vmax"])
        if (c["cycle_length_days"] < MIN_CYCLE_DAYS
                or c["amplitude"] < MIN_AMPLITUDE
                or vmax_check < MIN_VMAX):
            rec["cycle_type"] = "non-sugarcane"
            rec["tau_bare_days"] = None
            out.append(rec)
            prev_F = pd.to_datetime(c["yang_points"]["F"])
            continue
        # Rule 1: SOS-month calendar.
        # Use max(Point A, cycle_start) so an extrapolated A (before the
        # cycle data begins) doesn't pull the SOS month into a wrong window.
        # cycle_start is the trough between cycles — the earliest plausible
        # planting/emergence date supported by the data.
        a_raw = pd.to_datetime(c["yang_points"]["A"])
        cs = pd.to_datetime(c["cycle_start"])
        a_date = max(a_raw, cs)
        m = a_date.month
        if m in NATSU_MONTHS:
            rec["cycle_type"] = "夏植え"
            rec["tau_bare_days"] = None
        elif m in HARU_MONTHS:
            # Rule 2: bare-soil gap
            if prev_F is None:
                rec["cycle_type"] = "春植え_or_株出し-unresolved"
                rec["tau_bare_days"] = None
            else:
                tau = (a_date - prev_F).days
                rec["tau_bare_days"] = int(tau)
                rec["cycle_type"] = "春植え" if tau >= TAU_BARE_THRESHOLD_DAYS else "株出し"
        else:
            rec["cycle_type"] = "off-calendar"
            rec["tau_bare_days"] = None
        out.append(rec)
        prev_F = pd.to_datetime(c["yang_points"]["F"])
    return out


def flatten_cycles(parcel_records: list[dict]) -> pd.DataFrame:
    rows = []
    for p in parcel_records:
        for i, c in enumerate(p["cycles_classified"]):
            rows.append({
                "polygon_uu":      p["polygon_uu"],
                "cycle_idx":       i,
                "cycle_type":      c["cycle_type"],
                "cycle_start":     c["cycle_start"],
                "cycle_end":       c["cycle_end"],
                "cycle_length_d":  c["cycle_length_days"],
                "amplitude":       round(c["amplitude"], 4),
                "vmax_obs":        round(c.get("vmax_obs", float("nan")), 4),
                "vmax":            round(c["params"]["vmax"], 4),
                "vmin_a":          round(c["params"]["vmin_a"], 4),
                "vmin_b":          round(c["params"]["vmin_b"], 4),
                "tau_bare_days":   c.get("tau_bare_days"),
                "germination":     c["bbch_stage_dates"]["germination"],
                "tillering":       c["bbch_stage_dates"]["tillering"],
                "elongation":      c["bbch_stage_dates"]["elongation"],
                "maturity":        c["bbch_stage_dates"]["maturity"],
                "point_A":         c["yang_points"]["A"],
                "point_B":         c["yang_points"]["B"],
                "point_E":         c["yang_points"]["E"],
                "point_F":         c["yang_points"]["F"],
            })
    return pd.DataFrame(rows)


def dominant_type(cycle_types: list[str]) -> str:
    """Return the most common sugarcane cycle type, or '' if none."""
    sc_only = [t for t in cycle_types if t in {"春植え", "夏植え", "株出し",
                                                "春植え_or_株出し-unresolved"}]
    if not sc_only:
        return "non-sugarcane" if "non-sugarcane" in cycle_types else "off-calendar"
    return pd.Series(sc_only).value_counts().idxmax()


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fits-dir",  default="sugarcane_phenology/output/fits")
    ap.add_argument("--parcels",   required=True,
                    help="Parcel shapefile (must contain --id-field).")
    ap.add_argument("--id-field",  default="polygon_uu")
    ap.add_argument("--out-csv",   default="sugarcane_phenology/output/cycles_v1.csv")
    ap.add_argument("--out-geojson", default="sugarcane_phenology/output/cycles_v1.geojson")
    args = ap.parse_args()

    fits_dir = Path(args.fits_dir)
    fits = sorted(fits_dir.glob("*.json"))
    print(f"Reading {len(fits)} fit files from {fits_dir}")

    parcel_records = []
    for fp in fits:
        try:
            data = json.loads(fp.read_text())
        except Exception as exc:
            print(f"  {fp.name}: ERR {exc}")
            continue
        if not data.get("cycles"):
            continue
        # Sort cycles chronologically
        data["cycles"].sort(key=lambda c: c["cycle_start"])
        data["cycles_classified"] = classify_cycles_for_parcel(data["cycles"])
        parcel_records.append(data)

    if not parcel_records:
        print("No parcels with classified cycles. Exiting.")
        return

    df = flatten_cycles(parcel_records)
    out_csv = Path(args.out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_csv, index=False)
    print(f"Wrote {len(df)} cycle rows → {out_csv}")
    print(df["cycle_type"].value_counts())

    # Per-parcel dominant cycle type → GeoJSON
    parcels = gpd.read_file(args.parcels)
    if parcels.crs is None or parcels.crs.to_epsg() != 4326:
        parcels = parcels.to_crs(4326)
    dom = (df.groupby("polygon_uu")["cycle_type"]
             .apply(list)
             .apply(dominant_type)
             .rename("cycle_type_dominant"))
    n_cycles = (df.groupby("polygon_uu").size().rename("n_cycles_detected"))
    out_gdf = parcels.merge(dom, left_on=args.id_field, right_index=True, how="inner")
    out_gdf = out_gdf.merge(n_cycles, left_on=args.id_field, right_index=True, how="left")
    out_gdf.to_file(args.out_geojson, driver="GeoJSON")
    print(f"Wrote {len(out_gdf)} parcel features → {args.out_geojson}")
    print("Dominant cycle types:")
    print(out_gdf["cycle_type_dominant"].value_counts())


if __name__ == "__main__":
    main()
