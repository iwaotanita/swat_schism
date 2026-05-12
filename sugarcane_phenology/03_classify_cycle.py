#!/usr/bin/env python3
"""
03_classify_cycle.py — Classify detected cycles by planting type
(春植え / 夏植え / 株出し / non-sugarcane) and emit:

  - output/cycles_v1.csv      : one row per (parcel, cycle) with stage dates
  - output/cycles_v1.geojson  : parcel polygons + dominant-cycle-type column

Decision rules
--------------
For each cycle (sorted by cycle_start):

  Rule 0 (sugarcane plausibility filter — at the cycle level, v1):
    cycle_length_days ≥ 240             AND
    amplitude         ≥ 0.20            AND
    vmax_obs          ≥ 0.40
  Otherwise → 'non-sugarcane'.

  Rule 0b (parcel-level QC — v2 added 2026-05-12):
    After cycles are classified, gate at the parcel level using aggregated
    signatures that separate perennial / multi-year crops from sugarcane:

      * pasture-like:   parcel-mean min(vmin_a, vmin_b) > 0.32
        Perennial grass / wild-grass NDVI never falls to bare-soil values.
        H28 pasture cycles have median min_vmin = 0.37 vs cane ≈ 0.25.
      * pineapple-like: parcel-median cycle_length > 700 days AND
                        parcel has ≤ 5 cycles in the data window.
        Pineapple is a 2–3 yr crop with few replants; H28 pineapple has
        median cycle length 672 d vs cane 499 d, and ≤ 5 cycles vs ≥ 9.

    When EITHER gate fires, all of the parcel's cane-typed cycles
    (春植え / 夏植え / 株出し / unresolved) are reassigned to
    'non-sugarcane-pasture-like' or 'non-sugarcane-pineapple-like'
    respectively (the cycle-type label is decorated to preserve provenance
    in the downstream year-state mapping, but they aggregate to
    'rotated-or-other-crop' in 08_flatten).

  Rationale: cycle-level filters that tried to catch this (raising
  MIN_VMAX / MIN_AMPLITUDE or adding MAX_CYCLE_DAYS) hurt cane recall too
  much because individual cane cycles legitimately span 0.30-0.65 amplitude
  and the 12-22 mo plant/ratoon window has its own length variability.
  Parcel-level aggregation is more robust: only ~75% of cycles need to
  show the cane signature for the parcel to be called cane.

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

# Cycle-level (Rule 0) — calibrated against H28 N=50 known-cane cluster
# (cell 124,539, 2022–2024 S2 series): q25 vmax_obs = 0.40, q10 amplitude
# = 0.20. Parcel-mean NDVI is depressed below typical Brazilian / Indian
# cane (vmax ~ 0.7–0.8) by Kunigami-Maaji soil reflectance + narrow row
# spacing on Ishigaki.
MIN_CYCLE_DAYS = 240
MIN_AMPLITUDE  = 0.20
MIN_VMAX       = 0.40

# Parcel-level (Rule 0b) — v2 2026-05-12 calibration on H28 n=8,624 high-
# cover fude. See module docstring for rationale.
PARCEL_PASTURE_MIN_VMIN_THRESH    = 0.32  # parcel-mean min_vmin > 0.32 → pasture
PARCEL_PINEAPPLE_CYC_LEN_THRESH   = 700.0 # parcel-median cycle_length > 700 d
PARCEL_PINEAPPLE_MAX_N_CYCLES     = 5     # combined with above for pineapple gate

# Calendar windows — calibrated from H28 N=50 Point A month distribution.
# Ishigaki harvest is Dec–Feb (earlier than main-island Okinawa); ratoon /
# spring-plant emergence runs Feb–Apr; NDVI green-up Point A lags emergence
# by ~30 d → observed mass in Mar–Jul. NATSU planting (Aug–Oct) is rare in
# the empirical sample (3/93 cycles) but kept for completeness.
HARU_MONTHS = {3, 4, 5, 6, 7}
NATSU_MONTHS = {8, 9, 10}

# Plant-cane vs ratoon threshold
TAU_BARE_THRESHOLD_DAYS = 35


CANE_CYCLE_TYPES = {"春植え", "夏植え", "株出し", "春植え_or_株出し-unresolved"}


def parcel_level_qc(classified: list[dict]) -> tuple[list[dict], dict]:
    """Rule 0b parcel-level filter. Reassign cane-typed cycles on parcels
    with a clear pasture-like or pineapple-like aggregate signature to
    'non-sugarcane'. Returns (possibly-modified cycles, diagnostics)."""
    if not classified:
        return classified, {"parcel_flag": None}

    # Aggregate signatures across ALL cycles on this parcel (cane or not —
    # the question is whether the parcel ever shows a real cane harvest).
    min_vmins = [min(c["params"]["vmin_a"], c["params"]["vmin_b"])
                 for c in classified]
    lengths   = [c["cycle_length_days"] for c in classified]
    n_cycles  = len(classified)
    mean_min_vmin   = sum(min_vmins) / n_cycles
    median_length   = sorted(lengths)[n_cycles // 2]

    flag = None
    if mean_min_vmin > PARCEL_PASTURE_MIN_VMIN_THRESH:
        flag = "pasture-like"
    elif (median_length > PARCEL_PINEAPPLE_CYC_LEN_THRESH
          and n_cycles <= PARCEL_PINEAPPLE_MAX_N_CYCLES):
        flag = "pineapple-like"

    if flag is not None:
        for rec in classified:
            if rec["cycle_type"] in CANE_CYCLE_TYPES:
                rec["cycle_type"] = "non-sugarcane"
                rec["tau_bare_days"] = None
                rec["parcel_qc_flag"] = flag
    return classified, {
        "parcel_flag":      flag,
        "parcel_mean_vmin": mean_min_vmin,
        "parcel_med_length": median_length,
        "parcel_n_cycles":  n_cycles,
    }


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
        classified = classify_cycles_for_parcel(data["cycles"])
        classified, qc = parcel_level_qc(classified)
        data["cycles_classified"] = classified
        data["parcel_qc"] = qc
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

    # Parcel-level QC summary (Rule 0b)
    qc_flags = [p.get("parcel_qc", {}).get("parcel_flag") for p in parcel_records]
    flagged = pd.Series(qc_flags).value_counts(dropna=False)
    print("\nParcel-level QC (Rule 0b):")
    print(flagged.to_string())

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
