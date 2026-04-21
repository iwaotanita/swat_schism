---
title: Protocol 06 — River discharge monitoring, dam-data integration & rating-curve development
protocol_id: F2
linked_model_param: SWAT+ streamflow calibration; SCHISM point-source BC; pesticide load = C × Q
---

# Objective
Obtain continuous discharge Q(t) at each major Ishigaki river draining agricultural land, usable as (a) SWAT+ calibration data, (b) SCHISM freshwater + pesticide point-source boundary condition, (c) the Q term in C × Q pesticide load calculations. **Priority is to reuse public gauging and dam-operator data; field measurement is limited to ungauged streams and is ADCP-free.**

# Strategy — MLIT/dam data first, field measurement second
The biggest rivers on Ishigaki carry official gauges and/or are impounded by agricultural dams whose operators already record inflow and outflow. Getting those records by data request is orders of magnitude cheaper than building a new gauging programme. Protocol 06 therefore runs in three tiers:

| Tier | Data source | Rivers covered | Cost | Effort |
|---|---|---|---|---|
| **1. Public archive** | MLIT 水文水質データベース; Okinawa Prefecture 河川課 | Miyara (if gauged) | 0 | Web download |
| **2. Dam-operator request** | Okinawa Pref. 農林水産部, 土地改良区, Okinawa Sōgō Jimukyoku | Miyara (Tomuru/Sokohara), other impounded rivers | 0 | Formal data request (2–8 weeks) |
| **3. Field measurement** | Stage logger + propeller current-meter rating | Nagura + Shiraho small stream (ungauged) | ~80 k JPY | 1–2 trips |

# Tier 1 — MLIT / Okinawa Prefecture public data

