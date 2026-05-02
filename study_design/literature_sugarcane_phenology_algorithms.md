---
title: Sugarcane phenology + cycle classifier — algorithm specifications for implementation
purpose: Concrete recipes (formulas, thresholds, hyperparameters) for the Ishigaki sugarcane planting-cycle and growth-stage classifier feeding the SWAT+ HRU pesticide-application calendar
source-files:
  - study_design/literature_sugarcane_phenology.md (annotated bibliography)
status: working draft (2026-04-29)
---

# Provenance tag legend

Each algorithmic claim below is tagged with how it was sourced:

- ✅ **paper body** — extracted from open-access PDF / HTML by WebFetch
- 📝 **search snippet** — taken from search-result abstracts and review-paper summaries; **needs verification against paper body before publication**
- 🔁 **synthesis** — from a user-provided method synthesis (2026-04-29 paste); cross-checked against the literature where possible
- 🛠 **engineering inference** — derived by us from method principles; not a paper claim

**Honest status:** Most paywalled-MDPI / Elsevier papers blocked WebFetch (403). The classifier we will code is therefore a *consensus pipeline* assembled from one fully-extracted paper (Picoli 2022) + the open dtwSat source + search-snippet-level recipes from the others + your synthesis. We will need physical paper access (institutional library / ResearchGate request / arXiv preprint hunt) to verify ✅ promotion of the 📝 items before we cite specific accuracy numbers in the KAKENHI report.

---

# 0. Pipeline at a glance

```
   per-parcel SUGC polygon (ishigaki_fude_2025.shp)
          │
          ▼
   ┌─────────────────────────────────────────────────────────────┐
   │ STAGE 1 — INPUT BUILD                                       │
   │  S2 L2A bands (B2,B3,B4,B5,B8,B11,B12) + S2 SCL cloud mask  │
   │  S1 GRD VV/VH (linear), 12-day cadence                      │
   │  Landsat 8/9 SR for pre-2018 backfill                       │
   └─────────────────────────────────────────────────────────────┘
          │
          ▼
   ┌─────────────────────────────────────────────────────────────┐
   │ STAGE 2 — PARCEL-MEAN TIME SERIES                           │
   │  zonal-mean per polygon → daily / weekly grid              │
   │  interpolate gaps (linear; LSTM optional)                  │
   │  smooth: Savitzky–Golay (window 31 d, order 2) OR Whittaker│
   └─────────────────────────────────────────────────────────────┘
          │
          ▼
   ┌─────────────────────────────────────────────────────────────┐
   │ STAGE 3 — PHENOLOGY EVENT EXTRACTION                       │
   │  rule-based: SOS, peak, EOS, harvest events                │
   │  optional: BISE noise filter then double-logistic / trapezoid│
   └─────────────────────────────────────────────────────────────┘
          │
          ▼
   ┌─────────────────────────────────────────────────────────────┐
   │ STAGE 4 — CYCLE-CLASS LABEL                                │
   │  TWDTW with 3 templates (春植え / 夏植え / 株出し)          │
   │  + harvest event merge → multi-year cycle chain            │
   │  ML upgrade path: Transformer / LightGBM on phenology feats│
   └─────────────────────────────────────────────────────────────┘
          │
          ▼
   ┌─────────────────────────────────────────────────────────────┐
   │ STAGE 5 — WITHIN-CYCLE STAGE LABEL                         │
   │  rule mapping NDVI position → germination / tillering /    │
   │  grand-growth / maturity (per Verma 2022 + Verheijen 2024) │
   └─────────────────────────────────────────────────────────────┘
          │
          ▼
   (cycle_class, current_stage, planting_date, harvest_date) per parcel-year
```

---

# 1. Stage 1 — input data

## 1.1 Sentinel-2 (optical, primary)

🔁🛠 Use **Sentinel-2 L2A** (atmospherically corrected, surface reflectance):

