#!/usr/bin/env python3
"""
01_fetch_timeseries.py — Sentinel-2 NDVI parcel-mean time series.

Optimization for production scale: pre-rasterize parcel labels once onto the
chosen output grid; per-item parcel-mean is one np.bincount call, which is
O(scene_pixels + n_parcels). Replaces rasterstats per-polygon masking, which
is O(scene_pixels × n_parcels) and dominates at 13k parcels.

Items are processed individually (per-tile, per-date). An earlier version
tried to mosaic tiles per date via stackstac.median(dim="time") to reduce
STAC reads, but that forces a dask reduction over multiple lazy assets and
was 5x slower than per-item reads at the smoke scale, defeating the point.

Resume-safe: per-parcel CSVs are appended; a date already in a parcel's CSV
is skipped. Use `--clean` to wipe the output dir first.

Citations:
  - Yang et al. 2025, Agriculture 15:1578 (NDVI best for sugarcane stage).
  - Joshi et al. 2024, Remote Sens. 16:4244 (per-pixel QA cloud filter).
"""
from __future__ import annotations

import argparse
import shutil
from datetime import datetime
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import planetary_computer
import pystac_client
import rioxarray  # noqa: F401
import stackstac
import xarray as xr
from rasterio.features import rasterize

STAC_PC = "https://planetarycomputer.microsoft.com/api/stac/v1"
STAC_E84 = "https://earth-search.aws.element84.com/v1"
COLLECTION_PC = "sentinel-2-l2a"
COLLECTION_E84 = "sentinel-2-l2a"  # Element84 v1 uses the same name
EPSG_TARGET = 32651       # UTM 51N — project standard
RESOLUTION_M = 20         # SCL native; B04/B08 resampled
CLEAR_SCL = {4, 5, 6}     # Sen2Cor clear classes: VEGETATION, NOT_VEG, WATER


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def _search_one_window(bbox_lonlat, datetime_str,
                       retries=4, backoff_s=16):
    """Single-window STAC search on Planetary Computer.

    Notes:
      - No cloud-cover query filter — we filter client-side instead. PC's
        server-side `eo:cloud_cover` filter was repeatedly timing out
        queries that succeed without it.
      - We do NOT sign items here. Signing is done just-in-time in
        fetch_ndvi(), because PC SAS tokens have ~45-min validity and a
        long fetch (>45 min after search) sees them expire mid-run.
    """
    import time as _t
    last_exc = None
    for attempt in range(1, retries + 1):
        try:
            catalog = pystac_client.Client.open(STAC_PC)
            search = catalog.search(
                collections=[COLLECTION_PC],
                bbox=bbox_lonlat,
                datetime=datetime_str,
            )
            return list(search.items())
        except Exception as exc:
            last_exc = exc
            wait = backoff_s * attempt
            log(f"  PC search {datetime_str} attempt {attempt}/{retries} failed: "
                f"{type(exc).__name__}; retrying in {wait}s")
            _t.sleep(wait)
    raise RuntimeError(f"STAC search {datetime_str} failed after {retries} attempts: {last_exc!r}")


def search_items(bbox_lonlat, start_iso, end_iso, max_cloud_pct=60,
                 chunk_months=2):
    """2-month chunked STAC search; client-side cloud filter; per-window
    failures are warned but do NOT crash the job."""
    s = pd.to_datetime(start_iso)
    e = pd.to_datetime(end_iso)
    all_items = []
    n_failed_windows = 0
    cur = s
    while cur < e:
        nxt = min(cur + pd.DateOffset(months=chunk_months), e + pd.Timedelta(days=1))
        window = f"{cur:%Y-%m-%d}/{(nxt - pd.Timedelta(days=1)):%Y-%m-%d}"
        log(f"  STAC search window: {window}")
        try:
            items = _search_one_window(bbox_lonlat, window)
        except Exception as exc:
            log(f"    !! window {window} permanently failed; skipping. {exc}")
            n_failed_windows += 1
            cur = nxt
            continue
        # Client-side cloud filter
        kept = [it for it in items
                if (it.properties.get("eo:cloud_cover") or 0) < max_cloud_pct]
        log(f"    → {len(items)} items, {len(kept)} after client cloud<{max_cloud_pct}% filter")
        all_items.extend(kept)
        cur = nxt
    if n_failed_windows:
        log(f"  WARN: {n_failed_windows} windows permanently failed.")
    all_items.sort(key=lambda i: i.datetime)
    return all_items


