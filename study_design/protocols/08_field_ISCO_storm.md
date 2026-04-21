---
title: Protocol 08 — Event-triggered auto-sampler for storm pulse characterization
protocol_id: F4
linked_model_param: direct validation of SCHISM pulse-event simulation; input data for pulsed TKTD
---

# Objective
Capture sub-hourly pesticide concentration time series during storm/typhoon events at Todoroki river mouth (and optionally 1 coastal site) — the unique dataset needed for pulsed TKTD model calibration.

# Rationale
No published dataset captures hourly-scale pesticide pulses for Ishigaki. Onduka 2022 (monthly grabs) and Kodama 2024 (one sampling day) cannot characterise rising/falling-limb kinetics. GUTS-TKTD calibration for pulsed exposure requires resolution of ≤1 h during high-concentration events.

# Instrument
- **Teledyne ISCO 6712** Full-Size Portable Sampler with 24 × 1 L glass bottles — the standard for pesticide grab-equivalent composite sampling.
- Alternative budget option: **ISCO GLS** compact, 1 × 10 L composite bottle — cheaper but loses event time-resolution, not recommended.
- **Water-level trigger**: HOBO U20L on bubbler or pressure module → ISCO digital input.
- **Rain gauge** (tipping bucket) co-located for event timing.
- Solar-panel + battery pack for extended autonomy during power-loss events.

# Siting
Primary: **Todoroki river mouth**, above tidal influence (upstream of salinity intrusion). Specific location to be selected to co-locate with existing 東工大 sampling point if known, else at a stable section with guaranteed deployment access.

Secondary (optional, if funding allows a second unit): Miyara river mouth.

# Permits
- Okinawa Prefecture river management section (河川管理者 permit for in-river installation).
- Land-owner consent for the bank-side equipment box.
- Coordinate with JF Ishigaki if near fisheries gear.

# Programming
- **Trigger mode**: water-level rise > 0.1 m above baseline within 1 h.
- **Sampling schedule post-trigger**:
  - Bottles 1–8: every 15 min (rising limb high resolution — 2 h total)
  - Bottles 9–16: every 30 min (4 h)
  - Bottles 17–24: every 1 h (8 h, falling limb)
  - Total event duration captured: ~14 h
- **Volume per bottle**: 1 L (sufficient for SPE C18 extraction of 11 target compounds with LOQ ≤ 1 ng/L per Kodama 2024 method).
- **Inter-event re-arm**: manual — user must visit to retrieve bottles + reset. Alternatively, 2 × 24-bottle carousels in parallel → second auto-cycle possible (cost-driven decision).

# Bottle preparation
- Pre-cleaned (MeOH rinsed, oven-dried) amber glass bottles with PTFE-lined caps.
- Pre-load each with **100 µL 50 mg L⁻¹ sodium azide** to inhibit microbial degradation until SPE processing (standard water-quality preservation).
- Label bottles with event ID + bottle number via laser-etched glass.

# Post-event workflow
1. Visit within 48 h of event end.
2. Retrieve bottles on ice.
3. Return to base lab; begin SPE within 72 h (or freeze at −20 °C for up to 1 month).
4. Onduka lab → LC-MS/MS per Onduka 2022 method § 2.2 as extended by Kodama 2024.
5. Pair with:
   - Water level Q(t) from Protocol 06 rating curve.
   - Rainfall R(t) from co-located gauge + AMeDAS.
   - SCHISM plume simulation for the same event.

# Expected event frequency
- Ishigaki typhoon season: 3–5 events per year (Jun–Nov).
- Frontal rains: 2–4 additional ≥ 50 mm events (May, Sep).
- Realistic capture rate: **3–5 events/year** = ~100 samples analysed.

# QA/QC
- Field blank bottle (MilliQ spiked into the ISCO line) per sampling round.
- Known-spike control in at least 1 bottle per event — assess preservation efficacy.
- Recovery surrogate: spike diuron-d6 / atrazine-13C3 as per Onduka/Kodama method.
- Chain-of-custody form per event.

# Safety & resilience
- Equipment enclosure rated IP66 minimum.
- Cables routed above likely flood level.
- Secondary memory backup on a smartphone retrieval app (ISCO Flowlink).
- Agreed emergency contact with Dr. Kodama + Dr. Onduka for sample-handoff.

# Outputs
- `isco_event_NNN.csv`: timestamp, Q, rainfall, bottle concentrations (11 compounds).
- Plot of **pulse concentration vs hydrograph limb** — the headline figure for your first paper.

# Key references
- Kodama et al. 2024 — compatible 11-compound LC-MS/MS method.
- Onduka et al. 2022 — SPE / LC-MS/MS SOP.
- Teledyne ISCO operation manual (Model 6712 Portable Sampler User Manual, 2020).
- USGS (2006). National Field Manual for the Collection of Water-Quality Data. Chapter A4: Collection of Water Samples.
