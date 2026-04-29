"""
Watershed delineation via WhiteboxTools.

Pipeline:
  1. BreachDepressionsLeastCost on the 5 m DEM
  2. D8Pointer + D8FlowAccumulation
  3. ExtractStreams at a user-chosen accumulation threshold (default 400 cells = 0.01 km^2)
  4. Build pour points:
       - stream mouths: stream pixels that border DEM nodata (= coast)
       - dam/reservoir outlets: snapped centroid of every inland 海・ダム・池など polygon
  5. Watershed (WBT) using the combined pour points
  6. Vectorize streams, catchments, outlets -> GeoJSON in swat_plus/data/watersheds/

All rasters written in EPSG:32651 at 5 m.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import whitebox
from rasterio.features import shapes as rio_shapes
from scipy import ndimage
from shapely.geometry import LineString, Point, shape

ROOT = Path("/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model")
DEM = ROOT / "swat_plus/data/dem/ishigaki_5m_utm51n.tif"
OUT = ROOT / "swat_plus/data/watersheds"
WORK = OUT / "wbt_work"


def wbt_tool(wbt: whitebox.WhiteboxTools, name: str, **kwargs):
    """Call a WBT tool and raise if it returns non-zero."""
    fn = getattr(wbt, name)
    rc = fn(**kwargs)
    if rc != 0:
        raise RuntimeError(f"WBT {name} failed (rc={rc})")


def build_coast_pour_points(stream_tif: Path, dem_tif: Path, acc_tif: Path,
                             min_mouth_cells: int) -> np.ndarray:
    """Return (N, 2) array of (x, y) for one pour point per coastal drainage.

    A "mouth" is a stream pixel adjacent to DEM nodata (sea). Adjacent mouth
    pixels belong to the same drainage, so we cluster them with 8-connectivity
    and keep the pixel of maximum accumulation in each cluster. Clusters whose
    peak accumulation is below `min_mouth_cells` are dropped (they are
    hillslope rills, not streams).
    """
    with rasterio.open(stream_tif) as s, rasterio.open(dem_tif) as d, \
            rasterio.open(acc_tif) as a:
        streams = s.read(1)
        dem = d.read(1)
        acc = a.read(1)
        transform = s.transform
        s_mask = (streams == 1)
        nd = np.isnan(dem) if d.nodata is None or np.isnan(d.nodata) else (dem == d.nodata)
        neigh = np.zeros_like(nd)
        neigh[1:, :] |= nd[:-1, :]
        neigh[:-1, :] |= nd[1:, :]
        neigh[:, 1:] |= nd[:, :-1]
        neigh[:, :-1] |= nd[:, 1:]
        mouths = s_mask & neigh
        # Cluster (8-connectivity) and pick peak-accumulation pixel per cluster
        lbl, n = ndimage.label(mouths, structure=np.ones((3, 3), dtype=bool))
        pts = []
        for i in range(1, n + 1):
            comp = (lbl == i)
            peak = np.nanmax(acc[comp])
            if peak < min_mouth_cells:
                continue
            comp_acc = np.where(comp, acc, -np.inf)
            y, x = np.unravel_index(int(np.argmax(comp_acc)), comp_acc.shape)
            xx, yy = rasterio.transform.xy(transform, y, x)
            pts.append((xx, yy))
    return np.array(pts) if pts else np.zeros((0, 2))


def pond_interior_max_acc(pond_gdf: gpd.GeoDataFrame, acc_tif: Path
                           ) -> tuple[np.ndarray, np.ndarray]:
    """For each pond polygon, return (xy of max-acc interior pixel, acc value).
    Used for both on-stream dams (classification) and pond-catchment tracing.
    """
    from rasterio.features import rasterize
    with rasterio.open(acc_tif) as a:
        acc = a.read(1)
        transform = a.transform
        shape_ = acc.shape
    xy = np.full((len(pond_gdf), 2), np.nan)
    peak = np.full(len(pond_gdf), np.nan)
    for i, geom in enumerate(pond_gdf.geometry):
        mask = rasterize([(geom, 1)], out_shape=shape_, transform=transform,
                         fill=0, dtype="uint8").astype(bool)
        if not mask.any():
            continue
        vals = np.where(mask, acc, -np.inf)
        peak[i] = float(np.nanmax(vals))
        y, x = np.unravel_index(int(np.argmax(vals)), shape_)
        xy[i] = rasterio.transform.xy(transform, y, x)
    return xy, peak


def dam_outlet_points(dam_gdf: gpd.GeoDataFrame, acc_tif: Path,
                       min_dam_acc_cells: int) -> tuple[np.ndarray, np.ndarray]:
    """Classify each pond polygon by its interior max-accumulation. Ponds with
    max(acc) >= min_dam_acc_cells are on-stream dams → return their outlet
    points and kept indices."""
    xy, peak = pond_interior_max_acc(dam_gdf, acc_tif)
    keep = (peak >= min_dam_acc_cells) & np.isfinite(peak)
    keep_idx = np.where(keep)[0]
    pts = xy[keep] if keep.any() else np.zeros((0, 2))
    return pts, keep_idx


LANDUSE_SHP = ROOT / ("swat_plus/data/physical_base/landuse/④土地利用現況図/"
                      "GISデータ（土地利用現況図）/H28年3月_石垣・与那国地域.shp")

# TIMOKU categories that indicate ag fields producing sediment + pesticide runoff
AG_RUNOFF_TIMOKU = {"サトウキビ畑", "パイナップル畑", "普通畑", "田", "果樹園",
                    "その他の樹木畑", "牧場・牧草地", "温室"}


def count_stream_pixels_inside(pond_gdf: gpd.GeoDataFrame, stream_tif: Path
                                 ) -> np.ndarray:
    """For each pond, count stream-raster pixels whose centre falls inside the
    pond polygon. Used to distinguish 'dam spanning a stream' from 'pond
    beside a stream'."""
    from rasterio.features import rasterize
    with rasterio.open(stream_tif) as s:
        streams = (s.read(1) == 1)
        transform = s.transform
        shape_ = streams.shape
    counts = np.zeros(len(pond_gdf), dtype=np.int32)
    for i, geom in enumerate(pond_gdf.geometry):
        mask = rasterize([(geom, 1)], out_shape=shape_, transform=transform,
                         fill=0, dtype="uint8").astype(bool)
        counts[i] = int((mask & streams).sum())
    return counts


