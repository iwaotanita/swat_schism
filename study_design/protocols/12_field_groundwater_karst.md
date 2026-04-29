---
title: Protocol 12 — Karst groundwater & submarine groundwater discharge (SGD) pesticide sampling
protocol_id: F6
linked_model_param: SWAT+ aquifer-pesticide flag (`pest_pcsk`, `pest_alpha`); SCHISM coastal pesticide BC bypassing channel network; karst-zone risk adjustment for Shimajiri Maji sub-basins
---

# Objective
Quantify pesticide concentrations in (i) limestone springs, (ii) shallow agricultural wells, and (iii) submarine groundwater discharge (SGD) on the Shimajiri-Maji / 琉球石灰岩 (Ryukyu Limestone) zone of Ishigaki, to determine whether underground flow constitutes a non-trivial pesticide pathway to the reef that the surface SWAT+ → SCHISM chain misses.

# Rationale — why a karst-specific protocol is needed

The default SWAT+ → SCHISM coupling routes all pesticide load through stream channels: rainfall → surface runoff + lateral flow → channel → river mouth → SCHISM ocean grid. Two physical realities on Ishigaki break this assumption for ~18 % of the island:

1. **Shimajiri Maji on Ryukyu Limestone (琉球石灰岩)** — the calcareous lowland terrace, primarily under sugarcane and pineapple, sits on highly permeable karstified Pleistocene reef limestone (Kawaraya & Sato 2003; Ishida et al. 2011). Recharge bypasses the surface drainage network, travels through solution-enlarged conduits and matrix porosity, and discharges either at coastal springs or as **submarine groundwater discharge (SGD)** at the reef edge (Umezawa et al. 2008 from main-island Okinawa; Tokoro et al. 2021 for the Ryukyu arc more broadly).
2. **SWAT+ default groundwater pesticide module is OFF.** The 2-aquifer baseflow (`gwflow`) is on, but `pest.gwflow` is not parameterised in any of the QSWAT+ default databases. Pesticides reaching the shallow aquifer are tracked as soil-profile leaching loss, then disappear from the mass balance.

If a non-negligible fraction of land-applied pesticide reaches the reef via this path, the model's coastal concentration prediction is biased low, and risk assessment under-counts chronic exposure to coral / seagrass downstream of karst sub-basins.

This protocol generates the data needed to **either** (a) parameterise the SWAT+ aquifer-pesticide module with site-specific α (gw-decay) and δ (gw-travel-time) values for Ishigaki Shimajiri Maji, **or** (b) impose an empirical karst-SGD pesticide boundary condition directly into SCHISM (mass per metre of coastline per day, by season, for each target compound).

The protocol piggybacks on Protocols 06 (river discharge), 07 (passive samplers), 08.x (storm grabs), and 11 (pond sediment) — same campaigns, same gear set, low marginal cost.

# Scope
- **Compounds:** all 11 targets (2,4-D, bromacil, diuron, metribuzin; DDVP, diazinon, DMTP/methidathion, fipronil + 3 metabolites, BPMC/fenobucarb, MEP/fenitrothion, malathion). Tier-A (fipronil, diuron, diazinon) reported with full QC; the others as monitoring screen.
- **Tracers (for partition between SWAT+ surface vs. groundwater pathway):** EC, ²²²Rn (radon-222 — natural SGD tracer), δ¹⁸O / δ²H (recharge source), NO₃⁻ (agricultural N co-tracer), Cl⁻, Ca²⁺, alkalinity (limestone-saturation index).
- **Geographic extent:** Shimajiri Maji + Ryukyu-Limestone polygons only — extracted from `study_design/figures/soil_map_*.png` source data + JGGS geology layer. Kunigami-Maaji highland and lowland-alluvial zones are NOT karst and are out of scope.

# Sites — three tiers (5 fixed sites total)

Use `swat_plus/data/watersheds/catchments.geojson` to flag sub-basins draining the Shimajiri/limestone polygon. Sites within those sub-basins:

## Tier 1 — Limestone springs (湧水) — 2 sites
Springs emerging at the contact between limestone and underlying impermeable material, or along fault lines. Pre-survey with PI + Okinawa Pref. 環境部 / local 字会 — many are well-known and protected.

| # | Candidate site | Location hint | Why |
|---|---|---|---|
| GW-S1 | Maezato / Ishigaki city karst margin | south foot of 前勢岳 | Discharges agricultural recharge from city-water dam zone |
| GW-S2 | Shiraho hinterland karst spring | east of 白保 | Drains pineapple terraces directly upslope of the fringing reef |

## Tier 2 — Shallow agricultural wells — 2 sites
Existing private / JA / experimental-station wells on Shimajiri Maji terraces actively used for irrigation or station monitoring. **Negotiate access through PI's local partners; offer joint-data agreement and copy of analytical results.**

| # | Candidate site | Land use upstream | Why |
|---|---|---|---|
| GW-W1 | Sugarcane field on Maezato terrace | sugarcane, ~80 % | Diuron + DDVP signal |
| GW-W2 | Pineapple field, Shiraho/Ohama hinterland | pineapple, ~70 % | Bromacil signal (pineapple-specific herbicide) |

## Tier 3 — Submarine groundwater discharge (SGD) at the reef — 1 site
At the most karst-exposed segment of the fringing reef, where ²²²Rn surveying is most likely to detect a fresh-water groundwater plume.

| # | Candidate site | Location hint | Why |
|---|---|---|---|
| GW-SGD1 | Shiraho lagoon, low-tide intertidal seep zone | seaward of GW-S2 / Shiraho | Direct karst → reef pathway; reef is highest-value receptor |

Site list to be finalised in PI joint-walkover before Trip A; coordinates and photographs added to `study_design/figures/karst_gw_sites.png` post-survey.

# Equipment

| Item | Source | Cost (JPY) |
|---|---|---:|
| Peristaltic pump + 1/4″ Teflon tubing for well purging | Already in Protocol 07 | 0 |
| HOBO U24 conductivity logger × 2 (springs) | Purchase | 90 000 |
| Submersible mini logger (level + T) for wells × 2 | Purchase | 80 000 |
| RAD-7 ²²²Rn-in-water analyser | **Borrow from Iwate-U or partner inst.** | 0 |
| Field water-quality meter (pH, EC, DO, T) | Already in Protocol 06 / 07 | 0 |
| Sample bottles, 1 L amber glass + 250 mL PE for stable isotopes | Purchase | 30 000 |
| Tedlar bags + activated-carbon trap for ²²²Rn-in-air, optional | Purchase | 25 000 |
| Cooler + ice + GPS + logbook | Already in Protocol 07 | 0 |
| Analytical (LC-MS/MS, 11 pesticides × 5 sites × 4 trips = 20 samples + 4 blanks + 4 QC) | Out-source to contract lab | ~600 000 |
| Stable-isotope δ¹⁸O / δ²H × 20 samples | Out-source | 60 000 |
| ²²²Rn analysis time (if RAD-7 borrowed) | — | 0 |
| **Total marginal cost (excluding shared gear)** | | **~885 000** |

If RAD-7 cannot be borrowed, drop Tier 3 (SGD) — Tiers 1 + 2 still answer the SWAT+ aquifer-module question. Budget without RAD-7 ≈ 700 000 JPY.

# Sampling schedule

Aligned with the 4-trip-per-year campaign already in Protocols 06–08:

| Trip | Season | Springs (GW-S1, S2) | Wells (GW-W1, W2) | SGD (GW-SGD1) |
|---|---|---|---|---|
| A | Late dry season (Apr–May) | grab + EC + ²²²Rn | grab after purge | walk-survey + ²²²Rn |
| B | Pre-typhoon early wet (Jun–Jul) | grab + EC | grab | — |
| C | Late wet / typhoon recovery (Sep–Oct) | grab + EC + ²²²Rn | grab | walk-survey + ²²²Rn |
| D | Mid-dry (Jan–Feb) | grab + EC | grab | — |

