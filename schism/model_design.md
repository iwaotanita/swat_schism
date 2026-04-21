# SCHISM Pesticide Risk Assessment Model — Implementation Plan

## Context

Field monitoring of pesticide concentrations in Ishigaki's coastal waters shows highly variable pulse/plume events driven by agricultural application schedules and rainfall. Monitoring alone underestimates risk due to insufficient temporal coverage. This plan builds a SCHISM-based coastal hydrodynamic + tracer transport model to simulate pesticide (Fipronil, Diuron, Metribuzin — the 3 highest-priority compounds by Onduka 2022 RCR) movement, dilution, adsorption, and degradation in the coastal sea after runoff from agricultural land. It couples with SWAT+ (terrestrial) output via one-way offline coupling (vsource.th / msource.th). Additional compounds from the 11-compound Onduka 2022 / Kodama 2024 monitoring panel can be added as extra GEN tracers at marginal cost.

The Solomon Islands larval transport project provides extensively tested code for bathymetry processing, mesh generation, SCHISM configuration, forcing preparation, and HPC containerization. This plan adapts that infrastructure for Ishigaki with three novel additions: (1) M7021 contour-based bathymetry interpolation, (2) SWAT+ → SCHISM point source coupling, and (3) GEN module for pesticide tracer transport.

All new scripts go under `model/schism/`. Python runs in `~/venv`.

---

## Phase 1: Bathymetry Data Processing

**Goal**: Convert M7021 vector depth contours → 5m gridded bathymetry

**Data source**: `/home/tanita/documents/gis_data/M7021(Ver.2.0)/M7021_先島諸島_等深線.shp` (26,853 contour features, Shift-JIS, depth in `鉛直値` field). M7021 covers 1–1700m depth around Ishigaki, which fully covers the compact model domain (~2–5km offshore). No GEBCO merge needed.

### Script

**`schism/bathymetry/extract_bathymetry_points.py`**
- Read M7021 shapefiles (geopandas, encoding=Shift-JIS)
- Clip to Ishigaki domain (~lon 123.96–124.44, lat 24.21–24.71, ~10km offshore buffer)
- Sample points along each contour line (every ~10m) with depth from `鉛直値`
- Add coastline points (depth=0) from `M7021_先島諸島_海岸線.shp`
- Save as point cloud (lon, lat, depth arrays) — **no raster grid needed**
- Depth assigned to mesh nodes directly by the mesh generator via `griddata`
- Output: ~4.5M points, 108 MB

**Decisions**:
- No intermediate raster grid — bathymetry assigned directly to mesh nodes post-generation (same as Solomon approach)
- M7021 only — GEBCO not required for compact Ishigaki-coast domain
- All original contour depths used (no filtering), range 0–1800m
- Additional high-res bathymetry from collaborators can be merged into point cloud later

**Output**: `schism/bathymetry/input_data/ishigaki_bathymetry_points.pkl`

---

## Phase 2: Coastline, Reef, and Feature Extraction

**Goal**: Extract coastline polygons, reef polygons, mangrove areas, and stream mouth locations from OSM + M7021

### Scripts to create

1. **`schism/bathymetry/build_coastline_ishigaki.py`**
   - Adapt from Solomon: `.../preprocessing/build_coastline.py`
   - **Primary source**: M7021 `海岸線.shp` (official hydrographic chart coastline)
   - **Secondary source**: OSM `natural=coastline` clipped to Ishigaki domain
   - **Reconciliation**: OSM and M7021 may differ in areas with recent coastal construction (ports, seawalls, reclamation). Use M7021 as the baseline for bathymetry consistency, then manually inspect and patch with OSM where M7021 is outdated. Log all discrepancies for review.
   - Domain: Ishigaki coast (~lon 124.0–124.6, lat 24.2–24.65)
   - Output: `ishigaki_coastline.pkl`

