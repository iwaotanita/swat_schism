---
title: Protocol 06 — River discharge monitoring & rating-curve development
protocol_id: F2
linked_model_param: SWAT+ streamflow calibration; SCHISM point-source BC
---

# Objective
Obtain continuous discharge Q(t) at each major Ishigaki river draining agricultural land, usable as (a) SWAT+ calibration data, (b) SCHISM freshwater + pesticide point-source boundary condition.

# Rivers
1. Miyara (宮良川) — largest basin, 32 km² — sugarcane dominant.
2. Todoroki (轟川) — pre-existing monitoring (Tokyo Tech + Assega et al. 2019) — baseline.
3. Nagura (名蔵川) — west coast, mixed land use, receives agricultural + golf-course drainage (ref: Okinawa Pref. coastal use notices).
4. (optional) small stream draining Shiraho sugarcane block — represents ungauged small-catchment contribution.

# Instrument plan

| Gauge | Equipment | Cost (approx.) |
|---|---|---|
| Water-level logger, in-stream | HOBO U20L-04 or OTT Orpheus Mini | ¥50 k – 500 k |
| Atmospheric reference | HOBO U20L-atm | ¥30 k |
| Staff gauge (visual) | PVC ruler anchored at logger | ¥1 k |
| Velocity measurement | Propeller meter (existing) | 0 |
| Cross-section survey | Total station / RTK GPS | borrow |

Install logger in a stilling well (40 mm PVC pipe with perforations below low-flow water level, anchored to bedrock or stable concrete structure) to reduce wave/debris noise.

# Deployment procedure
1. Select cross-section: straight, uniform, rated channel downstream of any tidal influence (above upper tidal limit).
2. Survey cross-section at 0.5 m intervals (width + bed elevation).
3. Install logger + atm reference.
4. Install visual staff gauge for manual reference readings at each visit.
5. GPS-locate, photograph, logbook entry.

# Rating-curve development (velocity-area method, ISO 748:2007)

For a valid rating curve, you need **≥ 6 velocity measurements spanning the full observed stage range**, including at least one high-flow condition.

Per measurement visit:
1. Read staff gauge.
2. Subdivide cross-section into ≥ 10 verticals.
3. At each vertical, measure depth and current velocity at 0.6 × depth (or 0.2 + 0.8 for deep sections).
4. Compute Q = Σ (velocity × depth × segment-width).
5. Record in rating-curve spreadsheet.

## Capturing high flow
High flow is the hard part. Options:
- Plan one trip around a forecast typhoon; measure during the rising limb (safety permitting).
- If direct measurement impossible, use **slope-area method** (Manning's equation with surveyed slope + roughness calibration) — acceptable per USGS WSP 2175 (Benson & Dalrymple 1967).
- In extreme cases, install a simple float-camera (time-lapse) on a bridge to capture surface velocity via LSPIV (Large-Scale Particle Image Velocimetry; Muste et al. 2008).

## Rating-curve fit
- Fit Q = a × (h − h₀)^b by least-squares (log-log transform).
- Report 95 % CI; extrapolate only 20 % beyond measured range.
- Update annually (channel morphology can shift).

# Data processing
- 15-min logger data → atm correction → 15-min stage → rating curve → 15-min Q.
- QA/QC: compare against AMeDAS rainfall — timing of peaks consistent.
- Aggregate to daily for SWAT+ calibration (Moriasi et al. 2015: NSE, PBIAS, RSR criteria).

# Safety
- Never wade in > 0.7 m × v (m/s) (product > 1.0 m²/s).
- Always leave itinerary with local contact.
- Life-jacket if waist-deep.
- Typhoon days: post-storm measurement only, never during.

# Duration
- Installation: 1 week (trip A).
- Continuous logging: years.
- 4–6 rating measurement visits per year per site (1 each trip + request local help for 2 mid-flow visits per river).

# Outputs
- Daily Q(t) per river — SWAT+ calibration target.
- Storm-event Q(t) at 15-min → SCHISM point-source boundary for pulse events.

# Key references
- ISO 748:2007 Velocity-area.
- Benson, M.A., Dalrymple, T. (1967). General field and office procedures for indirect discharge measurements. USGS Techniques WSP Book 3, Chapter A1.
- Muste et al. 2008 — LSPIV.
- Assega et al. 2019 — Todoroki watershed SWAT baseline.
- Moriasi et al. 2015 — hydrologic model performance metrics.
