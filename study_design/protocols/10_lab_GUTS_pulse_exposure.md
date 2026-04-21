---
title: Protocol 10 — Pulsed-exposure toxicity test (GUTS-TKTD calibration)
protocol_id: L6
linked_model_param: TKTD rate constants (k_in, k_out, k_r, z / α, m_w) per pesticide × species
---

# Objective
Measure pulsed-vs-continuous survival (and sublethal Fv/Fm for photosynthetic organisms) response of indicator species to the 4 priority pesticides, in a design compatible with GUTS-SD, GUTS-IT, and full-damage GUTS model fitting.

# Reference frameworks
- Jager et al. 2011 *ES&T* 45: 2529 — GUTS core.
- Ashauer et al. 2016 *Sci Rep* 6: 29178 — species × exposure pattern sensitivity.
- EFSA PPR 2018 — regulatory-grade protocol.
- Jager & Ashauer 2018 — GUTS e-book with case studies.
- OECD 202 / 211 / 218 / 219 — baseline chronic test guidelines (use as scaffolding, extend to pulsed).

# Study matrix

| Functional group | Indicator | Primary pesticide | Secondary |
|---|---|---|---|
| Coral (branching) | *Acropora tenuis* | Diuron | Metribuzin |
| Seagrass | *Thalassia hemprichii* | Diuron | Metribuzin |
| Epifaunal crustacean | Amphipod (*Ampithoe* sp. — same as Kodama 2024) | Fipronil | Diazinon |
| Epifaunal mollusc (optional) | Gastropod (*Cerithium* sp. or *Trochus*) | Fipronil | — |

Minimum experimental scope for KAKENHI term: 4 species × 2 pesticides = 8 full GUTS calibrations.

# Experimental design per species × pesticide

## Concentration × regime matrix (5 × 3 × 5 = 75 units)

| Concentration × LC50_literature | Regime A: continuous 28 d | Regime B: 24-h pulse × 4 | Regime C: 4-h pulse × 8 |
|---:|---|---|---|
| 0 (control) | 5 reps | 5 reps | 5 reps |
| 0.1 × LC50 | 5 reps | 5 reps | 5 reps |
| 0.3 × LC50 | 5 reps | 5 reps | 5 reps |
| 1.0 × LC50 | 5 reps | 5 reps | 5 reps |
| 3.0 × LC50 | 5 reps | 5 reps | 5 reps |

**Matching AUC**: Regimes A, B, C deliver the same total (concentration × time) exposure. This is the key to extracting *k_r*.

## Test-unit setup
- **Coral**: 300 mL glass bowls, filtered seawater, 1 coral fragment (2 cm), flow-through at 100 mL min⁻¹ with mixing chamber; temperature 27 ± 1 °C; light 150 µmol m⁻² s⁻¹ 12:12.
- **Seagrass**: same as coral but 3 ramets per unit, 1 L aquaria.
- **Amphipod**: 200 mL beakers, 10 individuals per replicate.

## Pulse delivery
- Option 1 — **Flow-switching**: peristaltic pump switched between clean-water reservoir and spiked reservoir. Best for crisp pulses; hardest logistically.
- Option 2 — **Batch replacement**: full 100 % water change at start/end of pulse — acceptable if timing ≤ 10 % of pulse duration.
- Option 3 — **Spike+dilution**: for 24-h pulse, spike then 100 % clean water change at t=24 h.

Verify actual exposure profile by collecting water samples at 0, 30 min, 1 h, 2 h, 4 h, 6 h, 12 h, 24 h, end — measure on LC-MS/MS. Real concentration profile (not nominal) is used for TKTD fit.

## Duration
28 d for all regimes.

## Endpoints
- **Mortality/survival**: observed daily.
- **Fv/Fm** (corals, seagrass): PAM fluorometer (Diving-PAM or Junior-PAM) every 48 h. For pulsed regimes: measure pre-pulse, 4 h into pulse, immediately after pulse, 24 h post, 72 h post — this captures damage-and-recovery kinetics.
- **Growth** (seagrass): leaf-elongation marking weekly (Zieman 1974 method).
- **Behaviour** (amphipod): swimming activity score day 7, 14, 21, 28.

## Replication & blocking
- 5 biological replicates per cell (5 × 15 = 75 units × 8 species-pesticide = 600 units total).
- Randomised position in incubator; block by incubator shelf.

# Analysis / TKTD fit

## Data structure
For each replicate: vector of survival counts at each day; vector of Fv/Fm measurements; paired with measured (not nominal) C(t).

## Software
- **`morse` R package** (Baudrot et al. 2018) — most user-friendly in R.
- **openGUTS desktop** (free, EFSA-endorsed).
- **BYOM in MATLAB** — for full damage-based GUTS and TKTD flexibility.

## Model outputs per species × pesticide
- GUTS-SD parameters: k_d (scaled-damage dissipation rate), m_w (median killing threshold), b_w (killing rate), h_b (baseline mortality).
- GUTS-IT alternative parameters.
- Scaled-damage full GUTS: k_in, k_out, k_r, z, α.
- Rank GUTS-SD vs GUTS-IT by AIC / WAIC.

# QA/QC
- Control survival > 90 % across 28 d (baseline hazard h_b).
- Water quality daily: T, S, pH, dissolved O₂.
- Weekly TOC (coral cultures sensitive).
- Positive control: a known LC50 reference chemical (e.g. 3,5-dichlorophenol per OECD 202) run each test cycle.
- Coral collection: CITES / Washington Treaty considerations for *Acropora*; use aquaculture-derived fragments if possible.

# Duration
~3 months per species × pesticide (including acclimation + test + analysis). Plan phased across 12 months with 2 ongoing at any time.

# Outputs
- TKTD parameter tables per species × pesticide (point estimates + 95 % credible intervals).
- Source data for paper: "Pulsed pesticide exposure risk to Ishigaki coral reef and seagrass systems: a GUTS-TKTD framework."
- Directly fed into the spatial risk-mapping workflow (study memo §5.7).

# Key references
- Jager et al. 2011; Ashauer et al. 2016; EFSA PPR 2018 — GUTS framework (see references.md §11).
- Jones & Kerswell 2003; Negri et al. 2005; Cantin et al. 2007 — diuron × coral continuous studies (anchor your comparison).
- Wirth et al. 2004 — fipronil × estuarine epifauna.
- Haynes et al. 2000 — diuron × tropical seagrass.
- Ashauer et al. 2007 — first pulsed-exposure ETM paper.
- Baudrot et al. 2018 — `morse` package.
- Genty, B., Briantais, J.M., Baker, N.R. (1989). The relationship between the quantum yield of photosynthetic electron transport and quenching of chlorophyll fluorescence. *Biochim Biophys Acta* 990: 87–92 — Fv/Fm basis.
- Zieman, J.C. (1974). Methods for the study of the growth and production of turtle grass. *Aquaculture* 4: 139–143.
- OECD 202, 211, 218, 219 — baseline aquatic toxicity guidelines.
