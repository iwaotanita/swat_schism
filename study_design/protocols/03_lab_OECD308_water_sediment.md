---
title: Protocol 03 — OECD 308 water-sediment fate
protocol_id: L3
linked_model_param: SCHISM sediment tracer K_d, water-sediment DT50
---

# Objective
Measure pesticide partitioning between seawater and two sediment types representative of Ishigaki coastal domain (reef carbonate sand, lagoon mud), including transformation pathways and mass balance.

# Reference guideline
OECD Guideline 308 (2002): *Aerobic and Anaerobic Transformation in Aquatic Sediment Systems*. DOI: 10.1787/9789264070523-en.

# Rationale
Coral-reef **carbonate sediment** behaves very differently from the siliceous/organic sediments used in most OECD 308 studies — the dominant sorption mechanism is surface complexation with Ca/Mg carbonates, not OC partitioning (Doong et al. 2008). Fipronil anaerobic transformation to fipronil sulfide (more toxic, more persistent) is established in freshwater sediment (Lin et al. 2009) but not for tropical marine lagoon mud.

# Targets
- 4 compounds × 2 sediment types = 8 systems, each aerobic with anaerobic comparison for fipronil.

# Materials
- **Reef carbonate sand**: collect from a pristine reef flat adjacent to a sampling site (Shiraho or Kabira), 0–5 cm; sieve 2 mm; air-dry to constant; store in glass.
- **Lagoon mud**: collect from a depositional lagoon bottom (Nagura or river-mouth accumulation), 0–5 cm; cold-store moist.
- Characterise both: OC, grain size, CaCO₃ %, redox potential, porewater chemistry.
- Filtered seawater from an offshore station (not from a polluted area), 0.45 µm filtered, stored at 4 °C.
- 500 mL glass reaction vessels with aeration manifold (O₂ for aerobic; N₂ purged for anaerobic).
- Dark incubators 25 °C.

# Workflow

## Step 1 — System setup
- 50 g dry-equivalent sediment + 300 mL seawater per vessel (1:6 w/v).
- Equilibrate 14 d at 25 °C before spiking (OECD 308 §23).
- Monitor pH, dissolved O₂, redox Eh.

## Step 2 — Spiking
- Apply pesticide to water phase at **100 µg L⁻¹** (or ¼ of solubility, whichever lower).
- Shake gently; allow partitioning.
- Day 0 sample = 1 h post-spike.

## Step 3 — Sampling (100-day incubation)
Time-points: 0, 1, 3, 7, 14, 30, 60, 100 d.
At each, sacrifice one replicate set (n=3 per time × condition):
- Decant water phase; measure volume; filter 0.45 µm → SPE → LC-MS/MS.
- Extract sediment: acetone/water 80:20 × 3, combine, SPE, LC-MS/MS.
- Compute mass balance.

## Step 4 — Metabolite quantification (fipronil only)
Target fipronil sulfide, sulfone, amide, desulfinyl in both phases (authentic standards from Dr. Ehrenstorfer). Tracks Kodama et al. 2024 caveat.

## Step 5 — Kinetics
- Compute DT50_water, DT50_total, DT50_sediment separately.
- Fit SFO on total-system mass; report per FOCUS (2006) level-3 (pesticide in water/sediment system) kinetics.
- Derive sediment–water partition coefficient K_p = C_sed/C_water at near-equilibrium (14 d usually).

# QA/QC
- Mass balance ≥ 90 % (with sealed vessels, volatilization trap on aeration outlet for fipronil, 2,4-D).
- Sterile control (autoclaved sediment + filter-sterilised seawater) for each condition.
- Analytical blanks.

# Duration
4 months including setup.

# Outputs → SCHISM + fate module
- K_p (sediment-water) → pesticide tracer settling / resuspension parameters.
- DT50_water → first-order loss term in SCHISM GEN tracer module.
- Metabolite branch parameters (fipronil) → multi-tracer formulation if implemented.

# Key references
- OECD Guideline 308 (2002).
- Lin et al. 2009 *J Agric Food Chem* 57: 8594 — fipronil stream sediment fate.
- Doong et al. 2008 *Mar Pollut Bull* 57: 846 — tropical sediment behaviour.
- Gunasekara et al. 2007; Weston & Lydy 2014; Shi et al. 2023 — fipronil metabolite toxicity.