2. **`schism/bathymetry/download_features_osm_ishigaki.py`**
   - Adapt from Solomon: `.../preprocessing/download_reef_osm.py`
   - Extract: `natural=reef` (coral), `natural=mangrove`, `waterway=river/stream` (mouths)
   - Mangrove polygons are Ishigaki-specific (Nagura, Miyara) — not in Solomon workflow
   - Output: `ishigaki_reef.pkl`, `ishigaki_mangrove.pkl`, `ishigaki_stream_mouths.pkl`

**Decisions**:
- Mangrove extraction needed for spatially variable Manning's n (high friction zones)
- Stream mouth coordinates feed into Phase 8 (point source locations)
- **Habitat shapefiles** from Monitoring 1000 (モニタリングサイト1000, Ministry of Environment) are available from the ministry website for coral, seagrass, mangrove mapping — not needed for initial modeling but can be incorporated later for validation or spatial refinement

---

## Phase 3: Mesh Generation (Gmsh)

**Goal**: Variable-resolution unstructured triangular mesh

**Adapt from**: Solomon `.../bathymetry/upload/generate_mesh_raster.py` + `mesh_regenerate_gmsh.py`

### Script to create

**`schism/mesh/generate_mesh_ishigaki.py`**

Variable resolution strategy:

Ishigaki's small streams and coastal efflux points are very narrow and ideally require ≤1m resolution to fully resolve plume dynamics. However, computational cost analysis (see Resolution Tradeoff Analysis below) shows that 1m resolution is infeasible for a full-year simulation on 2 nodes (256 cores). The adopted compromise is **5m minimum** for the annual baseline, with the option of 1m event-scale runs later.

| Zone | Resolution | Rationale |
|------|-----------|-----------|
| Stream mouth / efflux plume zones (~20 locations) | **5m** | Compromise for annual run; captures plume structure (~5 cells across a 25m plume) |
| Nearshore reef/mangrove | 20–50m | Reef-scale hydrodynamics |
| Offshore buffer | 100–300m | Ocean boundary transition |

Implementation: Multi-source distance field in Gmsh — minimum distance to coastline OR stream outlet, with different base sizes per source type.

**Important: Gmsh can generate elements smaller than the target size field**, especially near sharp coastline vertices and boundary intersections. To prevent this from tightening the CFL constraint unexpectedly:
- Set `Mesh.MeshSizeMin` as a hard floor (e.g., 4m) so no element is generated below that size
- After mesh generation, check the actual minimum edge length and set dt accordingly
- The dt=5s target assumes dx_actual_min ≥ 5m; if smaller elements exist, dt must be reduced (e.g., dt=2–3s for dx~2–3m, roughly doubling wall time)

**Estimated mesh**: ~400–600K elements. Runs on AOBA-B using existing `gmsh-mesh-gen.sif` container.

**Domain**: Limited to a close area around the Ishigaki coastline (~2–5km offshore). Compact domain keeps element count tractable while GLORYS ocean boundary forcing remains reasonable at the outer boundary.

### Resolution Tradeoff Analysis

The binding constraint is the tracer CFL for the GEN module (TVD advection, explicit): `dt ≤ dx_min / u_max`. With Ishigaki tidal currents u_max ~ 0.5–1.0 m/s in reef passes, computational cost for a full-year run on 2 nodes (256 cores, AOBA-B) scales as:

| dx_min | dt (s) | Elements | Steps/year | Est. wall time | Feasibility |
|--------|--------|----------|------------|----------------|-------------|
| 1m | 0.5 | ~3M | 63M | ~8,000–9,000 h | Infeasible for full year |
| 5m | 5 | ~500K | 6.3M | ~150–200 h | **Adopted**: ~1 week wall time |
| 10m | 10 | ~250K | 3.15M | ~35–70 h | Comfortable |
| 20m | 20 | ~150K | 1.58M | ~9–18 h | Easy |

Cost scales as ~O(1/dx³) because both element count and timestep count increase with finer resolution.

**Future multi-scale option**: Once the 5m annual baseline is validated, high-resolution (1m, dt=0.5s) event-scale runs of 3–7 days can be performed for specific typhoon/heavy-rainfall events to resolve peak pulse concentrations. This captures the critical acute exposure dynamics that motivated the modeling effort.

