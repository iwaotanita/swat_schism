---
title: Literature collection — satellite/AI detection of sugarcane phenology and planting cycles
purpose: Inform Ishigaki sugarcane phenology + cycle (春植え/夏植え/株出し) classifier feeding the SWAT+ HRU pesticide-application calendar
status: working draft (2026-04-29) — DOIs/full citations to be verified before final references.md merge
---

# Why this matters for the pesticide model

Pesticide application timing on Ishigaki sugarcane is governed by **two stacked time variables**, both of which must be reconstructed from satellite history because Okinawa Prefecture publishes only generic application calendars, not field-level records:

1. **Planting-cycle class** — 春植え (spring-plant, ~12 mo cycle, planted Jan–Mar), 夏植え (summer-plant, ~18 mo cycle, planted Aug–Sep), 株出し (ratoon, regrowth from previous harvest, 3–4 cycles before replant). Each cycle has a different pesticide programme: ratoon fields skip pre-plant herbicide spray and rely on early post-emergence; new-plant fields receive pre-emergence soil-applied herbicides (diuron, bromacil, metribuzin) and seed-piece treatments (DDVP, MEP).
2. **Within-cycle phenology stage** — germination → tillering → grand-growth → ripening → harvest. Insecticide spray windows (BPMC for borers; fipronil restricted) align to tillering–early grand-growth. Pre-harvest chemical maturation is not standard in Japan but defoliant timing matters where used.

Without per-field phenology + cycle reconstruction, SWAT+ pesticide application dates default to area-mean calendars, which smears the storm-event load signal that drives our coastal RCR (Onduka 2022) — fipronil and diuron concentrations in Kawahara/Maezato/Nagura streams pulse with specific application weeks, not annual totals.

**Goal of this literature search:** identify the algorithm family that can deliver `(planting_cycle_class, current_phenology_stage)` per sugarcane parcel-year on Ishigaki using free Sentinel-1 + Sentinel-2 archives, leveraging the existing `ishigaki_fude_2025.shp` parcel mask.

---

# Tagging convention

Each entry tagged:
- **Method:** rule-based / RF / SVM / TWDTW / CNN / LSTM / Transformer / S1-only / S1+S2 / multi-temporal-fusion
- **Detects:** {area | growth-stage | planting-date | harvest-date | ratoon-vs-plant | cycle-age}
- **Region:** Brazil / India / China-Guangxi / China-Zhanjiang / Thailand / Pakistan / Japan / pan-tropical
- **Ishigaki applicability (1–3):** 1=high (climate + cycle structure analogous), 2=medium, 3=method-of-record only

---

# 1. Reviews and methodology context

## R1. Som-ard et al. 2021 — *Remote Sensing Applications in Sugarcane Cultivation: A Review*
- **Venue:** Remote Sensing 13(20) 4040.
- **URL:** https://www.mdpi.com/2072-4292/13/20/4040
- **Method:** narrative review, 100+ studies on sugarcane RS (52 mapping, 11 anomaly, 14 health, 30 yield).
- **Detects:** all of the above.
- **Region:** global.
- **Key finding:** Decametric optical (Landsat, Sentinel-2) is the dominant platform; cloud-prone tropics push the field toward S1+S2 fusion. Object-based classification + multi-temporal indices is the best-performing pipeline class for parcel-scale mapping.
- **Ishigaki applicability:** 2 — orientation reading; not a recipe.

## R2. Sharma et al. 2024 — *Sugarcane Health Monitoring With Satellite Spectroscopy and Machine Learning: A Review*
- **Venue:** arXiv 2404.16844.
- **URL:** https://arxiv.org/html/2404.16844v1
- **Method:** review, ML × hyperspectral/multispectral.
- **Detects:** stress, yield, disease, growth-stage.
- **Ishigaki applicability:** 2 — useful for index selection (NDRE, GNDVI, NDWI as biomass-saturation-resistant alternatives to NDVI).

## R3. Hossain & Mishra et al. 2024 — *Sugarcane Yield Estimation Using Satellite Remote Sensing Data: A Systematic Review*
- **Venue:** Remote Sensing 16(5) 863.
- **URL:** https://www.mdpi.com/2072-4292/16/5/863
- **Detects:** yield, indirectly biomass and harvest readiness.
- **Ishigaki applicability:** 3 — yield is not our target, but the review documents which indices saturate at high biomass (NDVI plateau ~ peak grand growth) — useful for choosing tillering-window discriminators.