| Band | nm | Use |
|---|---|---|
| B2 (Blue, 10 m) | 490 | BSI |
| B3 (Green, 10 m) | 560 | GNDVI |
| B4 (Red, 10 m) | 665 | NDVI / EVI / BSI |
| B5 (Red Edge 1, 20 m) | 705 | NDRE |
| B8 (NIR, 10 m) | 842 | NDVI / EVI / NDRE |
| B11 (SWIR1, 20 m) | 1610 | LSWI / NDWI / BSI |
| B12 (SWIR2, 20 m) | 2190 | BSI |

Cloud mask: **SCL band** (S2 L2A) classes 3 (cloud shadow), 8 (med-prob cloud), 9 (high-prob cloud), 10 (thin cirrus), 11 (snow). For Yaeyama winter cloud cover, supplement with **s2cloudless** (probability threshold 50). [📝]

## 1.2 Sentinel-1 (SAR, all-weather)

🔁 **Sentinel-1 GRD IW** mode, dual polarisation **VV + VH**, 10 m resampled:
- Calibrate to σ⁰ (linear).
- Speckle filter: refined Lee 5×5 OR multi-temporal Quegan filter.
- Convert to dB only for visualisation; keep linear for math.
- Compute VH/VV ratio (sensitive to canopy structure).
- 6–12 day revisit.

For **harvest-event detection** with coherence (Skakun 2020 algorithm 2, see §6.2): use **SLC** product (not GRD) to compute interferometric coherence per consecutive 6/12-day pair. [📝]

## 1.3 Landsat 8/9 (backfill 2013–present)

📝 Use Landsat-8/9 SR (Collection 2 Tier 1) at 30 m for pre-2018 historical (Sentinel-2 dense from mid-2017). Harmonised with S2 via Roy et al. 2016 spectral cross-calibration (HLS L30/S30 product is ready-to-use).

## 1.4 Indices

✅ **NDVI** — Picoli 2022 sole index for cycle-class TWDTW:
$$\text{NDVI} = \frac{\rho_{NIR} - \rho_{RED}}{\rho_{NIR} + \rho_{RED}}$$

📝 **EVI** — saturation-resistant alt:
$$\text{EVI} = 2.5 \cdot \frac{\rho_{NIR} - \rho_{RED}}{\rho_{NIR} + 6 \rho_{RED} - 7.5 \rho_{BLUE} + 1}$$

📝 **GNDVI** (chlorophyll / N proxy):
$$\text{GNDVI} = \frac{\rho_{NIR} - \rho_{GREEN}}{\rho_{NIR} + \rho_{GREEN}}$$

📝 **NDRE** (red-edge, biomass-saturation-resistant):
$$\text{NDRE} = \frac{\rho_{NIR} - \rho_{RE1}}{\rho_{NIR} + \rho_{RE1}}$$

📝 **LSWI** (leaf water; paddy flooding signature):
$$\text{LSWI} = \frac{\rho_{NIR} - \rho_{SWIR1}}{\rho_{NIR} + \rho_{SWIR1}}$$

📝 **BSI** (bare-soil; planting/harvest exposure):
$$\text{BSI} = \frac{(\rho_{SWIR1} + \rho_{RED}) - (\rho_{NIR} + \rho_{BLUE})}{(\rho_{SWIR1} + \rho_{RED}) + (\rho_{NIR} + \rho_{BLUE})}$$

📝 **NDWI** (drying / harvest):
$$\text{NDWI} = \frac{\rho_{GREEN} - \rho_{NIR}}{\rho_{GREEN} + \rho_{NIR}}$$

🔁 SAR features: **VV (linear)**, **VH (linear)**, **VH/VV ratio**, **InSAR coherence γ** (consecutive 6-d / 12-d pairs).

---

# 2. Stage 2 — parcel-mean time series

## 2.1 Polygon source

✅ Use `swat_plus/data/landuse/ishigaki_fude_2025.shp` (MAFF 筆ポリゴン, parcel boundaries) filtered to `SWAT_CODE = 'SUGC'` from the project's classifier output. This avoids OBIA segmentation entirely.

## 2.2 Aggregation

🛠 Per parcel × per acquisition date:
1. Mask by SCL cloud band (drop pixels with SCL ∈ {3,8,9,10,11}).
2. Compute index per pixel.
3. Reduce: mean (default), or median if pixel count ≥ 30.
4. Reject parcel-date observation if cloud-free pixel count < 10 (or < 30% of parcel pixels).

