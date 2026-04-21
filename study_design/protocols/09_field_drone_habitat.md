---
title: Protocol 09 — Drone + AI habitat mapping at spring low tide
protocol_id: F5
linked_model_param: habitat polygons for species-specific risk mapping
---

# Objective
Produce high-resolution (≤ 10 cm) maps of seagrass species cover and coral cover/morphology class around Ishigaki Island, suitable for overlay on SCHISM risk surfaces.

# Rationale
Satellite imagery (Sentinel-2 10 m) cannot distinguish *Thalassia* vs *Enhalus* seagrass, nor branching vs massive coral morphology — yet these differ by 10× in pesticide uptake (lipid, surface area) and sensitivity. Drone surveys at spring low tide, when intertidal habitat is exposed or under < 30 cm water, fill this gap cost-effectively.

# Equipment
- **DJI Mavic 3 Multispectral** (RGB 20 MP + 4 × 5 MP multispectral at 560, 650, 730, 860 nm + sunlight sensor) — recommended.
- Alternative: DJI Phantom 4 Multispectral (older but similar bands).
- Controller, 4 × batteries (≈ 80 min total flight), 128 GB microSD × 2.
- Ground Control Points (GCPs): 10 black-and-white checkerboard targets + RTK GPS (rental) for cm-accurate georeferencing — or use drone-integrated RTK.
- Calibration reflectance panel (provided with Mavic 3M) for radiometric correction.
- Hand-held quadrat (0.5 × 0.5 m) + species guide for ground truth.
- GoPro + snorkel for underwater validation transects.

# Flight planning
- Flight software: **DJI Terra** or **Litchi** for Mavic 3M.
- **Altitude**: 80 m AGL (GSD ≈ 2 cm, multispectral ≈ 4 cm).
- **Overlap**: 75 % forward / 65 % side.
- **Speed**: 5 m s⁻¹.
- **Time**: ≤ 2 h either side of spring low tide; sun angle > 40° above horizon; cloud cover < 30 %; wind < 8 m s⁻¹.
- **Line azimuth**: perpendicular to reef crest (minimise glint).
- Pre-flight: compass calibration; battery check; home-point set; permission logged with Ishigaki Control Tower (airport proximity).

# Permits & safety
- **Japan UAS registration**: confirm DIPS registration current.
- **Flight permission**: Okinawa District Transport Bureau — category-2 or -3 flight depending on distance from persons/structures.
- Ishigaki Airport proximity: file NOTAM if within 9 km.
- Sekisei Lagoon Marine Park: MOE notification.
- Coral reef: avoid low overflight (< 30 m AGL) during mass coral spawning events (June full moon + 5–10 days).

# Survey sites
Cover the same 8 sites as passive sampler + hydrodynamic stations:
1. Miyara river-mouth intertidal / subtidal
2. Todoroki river-mouth fringing reef
3. Nagura Bay mangrove-fringed inner reef
4. Shiraho reef-flat + lagoon
5. Kabira Bay seagrass meadow
6. Ibaruma reef flat
7. Offshore reference reef
8. Shiraho small-stream mouth nearshore

Plus spatial infills between as funding permits.

Each site: 500 × 500 m survey area ≈ 30 min flight with 2–3 battery swaps.

# Ground truthing (snorkel/wade)
At each site: ≥ 20 quadrats (0.5 × 0.5 m) covering the cover classes expected:
- Seagrass species 1 (*Thalassia*)
- Seagrass species 2 (*Enhalus*)
- Seagrass species 3 (*Cymodocea*, *Halodule* if present)
- Live coral (branching)
- Live coral (massive)
- Rubble / dead coral
- Sand
- Algal turf
- Macroalgae

Photo each quadrat with a GPS-tagged camera; ID species; note % cover.

# Image processing

## Photogrammetry
- **Agisoft Metashape** or **Pix4Dfields**: stitch images → orthomosaic + DSM.
- Radiometric correction using Mavic 3M sunlight sensor.
- GCP-based georeferencing → ±5 cm horizontal accuracy.

## Classification
Two-stage:
1. **Water-column correction** (Lyzenga 1978 depth-invariant transformation) on subtidal bands.
2. **Supervised segmentation** — random forest or U-Net CNN on: RGB + 4 MS + NDVI + water-column index.
  - Training: 80 % of quadrats; test: 20 %.
  - Baseline: ReefCloud platform (Gonzalez-Rivero et al. 2020) for coral; custom U-Net for seagrass species (transfer-learn from Kaggle seagrass models).

## Accuracy targets
- Overall accuracy ≥ 85 %.
- Per-class F1 ≥ 0.75 (seagrass species), ≥ 0.85 (broad habitats).
- Confusion matrix reported.

# Output
- Per-site raster habitat class map (GeoTIFF, 10 cm resolution, EPSG:32651).
- Vector habitat polygons (GeoPackage).
- Accompanying `habitat_mapping_report.md` with accuracy, method, caveats.

# Schedule

| Survey | Window | Piggyback |
|---|---|---|
| Site 1–4 | Trip A (July 2026 spring low pre-dawn; plan for 15–17 July new moon) | With mooring install |
| Site 5–8 | Trip B (Jan 2027 spring low afternoon, 16–18 Jan full moon) | With mooring retrieval |
| Repeat subset | Trip C (March equinox spring tide) | After 1 year to track changes |

# Key references
- Duffy et al. 2018 *ECSS* 200: 169 — drone intertidal seagrass.
- Gonzalez-Rivero et al. 2020 *Remote Sensing* 12: 489 — ReefCloud/CoralNet AI.
- Lyzenga 1978 *App Optics* 17: 379 — water-column depth-invariant transformation.
- Poursanidis et al. 2019 — satellite habitat mapping approaches.
- MLIT Japan (2024). Unmanned Aircraft Operations Guidelines (無人航空機の飛行に係るガイドライン).