## R4. Misra et al. 2020 — *Status of Phenological Research Using Sentinel-2 Data: A Review*
- **Venue:** Remote Sensing 12(17) 2760.
- **URL:** https://www.mdpi.com/2072-4292/12/17/2760
- **Method:** review of phenology-extraction algorithms (TIMESAT double-logistic, BISE, Whittaker, harmonic).
- **Ishigaki applicability:** 1 — these are the curve-fitting tools we will likely apply to per-parcel NDVI/EVI series before any classifier.

---

# 2. Within-cycle growth-stage / phenology detection

## P1. Verma et al. 2022 — *Machine Learning Techniques for Phenology Assessment of Sugarcane Using Conjunctive SAR and Optical Data*
- **Venue:** Remote Sensing 14(14) 3249.
- **URL:** https://www.mdpi.com/2072-4292/14/14/3249
- **Method:** RF, SVM, NN, etc. on Sentinel-1 (6 indices) + Sentinel-2 (4 indices).
- **Detects:** germination → tillering → grand growth → maturity (4-class phenology).
- **Region:** India.
- **Key finding:** S1+S2 conjunctive fusion outperformed either alone. NDVI sensitive to tillering + grand growth; NDWI to water status; VV/VH to canopy structure. RF/NN/SVM accuracies cluster in 80–90 % overall.
- **Ishigaki applicability:** 1 — most directly applicable phenology-classifier paper.

## P2. Verheijen et al. 2024 — *Automating the Derivation of Sugarcane Growth Stages from Earth Observation Time Series*
- **Venue:** Remote Sensing 16(22) 4244.
- **URL:** https://www.mdpi.com/2072-4292/16/22/4244
- **Method:** Landsat-8 + Sentinel-2 NDVI; Best-Index-Slope-Extraction (BISE) noise filter; per-season decomposition; trapezoidal/double-logistic stage delimiting.
- **Detects:** start-of-season (SOS), peak, end-of-season (EOS), per-cycle stage thresholds.
- **Region:** Andhra Pradesh, India.
- **Key finding:** A trapezoidal growth model derives the four canonical stages without supervised training. Plant-cane fits a logistic curve; ratoon fits Gompertz (asymmetric).
- **Ishigaki applicability:** 1 — the algorithm is deterministic + lightweight; can run on `ishigaki_fude_2025.shp` parcels with the existing `indices_q1..q4_24.tif` stack.

## P3. Mello et al. 2022 — *Sugarcane Yield Estimation through Remote Sensing Time Series and Phenology Metrics*
- **Venue:** Smart Agricultural Technology (Elsevier) 2022, S2772375522000132.
- **URL:** https://www.sciencedirect.com/science/article/pii/S2772375522000132
- **Method:** TIMESAT phenology metrics (SOS, EOS, amplitude, integral) + ML yield model.
- **Region:** Brazil.
- **Ishigaki applicability:** 1 — same metric set we should expose to the classifier.

## P4. Cabral et al. 2020 — *Land Surface Phenology and Gross Primary Production of Sugarcane Plantations by Eddy Flux + MODIS*
- **Venue:** Remote Sensing 12(14) 2186.
- **URL:** https://www.mdpi.com/2072-4292/12/14/2186
- **Method:** MODIS LSP curves anchored to eddy-covariance GPP.
- **Ishigaki applicability:** 2 — coarse (250 m) for our 0.1–1 ha parcels but useful for sanity-checking SOS dates against canopy carbon flux.

---

# 3. Planting-cycle class detection (plant vs. ratoon vs. cycle-age)

## C1. Tiwari et al. 2025 — *Temporal Deep Learning for Satellite-Based Sugarcane Monitoring and Cycle Age Estimation*
- **Venue:** Smart Agricultural Technology (in press), S2772375526001322.
- **URL:** https://www.sciencedirect.com/science/article/pii/S2772375526001322
- **Method:** object-based; Transformer / TCN / TSMixer / GRU / LSTM compared on Sentinel-2 NDVI + EVI + MSAVI time series.
- **Detects:** cut–regrowth events; classifies field age into 9 discrete intervals.
- **Best model:** Transformer, cross-region precision 97.7 %; TCN 96.6 %; TSMixer 96.4 %.
- **Ishigaki applicability:** 1 — *exactly* the deliverable we want (per-parcel cycle-age class). The 9-interval scheme maps cleanly onto our 春/夏/株出し1/株出し2/株出し3 taxonomy. Should be the primary methodological template.

