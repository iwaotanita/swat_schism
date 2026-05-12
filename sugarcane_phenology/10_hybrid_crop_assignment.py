#!/usr/bin/env python3
"""10_hybrid_crop_assignment.py — hybrid (H28-identity + phenology-timing)
per-(fude, year) crop-state table for the pesticide model.

Strategy (decided 2026-05-12 after the H28 vs phenology stability audit):

    Crop identity comes from H28 TIMOKU directly. The phenology classifier
    is used ONLY to provide within-year timing (sub-type + green-up date)
    on fude that H28 already labels as sugarcane. We do not let the
    classifier decide whether a fude is cane — its 47% pasture FP rate is
    too high, and our stability check found that ~5% of fude per class
    show plausibly-real conversion since H28 was published in 2016, vs
    20-75% apparent-but-noisy disagreement.

Inputs:
    --parcels     fude_full_upland_with_h28.shp (polygon_uu, h28_majori, …)
    --year-state  cycles_year_state_combined_full_v3.csv (per-year crop_state)
    --cycles      cycles_combined_full_v3.csv (per-cycle dates and metrics)
    --mapping     swat_plus/landuse_mapping_table.csv (TIMOKU → SWAT_CODE)

Output:
    --out-csv     hybrid_crop_assignment.csv
                  Columns:
                    polygon_uu, year,
                    h28_timoku,           — raw Japanese TIMOKU label
                    swat_crop_code,       — SUGC / PAST / PINE / RICE / …
                    swat_description, swat_category,
                    is_cane,              — True if H28 says cane
                    review_flag,          — stable | persistent_switch_*
                    For is_cane=True rows where a cycle covers this year,
                    additional phenology-timing columns:
                      cane_subtype,       — spring-plant / summer-plant /
                                            ratoon / unresolved /
                                            cycle-not-fitted
                      cycle_start, cycle_end,
                      green_up_date,      — Yang Point A (start of green-up)
                      peak_date,          — BBCH maturity (end of canopy max)
                      cycle_length_d, vmax_obs
"""
from __future__ import annotations

import argparse
from itertools import groupby
from pathlib import Path

import geopandas as gpd
import pandas as pd


CANE_CYCLE_TYPES_JP = {"春植え", "夏植え", "株出し",
                       "春植え_or_株出し-unresolved"}
SUBTYPE_EN = {
    "春植え":                       "spring-plant",
    "夏植え":                       "summer-plant",
    "株出し":                       "ratoon",
    "春植え_or_株出し-unresolved":  "unresolved",
}
CANE_YEAR_STATES = {"sugarcane-spring-plant", "sugarcane-summer-plant",
                    "sugarcane-ratoon", "sugarcane-subtype-unresolved"}


def load_mapping(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, comment="#")