def enrich_off_stream_ponds(pond_gdf: gpd.GeoDataFrame, acc_tif: Path,
                             d8_tif: Path, wbt: whitebox.WhiteboxTools,
                             work: Path) -> gpd.GeoDataFrame:
    """Compute contributing-area + upstream-landuse attributes for each off-
    stream pond, using a dedicated WBT Watershed run with pond interior max-
    acc pixels as pour points."""
    if len(pond_gdf) == 0:
        pond_gdf = pond_gdf.copy()
        pond_gdf["contributing_area_km2"] = np.nan
        pond_gdf["upstream_landuse_top3"] = ""
        pond_gdf["ag_fraction"] = np.nan
        pond_gdf["likely_sediment_basin"] = False
        return pond_gdf

    pond_gdf = pond_gdf.reset_index(drop=True).copy()
    xy, peak = pond_interior_max_acc(pond_gdf, acc_tif)
    # For ponds with no usable interior pixel, fall back to centroid
    fallback = ~np.isfinite(xy[:, 0])
    if fallback.any():
        c = pond_gdf.geometry.centroid
        xy[fallback, 0] = c.x.values[fallback]
        xy[fallback, 1] = c.y.values[fallback]

    pp_shp = str(work / "pond_pour_points.shp")
    pond_gdf["pond_idx"] = np.arange(1, len(pond_gdf) + 1, dtype=np.int32)
    pp = gpd.GeoDataFrame(
        {"FID": pond_gdf["pond_idx"].astype(np.int32),
         "geometry": [Point(x, y) for x, y in xy]},
        crs="EPSG:32651",
    )
    pp.to_file(pp_shp, driver="ESRI Shapefile")

    pond_catch_tif = str(work / "pond_catchments.tif")
    wbt_tool(wbt, "watershed",
             d8_pntr=str(d8_tif), pour_pts=pp_shp, output=pond_catch_tif)

    # Load landuse
    lu = gpd.read_file(LANDUSE_SHP).to_crs(32651)
    lu["geometry"] = lu.geometry.make_valid()

    # Polygonize pond catchments → per-pond polygon
    with rasterio.open(pond_catch_tif) as r:
        arr = r.read(1)
        transform = r.transform
        nodata = r.nodata
    mask = arr != nodata if nodata is not None else ~np.isnan(arr)
    polys: dict[int, list] = {}
    for geom, val in rio_shapes(arr, mask=mask, transform=transform):
        polys.setdefault(int(val), []).append(shape(geom))
    # merge per pond_idx
    from shapely.ops import unary_union
    contrib_km2 = np.zeros(len(pond_gdf))
    top3 = [""] * len(pond_gdf)
    ag_frac = np.zeros(len(pond_gdf))
    for i, pid in enumerate(pond_gdf["pond_idx"]):
        if pid not in polys:
            continue
        cat_geom = unary_union(polys[pid])
        contrib_km2[i] = cat_geom.area / 1e6
        # Landuse fractions within the catchment
        sel = lu[lu.geometry.intersects(cat_geom)]
        if len(sel) == 0:
            continue
        sel = sel.copy()
        sel["clip_area"] = sel.geometry.intersection(cat_geom).area
        by_cat = sel.groupby("TIMOKU")["clip_area"].sum().sort_values(ascending=False)
        total = by_cat.sum()
        if total <= 0:
            continue
        top3[i] = "; ".join(f"{k}:{v/total*100:.0f}%" for k, v in by_cat.head(3).items())
        ag_frac[i] = by_cat[by_cat.index.isin(AG_RUNOFF_TIMOKU)].sum() / total

    pond_gdf["contributing_area_km2"] = contrib_km2
    pond_gdf["upstream_landuse_top3"] = top3
    pond_gdf["ag_fraction"] = ag_frac
    # Heuristic: likely_sediment_basin if ≥60% ag upstream AND contributing area > 1 ha
    pond_gdf["likely_sediment_basin"] = (
        (ag_frac >= 0.60) & (contrib_km2 >= 0.01)
    )
    return pond_gdf


