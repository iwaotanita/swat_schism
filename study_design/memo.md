---
title: Study design memo — Ishigaki pesticide runoff risk assessment (KAKENHI)
author: Prepared for I. Tanita (Iwate Univ.)
date: 2026-04-21
---

# Purpose

This memo answers the design questions in `questions_260421.txt` and summarises the lab + field + risk-assessment parameter survey needed to build the four-module framework (SWAT+ → SCHISM → pesticide fate → ecotoxicological risk).

Full references: [`references.md`](references.md). Step-by-step protocols: [`protocols/`](protocols/).

---

# 1. Target pesticide list — revised

The earlier CLAUDE.md draft listed only Diuron / Ametryn / Fipronil. Correcting against the two anchor papers (Ametryn removed per PI decision):

**Onduka, Tanita & Yamada (2022)** — 8 compounds simultaneously measured by SPE–LC-MS/MS in coastal seawater:

| # | Compound | Class | Primary use |
|---|---|---|---|
| 1 | 2,4-D | Herbicide (phenoxy) | Sugarcane, pasture |
| 2 | Bromacil | Herbicide (uracil) | Pineapple, fruit trees |
| 3 | Diuron | Herbicide (phenylurea, PSII) | Sugarcane, pineapple |
| 4 | Metribuzin | Herbicide (triazinone, PSII) | Sugarcane |
| 5 | Dichlorvos (DDVP) | Insecticide (OP) | Vegetables |
| 6 | Diazinon | Insecticide (OP) | Sugarcane, vegetables |
| 7 | Methidathion (DMTP) | Insecticide (OP) | Sugarcane, fruit trees |
| 8 | Fipronil | Insecticide (phenylpyrazole) | Sugarcane (against stem borer) |

**Kodama, Onduka, Tanita et al. (2024)** — added 3 more with slight method modification:

| 9 | Fenobucarb (BPMC) | Insecticide (carbamate) |
| 10 | Fenitrothion (MEP) | Insecticide (OP) |
| 11 | Malathion | Insecticide (OP) |

**Ametryn** was previously listed in `pesticide_and_soil_parameters_evidence.csv` with a citation to Onduka et al. (2022), but Ametryn is **not** in that paper's analyte list. PI decision (2026-04-21): **Ametryn is excluded** from this study. The CSV has been corrected.

**Degradation products** (flagged in Kodama et al. 2024 as more toxic / persistent than parent):
- DCPMU (diuron metabolite) is already targeted by the Onduka 2022 method and remains included.
- Fipronil sulfide, sulfone, amide, desulfinyl: PI decision (2026-04-21) — **not included** in routine monitoring. Kept in scope only as a literature-flagged caveat when interpreting fipronil risk.

---

# 2. Tiered selection — what to carry forward into exposure experiments

**Rationale.** Eleven compounds can be analysed simultaneously from a single water sample (same C18 SPE + LC-MS/MS run), so **monitoring covers all 11**. Lab exposure experiments (sorption × soil, degradation, photolysis, pulsed toxicity on corals / seagrass / epifauna) are labour-limited, so must be restricted to 3–5 priority compounds. Selection is evidence-based using:
1. **Risk Characterization Ratio (RCR = max conc / PNEC)** from Onduka 2022 SSD analysis;
2. **Detection frequency and concentration trend** in Kodama 2024 and Tanita & Onduka 2021;
3. **Ecological target relevance** (coral vs seagrass vs epifauna);
4. **Gap in existing literature for tropical/Okinawan conditions**.

## RCR ranking from Onduka et al. 2022 (max coastal concentration / PNEC)

| Rank | Compound | Max conc. (ng/L) | PNEC (ng/L) | RCR | Primary target |
|---:|---|---:|---:|---:|---|
| 1 | **Fipronil** | 60 | 3.0 | **20** | Crustaceans, coral polyps |
| 2 | **Diuron** | 18 | 2.0 | **9.0** | Zooxanthellae (PSII), seagrass |
| 3 | **Diazinon** | 390 | 72 | 5.4 | Crustaceans, fish |
| 4 | DDVP | 90 | 350 | 0.26 | Crustaceans |
| 5 | Metribuzin | 16 | 86 | 0.19 | Seagrass (PSII) |
| 6 | Bromacil | 46 | 281 | 0.16 | Algae, seagrass |
| 7 | DMTP | 3 | 91 | 0.033 | — |
| 8 | 2,4-D | 54 | 2570 | 0.021 | — |

