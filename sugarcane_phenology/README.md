# Sugarcane phenology pipeline (Option A')

Per-parcel sugarcane phenology classifier for Ishigaki Island. Outputs per
cycle: **planting cycle type** (春植え / 夏植え / 株出し) plus **four BBCH
stages** (germination, tillering, elongation, maturity) with calendar dates.

## Algorithm

| Stage | Method | Source |
|---|---|---|
| Sensor | Sentinel-2 L2A (PoC); +Landsat-5/7/8/9 (production) | Microsoft Planetary Computer STAC |
| VI | NDVI = (B08 − B04) / (B08 + B04) | std. |
| Cloud mask | SCL bands 4,5,6,7 (clear) | ESA |
| Noise filter | BISE, 30-day sliding window | Joshi et al. 2024, *Remote Sens.* 16:4244 |
| Smoothing | Savitzky-Golay, window 31 d, order 2 | Castro Manrique et al. 2024 |
| Seasonal split | FFT low-frequency components + DoG | Joshi et al. 2024 |
| Curve fit | 6-parameter double-logistic per cycle | Yang et al. 2025, *Agriculture* 15:1578 |
| Stage extraction | Change-detection on derivatives — germ = A−25d, till = A+20d, elong = B, mat = E | Yang et al. 2025 |
| Cycle type — calendar | SOS month: Feb–Apr → 春植え/株出し; Aug–Sep → 夏植え | Okinawa Pref. crop guidance |
| Cycle type — imagery | Bare-soil gap τ = SOS_n − EOS_{n−1} ≥ 35 d → plant-cane else 株出し | Joshi 2024 (E_plant=45–50 d, E_ratoon=30 d) |
| Harvest verification | NDVI drop ≥ 0.31 between two scenes | Picoli et al. 2022, *ESSD* 14:2065 |

Originally proposed as R-heavy (`phenofit` + `dtwSat`); pivoted to pure-Python
(scipy) on Gentoo because R `sf` requires `sci-libs/gdal+proj+geos` emerge.
Algorithms and citations are unchanged. See `pipeline_choice_rationale.md`
for the full decision trail.

## Scope

Cycle classification needs a **lookback window** — Point A of the *previous*
cycle must be inside the data, otherwise 春植え cannot be distinguished from
株出し for the earliest target cycles. 春植え/株出し is 12 mo, 夏植え is 18 mo,
plus we need the previous-cycle Point F → effective minimum lookback ≈ 30 mo
before the first target year.

| Pass | Sensor | Data window | Target classification window | Parcels | Status |
|---|---|---|---|---|---|
| Smoke | S2 | 2022-01 → 2024-12 | 2023–2024 (2022 is lookback) | 5 | running |
| PoC | S2 | 2015-06 → 2026-04 | 2017+ (2015–2016 is lookback) | all `land_type==200` (~13k) | pending |
| Production | L5/L7/L8/L9+S2 | 2005-01 → 2026-04 | 2007-05+ (Sheikh 2009 survey baseline) | all upland | pending |

## Why not the v4 classifier

`ishigaki_scientific_v4.py` uses single-quarter snapshots and BSI/NDVI
thresholds attributed to mis-cited refs (see `memory/project_fabricated_crop_refs.md`).
On the 14,789 parcels it currently labels only 4 as sugarcane — implausible
for an island with ~3,000 ha of cane. This pipeline supersedes it with a
proper time-series approach.

## Run order

```
01_fetch_timeseries.py  → output/ndvi_timeseries/{polygon_uu}.csv
02_smooth_fit.py        → output/fits/{polygon_uu}.json
03_classify_cycle.py    → output/cycles_v1.{csv,geojson}
test_synthetic.py       → standalone algorithm tests (synthetic NDVI traces)
```

## Smoke-test results (2026-05-01)

5 random upland parcels, S2-only 2022-01 → 2024-12:

| Parcel | NDVI obs | Cycles | Classification |
|---|---|---|---|
| 1741e236 | 24 (after QA+BISE) | 2 | 春植え_or_株出し-unresolved + non-sugarcane |
| 4d9ad0ef | 17 | 1 | non-sugarcane (low amplitude — likely fruit trees) |
| 532ef022 | 24 | 2 | off-calendar + non-sugarcane |
| 6356c9be | 16 | 1 | non-sugarcane |
| f6cb965f | 29 | 2 | off-calendar + 株出し (cycle len 348d, τ_bare 21d) |

**Findings:**
- Pipeline runs end-to-end. One clean 株出し classification with all stage dates.
- S2 observation density too low (16–32 obs / 3 yr after QA, vs ~50/yr nominal).
  Drivers: aggressive cloud filter + per-tile-not-merged STAC reads.
- Synthetic unit tests (`test_synthetic.py`) all pass: ta/tb recovered to 0.0 d
  on clean curves, BISE catches 8/8 cloud spikes, two-cycle decomposition works.
- Tuned thresholds on real data:
  - cycle decomposition: `prominence=0.20`, `min_cycle_days=270`
  - sugarcane plausibility: `vmax≥0.45`, `amplitude≥0.25`, `length≥240d`
  - 株出し vs plant-cane: `τ_bare<35d` → ratoon

**Before scaling to PoC:**
- Merge multi-tile S2 reads per date in `01_fetch_timeseries.py` (3–4× speedup,
  currently ~70 min for 5 parcels × 3 yr).
- All thresholds in this section are tentative and will need re-tuning once
  any field-validated ground-truth set exists for Ishigaki cycle types.

## Files

- `01_fetch_timeseries.py` — STAC NDVI per parcel
- `02_smooth_fit.py` — BISE + S-G + double-logistic fit
- `03_classify_cycle.py` — stages + cycle-type → GeoJSON
- `lib/` — shared utilities (BISE, double-logistic, change detection)
- `output/` — per-parcel CSV + final GeoJSON
- `logs/` — run logs