Plus **one event-triggered visit** to the spring sites within 7 d after a >50 mm rainfall event in trip-A or trip-C window — captures recharge-flush of pesticide pulse.

Continuous EC + level loggers at GW-S1, S2 and GW-W1, W2 record the full year between trips.

# Sampling procedure

## Springs (GW-S1, S2)
1. Locate the source pool / outflow before any disturbance; photograph + GPS.
2. Field meter: T, EC, pH, DO at the source; record discharge by bucket-and-stopwatch (≥ 3 reps).
3. Pesticide grab: 1 L amber, fill from below the surface with no headspace, stainless-steel ladle pre-rinsed with sample water; cap with Teflon-lined lid; on ice within 5 min.
4. ²²²Rn: pull 250 mL into an evacuated RAD-AQUA bottle, run through RAD-7 within 4 h (in-situ if possible) — short half-life (3.8 d) demands rapid analysis.
5. Stable isotopes: 60 mL HDPE, no headspace, no preservative, ambient.
6. Field blank from milli-Q taken to site, handled identically.
7. Logbook entry: weather, recent rainfall (AMeDAS), discharge, EC, observations.

## Shallow wells (GW-W1, W2)
1. Negotiate with owner; record usage history (irrigation? domestic? abandoned?).
2. Measure static water level; well log with depth, casing material, screen interval.
3. **Purge ≥ 3 well-volumes** with peristaltic pump or owner's existing pump; monitor EC + T + pH stabilization (Δ < 5 % over 3 readings).
4. Sample after stabilization: same bottles + protocol as springs.
5. Re-measure water level after sampling.
6. Annual dynamic test: pump 4 h while monitoring drawdown; rough hydraulic conductivity for SWAT+ aquifer parameterisation.

## SGD survey (GW-SGD1)
1. Low-tide reef-flat walkover during spring tide. Map seep zones by visible bubbling, chemocline, vegetation banding.
2. ²²²Rn-in-water transect: 5–10 stations along seep zone + 2 offshore reference, RAD-AQUA → RAD-7. Elevated ²²²Rn (> 5× ambient seawater ~0.5 dpm/L) confirms groundwater contribution.
3. Salinity transect from seep mouth seaward — fresh-water signature.
4. **Pesticide grab at the strongest-Rn station only** (cost control): 1 L amber, ice. Treat as compound-detection screen, not quantified flux.
5. Pair with adjacent seawater background grab for blank-correction.
6. Note: SGD pesticide flux cannot be calculated from a single grab — the goal here is **detection** (does the karst pathway actually deliver applied pesticide to the reef?). Quantification would require multi-day Rn-mass-balance, deferred unless detection is positive.

# Analysis

## Pesticides
- LC-MS/MS multi-residue (same method as Protocols 07, 08) for the 11 targets + 3 fipronil metabolites.
- Reporting limit ≤ 1 ng/L for Tier-A compounds in groundwater (well below freshwater ecotox PNECs but enough to detect the karst pathway).
- Hold time ≤ 7 d at 4 °C; freeze if longer.

## Tracers
- ²²²Rn: in-situ RAD-7 within 4 h.
- δ¹⁸O / δ²H: out-source IRMS; precision ±0.1 ‰ / ±1 ‰. Plot on Local Meteoric Water Line (Ueda 2014 Okinawa LMWL); offset diagnoses recharge season.
- NO₃⁻ + Cl⁻ + Ca²⁺ + alkalinity: standard ion chromatography + titration; gives carbonate-saturation index for limestone equilibration.

# Linkage to model

## Decision rule from results

The protocol's main analytical output is the answer to:

> **Does at least one Tier-A pesticide (fipronil, diuron, diazinon) appear in either the spring or the well samples at concentrations > 10 % of the median surface-channel concentration measured in Protocol 07 over the same season?**

