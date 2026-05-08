# Sugarcane phenology pipeline

Per-parcel sugarcane phenology classifier for Ishigaki Island. Outputs per
cycle: **planting cycle type** (春植え / 夏植え / 株出し) plus **four BBCH
stages** (germination, tillering, elongation, maturity) with calendar dates.

## What this pipeline IS and IS NOT

It IS a **phenology validator** for polygons whose crop label is already
known (or assumed). For each input polygon and a 3-year time window, it
decides whether the NDVI signal is consistent with sugarcane and, if so,
which planting cycle the field is on.

It is NOT a crop detector. We do not classify "this polygon is sugarcane vs
other crop" from imagery alone — the input polygon must already carry a
crop label (e.g. from H28 TIMOKU). The pipeline only confirms or rejects
that the polygon currently behaves like cane.

## Procedure (plain English)

### Step 1 — Choose the analysis unit (polygon)

The unit MUST be one farmer-managed field, not a contiguous land-use block.
Mixing several fields with different planting dates inside one polygon
flattens the parcel-mean NDVI curve and breaks the cycle decomposition.

**Use `swat_plus/data/landuse/ishigaki_fude_2025.shp` (MAFF 筆ポリゴン)** —
14,789 individually digitised farmer fields. The crop label is transferred
from H28 (Okinawa Pref. 土地利用現況図, 2016) via spatial-majority join:
for each fude polygon, the majority H28 TIMOKU class within its area is
attached as a column.

The earlier (deprecated) approach used H28 cane *blocks* directly as the
analysis unit. H28 polygons merge any contiguous run of same-use fields
into a single polygon, so a single H28 サトウキビ畑 polygon often covers
5–10 farmer fields whose phenologies are not synchronised. Parcel-mean
NDVI then averages across them and the cycle decomposition fails. See
`results/limitations_h28_block_unit.md` for the detailed failure analysis
on the 50-parcel H28 cluster.

### Step 2 — Build NDVI time series per polygon

For each Sentinel-2 L2A scene that covers the bbox of the input polygons:

1. Read 10 m bands B04 (red), B08 (NIR), and the 20 m SCL classification
   layer through the Microsoft Planetary Computer STAC API.
2. Mask cloud, shadow, snow, water — keep only **SCL ∈ {4, 5, 6}**
   (vegetation, bare soil, water — last is kept because masked pixels are
   excluded by the cane-only step). Compute pixel NDVI = (B08 − B04) / (B08 + B04).
3. Rasterise all polygons onto the scene's 10 m grid once. For each polygon
   ID label `k`, take the **mean of clear NDVI pixels with label = k**
   using a `bincount` zonal reduction.
4. Append one row to that polygon's CSV: `(date, ndvi_mean, n_clear_pixels)`.

A 3-year run produces ~30–60 cloud-free observations per polygon depending
on cloud cover.

### Step 3 — Smooth and filter the time series

For each polygon's CSV:

1. **BISE filter (Viovy 1992; Joshi 2024 §2.8)** — drop downward NDVI
   spikes that recover within 30 days. Sustained drops (real senescence)
   are kept.
2. **Linear interpolation** of the surviving observations onto a daily grid.
3. **Savitzky-Golay smoothing** (31-day window, order 2; Castro Manrique 2024).

### Step 4 — Decompose into cycles

Sugarcane cycles are 12–18 months with one annual peak.

- Find local NDVI minima (troughs) on the smoothed curve using
  `scipy.signal.find_peaks(-smoothed, prominence=0.20, distance=≥270 d)`.
- Each pair of consecutive troughs defines one cycle.

### Step 5 — Fit double-logistic per cycle

For each cycle segment, fit a 6-parameter Beck-style asymmetric
double-logistic (Yang 2025 Eq. 7):

    NDVI(t) = vmin_a + (vmax − vmin_a) · σ_a(t)
                     − (vmax − vmin_b) · σ_b(t)

Compute Yang Points A–F analytically from the fit:

- **Point A** = T_a − 1.317 / S_a   start of green-up
- **Point B** = T_a                  max growing rate (ascending inflection)
- **Point C** = T_a + 1.317 / S_a   end of accelerating green-up
- **Point D** = T_b − 1.317 / S_b   start of senescence
- **Point E** = T_b                  max senescence rate
- **Point F** = T_b + 1.317 / S_b   end of senescence

Reject the cycle if vmax saturates the upper bound on a short cycle
(< 240 d) — partial-cycle fit artefact.

