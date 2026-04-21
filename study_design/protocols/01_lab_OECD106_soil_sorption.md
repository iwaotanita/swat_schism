---
title: Protocol 01 — OECD 106 batch sorption on Okinawan soils
protocol_id: L1
linked_model_param: SWAT+ `koc`, `decay_s` (implicit), `sol_k` (via Kd)
---

# Objective
Determine equilibrium sorption isotherms (Freundlich K_f, 1/n; linear K_d; OC-normalized K_oc) of the 4 priority pesticides on the 3 dominant Ishigaki soil types, under tropical-relevant conditions.

# Rationale
Generic K_oc values (PPDB, Lewis et al. 2016) are derived mostly from temperate silicate/organic soils. Kunigami Maaji cluster (kaolinite, low OC), Shimajiri Maji (calcareous, on 琉球石灰岩), and Ishigaki lowland alluvial (gley + brown, river-valley) are not represented. Without local K_d values, the SWAT+ pesticide module is effectively uncalibrated for Ishigaki.

**Correction 2026-04-21:** an earlier draft listed "Jaagaru" as one of the three soils. MLIT 土壌図 verification shows zero 灰色台地土 polygons on Ishigaki — Jaagaru is a main-island Okinawa soil and has been replaced here with **lowland alluvial** (dominant in Miyara / Nagura / Todoroki river valleys).

# Targets
- **Compounds (4):** fipronil, diuron, metribuzin, diazinon.
- **Soils (3):** Kunigami Maaji cluster, Shimajiri Maji, lowland alluvial — sampled from 3 field sites per soil type (9 composite field samples; combined within soil type to one bulk working soil). Site coordinates in `study_design/memo.md` §7 Still-open items.

# Reference guideline
OECD Guideline 106 (adopted 2000): *Adsorption-Desorption Using a Batch Equilibrium Method*. DOI: 10.1787/9789264069602-en.

# Materials
- Analytical standards (≥98 %): fipronil, diuron, metribuzin, diazinon. Isotope-labelled internal standards (diuron-d6, atrazine-13C3 already in your Onduka/Kodama SOP).
- 0.01 M CaCl₂ in Milli-Q water (background electrolyte).
- Soil (air-dried, 2 mm sieved, bulk-homogenized per soil type). Characterise: organic C (Walkley-Black or TOC analyser), pH (1:2.5 H₂O), CEC (ammonium acetate), texture (laser diffraction), free iron (DCB), clay mineralogy (XRD).
- 50 mL glass centrifuge tubes with PTFE-lined caps.
- End-over-end shaker (rotator), ~20 rpm.
- Refrigerated centrifuge (4000 × g capable).
- 0.45 µm PTFE syringe filters.
- LC-MS/MS (as per Onduka et al. 2022 SOP — internal-standard correction).

# Workflow

## Step 1 — Preliminary tests
- **Mass / volume optimization**: soil:solution ratios of 1:1, 1:5, 1:10, 1:25, 1:50 (w/v). Choose ratio giving 20–80 % sorption at the nominal mid concentration. For high-K_oc fipronil on Kunigami Maaji, expect 1:50; for low-K_oc 2,4-D (if you add it), expect 1:1–1:5.
- **Equilibration kinetics**: run 4-point kinetics (2, 6, 24, 48 h). Equilibrium declared when Δ < 5 % between last two points. Most pesticides reach equilibrium by 24 h.
- **Stability blank**: pesticide in 0.01 M CaCl₂ only, 24 h — verify <10 % loss to glass walls / degradation.

## Step 2 — Sorption isotherm (5-point)
Nominal initial concentrations per compound (choose based on Onduka/Kodama observed max × 10 as upper bound; adjust for solubility):

| Compound | C_0 nominal (µg L⁻¹) |
|---|---|
| Fipronil | 10, 50, 200, 1000, 5000 |
| Diuron | 20, 100, 500, 2500, 10000 |
| Metribuzin | 20, 100, 500, 2500, 10000 |
| Diazinon | 20, 100, 500, 2500, 10000 |

For each compound × soil × concentration:
1. Weigh soil (oven-dry equivalent) into tube.
2. Add 0.01 M CaCl₂ pre-spiked with pesticide to target ratio (e.g. 2 g soil + 20 mL spiked solution = 1:10).
3. Cap, shake end-over-end 24 h at 20 ± 2 °C (laboratory ambient). **Also replicate at 28 °C** for half of the compound-soil combinations to characterise temperature sensitivity (tropical relevance).
4. Centrifuge 4000 × g × 15 min.
5. Supernatant → 0.45 µm filter → autosampler vial. Analyse by LC-MS/MS within 48 h (or freeze).
6. **Replicates**: 3 per concentration-soil-compound cell.
7. **Blanks**: soil-only (no pesticide), solution-only (no soil), at each concentration.

## Step 3 — Desorption (single step — OECD 106 §33 minimal path)
After supernatant removal, replace with equal volume of fresh 0.01 M CaCl₂, re-equilibrate 24 h, analyse. Compute desorption K_d_desorb; hysteresis ratio H = K_d_desorb / K_d_sorb.

## Step 4 — Data reduction
- Sorbed concentration: C_s (mg kg⁻¹) = (C_0 − C_eq) · V / m_soil.
- Fit **linear**: C_s = K_d × C_eq
- Fit **Freundlich**: log C_s = log K_f + (1/n) · log C_eq
- Report with 95 % CI.
- OC-normalise: K_oc = K_d / f_OC.
- Compare to PPDB (Lewis et al. 2016) K_oc.

## Step 5 — QA/QC (per OECD 106 §29–32)
- Mass balance ≥ 90 % (else re-run).
- Analytical blank < LOD.
- Isotope-labelled IS recovery 70–120 %.
- Replicate CV < 15 %.
- Record all raw data in a single-study SOP-bound notebook (physical) + backed-up spreadsheet.

# Duration
| Phase | Time |
|---|---|
| Soil sampling + characterisation | 3 weeks |
| Preliminary kinetics | 2 weeks |
| Full sorption + desorption runs | 4 weeks (4 cpd × 3 soils × 5 conc × 3 rep + duplicate temps ≈ 270 samples) |
| LC-MS/MS analysis (Onduka lab) | 2 weeks |
| Data reduction + write-up | 2 weeks |
| **Total** | ~3 months |

# Outputs → SWAT+
Write to `pest.pst`:
- `koc` = K_oc (per pesticide; weight-averaged across soil types by area from landuse map, or set per HRU if SWAT+ allows spatial assignment).
- Linear `sol_kp` or Freundlich 1/n if SWAT+ pesticide module version supports non-linearity.

# Key references
- OECD 2000 Guideline 106 (see references.md §5).
- Wauchope et al. 2002 *Pest Manag Sci* 58: 419 — authoritative review.
- Celis et al. 1997; Spark & Swift 2002 — clay/OM sorption mechanisms.
- Lewis et al. 2016 — PPDB benchmark values.