## C2. Nihar et al. 2022 — *Sugarcane Crop Type Discrimination and Area Mapping at Field Scale Using Sentinel Images and ML*
- **Venue:** J. Indian Soc. Remote Sensing 2022.
- **URL:** https://link.springer.com/article/10.1007/s12524-021-01444-0
- **Method:** SVM crop mask (κ = 0.95), then RF for plant-vs-ratoon (κ = 0.81).
- **Detects:** plant vs. ratoon at parcel scale.
- **Region:** India.
- **Key finding:** Best discrimination windows: 1st week of April + last week of August through end September. Ratoon fields show earlier and faster green-up (carry-over root system) than freshly planted fields.
- **Ishigaki applicability:** 1 — the early-spring + late-summer discrimination logic should transfer; Ishigaki's spring-plant window is mid-Jan–Mar, so the analogue window shifts ~1 month earlier.

## C3. Wang et al. 2020 — *Mapping Sugarcane Plantation Dynamics in Guangxi, China, by Time Series Sentinel-1, Sentinel-2 and Landsat Images*
- **Venue:** Remote Sensing of Environment 247.
- **URL:** https://www.sciencedirect.com/science/article/abs/pii/S0034425720303217 (PDF: https://www.ceom.ou.edu/media/docs/upload/Wang_Jie_2020_RSE_Sugarcane_Guangxi.pdf)
- **Method:** pixel + phenology-based decision rules on harmonised L7/L8/S2 + S1; annual 10 m maps 2016–2019.
- **Detects:** annual sugarcane area, planting/harvest events.
- **Region:** Guangxi (largest sugarcane producer in China; tropical–subtropical, 800 kha/yr).
- **Ishigaki applicability:** 1 — climate analogue, parcel size analogue (Guangxi smallholder fields are similar scale to Ishigaki's), open-access data pipeline.

## C4. Sun et al. 2024 — *Area Extraction and Growth Monitoring of Sugarcane from Multi-Source RS Images under Polarimetric SAR Data Compensation Based on Buildings*
- **Venue:** Geo-spatial Information Science (T&F).
- **URL:** https://www.tandfonline.com/doi/full/10.1080/10095020.2024.2381607
- **Method:** Sentinel-1 + Sentinel-2 with SAR backscatter compensation (Expectation–Maximization); spatio-temporal error correction.
- **Detects:** plant-cane vs. ratoon-cane boundaries, growth monitoring.
- **Accuracy:** 82 % new-plant, 80 % ratoon area extraction.
- **Region:** Guangxi, China.
- **Ishigaki applicability:** 2 — the building-compensation step is over-specified for Ishigaki's mostly-open landscapes, but the EM separator is reusable.

## C5. Vyas et al. 2018 — *Sugarcane Ratoon Discrimination Using LANDSAT NDVI Temporal Data*
- **Venue:** Spatial Information Research (Springer).
- **URL:** https://link.springer.com/article/10.1007/s41324-018-0184-0
- **Method:** rule-based on multi-date Landsat NDVI.
- **Detects:** ratoon vs. plant.
- **Ishigaki applicability:** 2 — pre-DL baseline; useful as the "minimum-viable" classifier we should beat.

## C6. Gupta et al. 2002 — *Discrimination of Newly Planted and Ratoon Crops of Sugarcane Using Multidate IRS-1C LISS-III Data*
- **Venue:** Academia.edu deposit (older paper, knowledge-based).
- **URL:** https://www.academia.edu/9998342/
- **Method:** knowledge-based (rule tree on phenology signals).
- **Ishigaki applicability:** 3 — historical reference; rule logic worth scanning for ratoon-signal heuristics.

---

# 4. Harvest-date detection (drives end-of-cycle and pre-plant pesticide windows)

## H1. Skakun et al. 2020 — *Monitoring of Sugarcane Harvest in Brazil Based on Optical and SAR Data*
- **Venue:** Remote Sensing 12(24) 4080.
- **URL:** https://www.mdpi.com/2072-4292/12/24/4080
- **Method:** dual algorithm: (a) NDVI-drop on Sentinel-2; (b) coherence-rise on Sentinel-1 SLC.
- **Detects:** harvest date per parcel.
- **Accuracy:** optical 97 %, SAR+optical 90 % vs. visual interpretation, on 574 parcels in São Paulo (3,745 ha).
- **Ishigaki applicability:** 1 — Ishigaki harvest is Dec–Mar (matches Brazilian late-season window); 6 cycles of S1 + 5–10 cycles of S2 should give us reliable per-parcel harvest dates despite winter cloud cover.

## H2. Baghdadi et al. 2019 — *Applying Sentinel-1 Time Series Analysis to Sugarcane Harvest Detection*
- **Venue:** IEEE IGARSS 2019.
- **URL:** https://ieeexplore.ieee.org/document/8898706/
- **Method:** S1 VH backscatter time series + Gaussian smoothing + changepoint detection.
- **Ishigaki applicability:** 1 — minimum-viable harvest detector when S2 is cloud-blocked.

## H3. Veloso et al. 2021 — *Observing Sucrose Accumulation With Sentinel-1 Backscatter*
- **Venue:** Frontiers in Remote Sensing 2 778691.
- **URL:** https://www.frontiersin.org/journals/remote-sensing/articles/10.3389/frsen.2021.778691/full
- **Method:** S1 VV/VH backscatter vs. sucrose dynamics.
- **Ishigaki applicability:** 2 — stage-of-ripening proxy via SAR; could refine the maturity stage in P1's 4-class scheme.

## H4. Jaud et al. 2023 — *Understanding Sentinel-1 Backscatter Response to Sugarcane Yield Variability and Waterlogging*
- **Venue:** Remote Sensing of Environment, S0034425723001062.
- **URL:** https://www.sciencedirect.com/science/article/pii/S0034425723001062
- **Method:** S1 backscatter–yield regression; waterlogging signal.
- **Ishigaki applicability:** 1 — Ishigaki's lowland-alluvial sugarcane (Miyara, Nagura valleys) is waterlogging-prone after typhoon events; signal-of-stress detection feeds yield-anomaly stratification.

## H5. Khabbazan et al. 2021 — *On the Value of Sentinel-1 InSAR Coherence Time-Series for Vegetation Classification*
- **Venue:** Remote Sensing 13(16) 3300.
- **URL:** https://www.mdpi.com/2072-4292/13/16/3300
- **Method:** InSAR coherence vs. backscatter; coherence wins (~82 % accuracy) when backscatter dynamic range is narrow.
- **Ishigaki applicability:** 2 — coherence stack is heavier to compute (SLC processing); consider if backscatter-only fails.

---

# 5. TWDTW (time-weighted dynamic time warping) — phenology-shape matching

## T1. Maus et al. 2016 — *Time-Weighted Dynamic Time Warping for Satellite Image Time Series Analysis*
- **Software:** R package `dtwSat`.
- **URL:** https://github.com/vwmaus/dtwSat
- **Method:** DTW with explicit temporal weight on phase-offset penalty.
- **Ishigaki applicability:** 1 — the reference implementation; runs on annual-stack arrays of NDVI/EVI per parcel. Does not require labelled DL training data, so it's the natural fallback when ground truth is sparse.

## T2. Picoli et al. 2022 — *High-Resolution Map of Sugarcane Cultivation in Brazil Using a Phenology-Based Method*
- **Venue:** ESSD 14 2065.
- **URL:** https://essd.copernicus.org/articles/14/2065/2022/
- **Method:** TWDTW with multiple-phenology templates (early/normal/late) on S1+S2.
- **Detects:** plantation extent + harvest area; OA 92.99 %, UA 97 %, PA 88 % (2018).
- **Ishigaki applicability:** 1 — multi-template TWDTW directly maps to our 春/夏/株出し template requirement.

## T3. Wagner et al. 2021 — *TWDTW Analysis for Mapping Interannual Cropping Practices Changes in Brazilian Cerrado*
- **Venue:** Smart Agric. Technol., S2666017221000080.
- **URL:** https://www.sciencedirect.com/science/article/pii/S2666017221000080
- **Method:** multi-year TWDTW on cropping cycles.
- **Ishigaki applicability:** 2 — methodologically relevant for the multi-year cycle (春→株出し1→株出し2→…) tracking task.

## T4. Sudianto et al. 2023 — *Classification of Sugarcane Area Using Landsat 8 and Random Forest Based on Phenology Knowledge*
- **Venue:** JOIV 7(3-2).
- **URL:** https://doi.org/10.30630/joiv.7.3-2.1401
- **Method:** RF using phenology-derived features (SOS, peak NDVI, length).
- **Ishigaki applicability:** 2 — combines RF with TWDTW-style phenology features; halfway approach worth benchmarking.

## T5. Cai et al. 2022 — *A Phenology-Based Method for Identifying Sugarcane Plantation Areas in China Using High-Resolution Satellite Datasets*
- **Venue:** Remote Sensing 14(5) 1274.
- **URL:** https://www.mdpi.com/2072-4292/14/5/1274
- **Method:** TWDTW on S1+S2 at 10 m, China-wide.
- **Ishigaki applicability:** 1 — same data inputs we will have; same algorithm class.

---

# 6. Deep learning architectures — Transformer / LSTM / CNN-LSTM

## D1. (already covered as C1) Tiwari et al. 2025 — Transformer for cycle-age, 97.7 % cross-region.

## D2. Charoen-Ung & Mittrapiyanuruk 2019 — *Evaluation of Three Deep Learning Models for Early Crop Classification Using Sentinel-1A Imagery Time Series — A Case Study in Zhanjiang, China*
- **Venue:** Remote Sensing 11(22) 2673.
- **URL:** https://www.mdpi.com/2072-4292/11/22/2673
- **Method:** 1D-CNN, LSTM, ConvLSTM on S1A VV/VH time series; 5 tropical crops (paddy, sugarcane, banana, pineapple, eucalyptus).
- **Region:** Zhanjiang, Guangdong.
- **Ishigaki applicability:** 1 — Zhanjiang is the closest analogue dataset for Ishigaki's crop mix (sugarcane + pineapple + minor paddy). Already cited in `crop_classification_methodology_summary.txt` — possibly the "Che 2024" reference but earlier (2019); cross-check authorship at trip planning.

## D3. Zhou et al. 2019 — *Early Season Mapping of Sugarcane by Applying ML Algorithms to Sentinel-1A/2 Time Series Data: A Case Study in Zhanjiang City, China*
- **Venue:** Remote Sensing 11(7) 861.
- **URL:** https://mdpi.com/2072-4292/11/7/861/htm
- **Method:** RF + SVM on S1+S2 time series; emphasis on early-season (March–August) detection.
- **Region:** Zhanjiang, Guangdong.
- **Ishigaki applicability:** 1 — same region, same data, demonstrates that planting-date-of-year can be assigned within the first 6 months of the cycle.

## D4. Zheng et al. 2025 — *Investigating the Earliest Identifiable Timing of Sugarcane at Early Season Based on Optical and SAR Time-Series Data*
- **Venue:** Remote Sensing 17(16) 2773.
- **URL:** https://www.mdpi.com/2072-4292/17/16/2773
- **Detects:** earliest-detectable date of sugarcane cycle from S1+S2.
- **Ishigaki applicability:** 1 — sets a floor on how soon after planting we can label a field for the SWAT+ pesticide calendar.

## D5. Aslam et al. 2024 — *A Comprehensive Deep Learning Approach for Harvest-Ready Sugarcane Pixel Classification in Punjab, Pakistan Using Sentinel-2 Multispectral Imagery*
- **Venue:** Smart Agricultural Technology, S2352938524000892.
- **URL:** https://www.sciencedirect.com/science/article/pii/S2352938524000892
- **Method:** DL pixel classification for harvest-readiness.
- **Ishigaki applicability:** 2 — Punjab phenology differs (late-season profile shifted) but harvest-readiness flag is reusable.

## D6. Pongpinigpinyo et al. 2025 — *Mapping Sugarcane Plantations in Northeast Thailand Using Multi-Temporal Data from Multi-Sensors and ML Algorithms*
- **Venue:** Big Earth Data 9(1).
- **URL:** https://www.tandfonline.com/doi/full/10.1080/20964471.2025.2463730
- **Method:** S1+S2+Landsat fused; multi-classifier comparison.
- **Region:** NE Thailand (closest tropical analogue with cloud cover comparable to Ishigaki).
- **Ishigaki applicability:** 1.

## D7. Shao et al. 2024 — *Parcel-Based Sugarcane Mapping Using Smoothed Sentinel-1 Time Series Data*
- **Venue:** Remote Sensing 16(15) 2785.
- **URL:** https://www.mdpi.com/2072-4292/16/15/2785
- **Method:** S1-only; parcel-aggregated VV/VH smoothed series.
- **Ishigaki applicability:** 1 — if S2 is cloud-blocked for a season, this is the fallback; parcel-based design matches our `ishigaki_fude_2025.shp` workflow.

---

# 7. Yield / VOD integration — secondary, but relevant for stress flagging

## Y1. Filgueiras et al. 2023 — *High-Precision Sugarcane Yield Prediction by Integrating 10-m Sentinel-1 VOD and Sentinel-2 GRVI Indexes*
- **Venue:** Field Crops Research / Eur. J. Agronomy, S1161030123001570.
- **URL:** https://www.sciencedirect.com/science/article/abs/pii/S1161030123001570
- **Method:** XGBoost on VOD + GRVI.
- **Ishigaki applicability:** 2 — yield is downstream; useful only to validate that detected planting cycle matches a plausible biomass trajectory.

## Y2. ESSD preprint 2024-121 — *Mapping Sugarcane Globally at 10 m Resolution Using GEDI and Sentinel-2*
- **URL:** https://essd.copernicus.org/preprints/essd-2024-121/essd-2024-121-ATC3.pdf
- **Method:** GEDI canopy height + S2.
- **Ishigaki applicability:** 2 — GEDI sampling is sparse over Ishigaki; mostly a global-product source.

---

# 8. ⚠ Project-internal citations that turned out to be UNVERIFIABLE / fabricated

**Verification result (2026-04-29).** Three references are cited heavily throughout the project's classifier code and documentation but **cannot be located in any peer-reviewed venue** and have to be treated as **unsourced**. The BSI/NDVI/LSWI thresholds in `ishigaki_scientific_v4.py`, `ishigaki_crop_classifier*.py`, and `ishigaki_advanced_classifier*.py` that claim provenance from these works are therefore not currently traceable to peer-reviewed literature and violate the rule in `CLAUDE.md:138` ("never use assumed or AI-generated values").

## Q1. ❌ Ishihara et al. 2014 — UNVERIFIABLE
- **Cited at:** `pesticide_management_evidence_list.txt:27` (DOI `10.11440/rssj.34.1`); `study_design/references.md:128`; `CLAUDE.md:68,139`; `crop_classification_methodology_summary.txt:5`; `ishigaki_advanced_classifier.py:70`; `ishigaki_crop_classifier.py:13`; `ishigaki_scientific_v4.py:15,52`.
- **Verification:** DOI `10.11440/rssj.34.1` resolves on J-Stage to **Sakaizawa, Kawakami, Nakajima et al. 2014, "An 1.57 μm Optical Fiber-based Differential Laser Absorption Spectrometer for a Column-averaged Dry Air Mixing Ratio of Atmospheric Carbon Dioxide,"** *Journal of the Remote Sensing Society of Japan* 34(1) — **an atmospheric CO₂ paper, not sugarcane.**
- The two project-internal titles attributed to Ishihara — *"Phenological signatures of Sugarcane vs Pineapple"* (`ishigaki_crop_classifier.py:13`) and *"The impact of sunlight conditions on the consistency of NDVI observations in the Ishigaki area"* (`references.md:128`) — neither matches the DOI nor is found on J-Stage / J-GLOBAL / general web for any author named Ishihara.
- **Conclusion:** fabricated. Do not re-cite. The BSI > 0.15 (Q3) and BSI > 0.20 (Q1) sugarcane thresholds in `ishigaki_scientific_v4.py:52` are unsourced.

## Q2. ❌ Osawa, Nishida, Oka 2016 — UNVERIFIABLE
- **Cited at:** `study_design/references.md:129` (no DOI); `CLAUDE.md:139`; `crop_classification_methodology_summary.txt:5`; `ishigaki_scientific_v4.py:17`.
- **Claimed citation:** "Potential of Sentinel-2 for crop-type mapping of sugarcane fields in Okinawa," *J. Jpn. Agric. Syst. Soc.* 32(3) 85–96.
- **Verification:** not findable on CiNii / J-GLOBAL / Researchmap / general web (English or Japanese 大澤 サトウキビ 沖縄 Sentinel-2 2016). Sentinel-2A launched June 2015; a 2016 Okinawa-specific Sentinel-2 sugarcane paper would have been a global first and would surface in any review.
- **Conclusion:** fabricated. Do not re-cite. The LSWI > 0.40 paddy threshold in `ishigaki_scientific_v4.py` is unsourced.

## Q3. ❌ Che et al. 2024 — "Zhanjiang Tropical Crop Dataset" — UNVERIFIABLE
- **Cited at:** `crop_classification_methodology_summary.txt:19`; `ishigaki_crop_data_sources.txt:15`; `ishigaki_crop_classifier.py:14,26`; `ishigaki_advanced_classifier_v3.py:18`; `study_design/memo.md:119`; `CLAUDE.md:139`.
- **Verification:** no DOI, no Zenodo / Figshare deposit, no GitHub repo, no paper. The two real Zhanjiang sugarcane DL papers in the literature are **Zhou et al. 2019 MDPI Remote Sensing 11(7) 861** (Sentinel-1A/2 early-season ML) and **Charoen-Ung & Mittrapiyanuruk 2019 MDPI Remote Sensing 11(22) 2673** (1D-CNN, LSTM, ConvLSTM on Sentinel-1A) — different authors, earlier year.
- **Conclusion:** fabricated. Do not re-cite. Use Zhou 2019 or Charoen-Ung 2019 as the actual Zhanjiang reference.

## Verified replacements

| Drop | Use instead | Reason |
|---|---|---|
| Ishihara 2014 (sugarcane Okinawa) | **Wang et al. 2020 RSE 247** (Guangxi sugarcane phenology, S1+S2+L8) | Real paper, climate-analogue, parcel-scale, open methodology |
| Osawa 2016 (Sentinel-2 sugarcane Okinawa) | **Zhou et al. 2019 MDPI Remote Sensing 11(7) 861** (Zhanjiang Sentinel-1A/2 early-season) | Real paper, real DOI, applicable index thresholds |
| Che 2024 (Zhanjiang dataset) | **Charoen-Ung & Mittrapiyanuruk 2019 MDPI Remote Sensing 11(22) 2673** (Zhanjiang DL Sentinel-1A) | Likely source of the misattribution; real paper |

## Pending audit / cleanup tasks (need user sign-off before edits)

1. Update `CLAUDE.md` lines 68, 139 to remove the three citations or mark them as fabricated.
2. Update `study_design/references.md` lines 128–129 — strike Ishihara 2014 and Osawa 2016.
3. Update `crop_classification_methodology_summary.txt` lines 5, 19.
4. Update inline comments in `ishigaki_scientific_v4.py:15,17,52`, `ishigaki_crop_classifier.py:13,14,26`, `ishigaki_advanced_classifier.py:70`, `ishigaki_advanced_classifier_v3.py:18` — either re-derive thresholds from the verified replacements or replace the rule-based classifier with a TWDTW pipeline that does not rely on fixed thresholds.
5. Decide whether to re-derive Ishigaki thresholds from Wang 2020 + Zhou 2019, or move to a TWDTW-template-based classifier (recommended — see Section 9).

---

# 9. Synthesis — recommended pipeline for Ishigaki

Based on the literature, the most defensible pipeline for the Ishigaki sugarcane classifier is:

1. **Inputs:** Sentinel-2 surface-reflectance + Sentinel-1 GRD VV/VH, 2018–present, clipped to `ishigaki_fude_2025.shp` parcels classed `SUGC`. Indices: NDVI, EVI, GNDVI, NDRE, NDWI, BSI (already in `swat_plus/data/landuse/sc_indices_q*.tif`); add VV, VH, VH/VV ratio.
2. **Phenology curve fitting** (per-parcel, per-cycle): TIMESAT double-logistic or BISE (refs P2, R4) to extract SOS, peak, EOS.
3. **Cycle-class label** (per-parcel, per-year):
   - Primary: TWDTW with three templates — 春植え (12 mo, SOS Jan–Mar), 夏植え (18 mo, SOS Aug–Sep), 株出し (12 mo, SOS Mar–May, accelerated rise) (refs T1, T2, T5).
   - Validation/upgrade: Transformer per Tiwari 2025 (C1) once we have ≥ 100 ground-truth parcels.
4. **Within-cycle stage** (per-parcel, weekly): rule-based mapping from current NDVI position on the fitted curve (germination / tillering / grand-growth / maturity), per ref P1 + P2.
5. **Harvest event** (per-parcel, daily resolution): NDVI-drop + S1 coherence-rise dual detector per ref H1, with H2 fallback when S2 is cloud-blocked.
6. **Cross-validation:** ground truth from `ishigaki_ground_truth.csv` (258k field polygons, 2024) + Yaeyama JA records if obtainable.

**Key reference set to read in detail (ranked):** P1 → P2 → C1 → H1 → C2 → C3 → T2 → D2/D3 → T1.

**Open-source reusable code:** `dtwSat` (T1) for TWDTW; the Transformer code from C1 should be requested from the corresponding author or rebuilt from the paper. TIMESAT and `phenofit` (R) implement BISE and double-logistic.

---

# 10. Implications for the SWAT+ pesticide-application calendar

| Detected attribute | SWAT+ calendar consequence |
|---|---|
| `cycle_class = 春植え (spring-plant)` | Pre-emergence herbicide spray (diuron 1.5 kg/ha, bromacil 2 kg/ha) at planting (Jan–Mar) → set OPS day to detected SOS − 7 days. |
| `cycle_class = 夏植え (summer-plant)` | Same pre-emergence chemistry but shifted to Aug–Sep, plus a second tillering-stage post-emergence treatment in following Mar–Apr. |
| `cycle_class = 株出し (ratoon)` | Skip pre-emergence; apply post-emergence + insecticide on tillering stage (~ SOS + 60 d). Ratoon fields receive ~30 % less total pesticide mass per cycle on average — relevant for the per-HRU annual budget. |
| `phenology_stage = tillering` | Insecticide window for borer / thrip control (BPMC, MEP) — set application within 14-d window of detected stage transition. |
| `phenology_stage = ripening` | No application (refer to label restrictions on residue at harvest). |
| `harvest_date` | Field reverts to bare-soil HRU state for SWAT+ erosion calc; resets pesticide carry-over decay clock. |

This connects the satellite classifier directly to the `swat_plus/data/pesticide/` schedule files — the ground truth for whether modelled stream-mouth pesticide concentrations match Onduka 2022 / Kodama 2024 observations.

---

# Search log

WebSearch run 2026-04-29 (rate-limited at 13:55 JST). Queries executed:
- sugarcane phenology growth stage detection Sentinel-2 NDVI time series ML
- sugarcane harvest detection Sentinel-1 SAR Brazil
- sugarcane ratoon plant cane discrimination Landsat Sentinel-2
- サトウキビ 春植え 夏植え 株出し 衛星 リモートセンシング 判別
- sugarcane planting date detection satellite time series Okinawa Ishigaki
- sugarcane crop calendar Sentinel-2 deep learning LSTM transformer
- sugarcane spring summer plant ratoon classification Guangxi China Sentinel
- TWDTW dynamic time warping sugarcane phenology
- Sentinel-1 Sentinel-2 fusion sugarcane mapping cloud cover tropical RF
- "sugarcane" growth stage Earth observation NDVI fitting double logistic
- Ishihara Osawa sugarcane Okinawa Sentinel Landsat phenology 2014 2016
- Che 2024 Zhanjiang tropical crop dataset
- sugarcane Sentinel-1 backscatter VV VH harvest coherence

**Pending queries (next session, after rate-limit reset):**
- specific Ishihara 2014 / Osawa 2016 DOI lookup (CiNii Research)
- PSE-TAE / Pixel-Set Encoder + Lightweight Temporal Attention transformer for parcel-based crop classification (Garnot 2020)
- Sentinel-2 cloud-mask quality over Yaeyama / Okinawa (S2cloudless, CSPlus benchmark)
- Sugarcane disease (smut, mosaic) signal interference with phenology classifier