### Step 6 — Translate Yang Points to BBCH stages

Following Yang 2025 §3.4.1:

- germination = Point A − 25 d
- tillering   = Point A + 20 d
- elongation  = Point B
- maturity    = Point E

(Tillering is capped at elongation−1 d when S_a is steep.)

### Step 7 — Classify cycle type

Three sequential rules per cycle (chronological order):

**Rule 0 — sugarcane plausibility filter** — accept only if
- cycle length ≥ 240 d, AND
- amplitude (max − min observed NDVI in the cycle) ≥ 0.20, AND
- `vmax_obs` ≥ 0.40

Else → `non-sugarcane`. Thresholds were calibrated against an N=50
H28-known cane cluster (see `results/threshold_calibration_2026-05-07.md`).
**`vmax_obs` is the max observed NDVI, not the fit-param `vmax` —** the
fit can saturate to 1.0 on partial / monotonic cycles, falsely passing
plausibility on flat fallow signals.

**Rule 1 — calendar match on Point A month**:

- month(A) ∈ {3, 4, 5, 6, 7} → 春植え-candidate (resolve with Rule 2)
- month(A) ∈ {8, 9, 10}      → 夏植え (assumed plant cane)
- otherwise                  → off-calendar

The calendar windows are calibrated for Ishigaki: harvest is Dec–Feb
(earlier than main-island Okinawa), so green-up Point A mass is Mar–Jul,
not the canonical literature Feb–Apr.

**Rule 2 — bare-soil gap (Joshi 2024)** for 春植え-candidates only:

    τ_bare = (Point A this cycle) − (Point F previous cycle)

- τ_bare ≥ 35 d → 春植え (replanted, plant cane)
- τ_bare < 35 d → 株出し (ratoon, regrew from stubble)
- no previous cycle in the data window → unresolved

The 35-d threshold separates Joshi 2024's reported establishment
durations (45–50 d for plant cane vs ~30 d for ratoon).

#### Why τ_bare is only used in the spring window

τ_bare is a *disambiguator*, not a property. It is only computed where two
production options share a calendar window. Only the spring-plant window is
ambiguous on Ishigaki, so that is the only window in which τ_bare is needed.

**Spring window {Mar–Jul} is ambiguous.** Two production options both produce
green-up Point A in this window:

- *Plant cane (春植え)* — old crop pulled, soil bare for 1–2+ months, fresh
  setts planted ~Mar–Apr → emergence Apr–May → green-up Mar–Jul.
- *Ratoon (株出し)* — stubble (株) left in the ground after harvest, regrows
  on its own without bare soil → green-up Mar–Jul.

Calendar alone cannot tell the two apart, so the gap between the previous
cycle's Point F and this cycle's Point A is needed: replant ⇒ real bare
interval (τ_bare ≥ 35 d), regrow-from-stubble ⇒ near-zero (τ_bare < 35 d).

**Summer window {Aug–Oct} is unambiguous.** Three locked-in reasons keep
ratoon out of this window on Ishigaki:

1. *Mill schedule fixes when regrowth starts.* Okinawa sugar mills run
   Dec–Apr, so cane is harvested Dec–Feb regardless of whether the previous
   cycle was 春植え, 夏植え, or 株出し. Stubble regrows immediately →
   first green-up Mar–Jul. There is no industrial mechanism that produces
   Aug–Oct ratoon emergence.
2. *Sucrose biology forbids summer harvest.* Sugar accumulates Dec–Mar;
   harvesting in August forfeits most of it. With no summer harvest there
   is no fresh stubble to ratoon from in summer.
3. *Aug–Oct is by definition a fresh-sett window.* 夏植え means setts
   pressed into prepared, cleared ground in Aug–Oct on an 18-month cycle.
   The field has been tilled — there is no stubble in the ground to
   regrow from. Aug–Oct green-up therefore can only be a fresh planting.

So Aug–Oct green-up uniquely implies fresh setts → 夏植え, and τ_bare is
left as `None` for those cycles. (A *single field* can still go 夏植え →
株出し across years: the 18-month 夏植え cycle is harvested the next-next
Dec–Feb, then the stubble regrows in spring → next cycle is labeled 株出し
in the *spring* window. Same field, different cycles, never the same window.)

This logic is encoded in `03_classify_cycle.py`: τ_bare is computed and
applied only inside the `HARU_MONTHS` branch; the `NATSU_MONTHS` branch
emits 夏植え unconditionally.

### Step 8 — Per-parcel summary