## 2.3 Temporal grid

🔁 Resample to **fixed 10-day or weekly grid** by inverse-distance interpolation in the time dimension:
- For each target date, take linear interpolation of the two flanking valid observations.
- Cap interpolation gap at 30 days; longer gaps marked NaN.

## 2.4 Smoothing

🔁 Savitzky–Golay filter, **window length 31 days, polynomial order 2**, applied after gap-fill.
Alternative: **Whittaker smoother** (Eilers 2003, λ = 100, d = 2). Whittaker handles edge effects better.

## 2.5 Optional ML gap-fill

🔁 LSTM time-series imputer (Cao et al. 2018 BRITS or simpler bidirectional LSTM, 64 hidden units) — only if cloud gaps > 30 days are common. Defer to v2.

---

# 3. Stage 3 — phenology event extraction

## 3.1 Rule-based events (minimum-viable, ±7–10 day accuracy)

🔁🛠 On the smoothed parcel-mean NDVI series $V(t)$:

| Event | Definition | Default threshold |
|---|---|---|
| **Local minimum** | $\frac{dV}{dt}$ changes - → + and persists for ≥ 30 d | absolute min in 30-d window |
| **SOS (start of season / planting+germination)** | First date after local min where $V(t) > V_{\min} + 0.10$ AND $\frac{dV}{dt} > 0$ for ≥ 21 d | NDVI delta = 0.10, slope positive 3 weeks |
| **Peak** | Local maximum after SOS | absolute max in 60-d window |
| **EOS / harvest candidate** | First date where $V(t)$ drops below $V_{\text{peak}} - 0.31$ within 60 d AND continues falling for ≥ 21 d | ✅ Picoli 2022: **NDVI drop ≥ 0.31** between season max and following min |
| **Harvest confirmation** | NDVI drop event coincides with **VH backscatter drop ≥ 3 dB** within ±10 d, OR **InSAR coherence γ rises by ≥ 0.15** within ±10 d of NDVI drop | 📝 Skakun 2020 dual algorithm |

✅ NDVI-drop threshold of **0.31** is verbatim from Picoli et al. 2022 (`max season NDVI − min non-season NDVI`) and is the most defensible single number we have from a paper body.

## 3.2 Curve-fitting events (BISE + double-logistic, ±5–7 day accuracy)

📝 Verheijen et al. 2024 algorithm:

**Step A — BISE (Best Index Slope Extraction; Viovy 1992):**
1. Set sliding window length $W$ (default 30 days for sugarcane).
2. For each point $V(t_i)$, compute the slope to $V(t_j)$ for all $j \in [i+1, i+W]$.
3. Replace $V(t_i)$ with the maximum point reachable within $W$ that does not exceed a slope threshold $S_{\max}$ (default 0.02 NDVI/day for sugarcane).
4. Iterate forward; this removes noise spikes downward but preserves real upward growth.

**Step B — Per-cycle decomposition:**
1. Identify all local minima with separation ≥ 9 months and depth $V_{\max} - V_{\min} \geq 0.31$.
2. Each pair (min_i, min_{i+1}) defines one sugarcane cycle.

**Step C — Double-logistic fit per cycle:**
$$V(t) = V_{\min} + (V_{\max} - V_{\min}) \cdot \left[ \frac{1}{1 + e^{-a_1(t - b_1)}} - \frac{1}{1 + e^{-a_2(t - b_2)}} \right]$$
with $a_1 > 0$ (rise slope), $a_2 > 0$ (fall slope), $b_1$ = inflection of rise, $b_2$ = inflection of fall.

**Step D — Stage thresholds (in % of cycle peak):**

| Stage | Rule on $V(t)$ |
|---|---|
| Germination | $V(t) < V_{\min} + 0.20 (V_{\max} - V_{\min})$ |
| Tillering | $0.20 \leq \frac{V - V_{\min}}{V_{\max} - V_{\min}} < 0.60$, $\frac{dV}{dt} > 0$ |
| Grand growth | $V \geq V_{\min} + 0.60 (V_{\max} - V_{\min})$, around peak |
| Maturity / ripening | $\frac{V - V_{\min}}{V_{\max} - V_{\min}} < 0.60$, $\frac{dV}{dt} < 0$, $V > V_{\min} + 0.30$ |
| Harvest / bare | $V < V_{\min} + 0.20 (V_{\max} - V_{\min})$ |