def fill_hillslope_gaps(watersheds_tif: Path, dem_tif: Path,
                        out_tif: Path) -> tuple[int, set[int]]:
    """Assign unassigned land pixels (DEM valid, watershed nodata) to new
    basin IDs by connected-component labeling. Returns (n_new, new_id_set).
    """
    with rasterio.open(watersheds_tif) as w:
        wsh = w.read(1).astype("int32")
        profile = w.profile
        wsh_nd = w.nodata
    with rasterio.open(dem_tif) as d:
        dem = d.read(1)
        land = ~(np.isnan(dem) if (d.nodata is None or np.isnan(d.nodata))
                  else (dem == d.nodata))
    assigned = (wsh != wsh_nd) if wsh_nd is not None else (wsh != 0)
    gap = land & ~assigned
    lbl, n = ndimage.label(gap, structure=np.ones((3, 3), dtype=bool))
    # Start from an output that is 0 everywhere, copy in assigned cells only
    out = np.zeros_like(wsh, dtype="int32")
    out[assigned] = wsh[assigned].astype("int32")
    new_ids: set[int] = set()
    if n > 0:
        max_id = int(out[assigned].max()) if assigned.any() else 0
        offsets = np.where(lbl > 0, lbl + max_id, 0).astype("int32")
        out = np.where(gap, offsets, out).astype("int32")
        new_ids = set(range(max_id + 1, max_id + n + 1))
    profile.update(dtype="int32", nodata=0, compress="lzw")
    with rasterio.open(out_tif, "w", **profile) as dst:
        dst.write(out.astype("int32"), 1)
    return n, new_ids