**Post-mesh**:
- Reef depth clamping: nodes within reef polygons clamped to 0.2m MSL (per `reef_depth_rationale.txt`)
- Mesh healing: Adapt Solomon `heal_mesh_topology.py`, `mesh_healer.py`

**Output**: `hgrid.gr3`, `hgrid.ll`

**Depends on**: Phase 1 (bathymetry), Phase 2 (coastline, reef, stream mouths)

---

## Phase 4: SCHISM Auxiliary Files

**Goal**: Generate all .gr3, .ic, .prop files from hgrid

**Adapt from**: Solomon `.../postprocess_mesh/regenerate_schism_files.py`

### Script to create

**`schism/config/regenerate_schism_files_ishigaki.py`**

| File | Value | Notes |
|------|-------|-------|
| `albedo.gr3` | 0.06 | Same as Solomon |
| `manning.gr3` | **Spatially variable** | See below |
| `diffmin.gr3` | 1e-6 | Same as Solomon |
| `diffmax.gr3` | 1.0 | Same as Solomon |
| `watertype.gr3` | 1.0 | Same as Solomon |
| `windrot_geo2proj.gr3` | 0.0 | ics=2 (lon/lat) |
| `tvd.prop` | 1 (per element) | TVD for all tracers |
| `salt.ic` | 35.0 PSU | Or from GLORYS snapshot |
| `temp.ic` | 25.0 C | Subtropical annual mean |
| `GEN_1.ic`, `GEN_2.ic`, `GEN_3.ic` | 0.0 | No initial pesticide |

**Manning's n** (spatial, key Ishigaki feature):

| Zone | n | Literature |
|------|---|-----------|
| Reef areas (h<=50m, within reef polygons) | 0.050 | Storlazzi et al. 2011 |
| Mangrove areas | 0.10–0.15 | Mazda et al. 1997 |
| Non-reef shallow (h<=50m) | 0.030 | Soulsby 1997 |
| Deep (h>50m) | 0.022 | Chow 1959 |

**Depends on**: Phase 3 (hgrid.gr3), Phase 2 (reef/mangrove polygons)

---

## Phase 5: Vertical Grid and param.nml

**Goal**: Configure SCHISM core parameters for Ishigaki pesticide transport

### Scripts to create

1. **`schism/config/generate_vgrid.py`** — Generates `vgrid.in`:
   ```
   ivcor=2 (LSC2), nvrt=20, kz=1, h_s=10000
   h_c=5.0, theta_b=0.5, theta_f=5.0
   20 sigma levels
   ```
   Rationale from Solomon `vgrid_rationale.txt`: h_c=5m gives pure sigma in shallow reef areas; theta_f=5.0 concentrates layers at surface for plume tracking.

2. **`schism/config/param.nml`** — Adapt Solomon template with key changes:

   | Parameter | Solomon | Ishigaki | Reason |
   |-----------|---------|----------|--------|
   | `ntracer_gen` | 0 | 3 | 3 pesticides (dissolved phase) |
   | `if_source` | 0 | 1 | Point sources from SWAT+ |
   | `dt` | 10 | 5 | CFL constraint from 5m elements (tracer TVD advection) |
   | `rnday` | 2 | 30 (test) → 365 | Full agricultural cycle |
   | `nchi` | -1 | -1 | Manning's n (same) |
   | `ics` | 2 | 2 | lon/lat (same) |

### Tracer design (start simple, 3 tracers):

The 3 Tier-A/B priority compounds (highest RCR per Onduka 2022 SSD + sugarcane PSII partner) are simulated as independent dissolved tracers. Monitoring-tier compounds (2,4-D, Bromacil, DDVP, DMTP, BPMC, MEP, Malathion) can be added as additional GEN tracers later at marginal runtime cost if needed.

| GEN # | Pesticide | Phase | Tier |
|-------|-----------|-------|------|
| GEN_1 | Fipronil (dissolved) | Conservative tracer; decay applied post-hoc | A (highest RCR=20) |
| GEN_2 | Diuron (dissolved)   | Conservative tracer; decay applied post-hoc | A (RCR=9.0) |
| GEN_3 | Metribuzin (dissolved) | Conservative tracer; decay applied post-hoc | B (PSII partner to Diuron) |

