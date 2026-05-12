# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a **pesticide runoff impact assessment model for Ishigaki Island (石垣島農薬流出影響評価モデル)** — a KAKENHI-funded research project. The goal is to quantify transport of the **11 target pesticides simultaneously measured by Onduka et al. (2022) and Kodama et al. (2024)** from agricultural fields (sugarcane, pineapple, tobacco) through watersheds into coastal/coral reef ecosystems, and assess ecotoxicological risk.

Target pesticides (see `pesticide_and_soil_parameters_evidence.csv` for full parameter list and citations):
- **Herbicides (4):** 2,4-D, Bromacil, Diuron, Metribuzin
- **Insecticides (7):** Dichlorvos (DDVP), Diazinon, Methidathion (DMTP), Fipronil, Fenobucarb (BPMC), Fenitrothion (MEP), Malathion

Risk-ranking priority for exposure experiments (based on Onduka 2022 SSD + RCR analysis): **Fipronil (RCR=20) > Diuron (9.0) > Diazinon (5.4)** → Tier-A. Metribuzin added as Tier-B PSII-inhibitor partner to Diuron. Remaining 7 compounds: monitoring only.

The modeling framework integrates:
1. **陸域流出モデル** (SWAT+) — daily continuous runoff from agricultural fields
2. **海洋流動モデル** (SCHISM) — coastal hydrodynamics and transport
3. **農薬運命・移行モデル** — fate and transport of pesticides
4. **生態リスク評価** — RQ, TU, TKTD models for coral/seagrass impacts

## Running the Scripts

There is no build system. Scripts are standalone Python 3 files run directly:

```bash
python convert_dem_v2.py
python mosaic_dem.py
python full_island_drainage_analysis.py
python ishigaki_scientific_v4.py --help
```

Key dependencies (not in a requirements.txt — install manually):
- Geospatial: `geopandas`, `rasterio`, `rioxarray`, `shapely`, `pysheds`
- Satellite: `pystac_client`, `stackstac`, `xarray`, `planetary_computer`
- Analysis: `pandas`, `numpy`, `rasterstats`

## Workflow Stages

```
[1] DEM Processing
    convert_dem_v3.py  →  mosaic_dem.py
    Parses Japanese JPGIS XML → GeoTIFF → mosaic + reproject to UTM 51N (EPSG:32651)
    v3 fixes a v2 bug: <gml:startPoint> was ignored, shifting coastal panels
    by up to 285 m. Always use v3; v2 output is wrong.

[2] Watershed Delineation
    watersheds_wbt.py  →  preview_watersheds.py
    WhiteboxTools D8 pipeline: breach → flow acc → extract streams (acc>400)
    → stream-mouth clustering + pond pour points → Watershed → hillslope-gap
    fill. Outputs catchments / streams / outlets / ponds GeoJSON + preview PNG
    into swat_plus/data/watersheds/.
    delineate_watersheds.py + full_island_drainage_analysis.py are earlier
    pysheds attempts, kept for reference only — their output is wrong.

[3] Crop Classification (Sentinel-2 via Planetary Computer STAC API)
    ishigaki_crop_classifier_cli.py      — STAC-based CLI classifier
    ishigaki_advanced_classifier_v3.py   — Adds Q4 phenology, GNDVI, Mango/Fruit Trees
    ishigaki_scientific_v4.py            — Final version using peer-reviewed thresholds

[4] SWAT+ Setup
    swat_plus/README_setup.md — Project initialization guide (QSWAT+ in QGIS)

[5] SCHISM Coupling  (not yet implemented in code)
```

## Land-use polygon datasets — what to use when

Two different polygon datasets are available; they answer different questions
and have very different per-polygon semantics:

**MAFF 筆ポリゴン (fude polygons, 2018 / 2025)** —
`swat_plus/data/landuse/ishigaki_fude_2025.shp`. Cadastral-style: one polygon
≈ one farmer-managed field. 14,789 Ishigaki polygons. Attributes: `polygon_uu`
(unique id), `land_type` (200 = 畑/upland, 100 = 田/paddy). **No crop label.**