def vectorize_streams(stream_tif: Path, pointer_tif: Path, out_geojson: Path) -> int:
    """Polygonize the stream raster as line segments, one per D8 step.

    Each stream pixel contributes one segment from its centre to the centre
    of its D8 downstream neighbour. WBT encodes D8 as 1(E),2(NE),4(N),8(NW),
    16(W),32(SW),64(S),128(SE).
    """
    d8_dx = {1: 1, 2: 1, 4: 0, 8: -1, 16: -1, 32: -1, 64: 0, 128: 1}
    d8_dy = {1: 0, 2: -1, 4: -1, 8: -1, 16: 0, 32: 1, 64: 1, 128: 1}
    with rasterio.open(stream_tif) as s, rasterio.open(pointer_tif) as p:
        streams = s.read(1)
        ptr = p.read(1)
        transform = s.transform
        s_mask = (streams == 1)
        ys, xs = np.where(s_mask)
        lines = []
        for y, x in zip(ys, xs):
            code = int(ptr[y, x])
            if code not in d8_dx:
                continue
            ny, nx = y + d8_dy[code], x + d8_dx[code]
            x0, y0 = rasterio.transform.xy(transform, y, x)
            x1, y1 = rasterio.transform.xy(transform, ny, nx)
            lines.append(LineString([(x0, y0), (x1, y1)]))
    gdf = gpd.GeoDataFrame({"geometry": lines}, crs="EPSG:32651")
    gdf.to_file(out_geojson, driver="GeoJSON")
    return len(gdf)


def _largest_shared_boundary_neighbor(target_geom, candidates: gpd.GeoDataFrame,
                                       sindex, exclude_id: int,
                                       id_col: str = "basin_id") -> int | None:
    """Return id of the candidate that shares the longest boundary with target_geom,
    or None if no neighbour touches. Caller passes the column name carrying the id.
    """
    best_id, best_len = None, 0.0
    for ci in sindex.intersection(target_geom.bounds):
        cand = candidates.iloc[ci]
        cand_id = int(cand[id_col])
        if cand_id == exclude_id:
            continue
        shared = target_geom.boundary.intersection(cand.geometry.boundary)
        if shared.is_empty:
            continue
        if shared.length > best_len:
            best_len, best_id = shared.length, cand_id
    return best_id


def _resolve_transitive(moves: dict[int, int]) -> dict[int, int]:
    """Collapse chains A->B->C into A->C."""
    out = {}
    for src in moves:
        seen = {src}
        tgt = moves[src]
        while tgt in moves and tgt not in seen:
            seen.add(tgt)
            tgt = moves[tgt]
        out[src] = tgt
    return out


