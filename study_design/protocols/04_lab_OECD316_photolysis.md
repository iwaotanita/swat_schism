---
title: Protocol 04 — OECD 316 aqueous photolysis
protocol_id: L4
linked_model_param: SCHISM pesticide tracer DT50_photo (surface water)
---

# Objective
Measure direct and indirect photolysis rate constants of the 4 priority pesticides in Ishigaki seawater under tropical-equivalent UV irradiance.

# Reference guideline
OECD Guideline 316 (2008): *Phototransformation of Chemicals in Water – Direct Photolysis*. DOI: 10.1787/9789264067585-en.

# Rationale
Ishigaki surface UV (≈6 kWh m⁻² d⁻¹ in June, ≈3 in December) exceeds temperate values. Diuron photolysis is well-studied (Okamura 2002; Giacomazzi & Cochet 2004), but fipronil → desulfinyl photoproduct has tropical-UV kinetics poorly characterised. Metribuzin and diazinon photolysis data are sparse.

# Targets
- 4 compounds × direct (pure water) + indirect (natural seawater with DOM, nitrate) = 8 conditions.

# Materials
- Solar simulator with AM1.5G filter (e.g. Atlas SUNTEST CPS+). Alternatively, outdoor exposure during sunny days with pyranometer logging — cheaper, but weather-dependent.
- Quartz-glass photolysis tubes (20 mL, stoppered).
- Filtered (0.2 µm) natural seawater from offshore reference + filtered Milli-Q as direct-photolysis control.
- Actinometer (p-nitroanisole/pyridine, Dulin & Mill 1982) for light dose calibration.
- Dark control bottles wrapped in aluminium foil — equivalent conditions.

# Workflow

## Step 1 — Calibration
- Run actinometer under simulator or outdoors → photon flux (E-day⁻¹ per nm band).
- Compare to Ishigaki surface UV (OMI satellite data or local pyranometer record).

## Step 2 — Experiment
- Prepare pesticide stock, spike pure water + seawater at 10 µg L⁻¹.
- Load 20 mL per tube, triplicate per time-point per condition.
- Expose: 0, 2, 6, 12, 24, 48, 96 h.
- Sacrificial sampling: all tube content → SPE → LC-MS/MS.
- Dark control at same time-points — distinguishes hydrolysis from photolysis.
- Measure fipronil metabolites (desulfinyl, sulfone) separately.

## Step 3 — Kinetics
- Fit first-order: C(t) = C_0 × exp(−k_p × t).
- Report: k_p (direct, pure water); k_p (indirect, seawater); DT50 under both.
- Quantum yield φ via actinometer normalization.

## Step 4 — Field-irradiance extrapolation
Convert to field DT50 using average Ishigaki irradiance (JMA/AMeDAS solar radiation; or OMI UVB).

# QA/QC
- Actinometer validation ±10 %.
- Dark control loss < 10 % over study duration.
- Blank (no pesticide) — check for interferences.
- Mass balance with metabolite sum for fipronil.

# Duration
~1 month including method development + analytical.

# Outputs → SCHISM GEN tracer
- Surface-water first-order DT50_photo per pesticide, modulated by depth (extinction of UV in turbid river plumes vs clear reef water).
- Metabolite branching fractions for fipronil.

# Key references
- OECD Guideline 316 (2008).
- Okamura 2002 *Wat Res* 36: 1589 — diuron.
- Giacomazzi & Cochet 2004 *Chemosphere* 56: 1021.
- Gunasekara et al. 2007 — fipronil desulfinyl pathway.
- Dulin, D., Mill, T. (1982). Development and application of an actinometer. *Environ Sci Technol* 16: 815–820.