**Why 3 not 11**: Dissolved phase dominates acute water-column exposure risk; these 3 account for the compounds with both highest RCR and a planned TKTD exposure experiment. Koc-based partitioning and first-order decay applied in post-processing (half-lives slow vs. transport timescales of hours–days). Simplifies initial setup; upgrade to more tracers + dissolved+sorbed with Fortran-level decay for publication.

**Can start in parallel with**: Phases 1–3

---

## Phase 6: Tidal Boundary Conditions

**Goal**: Generate `bctides.in` with tidal forcing

### Script to create

**`schism/config/generate_bctides_ishigaki.py`**

- Extract TPXO10 tidal constituents (M2, S2, K1, O1, N2, K2, P1, Q1) at open boundary nodes
- Ishigaki tidal regime: mixed semidiurnal, ~1.5m spring range
- Tidal forcing critical for reef flat exposure/flushing and nearshore transport

**Alternative**: GLORYS-only (simpler but less accurate for tides)

**Adapt from**: Solomon `process_tpxo10_atlas.py` if available; otherwise new script

**Depends on**: Phase 3 (open boundary node locations from hgrid.gr3)

---

## Phase 7: Atmospheric and Ocean Forcing

**Goal**: ERA5 atmospheric + GLORYS12V1 ocean boundary forcing for Ishigaki domain

### Scripts to create (adapt Solomon templates)

1. **`schism/forcing/download_era5_ishigaki.py`**
   - Adapt from: `.../local/scripts/preprocessing/download_era5_2025_feb.py`
   - Domain: N=25.5, W=123.0, S=23.5, E=125.5
   - Period: 1 year (aligned with SWAT+ simulation)
   - 8 ERA5 variables (u10, v10, msl, t2m, d2m, tp, ssr, strd)

2. **`schism/forcing/process_era5_to_sflux.py`**
   - Adapt from: Solomon `process_era5_to_sflux_2025_feb.py`
   - Output: `sflux/sflux_air_1.*.nc`, `sflux_prc_1.*.nc`, `sflux_rad_1.*.nc`

3. **`schism/forcing/download_glorys_ishigaki.sh`**
   - Adapt from: `.../local/scripts/preprocessing/download_glorys_2025_feb.sh`
   - Same domain/period as ERA5

4. **`schism/forcing/process_glorys_to_boundary.py`**
   - Adapt from: Solomon `process_glorys_to_boundary_2025_feb.py`
   - Output: `elev2D.th.nc`, `uv3D.th.nc`, `TEM_3D.th.nc`, `SAL_3D.th.nc`

5. **`schism/forcing/generate_hotstart.py`**
   - Adapt from: Solomon `generate_hotstart_from_glorys.py`
   - 3D T/S initialization from GLORYS snapshot

**Requires**: CDS API key (`~/.cdsapirc`), Copernicus Marine credentials

**Can start in parallel with**: Phases 1–3

---

## Phase 8: SWAT+ → SCHISM Coupling

**Goal**: Convert SWAT+ daily output to SCHISM point source files

This is the novel coupling component (described in `modeling_framework_proposal.md` Section 2).

### Scripts to create

1. **`schism/coupling/identify_source_elements.py`**
   - Map SWAT+ reach outlets → nearest SCHISM mesh elements
   - Use watershed outlets from `full_island_drainage_analysis.py` (~200 sub-basins)
   - Filter to 10–30 significant discharge points (3 major rivers + coastal streams + key seepage zones)
   - Output: `source_sink.in`

2. **`schism/coupling/convert_swat_to_schism.py`**
   - Read SWAT+ output (`reach_pst_out.txt`: daily flow, sediment, pesticide loads per reach)
   - Compute concentration = mass_load / flow_rate
   - Write `vsource.th` (volume) and `msource.th` (T=25C, S=0, GEN concentrations)
   - Time units: seconds since model start

