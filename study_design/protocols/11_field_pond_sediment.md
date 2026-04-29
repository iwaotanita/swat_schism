---
title: Protocol 11 — On-farm pond sediment pesticide residues (沈砂池)
protocol_id: F5
linked_model_param: SWAT+ pond-object `trap_eff`, `pond_sed_init` (pesticide); risk adjustment for reef-bound load from agricultural sub-basins
---

# Objective
Quantify sediment-phase and pore-water residues of the 11 target pesticides in the largest on-farm sediment-retention ponds (沈砂池) on Ishigaki, to (i) parameterise SWAT+ pond objects with site-specific trap-efficiency + back-partitioning kinetics, and (ii) flag ponds that may act as secondary chronic sources of pesticides reaching the reef during storm overflow.

# Rationale
Ishigaki has dozens of small farm ponds sited specifically to intercept 赤土 (red-soil) runoff under the **Okinawa Prefecture 赤土等流出防止条例 (1995)** — many sit at the downslope edge of sugarcane, pineapple, and 普通畑 fields. These ponds affect pesticide dynamics bidirectionally:

- **Sink**: sediment-bound hydrophobic compounds (fipronil K_oc 700–1000; diuron 480) partition into settled sediment, reducing downstream load.
- **Extended residence time → degradation**: for short-t½ compounds (DDVP, MEP, BPMC, malathion, 2,4-D) a pond residence of days-to-weeks can remove > 80 % of the inflowing load.
- **Source**: pond bottom sediments accumulate residue over years; storm overflow can flush the upper water column as an acute pulse; reductively-transformed metabolites (e.g., fipronil sulfide) can persist and re-equilibrate.
- **Direct drift / aerial deposition** onto the open pond surface.

None of these processes is captured by a stream-only grab-sample programme. The ponds therefore constitute both an **SWAT+ parameterisation gap** and a **monitoring blind spot**.

The CLI watershed pipeline (`watersheds_wbt.py`) produces `ponds.geojson` with per-pond `contributing_area_km2`, `ag_fraction`, `area_ha`, and a 2-class label (`reservoir` for KSJ-registered on-stream impoundments / `pond` for off-stream agricultural sediment basins). The sampling target set for this protocol is the **`pond` class (intercepts agricultural HRU runoff) plus selected `reservoir` polygons whose immediate sub-basin drains agricultural land** (e.g., Maezato, Nagura).

# Targets

## Compounds
All 11 targets (2,4-D, bromacil, diuron, metribuzin; DDVP, diazinon, DMTP/methidathion, fipronil, BPMC/fenobucarb, MEP/fenitrothion, malathion) in **both sediment and water phases**. Include the three fipronil transformation products (sulfide, sulfone, desulfinyl) — they dominate total fipronil mass in anaerobic sediments.

## Sites — 5 ponds, selected from `ponds.geojson`
Selection criteria applied in order:
1. `class = pond` (off-stream, ag-fraction filter already applied during classification) — first 3 by `contributing_area_km2` descending.
2. `class = reservoir` whose immediate / first downstream sub-basin drains > 50 % agricultural land — up to 2 additional sites (Maezato, Nagura — receive field pesticide input despite city-supply role).
3. If criterion 1 yields fewer than 3 ponds at the current stream-threshold setting (intermittent-stream classification can shrink the off-stream pond count), augment from the `dams_reservoirs.geojson` raw set with manual ag-fraction QC.

Candidate shortlist (re-confirm from `ponds.geojson` at trip planning):
| Priority | Nominal name | Rationale |
|---|---|---|
| S1 | largest off-stream `pond` #1 (Miyara block) | highest pesticide-delivery drainage |
| S2 | largest off-stream `pond` #2 (Nagura block) | mixed mango + sugarcane |
| S3 | largest off-stream `pond` #3 (Todoroki block) | pineapple-dominant slope |
| S4 | Maezato Dam (KSJ `reservoir`, on-stream) | long residence, reference for reductive metabolites |
| S5 | small isolated pond in sugarcane block (manual pick) | direct-drift reference, no runoff pathway |

# Materials
- Gravity corer (Wildco / Rigo; 6 cm ID acrylic liner) or Ekman grab for shallow ponds < 1 m depth. Pre-cleaned with acetone + hexane.
- PTFE-lined core extruder.
- Pre-combusted (450 °C, 4 h) glass jars, 250 mL, Al-foil-lined lids.
- 1 L amber-glass bottles for pond surface water.
- Teflon-bladder / peristaltic pump with PTFE tubing for pore-water extraction (Rhizon sampler alternative: Rhizon CSS 5 cm PES filter).
- YSI multi-parameter probe (pH, EC, DO, ORP, T) — ORP is critical for Eh-controlled metabolite interpretation.
- Handheld GPS (meter accuracy sufficient; site locations are vector-fixed).
- Dry ice for transport; −20 °C freezer for short-term storage; −80 °C for long-term if sulfide/desulfinyl speciation is required.

# Reference guidelines
- **Sediment sampling**: USGS *Field Techniques for Bed-Sediment Sampling* (Edwards & Glysson 1999); ISO 5667-12:2017 (water quality — sediment sampling).
- **Sediment pesticide extraction**: US EPA Method 3545A (pressurised fluid extraction) or Method 3550C (sonication) + Method 8270E (GC-MS) / 1694 (LC-MS/MS).
- **Pore-water extraction**: Seeberg-Elverfeldt et al. 2005 (Rhizon samplers, *Limnol. Oceanogr. Methods* 3: 361).
- **Fipronil metabolite speciation**: Gunasekara et al. 2007 (*J. Pestic. Sci.* 32: 189).

# Workflow

## Per-pond field protocol (allow 90 min per pond)