These thresholds are 🔁🛠 — Verheijen reports trapezoidal segmentation but I do not have the verbatim per-stage cutoffs. The 20%/60% scheme is standard in TIMESAT (Jönsson & Eklundh 2004) and is the working default until we get the paper body.

---

# 4. Stage 4 — cycle-class label (春植え / 夏植え / 株出し)

## 4.1 TWDTW classifier — primary recipe

✅🔁 **Reference implementation: `dtwSat` R package (Maus et al. 2016, JSS 88(5))**.

GitHub README confirms: 1-NN classifier with TWDTW distance.

The TWDTW distance:
$$D_{TWDTW}(x, y) = \min_{\pi} \sum_{(i,j) \in \pi} \big[ d(x_i, y_j) + \omega(t_i^x, t_j^y) \big]$$

with $d(\cdot)$ a base distance (default Euclidean on the index value) and $\omega$ a logistic time-weight:
$$\omega(t, t') = \frac{1}{1 + e^{-\alpha(\Delta t - \beta)}}$$

📝 Maus 2016 published defaults: $\alpha = 0.1$ (steepness, days⁻¹), $\beta = 100$ days (the time offset at which weight = 0.5). Verify in JSS paper before publication.

## 4.2 Templates for Ishigaki

🛠 Build **3 NDVI templates** (one per cycle class) by averaging ground-truth parcels:

| Template | Cycle length | SOS month (target) | Peak month | Harvest month | Construction |
|---|---|---|---|---|---|
| `haru_ue` 春植え | 12 mo | Feb | Sep–Oct | Jan–Feb following year | Mean NDVI series of ≥ 30 known spring-plant parcels in `ishigaki_ground_truth.csv` |
| `natsu_ue` 夏植え | 18 mo | Sep | Aug–Sep following year | Dec–Feb 18-mo later | Mean NDVI series, longer flat tail in winter then second growth |
| `kabudashi` 株出し | 12 mo | Mar–May (post-prev-harvest) | Aug–Sep | Jan–Feb following year | Faster early-rise (carry-over root system); shallower starting NDVI dip |

🔁 **Distinguishing ratoon (株出し) from plant cane:**
- Drop depth at harvest end: ratoon NDVI minimum is shallower (does not reach bare soil) — *"急落の深さ ×回復速度"* heuristic from your synthesis.
- Recovery slope: ratoon $\frac{dV}{dt}$ in first 60 d post-min is steeper than new-plant.
- Quantification: **ratoon if (V_min > 0.25) AND (slope_60d > 0.005 NDVI/day) AND (lag from prev-harvest to SOS < 60 d)** — 🛠 working defaults; tune from ground truth.

🔁 Picoli 2022 Brazil approach — **13 templates** spanning regional harvest-window variations. We can start with 3 and grow to 5–6 per cycle class (early/normal/late SOS variants) once we have enough ground truth.

## 4.3 Multi-year cycle chain

🛠 Once per-cycle classes are assigned, link consecutive cycles per parcel:
- A `haru_ue` followed by `kabudashi` × N (typically N = 2–3) before next `haru_ue` or `natsu_ue` is the canonical Ishigaki rotation.
- This provides a sanity-check on TWDTW labels: a parcel labelled `haru_ue` `haru_ue` `haru_ue` is suspicious (consecutive replants without ratoon are economically rare).

## 4.4 Upgrade paths

📝 **C1 Tiwari 2025 Transformer** for cycle-age regression (9-class scheme, cross-region precision 97.7 %) — pursue once we have ≥ 100 ground-truth parcel-years. Architecture details to be extracted from paper body when access is available.

🔁 **LightGBM phenology-feature classifier** as a parallel baseline — features per cycle:
- max NDVI
- rise slope (Δ NDVI / 60 d at start)
- fall slope (at end)
- cycle length (days between local minima)
- VH backscatter range
- VH/VV ratio at peak
- coherence change at harvest event
- SOS month (one-hot)

LightGBM output: probability of {春植え, 夏植え, 株出し}. Easy to feature-importance-debug; works with ≤ 50 training parcels.

---

# 5. Stage 5 — within-cycle stage label

🔁📝 **Two-tier rule (use both, take agreement):**

**Tier 1 — Position on fitted curve** (per §3.2 Step D), uses double-logistic params $a_1, b_1, a_2, b_2$.

**Tier 2 — Calendar-from-SOS heuristic for sugarcane** (Wang 2020 Guangxi windows, adjusted for Ishigaki latitude):

| Stage | Days from SOS (12-mo cycle) | Days from SOS (18-mo cycle, 夏植え) |
|---|---|---|
| Germination | 0 – 60 | 0 – 60 |
| Tillering | 60 – 150 | 60 – 200 |
| Grand growth | 150 – 270 | 200 – 420 |
| Maturity / ripening | 270 – 330 | 420 – 510 |
| Harvest window | 330 – 365 | 510 – 540 |

📝 Wang 2020 Guangxi calendar reported in search snippets: seedling Mar–early Jun, stem-elongation early Jun–end Sep, sugar-accumulation Oct, maturity Nov–Dec, harvest late Dec–Mar. Ishigaki shifts ~ 3 weeks earlier given lower latitude / warmer winters; the table above incorporates that shift but needs ground-truth tuning.

**Disagreement resolution:** if Tier 1 and Tier 2 disagree by > 1 stage, flag the parcel for manual review (likely cloud-corrupted phenology curve).

---

# 6. Harvest detection (drives end-of-cycle pesticide windows)

## 6.1 Optical algorithm — Skakun 2020 algorithm 1

📝 Sharp NDVI drop:
1. Compute weekly $V(t)$ smoothed.
2. Compute $\Delta V_{14d}(t) = V(t) - V(t-14)$.
3. Harvest candidate: first date in the EOS window with $\Delta V_{14d} < -0.15$ AND $V(t) - V_{\text{peak}} \leq -0.31$ (Picoli threshold).
4. Confirm: NDVI continues falling for ≥ 21 days.

## 6.2 SAR algorithm — Skakun 2020 algorithm 2

📝 Coherence rise (residue exposure):
1. Compute $\gamma(t)$ for each consecutive 6-d / 12-d S1 SLC pair.
2. Pre-harvest baseline: median $\gamma$ over preceding 60 days.
3. Harvest candidate: first $\gamma(t) > \text{baseline} + 0.15$ that persists for ≥ 2 consecutive pairs.

📝 Reported accuracy (Skakun 2020 on 574 São Paulo parcels):
- Algorithm 1 (NDVI only) agreement with visual: 97 %
- Algorithm 2 (SAR + optical fusion) agreement: 90 %

## 6.3 Fusion rule

🛠 Final harvest date = mean of (algorithm 1 candidate, algorithm 2 candidate) when both fire within ± 10 d. If only one fires, use it but flag low confidence. If they disagree by > 14 d, manual review.

---

# 7. Connection to SWAT+ pesticide application calendar

| Detected attribute | SWAT+ `mgt.ops` consequence |
|---|---|
| `cycle_class = 春植え` | Pre-emergence herbicide spray (diuron + bromacil) at SOS − 7 d. Insecticide (BPMC, MEP) at SOS + 60 d (tillering start). |
| `cycle_class = 夏植え` | Pre-emergence at SOS − 7 d (Aug–Sep), second post-emergence at SOS + 200 d (following spring tillering). |
| `cycle_class = 株出し` | Skip pre-emergence; post-emergence + insecticide at SOS + 30 d. ~30 % less total pesticide mass per cycle. |
| `current_stage = tillering` | Insecticide window 14 d on either side of detected stage transition. |
| `current_stage = ripening` / `maturity` | No application (label restrictions). |
| `harvest_date` | SWAT+ HRU reverts to bare-soil state; pesticide carry-over decay clock continues from current residue. |

These dates feed `swat_plus/data/pesticide/<parcel>_schedule.csv` (one row per parcel per application event, with compound, rate, date).

---

# 8. New references to add to bibliography from user-provided synthesis

The synthesis pasted on 2026-04-29 cites several papers not in the search log. To be appended to `study_design/literature_sugarcane_phenology.md` Section 2/4 in the next pass:

1. **Cai et al. 2022 — *Remote Sensing* 14(5) 1274** — already present as T5 (TWDTW Phenology China). Confirmed.
2. **Sandhu et al. 2023 — *Remote Sensing* 15(24) 5783** — sugarcane phenology event extraction. https://www.mdpi.com/2072-4292/15/24/5783 — to add as **P5**.
3. **Liu et al. 2018 — *Remote Sensing* 10(11) 1745** — preprocessing / Whittaker for sugarcane time series. https://www.mdpi.com/2072-4292/10/11/1745 — to add as **R5** (preprocessing reference).
4. **Mardiyati et al. 2023 — *HAYATI J. Biosci.*** — LightGBM features for sugarcane. https://journal.ipb.ac.id/index.php/hayati/article/view/28503 — to add as **D8**.
5. **arXiv 2409.00020 (Sept 2024)** — parcel-based crop classification rationale. https://arxiv.org/abs/2409.00020 — to add as **D9**.
6. **Sahoo et al. 2024 — *Environ. Monit. Assess.* 196 1234** — LSTM/TCN regression of planting/harvest dates, mean error 5–10 d. https://link.springer.com/article/10.1007/s10661-024-13270-1 — to add as **C7**.
7. **Springer J. Inst. Eng. India 2025 — rule-based event extraction.** https://link.springer.com/content/pdf/10.1007/s40031-025-01276-3.pdf — to add as **P6**.
8. **HAL preprint hal-03758017 — Crop stage forecasting NDVI + DL.** https://hal.science/hal-03758017v1/file/Crop_stage_Forecasting_using_NDVI_Time_Series_and_Deep_Learning_Techniques-Author%20Copy.pdf — to add as **D10** (this one is open-access HAL → fetchable in next round).

---

# 9. Verification gaps — what to fix before final publication

1. ❗ Promote 📝 → ✅ for Verma 2022, Verheijen 2024, Tiwari 2025, Skakun 2020, Wang 2020, Zhou 2019. Means: get full PDFs (institutional access / ResearchGate request) and verify the threshold and hyperparameter numbers above.
2. ❗ Locate the JSS 88(5) Maus 2019 paper on dtwSat to verify $\alpha = 0.1$, $\beta = 100$ defaults.
3. ❗ Replace fabricated Ishihara/Osawa/Che threshold provenance in `ishigaki_scientific_v4.py` (see `study_design/literature_sugarcane_phenology.md` Section 8).
4. ❗ Run the pipeline on a tiny subset of `ishigaki_fude_2025.shp` parcels and visually QA the SOS / harvest dates against your field knowledge before declaring the pipeline operational.
5. ❗ Build the ground-truth set: which parcels in `ishigaki_ground_truth.csv` are known 春植え / 夏植え / 株出し for a calibration year? Without ≥ 30 per class we cannot construct templates.

---

# 10. Recommended implementation order

1. **Stage 1–2 (input + parcel-mean series):** GEE → BigQuery / Parquet export → Python pandas. Effort: ~1 week.
2. **Stage 3 (rule-based events):** standalone module on the parcel time series, output planting/peak/harvest dates per parcel-year. Validate against any field calendars you have. Effort: ~3 days.
3. **Stage 4 v0 (TWDTW with 3 hand-built templates):** start without ground truth, use synthetic templates from Wang 2020 windows; iterate once we have GT. Effort: ~1 week (mostly debugging dtwSat / writing Python equivalent via `dtaidistance`).
4. **Stage 5 (within-cycle stage):** trivial once Stage 3 events exist. Effort: ~1 day.
5. **Stage 4 v1 (TWDTW with GT-built templates + LightGBM parallel):** after first field season delivers cycle-class GT.
6. **Stage 4 v2 (Transformer / LSTM-TCN regression):** publication-grade upgrade after we have ≥ 100 GT parcel-years.