## What to check first
- **MLIT 水文水質データベース** (http://www1.river.go.jp/) — search for 石垣 / 宮良川. If daily Q is published for 2015 onward, this single download covers SWAT+ calibration for the largest basin.
- **Okinawa Prefecture 河川課** — supplementary prefectural gauges; request current catalogue.
- **沖縄総合事務局開発建設部** — federal river works.

## Outputs expected from Tier 1
- Daily Q (m³/s) at one or more gauges per river.
- Hourly Q during flood events (may require specific request — the web portal usually shows daily).
- Gauge rating curves (used by the operator) — ask for them; they validate the public Q.

## If Tier 1 returns adequate data
Declare that river "gauged", skip to the QA section, and move field effort to ungauged streams.

# Tier 2 — Dam-operator data

## Why dam data matter (critical for this project)
Ishigaki's major agricultural rivers are impounded. Dams fundamentally alter both the **water balance** and the **pesticide mass balance** that SWAT+ must reproduce:

- **Flow regulation** — the hydrograph at the coast is not the natural rainfall-runoff signal; SWAT+ must model the reservoir or import dam outflow directly.
- **Residence-time degradation** — water in a reservoir resides for days to months. Fipronil (t½ ≈ 120–300 d in soil, but photolysis in surface water much faster) and Diuron photodegrade and partition to sediment while impounded. Ignoring this overstates downstream loads by factors of 2–10×.
- **Spillway events** — during heavy rain, spillway outflow can deliver a sudden pulse of reservoir-integrated pesticide load that is not predictable from catchment rainfall-runoff alone.

## Known major dams on Ishigaki (to confirm with PI / operator)
| Dam (confirmed spellings TBC) | River system | Operator | Purpose |
|---|---|---|---|
| **Tomuru / Sokohara Dam (底原ダム)** | Miyara (upper) | Okinawa Pref. 農林水産部 / 土地改良区 | Agricultural irrigation |
| **Makabe / Maezato Dam (真栄里 / 前勢岳ダム)** | urban supply watershed | Okinawa Pref. 企業局 | Water supply |
| **Ohtomi Dam** (if applicable) | TBC | TBC | TBC |
| **Nagura Dam** (if applicable) | Nagura | TBC | TBC |

PI to confirm names and operators at first contact; list above is a starting point.

## Data to request from each operator
1. **Inflow 流入量** — daily, and if available hourly, 2020–present. Validates SWAT+ upper-basin runoff prediction.
2. **Outflow 放流量** — daily + hourly during flood events. This is the actual downstream boundary condition — more reliable than any modelled Q for SCHISM river forcing.
3. **Reservoir water level / storage 貯水位 / 貯水量** — daily. Closes the water balance.
4. **Spillway event log 洪水吐き放流記録** — timestamps + peak discharge. Aligns with Protocol 08.1 pesticide pulse events.
5. **Operator's rating curve & calibration history** — reveals uncertainty in reported Q.
6. **Catchment delineation shapefile** — the operator's official upstream basin.

## How to request — 2 parallel paths
1. **Public records request (公文書公開請求)** through Okinawa Prefecture — formal channel, ~4-week turnaround, free or low fee. Template form available on prefecture website.
2. **Research collaboration letter** from PI's institution on KAKENHI letterhead, sent directly to operator's technical division (e.g. 土地改良区事務所 / 農村整備課). Often faster and opens dialogue for hourly / event-scale data.

Use both. Public request establishes the formal record; collaboration letter unlocks informal access.

## If the operator refuses or data are coarse
Field-measure below the dam (Tier 3) at a fixed cross-section to get independent outflow Q. One season of paired outflow + dam-reported outflow lets you validate (or correct) the reported data for the historical period.

# Tier 3 — Field measurement at ungauged streams

## Target sites
1. **Nagura river** — if no Tier 1/2 coverage. Mixed land use + golf-course drainage.
2. **Shiraho small stream** — ungauged, agricultural small-catchment contribution, relevant to the fringing reef.
3. **Below-dam cross-section** on Miyara — optional, to validate Tier 2 operator-reported outflow.

## Equipment (no ADCP, no borrow list)

| Item | Source | Cost (JPY) |
|---|---|---:|
| HOBO U20L-04 pressure logger × 2 | Purchase — already in Protocol 05 budget | 0 (shared) |
| Atmospheric reference logger | Already in Protocol 05 | 0 (shared) |
| Staff gauge (PVC) | DIY | 2 000 |
| **Propeller current meter** | **Owned by PI** | 0 |
| **EC meter** (for salt-dilution gauging) | Purchase — Hanna HI98303 class | 40 000 |
| NaCl (food-grade, 25 kg) for salt-dilution | Purchase | 5 000 |
| Tape measure, stopwatch, float markers | Purchase | 5 000 |
| Cross-section survey (autolevel rental for 1 trip) | Rent | 20 000 |
| **Total** | | **~72 000** |

## Installation (per site)
1. Select cross-section: straight, uniform-bed, above tidal influence, with bankside structure to anchor logger.
2. Survey cross-section at 0.5 m intervals with autolevel.
3. Install logger in a 40 mm PVC stilling well with perforations below low-flow level, anchored to bedrock or a concrete pier.
4. Install visual PVC staff gauge alongside for every-visit manual reading (logger QA).
5. GPS, photograph, logbook entry.

## Rating-curve gaugings — three ADCP-free methods

### Method A: propeller current-meter velocity-area (ISO 748:2007 §7.1)
Primary method for wadeable flows up to ~0.7 m depth.
1. Read staff gauge.
2. Subdivide cross-section into ≥ 10 verticals.
3. Measure depth + velocity at 0.6 × depth (or 0.2/0.8 average for deep sections).
4. Q = Σ (v × d × w). Target **≥ 8 gaugings spanning the observed stage range**.

### Method B: salt-dilution gauging (Moore 2005, ISO 9555-1:1994)
For turbulent small streams and higher-flow conditions where wading is risky.
1. Inject known mass of NaCl at an upstream point (typically 1–5 kg depending on Q).
2. EC meter 50–200 m downstream records conductivity breakthrough curve.
3. Q = (injected mass) / ∫ (ΔEC × calibration factor) dt.
4. Turbulent reach requirement: mixing length ≥ 25 × channel width.
5. Useful for the Shiraho small stream and for high-flow gaugings at Nagura.

### Method C: float method (ISO 748:2007 §7.1.4)
Emergency / validation fallback only.
1. Time floats over a measured reach (≥ 10 m).
2. Apply correction factor 0.85 × surface velocity → mean section velocity.
3. Q = corrected mean v × cross-section area.

### Method D: slope-area / Manning (indirect, for highest flows)
When no direct gauging is safe (very high flow):
1. Measure high-water mark after event.
2. Survey water-surface slope over reach.
3. Apply Manning Q = (1/n) A R^(2/3) S^(1/2) with n calibrated from low-flow direct gaugings.
4. Per USGS Techniques WSP Book 3 Ch. A1 (Benson & Dalrymple 1967).

## Target number of gaugings
- **8–12 per site** across the stage range.
- At least **2 at the upper third** of observed stage — the hardest and most important.
- Schedule gaugings across the 2 trips/year + 1 event-triggered heavy-rain trip (with Protocol 08.1).

## Rating-curve fit
- Q = a × (h − h₀)^b by log-log least-squares; report 95 % CI.
- Extrapolate only 20 % beyond measured stage range — flag higher stages as "Manning-extended" (less confident).
- Re-survey cross-section annually; channel morphology shifts after large events.

# Data processing & integration

## Merging tiers
- Where MLIT (Tier 1) and dam-operator (Tier 2) Q exist for the same river, prefer dam outflow at the downstream boundary and MLIT gauge for upstream sub-basin calibration.
- For field-measured sites (Tier 3), process logger stage → rating curve → 15-min Q → aggregate to daily for SWAT+.

## Pesticide load calculation
- L(t) = C(t) × Q(t). C from Protocol 07 (passive TWA) and Protocol 08.1 (heavy-rain pulse grabs).
- Annual load = ∫ L(t) dt. Propagate Q-uncertainty (±15 % for field-measured sites, ±5–10 % for MLIT gauged, ±2–5 % for dam outflow directly read) into load CI.

## QA/QC
- Compare Q-peak timing against AMeDAS rainfall — lag consistent with basin size.
- Compare field-measured Q against any Tier 1/2 values for overlapping sites.
- SWAT+ calibration criteria (Moriasi et al. 2015): daily NSE > 0.5, PBIAS within ±15 %, RSR < 0.7.

# Safety
- Do **not** wade when depth × velocity > 1.0 m²/s.
- Life-jacket above waist-deep.
- Never during typhoon or named-storm warnings.
- Salt-dilution: avoid in streams draining into aquaculture / drinking-water intake downstream.
- Leave itinerary with a local contact every field day.

# Duration
- **Desk phase (Tier 1 + 2 requests)**: 2026 Q2 — submit requests immediately after project kickoff; 4–8 week turnaround.
- **Installation (Tier 3)**: 1 week during Trip A (summer 2026).
- **Continuous logging**: multi-year.
- **Gauging visits**: 3–4 per year per ungauged site (each trip + event-triggered).

# Outputs
- `Q_daily_<river>.csv` — daily Q, source-tagged (MLIT / dam operator / field).
- `Q_15min_<river>_event_<id>.csv` — 15-min Q during Protocol 08.1 heavy-rain events.
- `dam_<name>_inflow_outflow_storage.csv` — full dam record.
- `rating_curve_<site>.md` — fit parameters, 95 % CI, gauging points, cross-section survey.
- Uncertainty table entering pesticide load calculation.

# Key references
- ISO 748:2007 — liquid flow in open channels: velocity-area method.
- ISO 9555-1:1994 — measurement by dilution methods.
- Benson & Dalrymple 1967 (USGS Techniques WSP Book 3, Ch. A1) — indirect discharge, slope-area.
- Moore 2005 *Streamline Watershed Management Bulletin* 8(2): 20 — slug-injection salt dilution.
- Muste et al. 2008 — LSPIV (optional surface-velocity method).
- Arnold et al. 2012 *Trans ASABE* 55(4): 1491 — SWAT model-use calibration guidelines.
- Moriasi et al. 2015 *Trans ASABE* 58(6): 1763 — hydrologic model performance criteria.
- Assega et al. 2019 — Todoroki SWAT baseline (reference for Ishigaki-specific calibration ranges).
- MLIT 水文水質データベース — http://www1.river.go.jp/ (accessed 2026-04-21).
