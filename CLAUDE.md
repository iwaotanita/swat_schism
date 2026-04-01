# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a **pesticide runoff impact assessment model for Ishigaki Island (石垣島農薬流出影響評価モデル)** — a KAKENHI-funded research project. The goal is to quantify pesticide (Diuron, Ametryn, Fipronil) transport from agricultural fields (sugarcane, pineapple, tobacco) through watersheds into coastal/coral reef ecosystems, and assess ecotoxicological risk.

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
    convert_dem_xml_to_tif.py / convert_dem_v2.py  →  mosaic_dem.py
    Parses Japanese JPGIS XML format → GeoTIFF → mosaic + reproject to UTM Zone 51N (EPSG:32651)

[2] Watershed Delineation
    delineate_watersheds.py          — D8 flow direction, 3 major rivers (Miyara, Todoroki, Nagura)
    full_island_drainage_analysis.py — Complete sub-basin delineation (~200 outlets), direct runoff zones

[3] Crop Classification (Sentinel-2 via Planetary Computer STAC API)
    ishigaki_crop_classifier_cli.py      — STAC-based CLI classifier
    ishigaki_advanced_classifier_v3.py   — Adds Q4 phenology, GNDVI, Mango/Fruit Trees
    ishigaki_scientific_v4.py            — Final version using peer-reviewed thresholds

[4] SWAT+ Setup
    swat_plus/README_setup.md — Project initialization guide (QSWAT+ in QGIS)

[5] SCHISM Coupling  (not yet implemented in code)
```

## Crop Classification Logic

Spectral thresholds are based on **Ishihara et al. (2014)** — do not change without citing peer-reviewed literature:

| Crop | Key Index | Season | Threshold |
|------|-----------|--------|-----------|
| Sugarcane (summer-plant) | BSI | Q3 | > 0.15 |
| Sugarcane (spring-plant) | BSI | Q1 | > 0.20 |
| Pineapple | NDVI | Year-round | 0.3–0.6 (stable) |
| Paddy Rice | LSWI | Q2 (flooding) | > 0.40 |
| Fruit Trees/Mango | NDVI | Year-round | > 0.65, low seasonality |

## Pesticide Parameters

All parameter values are evidence-based (peer-reviewed only — no speculation):

| Pesticide | Koc (mL/g) | Half-life (days) | Source |
|-----------|-----------|------------------|--------|
| Diuron    | 480       | 90–180           | Sheikh et al. 2012 |
| Fipronil  | 700–1000  | 120–300          | Kodama et al. 2024 |
| Ametryn   | 300       | 60               | Onduka et al. 2022 |

See `pesticide_and_soil_parameters_evidence.csv` for full citations.

## Soil & Hydrology

Soil Hydrologic Groups for Ishigaki Island soils:
- **Kunigami Maaji** (赤土) — HSG-C: low Ksat (~4 mm/h), high erodibility
- **Shimajiri Maji** — HSG-B
- **Jaagaru** (灰色粘土) — HSG-D: very high runoff potential

Projection standard: **EPSG:32651** (UTM Zone 51N) throughout all spatial analysis.

## Key Data Files

- `swat_plus/landuse_mapping_table.csv` — TIMOKU→SWAT+ land use code mapping (Okinawa Prefecture)
- `pesticide_and_soil_parameters_evidence.csv` — Koc, half-life, cited sources
- `ishigaki_ground_truth.csv` — 258,975 field polygon records for crop classification validation
- `scientific_evidence_report.txt` — Full soil physics and pesticide parameter justification
- `modeling_framework_proposal.md` — Technical proposal for the 4-module integration framework
- `swat_plus/README_setup.md` — SWAT+ project setup guide

## Research Constraints

- All parameter values must be traceable to peer-reviewed literature or official Okinawa Prefecture guidance — never use assumed or AI-generated values
- Management calendars reference official Okinawa Prefecture crop guidance documents
- Spectral classification thresholds reference: Ishihara et al. (2014), Osawa et al. (2016), Che et al. (2024)