1. **Surface water grab**: 1 L amber bottle, 10 cm depth at pond outlet AND inlet (pair sample).
2. **Multi-parameter profile**: T, pH, EC, DO, ORP at 0, 25, 50, 100 cm depth (if pond > 1 m).
3. **Sediment cores**: three 20 cm gravity cores spaced ≥ 5 m apart, near the inlet, centre, and outlet. If pond is too shallow, substitute Ekman grabs of the surface 0–5 cm.
4. **Core sectioning on-site** (field-folding table, clean Al-foil): 0–2, 2–5, 5–10, 10–20 cm depth slices. Transfer to pre-cleaned glass jars, label, freeze on dry ice.
5. **Pore water** (optional, from a 4th dedicated core or in-situ Rhizon): 0–5 cm and 5–20 cm composites, 20–50 mL each, filtered at 0.45 µm in the field.
6. **Pond geometry**: measure max depth at ≥ 5 points (or use drone bathymetry if available from Protocol 09). Photograph inlet, outlet, freeboard.
7. **Chain-of-custody** — photo, GPS waypoint, pond_id from `ponds.geojson`.

## Lab analytical workflow
- **Sediment characterisation** (per slice): dry weight (105 °C, 24 h), OC (Walkley-Black or TOC analyser), particle size (laser diffraction), Fe/Mn oxides (DCB) — needed for normalising sorption and interpreting reductive metabolite signal.
- **Sediment extraction**: EPA 3545A with 1:1 acetone:hexane (OPs + fipronil parent) AND 100 % methanol (polar urea herbicides + 2,4-D). Surrogate: atrazine-d5, diuron-d6. Dual-phase extraction recommended because no single solvent covers log K_ow from 2 to 5.
- **Clean-up**: GPC (for OPs in high-OC sediments) + SPE (Florisil or HLB) if needed.
- **Analysis**: LC-MS/MS for urea herbicides, 2,4-D, fipronil + metabolites, triazinone; GC-MS/MS for OPs and BPMC. Exact same transitions as Onduka/Kodama SOP — ensures inter-comparability with coastal surface-water datasets.
- **Water phase**: identical to Protocol 08 (storm grab) — SPE then LC-MS/MS + GC-MS.

# Sampling schedule
Piggybacks on existing field trips:

| Trip | Timing | Pond sampling |
|---|---|---|
| A | July (wet-season peak) | S1, S2, S3 — captures fresh input after early-season applications |
| B | January (dry season) | S1, S4 — reference for "in-storage" residue + reductive metabolites |
| C (optional) | March–April (pre-monsoon) | S5 — direct-drift only, isolated from runoff |

Minimum sample count per pond per trip: 3 cores × 4 depths + 2 water = 14 samples per pond-trip. S1 (2 trips) + S2 + S3 + S4 = 6 pond-trips × 14 = 84 samples; + S5 (1 trip) ≈ **100 samples/year**, well within LC-MS/MS + GC-MS throughput when batched with storm-grab work.

# QA/QC
- **Field blanks**: empty jar carried through field handling.
- **Trip blanks**: methanol-filled bottle transported sealed.
- **Duplicates**: every 10th core (expect CV < 35 % for sediment residues — naturally higher than water).
- **Matrix spikes** at 100 ng g⁻¹ dry weight for each compound class — recovery target 50–120 %.
- **Method blanks** per batch.
- **Reference material**: NIST SRM 1944 (contaminated sediment) for OPs; in-house certified lab spike for fipronil / phenylurea.
- **LOQ target**: 1 ng g⁻¹ dry weight (sediment), 0.1 ng L⁻¹ (pore water). Achievable with 10 g wet sediment extract concentrated to 1 mL.

# Outputs
- `pond_sediment_results.csv` — pond_id, depth_cm, compound, residue (ng/g dw), f_oc, Fe/Mn, Eh.
- `pond_water_results.csv` — pond_id, inlet/outlet, compound, conc (ng/L).
- Per-pond fact sheet (auto-generated): geometry + photo + residue depth profile.

# How the data feed the model
1. **SWAT+ pond-object parameters per sub-basin**
   - `trap_eff` (fraction of incoming pesticide retained): derived from pond-layer residues ÷ (pond-layer + outlet-water).
   - `pond_sed_init` (initial pesticide mass on sediment): sum over depth profile × bulk density × pond footprint area.
   - `pond_release_rate` (back-partitioning): tuned to reproduce dry-season baseline concentrations at downstream outlets.
2. **Risk adjustment**: for each compound, compute the pond-stored mass vs. annual inflow. If storage > 1 yr of typical inflow → flag the pond as a chronic-source risk; overflow pulse scenarios get special attention in the SCHISM+TKTD run.
3. **Validation of delivery ratios**: compare measured sub-basin-outlet load (passive sampler, Protocol 07) + pond-storage change → mass-balance check on SWAT+ pesticide routing.

# Key references
- Omija T. 2004 *Int. J. Sediment Res.* — Okinawa 赤土 settling-pond BMP.
- Seeberg-Elverfeldt et al. 2005 *Limnol. Oceanogr. Methods* 3: 361 — Rhizon pore-water sampling.
- Gunasekara et al. 2007 *J. Pestic. Sci.* 32: 189 — fipronil metabolite chemistry.
- Chopra et al. 2010 *J. Environ. Monit.* 12: 394 — pesticide partitioning in farm-pond sediment.
- Ishigaki City / Okinawa Prefecture 赤土等流出防止条例 implementation reports (1995–present).
- Onduka et al. 2022 *Reg. Stud. Mar. Sci.* 54: 102473 — Ishigaki coastal pesticide SSD / RCR.
- Kodama et al. 2024 *Mar. Pollut. Bull.* — Ishigaki coastal monitoring methods (method continuity).