Kodama et al. (2024) updated many of these maxima upward under peak agricultural / rainfall conditions — fipronil 1456, metribuzin 1896, diuron 1777, 2,4-D 3365 ng/L — but the ranking is preserved and the epifaunal field study directly confirmed fipronil as the dominant driver.

## Recommendation — 4 compounds for full TKTD exposure testing

| Tier | Compound | Justification |
|---|---|---|
| **A** | Fipronil | Highest RCR, direct epifaunal effect shown in Kodama 2024, crustacean-specific, include degradation products |
| **A** | Diuron | Second RCR, gold-standard PSII tracer for coral studies, well-positioned for pulse-vs-continuous comparison |
| **B** | Metribuzin | Same mode-of-action as diuron (PSII) but different K_oc/persistence; strong sugarcane co-tracer; >1000 ng/L observed |
| **B** | Diazinon | Highest RCR among OPs; cholinesterase endpoint distinct from fipronil, widely reported SSD data |

Remaining 7 compounds → **monitoring only** (water concentrations), with tiered ERA using SSD-based PNECs (Onduka 2022) and GUTS extrapolation for structurally-analogous compounds (e.g., Bromacil → use diuron TKTD parameters; DMTP/DDVP → use diazinon parameters).

---

# 3. SWAT+ lab parameter survey

## 3.1 Parameters SWAT+ needs (`pest.pst`)

| SWAT+ variable | Meaning | Obtained from |
|---|---|---|
| `koc` | OC-normalized soil sorption (L kg⁻¹) | OECD 106 batch sorption |
| `hlife_s` | Soil half-life (d) | OECD 307 soil incubation |
| `hlife_f` | Foliar half-life (d) | Foliar dissipation (optional) |
| `washoff` | Wash-off fraction | Rainfall simulator (optional) |
| `ap_ef` | Application efficiency | Default 0.75 |
| `solub` | Water solubility (mg L⁻¹) | PPDB / product data |
| `decay_s` / `decay_f` | Decay exponents | Derived from half-life fits |

## 3.2 Literature status (Okinawan / subtropical gap)

- **Generic Koc and DT50** are compiled in the PPDB (Lewis et al. 2016) and the USDA ARS Pesticide Properties DB. These are mostly from temperate soil assays — for our Ishigaki soils they are not directly reliable.
- Kunigami Maaji (国頭マージ, HSG-C) is **kaolinite-dominated with very low organic C** → OC-normalized Koc is expected to **over-predict** sorption; mineral-surface sorption dominates instead (Spark & Swift 2002; Celis et al. 1997 on clay–pesticide interactions).
- Shimajiri Maji is derived from uplifted coral limestone → calcareous soil chemistry, different sorption behaviour (Wauchope et al. 2002).
- **Jaagaru (灰色台地土) is not an Ishigaki soil** (verified against MLIT 土壌図, 0 polygons on mun 207). The third soil class on Ishigaki is **lowland alluvial (グライ土 + 褐色低地土)**, which dominates the Miyara / Nagura / Todoroki river valleys and is where paddy rice and vegetables are grown. It receives runoff from upstream Kunigami / Shimajiri and is the near-coast soil through which pesticides pass to the reef.
- **To our knowledge**, no published batch-sorption or incubation-degradation study covers the 4 priority pesticides × the 3 Ishigaki-relevant soil types (Kunigami Maaji cluster, Shimajiri Maji, lowland alluvial). This is a publishable gap and a necessary KAKENHI lab deliverable.

## 3.3 Recommended lab experiments (priority order)

| # | Protocol | Guideline | Scope | Duration | Output |
|---|---|---|---|---|---|
| L1 | Batch sorption isotherm | OECD 106 (2000) | 3 soils × 4 pesticides | 2 months | K_f, 1/n, K_d, K_oc |
| L2 | Soil aerobic degradation | OECD 307 (2002) | 3 soils × 4 pesticides @ 25 °C, 30 °C | 6 months | DT50, DT90 (SFO + biphasic) |
| L3 | Water–sediment fate | OECD 308 (2002) | Reef carbonate sand + lagoon mud × 4 pesticides | 100 d | DT50_total, DT50_water, mass balance |
| L4 | Aqueous photolysis | OECD 316 (2008) | 4 pesticides in seawater @ tropical irradiance | 30 d | Quantum yield φ, DT50_photo |
| L5 (opt.) | Foliar dissipation + wash-off | Willis & McDowell 1987 framework | Diuron, fipronil on sugarcane | 1 growing season | Foliar DT50, wash-off coefficient |