| Outcome | Modelling response |
|---|---|
| **Negative across all 4 trips, all sites** | Karst pathway is sub-detection. Document as "groundwater pesticide flux negligible at present sampling resolution"; use surface-only SWAT+ → SCHISM coupling without modification. Re-evaluate if larger event-driven surveys later detect a pulse. |
| **Positive at springs only** | Karst recharge transports pesticides but they degrade / sorb before reaching the coast. Update SWAT+ aquifer pesticide module (`pest_pcsk` decay rate, `pest_alpha` partitioning) with site-derived values; no SCHISM-side change. |
| **Positive at SGD station** | Direct karst-to-reef delivery confirmed. Add an SGD pesticide line-source boundary to SCHISM along the relevant coastline segment, parameterised from the trip-mean concentration × estimated SGD flux (Tokoro 2021 typical Ryukyu values: 0.1–1 m³/m/d). |

## Aquifer-module parameter targets (if pursued)
| SWAT+ parameter | Source from this protocol |
|---|---|
| `gwq_deep` (deep aquifer return) | Spring discharge bucket measurements |
| `pest_lat_kd` | Cross-check with Protocol 01 K_d (calcareous Shimajiri Maji) |
| `pest_pcsk` (gw decay) | Compound-by-compound from spring concentration vs. inferred travel time (²²²Rn age) |
| `pest_alpha` (gw lag, days) | δ¹⁸O / δ²H seasonal damping vs. AMeDAS rainfall isotope record |

# Permits, ethics, safety
- Spring sites: Okinawa Prefecture 環境部 + local 字会 walkover before first sampling.
- Wells: written agreement with owner; share results.
- ²²²Rn: RAD-7 has an ionisation chamber, no radioactive source — no radiation licence needed.
- Reef walkover at low tide: tide tables, two-person rule, leave itinerary; abide by Shiraho marine-protected-area access rules.

# QA/QC
- Trip blank, field blank, equipment rinse blank — one set per trip per site type.
- Replicate sample (1 of every 5 sites) — same bottles, same time.
- Surrogate spike at lab: d3-diuron, d10-fipronil, common.
- Detection-limit revalidation per analytical batch.
- Cross-correlate spring + well + AMeDAS rainfall + dam outflow records — physical sense-check.

# Outputs
- `karst_groundwater_pesticide_<trip>.csv` — per-site, per-compound, per-trip concentrations + tracers.
- `karst_sites_metadata.csv` — coordinates, well logs, photos, owner contacts.
- `karst_pathway_decision.md` — annual update of the decision-rule table; feeds modelling-team milestone gate.
- If SGD-positive: `schism_sgd_pesticide_BC_v1.csv` — line-source forcing for SCHISM, by season and compound.

# Duration
- **Site selection + permit work**: 2026 Q2 (concurrent with Protocols 06–07 setup).
- **Logger installation**: Trip A (summer 2026).
- **Quarterly sampling**: 4 trips/year for ≥ 2 years to span typhoon-year variability.
- **Decision gate**: end of Year 1 (post-Trip-D) — first full annual cycle informs whether to extend, scale up, or downgrade.

# Key references
- Kawaraya & Sato 2003 *J Groundwater Hydrol* 45: 27 — Ryukyu Limestone karst hydrology.
- Ishida et al. 2011 *Hydrol Process* 25: 2541 — groundwater flow in raised coral reef terrace, Okinawa.
- Umezawa et al. 2008 *Estuar Coast Shelf Sci* 78: 791 — SGD-N pollution to Okinawa coral reef.
- Tokoro et al. 2021 *Sci Total Environ* 757: 144175 — SGD across Ryukyu arc (review).
- Ueda 2014 *Geochem J* 48: 263 — δ¹⁸O / δ²H Local Meteoric Water Line, Okinawa.
- Burnett et al. 2006 *Sci Total Environ* 367: 498 — ²²²Rn-based SGD methodology.
- Lewis et al. 2016 PPDB — generic groundwater leaching parameters (placeholder for `pest_pcsk` until refined here).
- Arnold et al. 2012 *Trans ASABE* 55(4): 1491 — SWAT pesticide-aquifer parameter definitions.
