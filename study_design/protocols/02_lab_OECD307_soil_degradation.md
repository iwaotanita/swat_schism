---
title: Protocol 02 — OECD 307 aerobic soil degradation
protocol_id: L2
linked_model_param: SWAT+ `hlife_s`, `decay_s`
---

# Objective
Measure first-order (or biphasic) degradation half-lives of the 4 priority pesticides in the 3 Ishigaki soils under aerobic conditions at tropical temperatures (25 °C and 30 °C).

# Reference guideline
OECD Guideline 307 (2002): *Aerobic and Anaerobic Transformation in Soil*. DOI: 10.1787/9789264070509-en.
FOCUS kinetics guidance (2006) for degradation-kinetics fitting.

# Rationale
Half-lives in tropical/subtropical field conditions can differ by 2–5× from temperate lab values (Sheikh et al. 2012 for diuron; Gunasekara et al. 2007 for fipronil). Kunigami Maaji cluster has low OM → slower microbial co-metabolism; Ishigaki lowland alluvial (gley + brown) has seasonally reducing conditions that can shift fipronil transformation pathways. No published OECD 307 study exists on Ishigaki soils for our target compounds.

**Correction 2026-04-21:** the earlier version referenced "Jaagaru" as a high-clay soil with redox implications. Jaagaru does not occur on Ishigaki (MLIT 土壌図 = 0 polygons for 灰色台地土). Replaced with the Ishigaki-relevant **lowland alluvial** category, which is where the redox-driven fipronil transformation argument actually applies on this island.

# Targets
- 4 compounds × 3 soils × 2 temperatures = **24 incubation conditions**, each with 7 time-points and triplicates.

# Materials
- Field-moist soils (≤2 mm sieved, sampled within 2 weeks of start; hold at 4 °C). Moisture brought to 60 % of maximum water-holding capacity (WHC).
- Incubators set to 20 ± 1, 25 ± 1, 30 ± 1 °C (choose 25 + 30; 20 optional for FOCUS Arrhenius).
- 250 mL amber glass jars with aeration caps (loose PTFE).
- Separate jars for each time-point × replicate (sacrificial sampling).

# Workflow

## Step 1 — Soil preparation
- Determine WHC (Pressure plate or fast centrifuge method).
- Pre-incubate at target temperature for 7 d to stabilise microbial activity (OECD 307 §15).
- Measure microbial biomass C (chloroform fumigation-extraction) pre and post.

## Step 2 — Spiking
- Prepare acetone stock solutions of each pesticide.
- Spike at application-relevant concentration: 1 mg kg⁻¹ soil (equivalent to ~1 kg ha⁻¹ distributed in top 5 cm) — well below solubility and below inhibitory concentration.
- Apply to a 100 g sub-aliquot, mix thoroughly, then combine with remaining soil to achieve homogeneity.
- Allow acetone to evaporate under fume hood < 30 min.

## Step 3 — Incubation + sampling
Time-points: 0 (2 h after spike), 1, 3, 7, 14, 30, 60, 90, 180 d.
- At each time, sacrifice 3 jars (replicates) per condition.
- Extract: acetone/water (80:20), sonicate 15 min, shake 60 min, centrifuge, aliquot to SPE C18, eluate to LC-MS/MS vial.
- Internal standards: diuron-d6 (universal), plus pesticide-specific where available.

## Step 4 — Kinetics fitting
- Fit **SFO** (single first-order): C(t) = C_0 × exp(−k × t); DT50 = ln(2)/k.
- Fit **FOMC (Gustafson–Holden biphasic)**: C(t) = C_0 × (t/β + 1)^(−α). Useful when biphasic.
- Fit **DFOP**: two populations.
- Choose best per FOCUS (2006) §8 — goodness-of-fit (χ², visual) and parameter CI.
- Extract DT50 and DT90 per condition.

## Step 5 — Temperature extrapolation (optional)
If measurements at 25 and 30 °C show consistent ratio, extrapolate to SWAT+ time step using Arrhenius: k(T) = k(T_ref) × exp(E_a/R × (1/T_ref − 1/T)). Use default E_a = 65.4 kJ mol⁻¹ (FOCUS 2006) if insufficient data.

# QA/QC
- Mass balance check at day 0 (spike recovery 80–110 %).
- Sterile control (autoclaved soil) at 3 time-points per compound — distinguishes abiotic vs biotic degradation.
- Water-only control to detect glassware/air loss.

# Duration
6 months (180-d incubation). Plan start: early dry-lab work now, incubation begin month 2.

# Outputs → SWAT+ / fate model
- `hlife_s` = DT50 per pesticide (select representative soil — area-weighted, or per-HRU).
- Optional: `hlife_f` from a parallel foliar dissipation study (Protocol 05, optional).
- Biphasic parameters available for a more mechanistic pesticide fate extension if SWAT+ version supports it (DFOP in SWAT+ as of v67+ via modified source).

# Key references
- OECD Guideline 307 (2002).
- FOCUS (2006) Degradation Kinetics. EC Sanco/10058/2005.
- Gunasekara et al. 2007 — fipronil fate.
- Sheikh et al. 2012 — diuron half-life range 90–180 d in tropical conditions.
- Walker, A. (1974). A simple model for predicting pesticide persistence in soil. *J Environ Qual* 3: 396. (Classic water/temperature correction.)