See protocols 01–04 (and optional 05) in [`protocols/`](protocols/).

## 3.4 Non-lab SWAT+ inputs (tractable)

- **Application schedule** — Okinawa Pref. **病害虫防除計画** and **特別栽培農産物慣行レベル表** (令和6年 2月改訂), plus JA Okinawa crop calendars.
- **Sugarcane planting phenology** (春植 / 夏植 / 株出) — derivable from your Sentinel-2 BSI/NDVI v4 classifier (Ishihara et al. 2014; Osawa et al. 2016; Che et al. 2024).
- **Rainfall** — AMeDAS Ishigaki, AMeDAS Ibaruma (higher altitude), JMA XRAIN composite radar (GSMaP / Radar-AMeDAS).
- **DEM** — GSI 5-m (already processed, EPSG:32651).

---

# 4. SCHISM field-measurement design

## 4.1 Validation variables

SCHISM must reproduce:
1. Tidal elevation (M2, S2, K1, O1) — primary barotropic validation
2. Residual currents (wind- + buoyancy- + tidal-rectification)
3. Stratification (T, S)
4. River plume structure (nearfield of each outlet)

Wave-driven reef current coupling is deferred to a later model phase.

## 4.2 Instrument allocation, given constraints

Available: 1× EM current meter, 1× propeller current meter (river), 1× T-S logger, modest budget for additional loggers.

**Maximum-ROI plan:**

| Instrument | Quantity | Deployment | Purpose |
|---|---:|---|---|
| Tide logger (HOBO U20L-04 or RBR Solo³ D) | 4–6 | Ibaruma (N), Miyara Bay (E), Shiraho reef (SE), Nagura Bay (W); + JMA Ishigaki port as reference | Harmonic analysis M2/S2/K1/O1 phase & amplitude at island periphery |
| EM current meter (existing) | 1 | Reef-pass or lagoon exit (Shiraho or Kabira) | Tidal ellipse + residual current validation |
| T-S logger (existing) | 1 | River-mouth coral site (Todoroki or Miyara, 1–3 m) | Freshwater plume tracking |

**Deployment duration**: ≥ 35 days covers one spring–neap + lunar cycle. Two consecutive cycles preferred.

**Seasonal repeat**: 2 trips minimum — **summer (Jun–Aug)** captures SW monsoon + typhoons; **winter (Dec–Feb)** captures NE monsoon regime. These are the dominant dynamical contrasts.

~~**If an ADCP can be borrowed** (University of the Ryukyus, MRI, or JAMSTEC), a second moored profile doubles hydrodynamic validation power.~~ **PI decision 2026-04-21:** ADCP cannot be borrowed on this budget cycle. Drop ADCP from plan; rely on PI-owned EM current meter + propeller current meter + tide loggers (Protocol 05) for hydrodynamic validation.

## 4.3 River discharge — essential (public data + dams first, field measurement only where ungauged)

SWAT+ → SCHISM coupling requires **daily Q as a point-source boundary** and **Q(t) for pesticide load L = C × Q**. Without a calibrated Q, the entire risk calculation is indefensible.

**Budget constraint (500 k JPY/yr) and PI decision (2026-04-21):** ADCP cannot be borrowed. Strategy is therefore tiered to minimise field work:

### Tier 1 — MLIT / Okinawa Prefecture public gauge data (free)
- **MLIT 水文水質データベース** (http://www1.river.go.jp/) — Miyara river almost certainly published; download before any field design.
- Okinawa Prefecture 河川課 supplementary gauges — request catalogue.
- If adequate 2015– daily Q exists, declare that river "gauged" and skip field effort there.

### Tier 2 — Dam-operator data (free, but requires formal request; critical scientifically)
Ishigaki's major agricultural rivers are **impounded**. Dams fundamentally alter both the hydrograph and the pesticide mass balance:
- **Flow regulation** — coastal hydrograph ≠ catchment rainfall-runoff signal; SWAT+ must either model the reservoir or import dam outflow.
- **Reservoir residence time** — days to months; Diuron photolysis and Fipronil partitioning to sediment during impoundment lower the load that reaches the reef by factors of 2–10× compared with a rainfall-only model.
- **Spillway events** — during heavy rain, reservoir-integrated pesticide pulses are released in a burst not predictable from catchment rainfall-runoff alone.

Known major Ishigaki dams (PI to confirm names/operators):
- **Tomuru / Sokohara Dam (底原ダム)** — upper Miyara, agricultural irrigation, Okinawa Pref. 農林水産部 / 土地改良区.
- **Makabe / Maezato Dam (真栄里 / 前勢岳ダム)** — water-supply watershed, Okinawa Pref. 企業局.
- Additional smaller dams as applicable.

Data to request from each operator (dual-path: 公文書公開請求 + KAKENHI research-collaboration letter):
1. Daily + event-hourly **inflow 流入量** (validates SWAT+ upper-basin).
2. Daily + event-hourly **outflow 放流量** (use directly as SCHISM downstream BC — more reliable than any model).
3. Daily **reservoir storage / water level** (closes water balance).
4. **Spillway event log** (align with Protocol 08.1 pulses).
5. Operator's rating curve + catchment delineation.

### Tier 3 — ADCP-free field measurement at ungauged streams only
Target sites: **Nagura river** + **one Shiraho small stream**. (Todoroki already covered by 東工大 group; Miyara by Tiers 1–2.)

Equipment (all without borrowing): HOBO U20L stage loggers (shared with Protocol 05 budget), PI-owned propeller current meter, one EC meter (~40 k JPY) for salt-dilution gauging, NaCl, autolevel rental for one cross-section survey. **Total ~72 k JPY for Tier 3, plus 0 JPY for Tiers 1–2.**

Rating curve: velocity-area (ISO 748:2007) as primary; salt-dilution (Moore 2005 / ISO 9555-1:1994) for turbulent high-flow; slope-area Manning (Benson & Dalrymple 1967) as indirect fallback for the highest events. Target ≥ 8 gaugings per site spanning the stage range.

See revised `protocols/06_field_river_discharge.md` for full details and data-request templates.

## 4.4 Habitat mapping — drone + AI at spring low tide

Agreed with the user's plan. Key design points:
- Spring low tides at Ishigaki are pre-dawn in summer, mid-afternoon in winter → winter or equinox spring tides are preferable for daylight flights.
- DJI Mavic 3M (RGB + 4-band MS) or Phantom 4 MS; 80 m AGL; 75 % fwd / 65 % side overlap.
- Segmentation: ReefCloud (Gonzalez-Rivero et al. 2020) fine-tuned with ~200 ground-truth quadrats per cover class.
- Distinguishing **seagrass species matters for bioaccumulation** (*Thalassia hemprichii* vs *Enhalus acoroides* differ in leaf-surface area, turnover, and tissue lipid) — hand-validate 10–20 quadrats/site.

See `protocols/09_field_drone_habitat.md`.

## 4.5 Marine sediment & water pesticide fate

Published coverage for the 4 priority compounds in tropical coastal conditions is thin:

- **Coral-reef carbonate sediment sorption** is largely unstudied — carbonate surfaces bind pesticides very differently from temperate siliceous/organic sediment (Doong et al. 2008 on tropical sediments). This is a publishable gap.
- **Anaerobic fipronil degradation** → fipronil sulfide is more toxic than the parent (Gunasekara et al. 2007; Lin et al. 2009); must be explicitly simulated.
- **Diuron photolysis in tropical seawater** — some data (Okamura 2002; Giacomazzi & Cochet 2004) but quantum yield in Ishigaki UV conditions is uncertain.

See protocols `03_lab_OECD308_water_sediment.md` and `04_lab_OECD316_photolysis.md`.

## 4.6 Pesticide concentration spatio-temporal sampling — **the central validation dataset**

### Existing data
- Onduka, Tanita & Yamada (2022) — 64 station-visits, May 2020 + 2021, coastal
- Kodama et al. (2024) — 21 stations, May 2022, SW coast macrophyte beds
- Tanita & Onduka (2021) — diuron along Ishigaki + Miyakojima shorelines
- Tokyo Tech Todoroki River group — river-mouth data (published / grey literature)

### Gap
**Sub-daily, event-resolving sampling** during storm pulses — no such dataset currently exists for any Ishigaki pesticide. This is both a scientific gap and the direct model-validation need for a pulsed-exposure framework.

### Tiered sampling design (single-operator labour constrained)

**Tier 1 — Passive samplers** (time-integrated, low-labour)
- **POCIS** (pharmaceutical + pesticide config, Alvarez et al. 2004) for polar analytes (2,4-D, diuron, DCPMU, metribuzin, bromacil)
- **o-DGT polar sampler** as alternative/complement (Chen et al. 2012; Challis et al. 2016)
- **Silicone rubber sheet** for non-polar fipronil, diazinon, DMTP, fenitrothion (Rusina et al. 2010; Booij & Smedes 2010)
- Deploy **8 sites × 4 deployments/year × 14 d integration** = ~32 data-points/year per compound
  - Sites: Miyara mouth, Todoroki mouth, Nagura mouth, Shiraho reef, Kabira Bay, Ibaruma reef, offshore reference, river background
- Labour: deploy & retrieve during the 2 planned trips/year
- See `protocols/07_field_passive_samplers.md`

**Tier 2 — Event-triggered auto-sampler** (pulse characterization)
- 1× **Teledyne ISCO 6712** at Todoroki River (highest existing data coverage, pre-existing baseline)
- Trigger: water-level rise > 0.1 m → flow-proportional composite, 30-min interval during event, 24 × 1 L bottles per event
- 3–5 events/year × 24 bottles = ~100 samples/year
- Freeze immediately; C18 SPE at base lab; LC-MS/MS by Dr. Onduka (method as Onduka 2022)
- This dataset is the **primary target for pulsed TKTD model calibration and SCHISM pulse validation**
- See `protocols/08_field_ISCO_storm.md`

**Tier 3 — Intensive typhoon campaign** (one per year)
- 3 days of hourly grab sampling at 3 sites (river mouth, lagoon, offshore reef) during one typhoon = ~72 samples
- Paired with continuous turbidity, salinity, water-level logging
- This is the hardest-to-get and highest-value dataset; one campaign per year is sufficient

### Method harmonization
All three tiers use the same **SPE C18 + LC-MS/MS method** of Onduka et al. (2022), §2.2, with the modifications added by Kodama et al. (2024), §2.3, extending detection to 11 compounds. This ensures that your new data are directly comparable to the two anchor published datasets.

---

# 5. Risk assessment — pulsed / spatio-temporally heterogeneous exposure

## 5.1 Framework: GUTS-TKTD

The EFSA/OECD-accepted framework for pulsed exposure is **GUTS** (General Unified Threshold model of Survival; Jager et al. 2011; EFSA Scientific Opinion 2018; Jager & Ashauer 2018 book). It accepts an arbitrary exposure time series *C(t)* and returns survival *S(t)* (and sublethal endpoints with extensions).

Two sub-models:
- **GUTS-SD** (Stochastic Death): all individuals share a single threshold; death is a Poisson process once threshold exceeded.
- **GUTS-IT** (Individual Tolerance): individuals differ in threshold; each dies when its own threshold is exceeded.

Both are fitted simultaneously to continuous + pulsed survival data. The **full scaled-damage GUTS** (Ashauer et al. 2016) additionally resolves internal damage kinetics.

## 5.2 "Accumulate or reset?" — governed by k_r

The question posed in `questions_260421.txt` has a specific answer in TKTD:

Let:
- *k_in*, *k_out* = uptake and elimination rate constants (d⁻¹)
- *k_r* = damage-repair rate constant (d⁻¹) — dominant rate in scaled-damage GUTS

Then:
- *k_r × Δt_inter-pulse >> 1* → damage resets between pulses (reset-like)
- *k_r × Δt_inter-pulse << 1* → damage accumulates (cumulative-like)

These rate constants are **organism × compound specific** and cannot be assumed — they must be fitted from data. Ashauer et al. (2011, 2013) showed cases where the same pesticide behaved fully cumulatively in one species and fully reset-like in another.

## 5.3 LC50 extrapolation across taxa

User's plan (borrow LC50 from taxonomically similar organisms) is reasonable as a first-tier screening, but insufficient for pulsed exposure assessment because:
- Two species with identical LC50 can differ by >10× in pulse sensitivity (Ashauer et al. 2016).
- Pulsed sensitivity is a **rate** question, not a level question.

Use SSD-based PNECs (already produced by Onduka 2022) for routine compounds; do full GUTS on the 4 priority compounds for at least one indicator species in each functional group (see 5.5).

## 5.4 Existing pulsed-exposure literature for our target compounds

- **Diuron × corals** — Jones & Kerswell (2003); Jones (2005); Negri et al. (2005); Cantin et al. (2007); Owen et al. (2002). Mostly continuous or short-pulse Fv/Fm studies; coral-specific GUTS parameters are not fully published.
- **Fipronil × aquatic invertebrates** — Wirth et al. (2004), Weston & Lydy (2014); GUTS parameters in the literature mostly for Chironomus / Hyalella; not for coral-reef epifauna.
- **Metribuzin × seagrass** — Gao et al. (2011); limited.
- **Diazinon** — extensive OP literature incl. pulsed work (Ashauer et al. 2007 on Gammarus pulex).

Coral + Ishigaki target compounds + pulsed exposure is a publishable, novel contribution.

## 5.5 Indicator species per functional group

| Functional group | Indicator species | Endpoint | Primary pesticide concern |
|---|---|---|---|
| Scleractinian coral (branching) | *Acropora tenuis* or *A. millepora* | Fv/Fm, mortality, symbiont loss | Diuron, metribuzin |
| Scleractinian coral (massive) | *Porites lutea* | Mortality, calcification | Diuron |
| Seagrass (shallow, meadow-forming) | *Thalassia hemprichii* | Fv/Fm, leaf growth | Diuron, metribuzin |
| Seagrass (deep, climax) | *Enhalus acoroides* | Fv/Fm, rhizome carbohydrate | Diuron, metribuzin |
| Reef epifauna (crustacean) | Amphipod (*Ampithoe* sp., as per Kodama 2024) | Mortality, reproduction | Fipronil |
| Reef epifauna (mollusc) | Gastropod (e.g. *Trochus* sp.) | Mortality | Fipronil, diazinon |

## 5.6 Minimum viable pulsed-exposure experiment (per species × pesticide)

**"Equal-AUC pulse vs continuous" design**:
- 5 concentrations (including 0): 0, 0.1, 0.3, 1.0, 3.0 × literature LC50 (or relevant sublethal EC50)
- 3 exposure regimes at **matched area-under-curve**:
  - (A) Continuous 28 d
  - (B) 24-h pulse / 6-d recovery × 4 cycles
  - (C) 4-h pulse / 3-d recovery × 8 cycles
- 5 replicates each → 5 × 5 × 3 = **75 units per species per pesticide**
- Endpoints: survival (daily), Fv/Fm (every 48 h, corals/seagrass), growth (weekly)

Fits GUTS-SD, GUTS-IT, and scaled-damage GUTS through `openGUTS` or the R `morse` package (Baudrot et al. 2018).

See `protocols/10_lab_GUTS_pulse_exposure.md`.

## 5.7 Integration with SCHISM

Deliverable: **risk surface maps** around Ishigaki.
1. Extract simulated *C(x, t)* from each SCHISM grid cell (3 pesticides × 365 d).
2. Forward-run fitted GUTS per indicator species → *S(x, T = 30 d)*.
3. Tile across the coast; overlay habitat polygons (from drone mapping) → species × location-specific 30-d survival probability.
4. **Multi-pesticide mixtures**: apply concentration addition at the **damage level** (Ashauer et al. 2017), not at the external-concentration level — this is the correct mixture treatment in TKTD.

This spatialised pulsed-exposure risk assessment is the scientific novelty of the KAKENHI output.

---

# 6. Action list (priority order)

| # | Task | Responsible | Effort | Output | Target year |
|---:|---|---|---|---|---|
| 1 | Update CLAUDE.md + evidence CSV to 11-compound target list | Claude + I.T. | 0.5 d | Corrected docs | 2026 Q2 |
| 2 | Lab OECD 106 batch sorption, 3 soils × 4 pesticides | PI + lab tech | 2 mo | K_d, K_f, K_oc values | 2026 Q2–Q3 |
| 3 | Lab OECD 307 soil degradation @ 25 + 30 °C | PI + lab tech | 6 mo | DT50 / DT90 | 2026 Q3–Q4 |
| 4 | Lab OECD 308 water–sediment (reef carbonate + lagoon mud) | PI + lab tech | 4 mo | Sediment DT50, water-sed. partition | 2027 Q1 |
| 5 | Lab OECD 316 seawater photolysis | PI + lab tech | 1 mo | DT50_photo per pesticide | 2027 Q1 |
| 6 | Field trip A (summer 2026) — tide loggers, EM, T-S, drone | PI | 14 d | SCHISM hydro validation set | 2026-07 |
| 7 | River pressure loggers + rating curves install | PI | 7 d | Continuous Q(t) time series | 2026-07 |
| 8 | Passive sampler deployments 1–4 | PI + local collab | ongoing | 32 × 4 = 128 time-integrated samples | 2026–2027 |
| 9 | ISCO auto-sampler install at Todoroki | PI | 3 d | Event-resolved pulse dataset | 2026-06 |
| 10 | Typhoon campaign (hourly grabs) | PI (+1 assistant if possible) | 3 d per event | Hourly dataset (novel) | 2026-08–09 |
| 11 | GUTS pulse-exposure experiments: 4 pesticides × 2 indicators | PI + ecotox collab | 3 mo × 8 = phased | TKTD parameters | 2027 |
| 12 | Field trip B (winter 2027) — repeat mooring + drone | PI | 14 d | Seasonal hydro contrast set | 2027-01 |
| 13 | SCHISM coupling + risk map production | PI (modeller) | 6 mo | Risk surface maps + paper | 2027 Q3–Q4 |

---

# 7. Decisions resolved (2026-04-21)

- **Ametryn**: not included. Removed from target list.
- **Fipronil metabolites** (sulfide, sulfone, desulfinyl): not included in routine monitoring.
- **Thermistor chain / lagoon stratification**: not deployed.
- **Coral indicator species**: deferred for later decision.
- **Budget**: 500 k JPY/year. Drives all protocol downscaling below.
- **ADCP / borrowed current instruments**: not available. Protocol 05 hydrodynamic validation uses only PI-owned EM + propeller current meters + tide loggers.
- **ISCO 6712 auto-sampler (Protocol 08)**: unaffordable. Replaced by **two complementary budget protocols**:
  - **Protocol 08.1** — manual hourly grab sampling during heavy-rain events only (typhoon / named-storm events out of scope; coverage limited to when PI is on-island).
  - **Protocol 08.2** — DIY Arduino + PTFE-plumbed auto-sampler (~150–280 k JPY build cost) for unattended capture including nighttime and off-island events.
  - The two protocols are complementary: 08.1 gives high-confidence manual sampling during trips; 08.2 extends coverage to the ~49 weeks/yr when PI is not on Ishigaki.
  - Protocol 08 (ISCO 6712) remains the upgrade target if future funding allows.
- **Drone (Protocol 09)**: Mavic 3M unaffordable; Protocol 09.1 uses PI-owned DJI Mini 3 Pro + Dronelink mission planning + WebODM (OpenDroneMap) photogrammetry. RGB-only → broad habitat classes only; seagrass-species-level mapping deferred.
- **River discharge (Protocol 06)**: ADCP dropped. Tier-1 MLIT public gauge data + Tier-2 dam-operator data requests (Tomuru/Sokohara Dam, Makabe/Maezato Dam, etc.) come first. Tier-3 field gauging limited to Nagura + one Shiraho small stream, using PI-owned propeller current meter, salt-dilution (EC meter purchase ~40 k JPY), and slope-area Manning.

## Still-open items

1. **Soil sampling** for lab experiments (Protocols 01–02) — can be done during field trip A; need ~2 kg fresh topsoil from 3 typical sites per soil type. **Three types to sample (post-2026-04-21 correction):** Kunigami Maaji cluster, Shimajiri Maji, lowland alluvial (Jaagaru is NOT an Ishigaki soil; see §3.2).
   - **Site selection uses the MLIT 土壌図 (soil map) already present in the repo**: `3土地分類基本調査図.zip` contains `土壌図.shp` + `.dbf` + `仕様書.xlsx`. Also included: 傾斜区分図 (slope), 地形分類図 (landform), 表層地質図 (surface geology).
   - Workflow: unzip → filter to municipal code 207 → reproject to EPSG:32651 → intersect with `4土地利用現況図.zip` agricultural classes → pick 3 representative sugarcane/pineapple polygons per soil type.
   - **9 recommended sample sites** (3 per soil type) based on largest MLIT polygons of each 土壌統:

   All station coordinates below have been **verified by point-in-polygon** test against the MLIT 土壌図 (each point lands inside a polygon of the intended 土壌群):

   | Code | Soil group | 土壌統群 / 土壌統 | Lat | Lon | Location / target crop |
   |---|---|---|---|---|---|
   | K1 | Kunigami cluster | 乾性赤色土 / 野底1 | 24.4840 | 124.2510 | Nosoko plateau, sugarcane |
   | K2 | Kunigami cluster | 細粒黄色土 / 屋良 | 24.3970 | 124.1740 | Central plain (Yara), sugarcane + pineapple |
   | K3 | Kunigami cluster | 乾性黄色土 / 久志岳1 | 24.5780 | 124.3240 | Northern tip (Ibaruma hinterland), sugarcane |
   | S1 | Shimajiri Maji | 礫質暗赤色土 / 摩文仁 | 24.3640 | 124.2310 | Miyara south edge, sugarcane on Ryukyu limestone |
   | S2 | Shimajiri Maji | 細粒暗赤色土 / 多良間 | 24.3520 | 124.1644 | Nagura south limestone terrace, pineapple |
   | S3 | Shimajiri Maji | 礫質暗赤色土 / 摩文仁 | 24.4645 | 124.1386 | Kabira hinterland, pineapple / fruit trees |
   | L1 | Lowland alluvial | 細粒強グライ土 / 名護 | 24.4160 | 124.2260 | Lower Miyara alluvium, paddy rice |
   | L2 | Lowland alluvial | グライ土 (下層有機質) / 伊差川 | 24.4070 | 124.1610 | Nagura valley gley, paddy + vegetables |
   | L3 | Lowland alluvial | 中粗粒褐色低地土 / 屋部 | 24.3580 | 124.2050 | Todoroki lower basin, vegetables |

   See `study_design/figures/ishigaki_soil_map_sample_stations.png` for the map overlay.

   - Collect ~2 kg topsoil (0–15 cm) + 5 bulk-density cores (100 cm³) per site; composite 5 auger cores within a 10 m × 10 m plot.
   - Total: 1 day by car for all 9 sites from Ishigaki city.
2. **SSD-based PNECs for the 3 compounds added by Kodama 2024** (BPMC, MEP, Malathion) — not in Onduka 2022 SSD analysis; will need literature compilation or delegated derivation.

---

# 8. Files generated

- `study_design/memo.md` — this document
- `study_design/references.md` — full reference list with DOIs
- `study_design/protocols/01_lab_OECD106_soil_sorption.md`
- `study_design/protocols/02_lab_OECD307_soil_degradation.md`
- `study_design/protocols/03_lab_OECD308_water_sediment.md`
- `study_design/protocols/04_lab_OECD316_photolysis.md`
- `study_design/protocols/05_field_hydrodynamic.md`
- `study_design/protocols/06_field_river_discharge.md`
- `study_design/protocols/07_field_passive_samplers.md`
- `study_design/protocols/08_field_ISCO_storm.md` (reference; unaffordable on 500 k/yr)
- `study_design/protocols/08.1_field_manual_grab_storm.md` (budget alternative, heavy-rain only)
- `study_design/protocols/08.2_field_DIY_autosampler.md` (DIY Arduino auto-sampler, unattended coverage)
- `study_design/protocols/09_field_drone_habitat.md` (reference; Mavic 3M unaffordable)
- `study_design/protocols/09.1_field_drone_habitat_minipro.md` (budget variant: Mini 3 Pro + Dronelink + WebODM)
- `study_design/protocols/10_lab_GUTS_pulse_exposure.md`
- `study_design/protocols/11_field_pond_sediment.md`
- `study_design/protocols/12_field_groundwater_karst.md` (karst springs + wells + SGD on Shimajiri Maji / Ryukyu Limestone — answers whether underground pesticide flux to reef is non-negligible)