**Okinawa Pref. 土地利用現況図 (H28, 2016)** —
`swat_plus/data/physical_base/landuse/④土地利用現況図/GISデータ（土地利用現況図）/`.
Land-use status map: one polygon = one *contiguous* land-use block. Adjacent
fields with the same crop are merged into a single polygon. 13,471 polygons
on Ishigaki + Yonaguni; H28 (2016) for 石垣・与那国 and H14 (2002) for 八重山
are both present. Attributes include `TIMOKU` (35 land-use classes,
e.g. サトウキビ畑, パイナップル畑, 普通畑, 田, 野草地). **No per-field
boundary** — a single H28 polygon may span 5–10 farmer fields.

**Use `fude` for the per-field analysis unit.** Use H28 only for the
`TIMOKU` crop label. Standard recipe: spatial-majority join — for each fude
polygon, compute the area-weighted majority H28 TIMOKU and attach it as a
column. This gives one (polygon_uu, crop_label) row per farmer field.

The earlier phenology validation (sugarcane_phenology N=50, 2026-05-07)
analysed H28 cane *blocks* directly. That averages NDVI across multiple
real fields and produces flat, ambiguous parcel-mean curves on mixed-content
H28 polygons. The fude+H28 majority-join approach replaces it.

## Crop Classification Logic

### Single-image spectral thresholds (deprecated, kept for reference)

Spectral thresholds are based on **Ishihara et al. (2014)** — do not change without citing peer-reviewed literature:

| Crop | Key Index | Season | Threshold |
|------|-----------|--------|-----------|
| Sugarcane (summer-plant) | BSI | Q3 | > 0.15 |
| Sugarcane (spring-plant) | BSI | Q1 | > 0.20 |
| Pineapple | NDVI | Year-round | 0.3–0.6 (stable) |
| Paddy Rice | LSWI | Q2 (flooding) | > 0.40 |
| Fruit Trees/Mango | NDVI | Year-round | > 0.65, low seasonality |

These thresholds are used in `ishigaki_scientific_v4.py` and earlier classifiers. **Both v4 and the older `ishigaki_detailed_crops_2024.py` recover < 5 sugarcane parcels on the full island** — they should not be used for production. The phenology-time-series classifier below replaces them.

### Phenology-time-series classifier (production, `sugarcane_phenology/`)

The per-parcel NDVI time series (Sentinel-2 2017– plus Landsat-5/7/8/9 back-extension to 2005) is BISE-filtered + Savitzky-Golay smoothed, then decomposed into growth cycles using a Yang 2025 6-parameter double-logistic fit (`02_smooth_fit.py`). Each cycle is then classified by `03_classify_cycle.py` into a sugarcane sub-type (春植え / 夏植え / 株出し) or a non-sugarcane bucket. The cycle output is flattened to a (parcel × year) crop-state table by `08_flatten_to_yearstate.py`.

**Calibrated thresholds (Ishigaki, v3, 2026-05-12):**

Cycle-level **Rule 0** — minimum signal needed to even consider a cycle as cane:

| metric | threshold | source |
|---|---|---|
| `cycle_length_days` | ≥ 240 | crop calendar (12-mo minimum) |
| `amplitude` | ≥ 0.20 | H28 N=50 q10 calibration (Kunigami-Maaji soil depresses NDVI) |
| `vmax_obs` | ≥ 0.40 | H28 N=50 q25 calibration |

A cycle that passes Rule 0 then gets a sub-type from a Yang Point A month + τ_bare disambiguator (春植え Mar–Jul / 夏植え Aug–Oct / 株出し short τ_bare).

Parcel-level **Rule 0b** (added v3, 2026-05-12 — the per-cycle test cannot tell pasture from cane on a single cycle, but the 20-yr parcel pattern can):

| flag | criterion | catches | acts |
|---|---|---:|---|
| `pasture-like` | mean of min(vmin_a, vmin_b) over all parcel cycles > 0.32 | 948 / 7,855 parcels | flip all cane cycles on the parcel to `non-sugarcane` |
| `pineapple-like` | median cycle_length > 700 d AND parcel has ≤ 5 cycles in 20-yr window | 695 / 7,855 parcels | same |

