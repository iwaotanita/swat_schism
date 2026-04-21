---
title: Protocol 05 — Field hydrodynamic mooring (tide + current + T-S)
protocol_id: F1
linked_model_param: SCHISM elevation BCs, barotropic validation, baroclinic forcing
---

# Objective
Acquire time-series of sea-surface elevation, currents, and T-S at a geographically-distributed set of points around Ishigaki Island sufficient to validate SCHISM tidal and residual-flow reproduction across at least one spring-neap cycle per season.

# Instrument complement (available to PI)

| Instrument | Qty | Planned use |
|---|---:|---|
| Pressure / water-level logger (HOBO U20L-04 or RBR Solo³ D) | 4–6 (budget-new) | Tidal station |
| Atmospheric barometric logger (HOBO U20L-atm) | 1 | Pressure correction reference |
| Electromagnetic current meter (existing) | 1 | Reef pass tidal ellipse |
| Propeller current meter (existing) | 1 | River rating (see protocol 06) |
| Conductivity-Temperature-Depth logger (existing T-S) | 1 | River-mouth plume |

# Sites (see schematic map `study_design/figures/mooring_plan.png` — TBD)

| # | Site | Lat / Lon (approx.) | Instruments | Rationale |
|---:|---|---|---|---|
| 1 | Ishigaki Port (JMA gauge, reference) | 24.331, 124.157 | existing JMA | Phase reference, data download |
| 2 | Ibaruma Bay (N) | 24.569, 124.300 | Tide logger | North coastal tidal regime |
| 3 | Miyara Bay mouth (E) | 24.416, 124.250 | Tide logger | Major river influence |
| 4 | Shiraho reef lagoon (SE) | 24.358, 124.240 | Tide logger + T-S | Fringing reef dynamics |
| 5 | Nagura Bay (W) | 24.385, 124.113 | Tide logger | West coast, sheltered |
| 6 | Kabira Bay (NW) | 24.456, 124.149 | Tide logger + EM current meter | Semi-enclosed bay flushing |
| 7 (opt.) | Offshore reference | 24.200, 124.200 | Tide / ADCP (borrowed) | Open-water BC |

## Site selection criteria
- Cover all 4 cardinal coasts for tidal asymmetry characterisation.
- Pair at least one reef-pass with one lagoon-interior for flushing studies.
- One mouth in each of the 3 largest rivers (Miyara, Todoroki, Nagura) for plume/BC validation.
- Secure anchoring (tide loggers attached to existing permanent structures — piers, reef crest rebar, coral-cage blocks as last resort with local consent).
- Coordinate with Okinawa Prefectural Government / local community for permits.

# Deployment procedure

## Before trip (1 month prior)
- Programme loggers: HOBO U20L 5-min sample interval = 165 d endurance at 2× AA; RBR Solo 1-min interval 9 months. Use **5-min sampling** — Nyquist for semi-diurnal tide and storm surge.
- Calibrate T-S logger against a benchtop salinometer.
- Prepare anchor/mount hardware: stainless steel bolts (M10), concrete-embedded rebar, cable-tied PVC mounting tubes, galvanic anodes.
- Permit paperwork: Okinawa Prefecture coastal use; if within Sekisei Lagoon National Park, MOE notification; if within fisheries cooperative waters, JF Ishigaki approval.

## Field day (per site, ~2 h)
1. GPS fix (handheld, ±3 m).
2. Drill/cable-tie logger housing to anchor point, 0.2–0.5 m above bed.
3. Record start time, instrument S/N, depth, position, bottom substrate, photos.
4. Enter into the **mooring logbook** (paper) + duplicate in a waterproof-paper backup sheet.
5. Leave bright-coloured float + warning label (in Japanese + English) if instrument shallow enough for snorkeller interaction.
6. Note the nearest landmark for retrieval.

## During deployment (remote)
- Use 2-hourly JMA tide forecast + AMeDAS weather forecast to confirm retrieval window.
- If typhoon warning: if time permits, retrieve key instruments; if not, rely on anchor design (logger survives, data recoverable).

## Retrieval (per site, ~1 h)
1. Retrieve, photograph in-situ, rinse in fresh water, download data within 24 h.
2. Note biofouling extent — informs data-quality flag.
3. Compare pre/post calibration (T-S logger) — accept drift < 0.1 PSU, 0.1 °C.

# Data processing

## Tide
- Apply atmospheric-pressure correction using the atm logger (one site minimum; neighbour sites within 30 km assumed same).
- Harmonic analysis with **T_TIDE** (Pawlowicz et al. 2002) or **UTide** — extract M2, S2, N2, K1, O1, M4.
- Compare to TPXO9 regional model (Egbert & Erofeeva 2002) — if amplitudes agree within 10 %, OK.
- Extract residual (non-tidal) elevation; correlate with wind stress (AMeDAS) + IB response.

## Current
- Remove tidal harmonic component; extract residual vector.
- Compute tidal ellipse parameters (semi-major, eccentricity, inclination, phase).

## T-S
- Plot T-S timeseries; identify river-plume events by salinity excursions > 2 PSU below offshore baseline.
- Correlate with AMeDAS rainfall.

# SCHISM validation metrics
Following Moriasi et al. 2015 and standard coastal hydrodynamic practice:
- **Tidal elevation**: amplitude error < 15 %, phase < 20° for dominant constituents.
- **Residual current**: Taylor diagram; correlation r > 0.7 at least one mooring per season.
- **T-S plume**: salinity r > 0.6, RMSE < 2 PSU at river-mouth site.

# Duration & scheduling

| Trip | Dates | Focus |
|---|---|---|
| A (summer 2026) | 2026-07-10 to 2026-07-24 (14 d) | Install all moorings, deploy 60+ d |
| — remote — | — | Loggers continue recording |
| B (winter 2027) | 2027-01-10 to 2027-01-24 | Retrieve, re-deploy for winter season |
| C (spring 2027) | 2027-03-xx (low tides) | Retrieve; pair with drone habitat mapping (Protocol 09) |

# Key references
- Zhang et al. 2016 *Ocean Modelling* 102: 64 — SCHISM model.
- Pawlowicz et al. 2002 — T_TIDE / tidal harmonic analysis.
- Egbert & Erofeeva 2002 — TPXO global tide reference.
- Moriasi et al. 2015 — model performance metrics.