def compute_review_flag(parcel_years: pd.DataFrame, expected_cane: bool,
                        early=(2017, 2020), late=(2022, 2026)) -> str:
    """Strict 'real switch' test: in S2-era (2017+), check if the parcel was
    H28-consistent in the early window and persistently flipped in the late
    window. Returns one of:
      'stable'
      'persistent_switch_to_cane'    (H28 says non-cane, phenology says cane late)
      'persistent_switch_to_noncane' (H28 says cane, phenology says non-cane late)
    """
    s = parcel_years.set_index("year")["phenology_is_cane"]
    early_yrs = s.loc[early[0]:early[1]]
    late_yrs  = s.loc[late[0]:late[1]]
    if len(early_yrs) < 3 or len(late_yrs) < 3:
        return "stable"  # not enough coverage to claim a switch
    early_match = (early_yrs == expected_cane).mean() >= 0.6
    late_flip   = (late_yrs  != expected_cane).mean() >= 0.8
    if early_match and late_flip:
        return ("persistent_switch_to_cane" if not expected_cane
                else "persistent_switch_to_noncane")
    return "stable"


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--parcels",
                    default="sugarcane_phenology/data/fude_full_upland_with_h28.shp")
    ap.add_argument("--year-state",
                    default="sugarcane_phenology/output/cycles_year_state_combined_full_v3.csv")
    ap.add_argument("--cycles",
                    default="sugarcane_phenology/output/cycles_combined_full_v3.csv")
    ap.add_argument("--mapping",
                    default="swat_plus/landuse_mapping_table.csv")
    ap.add_argument("--year-min", type=int, default=2007)
    ap.add_argument("--year-max", type=int, default=2026)
    ap.add_argument("--out-csv",
                    default="sugarcane_phenology/output/hybrid_crop_assignment.csv")
    args = ap.parse_args()

    print("Loading inputs ...")
    parcels = gpd.read_file(args.parcels)[["polygon_uu", "land_type",
                                            "h28_majori", "h28_cover_"]]
    ys      = pd.read_csv(args.year_state)
    cycles  = pd.read_csv(args.cycles)
    mapping = load_mapping(Path(args.mapping))
    print(f"  parcels:       {len(parcels):,}")
    print(f"  year-state:    {len(ys):,}")
    print(f"  cycles:        {len(cycles):,}")
    print(f"  mapping rows:  {len(mapping):,}")

    # ---- 1. H28-derived crop identity per parcel
    # Merge TIMOKU → SWAT_CODE. Anything not in the mapping table falls
    # through to AGRL (generic agriculture) since we filtered to upland.
    parcels = parcels.merge(mapping, left_on="h28_majori", right_on="TIMOKU",
                            how="left")
    n_unmapped = parcels["SWAT_CODE"].isna().sum()
    if n_unmapped:
        print(f"  WARN: {n_unmapped} parcels with unmapped TIMOKU (defaulting to AGRL):")
        print("       " + str(parcels.loc[parcels["SWAT_CODE"].isna(), "h28_majori"]
                              .value_counts().to_dict()))
        parcels["SWAT_CODE"] = parcels["SWAT_CODE"].fillna("AGRL")
        parcels["Description"] = parcels["Description"].fillna("Generic Agriculture")
        parcels["Category"] = parcels["Category"].fillna("Agriculture")
    parcels["is_cane"] = parcels["SWAT_CODE"] == "SUGC"
    # Strict fude-rule (see memory project_fude_landtype_strict.md):
    # fude land_type is cadastrally exact, the H28 TIMOKU majority is a
    # spatial-join approximation. Both directions of artifact exist:
    #   land_type=100 (田) + H28 ≠ 田  → paddy mis-attributed; force RICE
    #   land_type=200 (畑) + H28 = 田  → upland mis-attributed; force AGRL
    # In this input we filtered to upland (200) so the first case can't fire,
    # but the second case has 32 spurious RICE assignments to clean up.
    paddy_mask = parcels["land_type"] == 100
    parcels.loc[paddy_mask, "SWAT_CODE"]    = "RICE"
    parcels.loc[paddy_mask, "Description"]  = "Paddy Rice"
    parcels.loc[paddy_mask, "Category"]     = "Agriculture"
    parcels.loc[paddy_mask, "is_cane"]      = False
    upland_fake_rice = (parcels["land_type"] == 200) & (parcels["SWAT_CODE"] == "RICE")
    parcels.loc[upland_fake_rice, "SWAT_CODE"]   = "AGRL"
    parcels.loc[upland_fake_rice, "Description"] = "Generic Agriculture"
    parcels.loc[upland_fake_rice, "Category"]    = "Agriculture"
    print(f"  H28-cane fude:  {parcels['is_cane'].sum():,} (SWAT_CODE=SUGC)")
    print(f"  paddy (田):      {paddy_mask.sum():,} (forced RICE by land_type)")
    print(f"  upland_fake_rice cleared:  {upland_fake_rice.sum():,} (was RICE → now AGRL)")
    print(f"  SWAT_CODE breakdown:")
    print(parcels["SWAT_CODE"].value_counts().to_string())

    # ---- 2. Phenology timing for cane × year (drop subtype data on non-cane)
    cycles_keep = cycles[["polygon_uu", "cycle_idx", "cycle_type", "cycle_start",
                          "cycle_end", "cycle_length_d", "vmax_obs",
                          "point_A", "maturity"]].copy()
    cycles_keep["cane_subtype"] = cycles_keep["cycle_type"].map(SUBTYPE_EN)

    # ys has (polygon_uu, year, cycle_idx, cycle_start, cycle_end). The
    # cycle_idx points at the dominant cycle for that year. Use it to join
    # in the per-cycle dates + subtype.
    ys = ys.merge(
        cycles_keep[["polygon_uu", "cycle_idx", "cane_subtype", "point_A",
                     "maturity", "cycle_length_d", "vmax_obs"]],
        on=["polygon_uu", "cycle_idx"], how="left")
    # Phenology cane-or-not at year level (used only for review_flag)
    ys["phenology_is_cane"] = ys["crop_state"].isin(CANE_YEAR_STATES)

    # ---- 3. Build per-(parcel, year) skeleton from H28
    years = list(range(args.year_min, args.year_max + 1))
    skeleton = (parcels.assign(_k=1)
                .merge(pd.DataFrame({"year": years, "_k": 1}), on="_k")
                .drop(columns="_k"))
    print(f"\nSkeleton: {len(skeleton):,} (parcel × year) rows")

    # ---- 4. Join phenology year-state for cane fude (and for review flag)
    ys_min = ys[["polygon_uu", "year", "phenology_is_cane", "cane_subtype",
                 "cycle_start", "cycle_end", "point_A", "maturity",
                 "cycle_length_d", "vmax_obs"]]
    out = skeleton.merge(ys_min, on=["polygon_uu", "year"], how="left")

    # For non-cane parcels, clear all phenology timing columns — H28 says
    # "this is pasture / pineapple / rice / …", we never use cane timing on
    # those, and showing it would be misleading.
    timing_cols = ["cane_subtype", "cycle_start", "cycle_end", "point_A",
                   "maturity", "cycle_length_d", "vmax_obs"]
    out.loc[~out["is_cane"], timing_cols] = pd.NA

    # For cane fude with no fitted cycle in a given year, mark explicitly
    cane_no_fit = out["is_cane"] & out["cane_subtype"].isna()
    out.loc[cane_no_fit, "cane_subtype"] = "cycle-not-fitted"

    # ---- 5. Review flag per parcel — only for the categories where it makes sense
    # (cane fude with persistent flip; non-cane fude with persistent flip TO cane).
    print("\nComputing review_flag (strict 2017-2020 vs 2022-2026 persistent-switch)...")
    flags = {}
    for pid, g in out.groupby("polygon_uu"):
        g = g.sort_values("year")
        expected = bool(g["is_cane"].iloc[0])
        # phenology_is_cane should be filled even for non-cane parcels
        # (we joined ys_min before clearing timing cols, but phenology_is_cane
        # is in ys_min and survives unless year had no fit — fillna False)
        g_local = g[["year", "phenology_is_cane"]].copy()
        g_local["phenology_is_cane"] = g_local["phenology_is_cane"].fillna(False)
        flags[pid] = compute_review_flag(g_local, expected)
    flag_series = pd.Series(flags, name="review_flag")
    out = out.merge(flag_series.rename("review_flag").reset_index()
                    .rename(columns={"index": "polygon_uu"}),
                    on="polygon_uu", how="left")
    print(f"  review_flag counts:")
    print("  " + str(out.drop_duplicates("polygon_uu")["review_flag"]
                     .value_counts().to_dict()))

    # ---- 6. Final column ordering and write
    final = out[[
        "polygon_uu", "year",
        "h28_timoku" if "h28_timoku" in out.columns else "h28_majori",
        "SWAT_CODE", "Description", "Category", "is_cane", "review_flag",
        "cane_subtype", "cycle_start", "cycle_end",
        "point_A", "maturity", "cycle_length_d", "vmax_obs",
    ]].rename(columns={
        "h28_majori":      "h28_timoku",
        "SWAT_CODE":       "swat_crop_code",
        "Description":     "swat_description",
        "Category":        "swat_category",
        "point_A":         "green_up_date",
        "maturity":        "peak_date",
    })
    final = final.sort_values(["polygon_uu", "year"]).reset_index(drop=True)

    out_path = Path(args.out_csv)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final.to_csv(out_path, index=False)
    print(f"\n  → {out_path}  ({len(final):,} rows × {final.shape[1]} columns)")

    # ---- 7. Summary
    print("\n" + "="*72)
    print("HYBRID ASSIGNMENT SUMMARY")
    print("="*72)
    print(f"Per-parcel breakdown ({final.polygon_uu.nunique():,} parcels):")
    pp = final.drop_duplicates("polygon_uu")
    print(f"  cane (SUGC):       {pp['is_cane'].sum():>5d}")
    print(f"  non-cane:          {(~pp['is_cane']).sum():>5d}")
    print(f"  review-flagged:    {(pp['review_flag'] != 'stable').sum():>5d} "
          f"  (stability check {pp['review_flag'].value_counts().get('persistent_switch_to_cane', 0)} → cane, "
          f"{pp['review_flag'].value_counts().get('persistent_switch_to_noncane', 0)} → non-cane)")
    print()
    print(f"Per-(parcel × year) breakdown ({len(final):,} rows):")
    cane_rows = final[final["is_cane"]]
    print(f"  cane × year rows:                 {len(cane_rows):>7,}")
    print(f"    with fitted cycle (subtype):    "
          f"{cane_rows['cane_subtype'].notna().sum() - (cane_rows['cane_subtype']=='cycle-not-fitted').sum():>7,}")
    print(f"    cycle-not-fitted (use calendar):"
          f"{(cane_rows['cane_subtype']=='cycle-not-fitted').sum():>7,}")
    print(f"  non-cane × year rows:             {(~final['is_cane']).sum():>7,}")
    print()
    print("Cane subtype distribution (cane × year rows only):")
    print(cane_rows["cane_subtype"].value_counts().to_string())


if __name__ == "__main__":
    main()