3. **`schism/coupling/disaggregate_daily_to_hourly.py`**
   - SWAT+ outputs daily; SCHISM needs sub-daily resolution for pulse dynamics
   - Weight daily total by hourly ERA5 precipitation pattern
   - Critical for capturing storm-driven pesticide pulses (per framework proposal Section 2)

**Depends on**: Phase 3 (hgrid for element mapping), Phase 7 (ERA5 for temporal disaggregation), SWAT+ simulation results

**Note**: SCHISM hydro can be tested independently with synthetic sources before real SWAT+ output is available.

---

## Phase 9: SCHISM Build with GEN Module + HPC

**Goal**: Rebuild SCHISM with `USE_GEN=ON` and deploy to AOBA-B

### Files to create/modify

1. **`schism/build/SCHISM.local.ishigaki`** — CMake config adding `set(USE_GEN ON CACHE BOOLEAN "Generic tracer module")`
   - Base from: `.../schism/schism_source/cmake/SCHISM.local.build`

2. **`schism/build/build_schism_gen.sh`** — Build script for AOBA-B

3. **`schism/run/submit_ishigaki.sh`** — PBS job submission script
   - 2 nodes, 256 cores (MPI ranks) on AOBA-B
   - dt=5s, dx_min=5m, ~500K elements
   - Est. ~150–200 hours wall time for 1-year run
   - Start with 4-day test run to verify stability and benchmark actual throughput

4. **`schism/run/sync_aoba.sh`** — rsync upload/download script (adapt from Solomon)

**Container**: Reuse existing Apptainer infrastructure from Solomon project

**Can start early**: Only needs CMake config, independent of mesh/forcing

---

## Phase 10: Post-Processing and Risk Assessment

**Goal**: Extract results → compute risk metrics → validate against field data

### Scripts to create

1. **`schism/postprocessing/extract_timeseries.py`**
   - Read SCHISM output (schout_*.nc), extract GEN tracer concentrations at monitoring sites
   - Sites: coral reef areas, seagrass beds, mangrove zones, stream mouths

2. **`schism/postprocessing/apply_decay_correction.py`**
   - Post-hoc first-order decay: `C_corrected = C_simulated * exp(-ln(2)/t_half * t)`
   - Half-lives (source: `pesticide_and_soil_parameters_evidence.csv`, to be refined by Protocol 02 OECD 307):
     - Diuron 150 d (Sheikh 2012)
     - Fipronil 210 d (Onduka 2022, Gunasekara 2007)
     - Metribuzin: PPDB generic (TBD, refine with local measurement)
   - Valid when decay is slow relative to transport (~hours–days)

3. **`schism/postprocessing/compute_risk.py`**
   - RQ = MEC / PNEC time series (per framework proposal Module 4)
   - TU_sum = sum(C_i / EC50_i) for mixture toxicity
   - Exceedance statistics: hours where RQ > 1, RQ > 10
   - PNEC values from Onduka et al. 2022, Kodama et al. 2024, Sheikh et al. 2012

4. **`schism/postprocessing/generate_risk_maps.py`**
   - Spatial maps: max concentration, mean concentration, exceedance duration, RQ
   - Identify "pesticide retention hotspots" in reef/mangrove areas

5. **`schism/postprocessing/validate_field_data.py`**
   - Compare simulated vs. observed concentrations from Tanita's coastal sampling data

---

## Dependency Graph

```
Phase 1 (Bathymetry)  ──┐
Phase 2 (Coastline)   ──┼──> Phase 3 (Mesh) ──> Phase 4 (Aux files) ──┐
                         │                                              │
Phase 5 (vgrid/param) ──┤                                              ├──> RUN
Phase 6 (Tides)       ──┤   (needs hgrid from Phase 3)                │
Phase 7 (ERA5/GLORYS) ──┤                                              │
Phase 8 (SWAT+ coupling)┘                                              │
Phase 9 (Build GEN)   ─────────────────────────────────────────────────┘
                                                                        │
                                                                        v
                                                              Phase 10 (Post-process)
```