def fetch_ndvi(item, bbox_lonlat):
    """Read one S2 item, mask via SCL, return a 2-D NDVI xarray.

    Item is signed just-in-time (PC SAS tokens have ~45-min validity).
    """
    item = planetary_computer.sign(item)
    stack = stackstac.stack(
        [item],
        assets=["B04", "B08", "SCL"],
        bounds_latlon=bbox_lonlat,
        epsg=EPSG_TARGET,
        resolution=RESOLUTION_M,
        chunksize=2048,
        rescale=False,
    ).squeeze("time", drop=True)

    b04 = stack.sel(band="B04").astype("float32").compute()
    b08 = stack.sel(band="B08").astype("float32").compute()
    scl = stack.sel(band="SCL").astype("int16").compute()

    denom = b08 + b04
    ndvi = xr.where(denom > 0, (b08 - b04) / denom, np.nan)
    clear = xr.zeros_like(scl, dtype=bool)
    for cls in CLEAR_SCL:
        clear = clear | (scl == cls)
    valid = (b04 > 0) & (b08 > 0) & clear
    ndvi_clean = ndvi.where(valid)
    ndvi_clean.rio.write_crs(EPSG_TARGET, inplace=True)
    return ndvi_clean


def rasterize_labels(parcels_gdf, ndvi_template):
    """Rasterize parcels onto the NDVI grid. Pixel = (parcel_index + 1); 0 = no parcel."""
    transform = ndvi_template.rio.transform()
    height, width = ndvi_template.shape
    shapes = ((geom, idx + 1) for idx, geom in enumerate(parcels_gdf.geometry))
    return rasterize(
        shapes, out_shape=(height, width), transform=transform,
        fill=0, dtype=np.int32, all_touched=False,
    )