The reasoning: real cane is harvested every 12–22 mo and exposes bare soil ridges between crops, so its 20-yr mean valley NDVI is ~0.25 and it has 8–15 cycles. Perennial grass cover never goes bare (mean valley NDVI ~0.37). Pineapple is a 2–3 yr crop with few replants. Rule 0b is enforced at the parcel level *because individual cane cycles legitimately span 0.30–0.65 amplitude and 0.20–0.50 valley NDVI* — a per-cycle vmin cap (tried in an earlier v2, rolled back) cost 30+ pp of cane recall.

**H28 confusion (v3, 2026-05-12, all 9,886 upland fude; n in table = fude where H28-majority TIMOKU equals the listed class):**

| H28 ground-truth class (n) | this study % cane | gap vs H28 |
|---|---:|---|
| sugarcane (5,070) | 58 % | **42 % under-call** (largest absolute gap, 2,129 parcels) — likely a mix of (a) real loss-of-crop since 2016 H28 epoch and (b) classifier no-cycle-fit on noisy fude |
| pasture/grass (2,561) | 47 % | **47 % over-call** (1,204 parcels) — second-largest absolute gap. Pasture parcels with renovation / mowing cycles produce cane-like NDVI patterns; Rule 0b only cleared ~300 of these |
| pineapple (494) | 29 % | 18 pp better than v1 |
| wild grass (502) | 28 % | 19 pp better than v1 |
| broadleaf forest (168) | 18 % | 26 pp better than v1 |

**The two most severe gaps are H28-sugarcane under-call (2,129 parcels) and H28-pasture over-call (1,204 parcels)**. The pasture over-call is the more concerning of the two for downstream pesticide modeling because pasture has a very different pesticide regime (minimal vs Diuron-heavy cane), so a 1,204-parcel over-application would significantly bias runoff predictions. The H28-sugarcane under-call is partly land-conversion (H28 was 2016, our window extends to 2026) and would need municipality cane-application records to disambiguate from classifier error.

Tuning knobs for further work:
- `PARCEL_PASTURE_MIN_VMIN_THRESH` — currently 0.32. Lower → more pasture caught, more cane recall lost.
- `PARCEL_PINEAPPLE_*` — currently 700 d / ≤ 5 cycles. Tighten by raising the cycle-count cap.
- Possible third gate: "≥ 30 % of cycles must have vmin < 0.25" — would require some genuine bare-soil events per parcel, not just the average. Not yet tried.

## Pesticide Parameters

All parameter values are evidence-based (peer-reviewed only — no speculation). Generic Koc / DT50 values cited from PPDB (Lewis et al. 2016) are placeholders that must be **refined with Ishigaki-soil-specific OECD 106 sorption + OECD 307 degradation measurements** before publication (see `study_design/protocols/01_lab_OECD106_soil_sorption.md` and `02_lab_OECD307_soil_degradation.md`).

### Tier-A (for exposure experiments)
| Pesticide | Class | Koc (mL/g) | Soil DT50 (days) | Primary sources |
|-----------|-------|-----------:|-----------------:|-----------------|
| Fipronil  | Insecticide (phenylpyrazole) | 700–1000 | 120–300 | Onduka 2022; Kodama 2024; Gunasekara 2007 |
| Diuron    | Herbicide (phenylurea, PSII) | 480      | 90–180  | Sheikh 2012; Onduka 2022 |

### Tier-B (added for exposure experiments)
| Pesticide  | Class | Koc (mL/g) | Soil DT50 (days) | Primary sources |
|------------|-------|-----------:|-----------------:|-----------------|
| Metribuzin | Herbicide (triazinone, PSII) | TBD (PPDB) | TBD (PPDB) | Lewis 2016; refine in Protocols 01–02 |
| Diazinon   | Insecticide (OP) | TBD (PPDB) | TBD (PPDB) | Lewis 2016; refine in Protocols 01–02 |