def refine_basins(cat: gpd.GeoDataFrame, coast_line, *,
                  min_area_ha: float = 5.0,
                  coast_tol_m: float = 10.0) -> gpd.GeoDataFrame:
    """Post-process catchments for SWAT+ ingestion.

    Step 1 — sliver merge: iteratively dissolve any sub-basin smaller than
    min_area_ha into the neighbour with the longest shared boundary. Most
    of our hillslope_direct basins are pixel-scale labelling artefacts.

    Step 2 — outlet typing:
        'stream'       : kind=='stream' → drains via stream mouth (SCHISM point source)
        'coast_direct' : kind=='hillslope_direct' AND boundary touches the coast
                         → drains as sheet flow (SCHISM line source)
        'interior_gap' : kind=='hillslope_direct' AND no coast contact
                         → numerical artefact or karst sink; absorbed into
                           the largest stream-fed neighbour for SWAT+ ingest.

    Returns a GeoDataFrame with: basin_id, area_km2, kind, outlet_type, geometry.
    """
    # Strip down to a minimal frame keyed by `gid` (group id) so we never end
    # up with duplicate column names after rename/dissolve.
    work = gpd.GeoDataFrame({
        "gid": cat["basin_id"].astype(int).values,
        "src_kind": cat["kind"].values,
        "src_area": cat.geometry.area.values,
        "geometry": cat.geometry.values,
    }, crs=cat.crs)

    min_area = min_area_ha * 10000.0

    # --- Step 1: sliver merge (iterate until no progress) ---
    while True:
        merged = work.dissolve(by="gid", as_index=False)
        merged["m_area"] = merged.geometry.area
        small = merged[merged["m_area"] < min_area]
        if len(small) == 0:
            break
        sindex = merged.sindex
        moves: dict[int, int] = {}
        for _, srow in small.iterrows():
            sid = int(srow["gid"])
            tgt = _largest_shared_boundary_neighbor(srow.geometry, merged, sindex,
                                                    sid, id_col="gid")
            if tgt is not None:
                moves[sid] = tgt
        if not moves:
            break  # orphans — handled below
        moves = _resolve_transitive(moves)
        work["gid"] = work["gid"].map(lambda x: moves.get(x, x))

    # Step 1b — drop orphan slivers (still < min_area after touching-merge pass).
    # They are pixel-scale labelling artefacts along the DEM edge with no shared
    # boundary to any larger basin. Total area is typically <0.1 % of the island.
    merged = work.dissolve(by="gid", as_index=False)
    merged["m_area"] = merged.geometry.area
    orphans = merged[merged["m_area"] < min_area]["gid"].tolist()
    if orphans:
        dropped_area = work.loc[work["gid"].isin(orphans)].geometry.area.sum() / 1e6
        print(f"       dropped {len(orphans)} orphan slivers (total {dropped_area:.3f} km², "
              f"no shared-boundary neighbour for merge)")
        work = work[~work["gid"].isin(orphans)].copy()

    # Pick each merged basin's kind from its largest original piece.
    final_kind = (
        work.groupby("gid", group_keys=False)
            .apply(lambda g: g.loc[g["src_area"].idxmax(), "src_kind"],
                   include_groups=False)
            .to_dict()
    )
    out = work.dissolve(by="gid", as_index=False)
    out = out.rename(columns={"gid": "basin_id"})
    out["kind"] = out["basin_id"].map(final_kind)
    out["area_km2"] = out.geometry.area / 1e6
    out = out[["basin_id", "kind", "area_km2", "geometry"]].copy()

    # --- Step 2a: outlet typing (pre-absorb) ---
    coast_buf = coast_line.buffer(coast_tol_m)

    def _outlet_type(row):
        if row["kind"] == "stream":
            return "stream"
        return "coast_direct" if row.geometry.boundary.intersects(coast_buf) else "interior_gap"

    out["outlet_type"] = out.apply(_outlet_type, axis=1)

    # --- Step 2b: absorb interior_gap basins into largest stream-fed neighbour ---
    interior = out[out["outlet_type"] == "interior_gap"]
    if len(interior):
        absorb_moves: dict[int, int] = {}
        stream_fed = out[out["outlet_type"] == "stream"].reset_index(drop=True)
        if len(stream_fed):
            sindex = stream_fed.sindex
            for _, irow in interior.iterrows():
                tgt = _largest_shared_boundary_neighbor(
                    irow.geometry, stream_fed, sindex,
                    int(irow["basin_id"]), id_col="basin_id")
                if tgt is not None:
                    absorb_moves[int(irow["basin_id"])] = tgt
        if absorb_moves:
            absorb_moves = _resolve_transitive(absorb_moves)
            out["basin_id"] = out["basin_id"].map(lambda x: absorb_moves.get(int(x), int(x)))
            # Recompute kind / outlet_type from largest piece
            out["_a"] = out.geometry.area
            kind_map = (out.groupby("basin_id", group_keys=False)
                         .apply(lambda g: g.loc[g["_a"].idxmax(), "kind"],
                                include_groups=False)
                         .to_dict())
            otype_map = (out.groupby("basin_id", group_keys=False)
                          .apply(lambda g: g.loc[g["_a"].idxmax(), "outlet_type"],
                                 include_groups=False)
                          .to_dict())
            out = out.drop(columns=["_a"]).dissolve(by="basin_id", as_index=False)
            out["kind"] = out["basin_id"].map(kind_map)
            out["outlet_type"] = out["basin_id"].map(otype_map)
            out["area_km2"] = out.geometry.area / 1e6

    return out[["basin_id", "kind", "outlet_type", "area_km2", "geometry"]]