Phases 1, 2, 5, 7, 9 can proceed **in parallel**. Phase 3 gates most downstream work.

---

## Verification Plan

1. **Phase 1–2**: Visual QC — plot merged bathymetry + coastline + reef polygons on a map; compare with Google Earth
2. **Phase 3**: Mesh quality metrics (min angle > 20deg, no hanging nodes); compare element count with estimate
3. **Phase 4–5**: Run SCHISM for 1 hour with no forcing to check numerical stability (no NaN/blow-up)
4. **Phase 6–7**: Compare tidal elevation at Ishigaki tide gauge against model output (M2 amplitude/phase)
5. **Phase 8**: Inject synthetic constant source; verify plume spreads physically (conservation check)
6. **Phase 9**: 4-day test run (2 nodes, 256 cores, dt=5s) to verify stability and benchmark throughput
7. **Phase 10**: Validate against field monitoring data; compare RQ patterns with known ecological stress zones

---

## Key Reusable Files (Solomon project)

| Component | Solomon path | Reuse level |
|-----------|-------------|-------------|
| Bathymetry merge | `.../bathymetry/preprocessing/merge_bathymetry.py` | HIGH — change bbox |
| Coastline build | `.../bathymetry/preprocessing/build_coastline.py` | HIGH — change bbox |
| Reef OSM download | `.../bathymetry/preprocessing/download_reef_osm.py` | HIGH — change bbox |
| SCHISM aux file gen | `.../bathymetry/postprocess_mesh/regenerate_schism_files.py` | HIGH — add spatial Manning's n |
| Mesh healers | `.../bathymetry/postprocess_mesh/heal_*.py` | HIGH — no changes |
| param.nml template | `.../schism/param.nml` | MEDIUM — add GEN config |
| ERA5 download | `.../local/scripts/preprocessing/download_era5_2025_feb.py` | HIGH — change bbox/dates |
| GLORYS download | `.../local/scripts/preprocessing/download_glorys_2025_feb.sh` | HIGH — change bbox/dates |
| GLORYS→boundary | `.../local/scripts/preprocessing/process_glorys_to_boundary_*.py` | HIGH — change paths |
| Hotstart generation | `.../local/scripts/preprocessing/generate_hotstart_from_glorys.py` | HIGH — change paths |
| Manning's n rationale | `.../bathymetry/input_data/drag_coefficient_rationale.txt` | Reference (Japanese) |
| vgrid rationale | `.../bathymetry/input_data/vgrid_rationale.txt` | Reference (Japanese) |

---

## Resolved Decisions

1. **Domain extent**: Compact domain closely following Ishigaki coastline (~2–5km offshore). dx_min=5m at stream mouths for annual baseline (~500K elements, dt=5s). Ocean boundary forcing from GLORYS at outer boundary. Can extend to Sekisei Lagoon later if needed. Future 1m event-scale runs possible for specific rainfall events (3–7 days).
2. **SWAT+ status**: Not ready yet. Start with **synthetic test sources** (constant flow + pesticide concentration) for SCHISM hydrodynamic validation. Build real coupling pipeline in Phase 8 but defer execution.
3. **Fine-resolution bathymetry**: Uncertain — design the merge pipeline to **optionally accept additional high-res datasets** from collaborators. Proceed with M7021 + GEBCO for now.
4. **AOBA-B allocation**: Active and ready to use.

## Recommended Implementation Order

Given SWAT+ is not ready and HPC is available, the practical order is:

1. **First** (local, parallel): Phases 1, 2, 5, 9 — bathymetry, coastline, config, SCHISM build
2. **Second** (local → HPC): Phase 3 — mesh generation on AOBA-B
3. **Third** (local + HPC): Phases 4, 6, 7 — aux files, tides, forcing
4. **Fourth** (HPC): Hydrodynamic-only test run (no pesticides) — validate tides + currents
5. **Fifth** (HPC): Add synthetic point sources with GEN tracers — validate plume behavior
6. **Later** (when SWAT+ ready): Phase 8 — real coupling + full production run
7. **Last**: Phase 10 — post-processing and risk assessment