When a parcel has multiple cycles, the **dominant cycle type** is the
mode of the per-cycle types. Output: one row per (parcel, cycle), one
GeoJSON polygon with `cycle_type_dominant`.

## Validation strategy

Two-stage validation:

1. **Recovery rate on known-cane parcels.** Pick polygons labelled
   サトウキビ畑 by the H28 prefectural survey, run the pipeline on
   2022–2024 S2, count how many are classified as some sugarcane type.
   Target: 70–90% (some parcels rotate out of cane between H28 (2016)
   and 2022–2024).
2. **Cross-check against an older survey.** Area-weighted majority H14
   (2002) TIMOKU class for each H28 cane parcel. Recovery rate should
   be similar for "cane in both H14 and H28" vs "cane added between H14
   and H28" — verifies the classifier is not biased by establishment age.

Visual confirmation on cloud-free Sentinel-2 RGB (script
`05_validate_visual.py`) is the third leg.

## Run order

```
01_fetch_timeseries.py  → output/ndvi_timeseries/{polygon_uu}.csv
02_smooth_fit.py        → output/fits/{polygon_uu}.json
03_classify_cycle.py    → output/cycles_v1.{csv,geojson}
04_visualize.py         → output/plots/{polygon_uu}.png
05_validate_visual.py   → output/validation/{overview,perclass}/*.png
test_synthetic.py       → standalone algorithm tests (synthetic NDVI traces)
data/build_h28_subsets.py        → reproducible H28 ground-truth subsets
data/build_fude_with_h28.py      → fude polygons labelled with H28 TIMOKU
                                   (per-farmer-field analysis units)
```

## Calibrated thresholds (2026-05-07)

| Knob | Value | Source |
|---|---:|---|
| MIN_CYCLE_DAYS | 240 | sugarcane biology, 12–18 mo cycle |
| MIN_AMPLITUDE  | 0.20 | q10 of N=50 empirical |
| MIN_VMAX (`vmax_obs`) | 0.40 | q25 of N=50 empirical |
| HARU_MONTHS | {3,4,5,6,7} | Ishigaki Point A distribution |
| NATSU_MONTHS | {8,9,10} | broadened from canonical {8,9} |
| TAU_BARE_THRESHOLD_DAYS | 35 | Joshi 2024 mid-point |

Thresholds may shift slightly when re-tuned on fude polygons (per-farmer
fields will have higher peak NDVI than averaged H28 blocks).

## Scope

Cycle classification needs a **lookback window** — Point A of the *previous*
cycle must be inside the data, otherwise 春植え cannot be distinguished from
株出し for the earliest target cycles. 春植え/株出し is 12 mo, 夏植え is 18 mo,
plus we need the previous-cycle Point F → effective minimum lookback ≈ 30 mo
before the first target year.

| Pass | Sensor | Data window | Target classification window | Parcels | Status |
|---|---|---|---|---|---|
| Smoke | S2 | 2022-01 → 2024-12 | 2023–2024 | 5 H28 random | done |
| H28 N=5  | S2 | 2022-01 → 2024-12 | 2023–2024 | 5 H28 cane | done |
| H28 N=50 | S2 | 2022-01 → 2024-12 | 2023–2024 | 50 H28 cane (cluster) | done — 84% recovery |
| Fude PoC | S2 | 2022-01 → 2024-12 | 2023–2024 | 750 stratified fude (cell-balanced) | done — 86% recovery |
| Fude full | S2 | 2015-06 → 2026-04 | 2017+ | all fude land_type=200 (~13k) | next |
| Production | L5/L7/L8/L9+S2 | 2005-01 → 2026-04 | 2007-05+ (Sheikh 2009 baseline) | all upland | pending |

## Files

- `01_fetch_timeseries.py` — STAC NDVI per parcel
- `02_smooth_fit.py` — BISE + S-G + double-logistic fit
- `03_classify_cycle.py` — stages + cycle-type → GeoJSON
- `04_visualize.py` — per-parcel diagnostic plot of every pipeline stage
- `05_validate_visual.py` — S2 RGB basemap + parcel overlays for visual QA
- `data/build_h28_subsets.py` — reproducible H28 ground-truth subsets
- `data/build_fude_with_h28.py` — fude × H28 spatial-majority join
- `test_synthetic.py` — algorithm unit tests on synthetic NDVI
- `output/` — per-parcel CSV + final GeoJSON (gitignored)
- `logs/` — run logs (gitignored)
