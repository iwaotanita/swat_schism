---
title: Protocol 07 — Passive sampler deployment (POCIS + silicone + o-DGT)
protocol_id: F3
linked_model_param: time-integrated pesticide concentrations for SCHISM validation
---

# Objective
Obtain time-weighted average (TWA) concentrations of the 11 target pesticides at 8 Ishigaki coastal stations, 4 deployments per year, at low operator cost.

# Rationale
Grab samples capture only the moment they are taken; pesticide concentrations can vary by 2–3 orders of magnitude within hours of rainfall. Passive samplers integrate over the deployment (typically 14 d), giving a robust mean value unaffected by short-term sampling bias. Proven for all our polar + moderately polar target compounds.

# Sampler selection per compound class

| Compound | Sampler type | Justification |
|---|---|---|
| 2,4-D, bromacil, metribuzin, diuron, DCPMU | POCIS (pesticide config) | Polar, log K_ow < 4; proven uptake |
| Diazinon, DMTP, DDVP, MEP, malathion, BPMC | POCIS pesticide or silicone (overlap) | Mid-polar, run both where possible |
| Fipronil (+ sulfide, sulfone, desulfinyl) | Silicone sheet (SR) | More hydrophobic, K_ow ≈ 4.0 |
| All | o-DGT polar (optional) | Independent validation of POCIS |

POCIS: polycoated with **OASIS HLB** (triphasic configuration) or **Pharmaceutical configuration (pesticide version)** per Alvarez et al. 2004.

Silicone rubber sheet: 7.5 × 5 × 0.5 mm, Altesil or equivalent, pre-cleaned per Rusina et al. 2010 (Soxhlet ethyl acetate + methanol sequence) — commercial source: Exposmeter AB or DIY.

o-DGT: polyacrylamide hydrogel + XAD-4/HLB sorbent, per Chen et al. 2012 / Challis et al. 2016. Optional — deploy at a subset of sites to cross-validate POCIS TWA.

# Sampler preparation (lab, 1 week before deployment)
- POCIS: assemble in clean fume hood; 200 mg HLB between PES membranes (90 cm²); stainless steel canister. Pre-equilibrate in Milli-Q water 24 h.
- Silicone sheet: Soxhlet clean; spike with performance reference compounds (PRCs — deuterated PAHs; Booij et al. 2003) to back-calculate in-situ sampling rate.
- Store in air-tight aluminium foil pouches at −20 °C; transport in cooler.

# Sites (8 stations; coincident with hydrodynamic moorings where possible)

| # | Site | Why |
|---:|---|---|
| 1 | Miyara river mouth, 2 m depth | Dominant agricultural drainage east |
| 2 | Todoroki river mouth | Baseline continuity with 東工大 group |
| 3 | Nagura river mouth | Mixed land-use west + golf course |
| 4 | Shiraho reef lagoon (coral) | Coral impact reference |
| 5 | Kabira Bay mid (seagrass) | Seagrass impact reference |
| 6 | Ibaruma reef flat | North coast reference |
| 7 | Offshore (1 km from coast) | Control / ocean background |
| 8 | Small-stream mouth (Shiraho block) | Small-catchment signature |

# Deployment procedure
1. Rinse deployment cage in site seawater.
2. Insert samplers: 3 POCIS + 3 silicone sheets (triplicate; 1 for each compound class group) + 1 field blank (sealed sampler exposed only during deployment/retrieval handling).
3. Anchor cage at 1–3 m depth in a zone of continuous submersion (well below lowest astronomical tide).
4. Record start time, GPS, water depth, photos.

## Deployment duration
- **14 d** standard (Alvarez et al. 2004 recommendation).
- Record water temperature and flow during deployment — sampling rate depends on these.

# Retrieval and post-treatment
1. Retrieve; rinse in Milli-Q; photograph biofouling extent; place in pre-labelled aluminium pouch; freeze −20 °C.
2. Transport on dry ice to lab.
3. POCIS: disassemble; transfer sorbent; elute with 40 mL methanol; evaporate; reconstitute 1 mL methanol; LC-MS/MS.
4. Silicone: Soxhlet with ethyl acetate or methanol; concentrate; LC-MS/MS (or GC-MS for OPs).
5. Convert sorbed mass m to TWA concentration using sampling rate R_s (specific to compound + sampler):
   C_TWA (ng L⁻¹) = m / (R_s × t_deployment)
6. Adjust R_s for in-situ flow + temperature via PRC method (Booij & Smedes 2010 for silicone).

# QA/QC
- Field blanks (opened at deployment + retrieval, carried but never submerged) — report as background.
- Trip blanks — sealed pouches, carried for full deployment cycle, never opened in field.
- Triplicate deployment — CV < 30 % acceptable for passive sampling (higher variability than grabs is expected).
- LOQ per compound — ~0.05–1 ng L⁻¹ for 14-d deployment (depends on extraction volume).

# Schedule — 4 deployments per year

| Deployment | Timing | Piggyback |
|---|---|---|
| D1 | July (wet season peak) | Trip A (install moorings) |
| D2 | November (dry-to-wet transition) | local contact + mail-in |
| D3 | January (dry season) | Trip B |
| D4 | April (pre-monsoon) | local contact / brief visit |

Expected yield: 8 sites × 4 deployments × 11 compounds = 352 TWA datapoints per year.

# Outputs
- `passive_sampler_results.csv` — site, deployment, compound, TWA (ng/L), uncertainty.
- Direct model-validation targets for SCHISM 14-d averaged tracer output.

# Key references
- Alvarez et al. 2004 *ETC* 23: 1640 — POCIS.
- Mills et al. 2007 *J Environ Monit* 9: 1016 — review.
- Rusina et al. 2010 *Chemosphere* 77: 1272 — silicone polymer selection.
- Booij et al. 2003 *Chemosphere* 52: 1617 — PRC method.
- Booij & Smedes 2010 *ES&T* 44: 6789 — sampling rate estimation.
- Chen et al. 2012 *J Environ Monit* 14: 1523 — o-DGT.
- Challis et al. 2016 *Anal Chem* 88: 10583 — o-DGT polar config.
- Morin et al. 2012 *TrAC* 36: 144 — POCIS review.