def parcel_means_bincount(ndvi_arr, labels_arr, n_parcels):
    arr = ndvi_arr.ravel()
    lbl = labels_arr.ravel()
    valid = np.isfinite(arr) & (lbl > 0)
    arr = arr[valid]
    lbl = lbl[valid]
    sums = np.bincount(lbl, weights=arr, minlength=n_parcels + 1)
    counts = np.bincount(lbl, minlength=n_parcels + 1)
    means = np.full(n_parcels, np.nan, dtype=np.float32)
    nonzero = counts[1:] > 0
    means[nonzero] = sums[1:][nonzero] / counts[1:][nonzero]
    return means, counts[1:].astype(np.int32)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--parcels", required=True)
    ap.add_argument("--id-field", default="polygon_uu")
    ap.add_argument("--out-dir", default="sugarcane_phenology/output/ndvi_timeseries")
    ap.add_argument("--start", default="2017-01-01")
    ap.add_argument("--end", default="2026-04-30")
    ap.add_argument("--max-cloud", type=int, default=60)
    ap.add_argument("--filter-land-type", type=int, default=200,
                    help="Keep parcels with this land_type (200=畑/upland). 0 disables.")
    ap.add_argument("--min-area-m2", type=float, default=2000)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--clean", action="store_true",
                    help="Wipe out-dir before fetching (no resume).")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    if args.clean and out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    log(f"Reading parcels: {args.parcels}")
    parcels = gpd.read_file(args.parcels)
    if parcels.crs is None or parcels.crs.to_epsg() != EPSG_TARGET:
        parcels = parcels.to_crs(EPSG_TARGET)
    if args.filter_land_type and "land_type" in parcels.columns:
        before = len(parcels)
        parcels = parcels[parcels["land_type"] == args.filter_land_type].copy()
        log(f"Filter land_type=={args.filter_land_type}: {before} → {len(parcels)}")
    parcels["_area_m2"] = parcels.geometry.area
    if args.min_area_m2 > 0:
        before = len(parcels)
        parcels = parcels[parcels["_area_m2"] >= args.min_area_m2].copy()
        log(f"Filter area>={args.min_area_m2:.0f} m²: {before} → {len(parcels)}")
    if args.limit > 0 and len(parcels) > args.limit:
        parcels = parcels.sample(n=args.limit, random_state=args.seed).reset_index(drop=True)
        log(f"Limit subset: n={len(parcels)} (seed={args.seed})")
    parcels = parcels.reset_index(drop=True)
    parcel_ids = parcels[args.id_field].astype(str).tolist()
    n_parcels = len(parcels)
    log(f"Final parcel count: {n_parcels}")

    parcels_lonlat = parcels.to_crs(4326)
    minx, miny, maxx, maxy = parcels_lonlat.total_bounds
    bbox_lonlat = [minx - 0.005, miny - 0.005, maxx + 0.005, maxy + 0.005]
    log(f"Parcel bbox (lonlat): {bbox_lonlat}")

    log(f"STAC search: {args.start} → {args.end}, cloud<{args.max_cloud}%")
    items = search_items(bbox_lonlat, args.start, args.end, args.max_cloud)
    log(f"Found {len(items)} S2 L2A items total")

    csv_paths = {}
    seen_dates: dict[str, set] = {}
    for pid in parcel_ids:
        p = out_dir / f"{pid}.csv"
        csv_paths[pid] = p
        if p.exists():
            try:
                seen_dates[pid] = set(pd.read_csv(p)["date"].astype(str).tolist())
            except Exception:
                seen_dates[pid] = set()
        else:
            p.write_text("date,ndvi_mean,n_clear_pixels\n")
            seen_dates[pid] = set()

    labels = None
    n_obs_added = 0
    n_skipped_dates = 0
    n_err = 0
    t_start = datetime.now()
    for i, item in enumerate(items, 1):
        date_str = item.datetime.strftime("%Y-%m-%d")
        if all(date_str in seen_dates[pid] for pid in parcel_ids):
            n_skipped_dates += 1
            continue
        try:
            ndvi = fetch_ndvi(item, bbox_lonlat)
        except Exception as exc:
            n_err += 1
            log(f"[{i}/{len(items)}] {date_str} FETCH-ERR {exc}")
            continue
        if labels is None:
            labels = rasterize_labels(parcels, ndvi)
            log(f"Rasterized parcels onto {labels.shape} grid (n_parcels={n_parcels})")
        try:
            means, counts = parcel_means_bincount(ndvi.values, labels, n_parcels)
        except Exception as exc:
            n_err += 1
            log(f"[{i}/{len(items)}] {date_str} ZONAL-ERR {exc}")
            continue

        n_ok = 0
        for j, pid in enumerate(parcel_ids):
            if date_str in seen_dates[pid]:
                continue
            if not np.isfinite(means[j]) or counts[j] == 0:
                continue
            with open(csv_paths[pid], "a") as fh:
                fh.write(f"{date_str},{float(means[j]):.5f},{int(counts[j])}\n")
            seen_dates[pid].add(date_str)
            n_ok += 1
            n_obs_added += 1
        if i % 20 == 0 or i == len(items):
            elapsed = (datetime.now() - t_start).total_seconds()
            rate = i / max(elapsed, 1)
            eta_s = (len(items) - i) / max(rate, 0.001)
            log(f"[{i}/{len(items)}] {date_str} +{n_ok}/{n_parcels} "
                f"rate={rate:.2f}/s eta={eta_s/60:.1f}m cum_obs={n_obs_added}")

    log(f"Done. Added {n_obs_added} obs across {n_parcels} parcels.")
    log(f"Items processed={len(items)-n_skipped_dates}, skipped={n_skipped_dates}, errors={n_err}")
    log(f"Output dir: {out_dir}")


if __name__ == "__main__":
    main()