def polygonize_catchments(catch_tif: Path, out_geojson: Path) -> int:
    with rasterio.open(catch_tif) as r:
        arr = r.read(1)
        transform = r.transform
        nodata = r.nodata
    mask = arr != nodata if nodata is not None else ~np.isnan(arr)
    feats = []
    for geom, val in rio_shapes(arr, mask=mask, transform=transform):
        if val == nodata:
            continue
        feats.append({"basin_id": int(val), "geometry": shape(geom)})
    gdf = gpd.GeoDataFrame(feats, crs="EPSG:32651")
    # merge pieces with the same basin_id
    gdf = gdf.dissolve(by="basin_id", as_index=False)
    gdf["area_km2"] = gdf.geometry.area / 1e6
    gdf.to_file(out_geojson, driver="GeoJSON")
    return len(gdf)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stream-threshold", type=int, default=10000,
                    help="Min flow-accumulation cells to define a stream (default 10000 = 0.25 km2 at 5 m). "
                         "Targets perennial + main intermittent channels (~1 km/km² density on Ishigaki). "
                         "Lower thresholds (e.g. 4000 = 0.10 km2) capture rainy-season intermittents but "
                         "produce visually busy networks; SWAT+ HRU-level routing handles ephemeral channels.")
    ap.add_argument("--snap-dist", type=float, default=50.0,
                    help="Snap distance (m) for pour points to nearest high-accum stream")
    ap.add_argument("--min-mouth-cells", type=int, default=10000,
                    help="Minimum upstream cells for a coastal mouth (default 10000 = 0.25 km2). "
                         "Should match stream-threshold so mouths align with the modeled stream network.")
    ap.add_argument("--min-dam-acc-cells", type=int, default=400,
                    help="Minimum interior-acc for a dam to be treated as a real on-stream outlet "
                         "(default 400 = 0.01 km2; ponds below this are dropped)")
    ap.add_argument("--min-basin-area-ha", type=float, default=5.0,
                    help="Sub-basins below this area are merged into the longest-shared-boundary "
                         "neighbour (default 5.0 ha). Most hillslope_direct entries are pixel-scale "
                         "labelling artefacts that QSWAT+ would drop anyway.")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)

    wbt = whitebox.WhiteboxTools()
    wbt.set_working_dir(str(WORK))
    wbt.set_verbose_mode(False)

    dem_in = str(DEM)
    breached = str(WORK / "dem_breached.tif")
    d8 = str(WORK / "d8_pointer.tif")
    acc = str(WORK / "d8_acc.tif")
    streams = str(WORK / "streams.tif")
    pp_shp = str(WORK / "pour_points.shp")
    pp_snapped_shp = str(WORK / "pour_points_snapped.shp")
    catch_tif = str(WORK / "watersheds.tif")

    print("[1/8] Breaching depressions (least-cost)...")
    wbt_tool(wbt, "breach_depressions_least_cost",
             dem=dem_in, output=breached, dist=50, fill=True)

    print("[2/8] D8 pointer...")
    wbt_tool(wbt, "d8_pointer", dem=breached, output=d8)

    print("[3/8] D8 flow accumulation (cells)...")
    wbt_tool(wbt, "d8_flow_accumulation", i=breached, output=acc, out_type="cells")

    print(f"[4/8] Extracting streams (acc > {args.stream_threshold} cells = "
          f"{args.stream_threshold * 25 / 1e6:.3f} km^2)...")
    wbt_tool(wbt, "extract_streams",
             flow_accum=acc, output=streams, threshold=args.stream_threshold)

    print("[5/8] Locating pour points (stream mouths + dams)...")
    mouth_pts = build_coast_pour_points(
        Path(streams), Path(dem_in), Path(acc),
        min_mouth_cells=args.min_mouth_cells,
    )
    print(f"       stream mouths at coast (clustered, >= "
          f"{args.min_mouth_cells * 25 / 1e6:.3f} km^2 upstream): {len(mouth_pts)}")

    all_water = gpd.read_file(OUT / "dams_reservoirs.geojson")
    # Pour points: ONLY the 5 KSJ-registered reservoirs split a sub-basin.
    # Other water-body polygons (wide-river segments, small farm ponds) do not split
    # the channel network — they're either part of the channel or HRU-level features.
    ksj_only = all_water[all_water["dam_name"].notna()].copy()
    dam_pts, kept_local = dam_outlet_points(ksj_only, Path(acc),
                                             min_dam_acc_cells=args.min_dam_acc_cells)
    kept_orig_idx = ksj_only.iloc[kept_local].index.tolist() if len(kept_local) else []
    print(f"       KSJ-registered reservoirs used as pour points: {len(dam_pts)}/{len(ksj_only)}")
    print("       enriching ALL water polygons with contributing-area + upstream landuse...")
    ponds = enrich_off_stream_ponds(all_water.copy(), Path(acc), Path(d8), wbt, WORK)
    ponds["pour_point_used"] = ponds.index.isin(kept_orig_idx)
    ponds["stream_pixels_inside"] = count_stream_pixels_inside(ponds, Path(streams))
    ponds["area_ha"] = ponds.geometry.area / 10000.0
    # 2-class simulation-driven taxonomy (only what SWAT+ actually represents):
    #   reservoir : KSJ W01-registered on-stream impoundment → SWAT+ `reservoir` object.
    #               Splits the sub-basin and routes channel flow through its own water balance.
    #               (5 dams on Ishigaki: 底原 / 名蔵 / 真栄里 / 大浦 / 石垣)
    #   pond      : Off-stream small impoundment on agricultural HRU runoff path
    #               (ag_fraction >= 0.30, NOT on a stream channel) → SWAT+ HRU `pond`.
    #               Intercepts field runoff before it reaches the channel (e.g., 沈砂池).
    # Polygons that match neither — wide river segments (stream goes through them) and
    # tiny isolated rain-fed ponds with non-agricultural catchments — are dropped because
    # they are not separate SWAT+ objects (the channel handles wide-river flow; isolated
    # perched ponds don't intercept agricultural runoff materially).
    has_ksj = ponds["dam_name"].notna()
    # Strictly off-stream: no part of the modeled stream network passes through the polygon.
    # (At stream_threshold = 0.25 km², the network is the perennial + main intermittent channels;
    # ag-ditches with smaller drainage are NOT counted, so a pond on a small ditch is off-stream.)
    on_stream = ponds["stream_pixels_inside"] > 0
    is_ag_pond = (~has_ksj) & (~on_stream) & (ponds["ag_fraction"] >= 0.30)
    cat = np.where(has_ksj, "reservoir",
           np.where(is_ag_pond, "pond", "drop"))
    ponds["class"] = cat
    n_dropped = (ponds["class"] == "drop").sum()
    ponds = ponds[ponds["class"] != "drop"].copy()
    print(f"       dropped (wide-river segments / non-ag perched ponds): {n_dropped}")
    print("       class counts:")
    for k, v in ponds["class"].value_counts().items():
        print(f"         {k}: {v}")
    ponds.to_file(OUT / "ponds.geojson", driver="GeoJSON")
    ponds[ponds["class"] == "reservoir"].to_file(OUT / "dams_on_stream.geojson", driver="GeoJSON")
    off = ponds[ponds["class"] == "pond"]
    if len(off):
        off.to_file(OUT / "ponds_off_stream.geojson", driver="GeoJSON")

    all_pts = np.vstack([mouth_pts, dam_pts]) if len(dam_pts) else mouth_pts
    src = ["mouth"] * len(mouth_pts) + ["dam"] * len(dam_pts)
    pp_gdf = gpd.GeoDataFrame(
        {"pp_id": np.arange(1, len(all_pts) + 1, dtype=np.int32), "src": src,
         "geometry": [Point(xy) for xy in all_pts]},
        crs="EPSG:32651",
    )
    pp_gdf.to_file(pp_shp, driver="ESRI Shapefile")

    print(f"[6/8] Snapping pour points (within {args.snap_dist} m)...")
    wbt_tool(wbt, "jenson_snap_pour_points",
             pour_pts=pp_shp, streams=streams, output=pp_snapped_shp,
             snap_dist=args.snap_dist)

    print("[7/9] Running Watershed...")
    wbt_tool(wbt, "watershed",
             d8_pntr=d8, pour_pts=pp_snapped_shp, output=catch_tif)

    print("[8/9] Filling hillslope-direct gaps with connected-component labeling...")
    filled_tif = str(WORK / "watersheds_filled.tif")
    n_gaps, new_ids = fill_hillslope_gaps(Path(catch_tif), Path(dem_in), Path(filled_tif))
    print(f"       hillslope-direct basins added: {n_gaps}")

    print("[9/9] Vectorizing outputs...")
    n_streams = vectorize_streams(Path(streams), Path(d8), OUT / "streams.geojson")
    polygonize_catchments(Path(filled_tif), OUT / "catchments.geojson")
    pp_gdf.to_file(OUT / "outlets.geojson", driver="GeoJSON")
    # Tag raw basin kind, then refine: merge slivers + tag outlet_type for SCHISM coupling.
    cat = gpd.read_file(OUT / "catchments.geojson")
    cat["kind"] = cat["basin_id"].apply(lambda i: "hillslope_direct" if i in new_ids else "stream")
    raw_n = len(cat)
    raw_hill = (cat["kind"] == "hillslope_direct").sum()
    print(f"       raw basins: {raw_n} ({raw_n - raw_hill} stream-fed + {raw_hill} hillslope-direct)")
    print(f"       refining: merging slivers <{args.min_basin_area_ha} ha + tagging outlet_type...")
    island = gpd.read_file(OUT / "island_outline.geojson")
    coast = island.geometry.iloc[0].boundary
    cat = refine_basins(cat, coast, min_area_ha=args.min_basin_area_ha)
    cat.to_file(OUT / "catchments.geojson", driver="GeoJSON")
    n_basins = len(cat)
    n_stream_b = (cat["outlet_type"] == "stream").sum()
    n_coast = (cat["outlet_type"] == "coast_direct").sum()
    n_interior = (cat["outlet_type"] == "interior_gap").sum()

    print()
    print(f"Done. {n_streams} stream segments, {n_basins} sub-basins after refinement")
    print(f"       outlet_type: stream={n_stream_b}, coast_direct={n_coast}, interior_gap={n_interior}")
    print(f"Outputs in: {OUT}")
    print("  streams.geojson         — stream network (lines)")
    print("  catchments.geojson      — sub-basins (polygons; attr: basin_id, kind, "
          "outlet_type, area_km2)")
    print("  outlets.geojson         — pour points (points, attr: pp_id, src)")
    print("  dams_on_stream.geojson  — on-stream reservoirs (used as pour points)")
    print("  ponds_off_stream.geojson — off-stream farm ponds (modeled at HRU level in SWAT+)")


if __name__ == "__main__":
    main()