### Monitoring-only
| Pesticide  | Class | Koc (mL/g) | Soil DT50 (days) | Primary sources |
|------------|-------|-----------:|-----------------:|-----------------|
| 2,4-D       | Herbicide (phenoxy)     | TBD (PPDB) | TBD (PPDB) | Lewis 2016 |
| Bromacil    | Herbicide (uracil)      | TBD (PPDB) | TBD (PPDB) | Lewis 2016 |
| DDVP        | Insecticide (OP)        | TBD (PPDB) | TBD (PPDB) | Lewis 2016 |
| DMTP (Methidathion) | Insecticide (OP) | TBD (PPDB) | TBD (PPDB) | Lewis 2016 |
| BPMC (Fenobucarb)   | Insecticide (carbamate) | TBD (PPDB) | TBD (PPDB) | Lewis 2016 |
| MEP (Fenitrothion)  | Insecticide (OP) | TBD (PPDB) | TBD (PPDB) | Lewis 2016 |
| Malathion           | Insecticide (OP) | TBD (PPDB) | TBD (PPDB) | Lewis 2016 |

Max observed coastal concentrations (Onduka 2022 / Kodama 2024) and PNECs (from Onduka 2022 SSD): see `pesticide_and_soil_parameters_evidence.csv`.

Note: **Ametryn is not in the target list** — the earlier project draft incorrectly listed it. It was not measured in Onduka 2022 or Kodama 2024 and has been removed.

## Soil & Hydrology

Soil Hydrologic Groups for Ishigaki Island soils, verified 2026-04-21 against the MLIT 土地分類基本調査 土壌図 in `3土地分類基本調査図.zip` (municipal code 207, 221 km² classified):

| Local name | MLIT 土壌群 | % Ishigaki | HSG | Notes |
|---|---|---:|---|---|
| **Kunigami Maaji cluster** | 赤、黄色土 + 黄色土 + 赤色土 | 72 % | C | Acidic, kaolinitic; Ksat ~4 mm/h; high erodibility |
| **Shimajiri Maji** | 暗赤色土 | 18 % | B | Calcareous, on 琉球石灰岩; moderate infiltration |
| **Lowland alluvial** | グライ土 + 褐色低地土 | 6 % | D (locally) | River valleys (Miyara / Nagura / Todoroki); paddy + vegetables |

**Jaagaru (ジャーガル / 灰色台地土) is NOT an Ishigaki soil** — the MLIT 土壌図 returns zero polygons on the island. Jaagaru is a main-island Okinawa soil derived from 島尻層群 mudstone; Ishigaki's geology lacks that substrate. Earlier drafts listed Jaagaru as one of three Ishigaki soils in error; removed 2026-04-21. Use "lowland alluvial" instead for the high-runoff river-valley soils.

Projection standard: **EPSG:32651** (UTM Zone 51N) throughout all spatial analysis.

## Key Data Files

- `swat_plus/landuse_mapping_table.csv` — TIMOKU→SWAT+ land use code mapping (Okinawa Prefecture)
- `pesticide_and_soil_parameters_evidence.csv` — Koc, half-life, max observed concentration, PNEC per compound with citations
- `ishigaki_ground_truth.csv` — 258,975 field polygon records for crop classification validation
- `scientific_evidence_report.txt` — Full soil physics and pesticide parameter justification
- `modeling_framework_proposal.md` — Technical proposal for the 4-module integration framework
- `swat_plus/README_setup.md` — SWAT+ project setup guide
- `study_design/memo.md` — Full research design memo (SWAT+ / SCHISM / TKTD) covering labs, field campaigns and risk framework
- `study_design/references.md` — Reference list (~80 citations with DOIs)
- `study_design/protocols/` — 10 step-by-step lab and field protocols

## Research Constraints

- All parameter values must be traceable to peer-reviewed literature or official Okinawa Prefecture guidance — never use assumed or AI-generated values
- Management calendars reference official Okinawa Prefecture crop guidance documents
- Spectral classification thresholds reference: Ishihara et al. (2014), Osawa et al. (2016), Che et al. (2024)
