#!/usr/bin/env python3
"""
01b_fetch_landsat.py — Landsat-5/7/8/9 NDVI parcel-mean time series, with
inline Roy 2016 / Claverie 2018 harmonisation to the Sentinel-2 NDVI scale
so the output CSVs are drop-in compatible with the S2 fetcher (01_) for
downstream smoothing / fitting / classification.

Why we need this: S2 only goes back to 2015-06 (S2A) / 2017-03 (S2B). The
production target for the pesticide model is Sheikh 2009 (2007-05+), which
requires Landsat-5 TM (1984–2013), Landsat-7 ETM+ (1999–present, SLC-off
striping after 2003), Landsat-8 OLI (2013–present), Landsat-9 OLI-2
(2021–present). Microsoft Planetary Computer hosts all four sensors in the
unified `landsat-c2-l2` Collection 2 Level-2 surface-reflectance archive.

Output format (drop-in compatible with 01_fetch_timeseries.py):
  per-parcel CSVs at <out-dir>/<polygon_uu>.csv with columns:
    date, ndvi_mean, n_clear_pixels, sensor
  (sensor column is informational; 02_smooth_fit.py ignores it.)

NDVI is harmonised to S2 reference scale via Roy 2016 / Claverie 2018:
  - L9 OLI-2 → S2: identity (OLI-2 ≈ OLI ≈ MSI for NDVI)
  - L8 OLI   → S2: identity
  - L7 ETM+  → S2: ndvi_S2 = 0.965 · ndvi_L7 + 0.011
  - L5 TM    → S2: ndvi_S2 = 0.970 · ndvi_L5 + 0.014

Cloud / shadow / snow masking uses qa_pixel bit-flags (Landsat C2 L2 spec):
  bit 1 dilated_cloud, 2 cirrus, 3 cloud, 4 cloud_shadow, 5 snow

Surface-reflectance scaling: SR = DN · 0.0000275 − 0.2 (Landsat C2 L2 standard).

Resume-safe: per-parcel CSVs are appended; (date, sensor) pairs already
present are skipped. Use --clean to wipe the output dir first.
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
COLLECTION = "landsat-c2-l2"
EPSG_TARGET = 32651
RESOLUTION_M = 30          # Landsat native; harmonised parcel-means

# Sensor-platform → (red asset, nir asset, harmonisation slope, intercept)
# Asset names follow PC's STAC item-asset aliases (red, nir08).
HARMONISATION = {
    "landsat-9":  ("red", "nir08", 1.000, 0.000),
    "landsat-8":  ("red", "nir08", 1.000, 0.000),
    "landsat-7":  ("red", "nir08", 0.965, 0.011),
    "landsat-5":  ("red", "nir08", 0.970, 0.014),
}

# qa_pixel bit-mask: bits 1..5 must all be 0 (no dilated_cloud, cirrus,
# cloud, cloud_shadow, snow). bit 0 = "fill" (no-data) — also reject.
QA_BAD_MASK = (1 << 0) | (1 << 1) | (1 << 2) | (1 << 3) | (1 << 4) | (1 << 5)

# Landsat C2 L2 surface-reflectance DN → reflectance
SR_SCALE  = 0.0000275
SR_OFFSET = -0.2


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def _search_one_window(bbox_lonlat, datetime_str, retries=4, backoff_s=16):
    import time as _t
    last_exc = None
    for attempt in range(1, retries + 1):
        try:
            catalog = pystac_client.Client.open(STAC_PC)
            search = catalog.search(
                collections=[COLLECTION],
                bbox=bbox_lonlat,
                datetime=datetime_str,
            )
            return list(search.items())
        except Exception as exc:
            last_exc = exc
            wait = backoff_s * attempt
            log(f"  PC Landsat search {datetime_str} attempt {attempt}/{retries} failed: "
                f"{type(exc).__name__}; retrying in {wait}s")
            _t.sleep(wait)
    raise RuntimeError(f"STAC Landsat search {datetime_str} failed after {retries} attempts: {last_exc!r}")


def search_items(bbox_lonlat, start_iso, end_iso, max_cloud_pct=60,
                 chunk_months=4):
    s = pd.to_datetime(start_iso)
    e = pd.to_datetime(end_iso)
    all_items = []
    n_failed_windows = 0
    cur = s
    while cur < e:
        nxt = min(cur + pd.DateOffset(months=chunk_months),
                  e + pd.Timedelta(days=1))
        window = f"{cur:%Y-%m-%d}/{(nxt - pd.Timedelta(days=1)):%Y-%m-%d}"
        log(f"  STAC Landsat search window: {window}")
        try:
            items = _search_one_window(bbox_lonlat, window)
        except Exception as exc:
            log(f"    !! window {window} permanently failed; skipping. {exc}")
            n_failed_windows += 1
            cur = nxt
            continue
        kept = [it for it in items
                if (it.properties.get("eo:cloud_cover") or 0) < max_cloud_pct]
        platforms = pd.Series([it.properties.get("platform", "?")
                                for it in kept]).value_counts().to_dict()
        log(f"    → {len(items)} items, {len(kept)} after cloud<{max_cloud_pct}%; "
            f"platform mix: {platforms}")
        all_items.extend(kept)
        cur = nxt
    if n_failed_windows:
        log(f"  WARN: {n_failed_windows} windows permanently failed.")
    all_items.sort(key=lambda i: i.datetime)
    return all_items


def fetch_ndvi(item, bbox_lonlat):
    """Read one Landsat C2 L2 item, mask via qa_pixel, return NDVI on S2 scale."""
    platform = item.properties.get("platform", "")
    if platform not in HARMONISATION:
        raise RuntimeError(f"Unknown Landsat platform: {platform!r}")
    red_asset, nir_asset, slope, intercept = HARMONISATION[platform]

    item = planetary_computer.sign(item)
    stack = stackstac.stack(
        [item],
        assets=[red_asset, nir_asset, "qa_pixel"],
        bounds_latlon=bbox_lonlat,
        epsg=EPSG_TARGET,
        resolution=RESOLUTION_M,
        chunksize=2048,
        rescale=False,
    ).squeeze("time", drop=True)

    red_dn = stack.sel(band=red_asset).astype("float32").compute()
    nir_dn = stack.sel(band=nir_asset).astype("float32").compute()
    qa     = stack.sel(band="qa_pixel").astype("uint16").compute()

    # SR DN → reflectance
    red = red_dn * SR_SCALE + SR_OFFSET
    nir = nir_dn * SR_SCALE + SR_OFFSET

    denom = nir + red
    ndvi = xr.where(denom > 0, (nir - red) / denom, np.nan)
    # Bit-mask QA: keep only pixels with NO bad bits set
    qa_int = qa.astype("uint32")
    bad = (qa_int & QA_BAD_MASK) != 0
    valid = (~bad) & (red > 0) & (nir > 0) & (red < 1) & (nir < 1)
    ndvi_clean = ndvi.where(valid)
    # Roy 2016 / Claverie 2018 NDVI harmonisation to S2 scale
    ndvi_harm = slope * ndvi_clean + intercept
    ndvi_harm.rio.write_crs(EPSG_TARGET, inplace=True)
    return ndvi_harm, platform


def rasterize_labels(parcels_gdf, ndvi_template):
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
    sums   = np.bincount(lbl, weights=arr, minlength=n_parcels + 1)
    counts = np.bincount(lbl,             minlength=n_parcels + 1)
    means = np.full(n_parcels, np.nan, dtype=np.float32)
    nonzero = counts[1:] > 0
    means[nonzero] = sums[1:][nonzero] / counts[1:][nonzero]
    return means, counts[1:].astype(np.int32)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--parcels", required=True)
    ap.add_argument("--id-field", default="polygon_uu")
    ap.add_argument("--out-dir",
                    default="sugarcane_phenology/output/ndvi_timeseries_landsat")
    ap.add_argument("--start", default="2007-01-01")
    ap.add_argument("--end",   default="2014-12-31")
    ap.add_argument("--max-cloud", type=int, default=60)
    ap.add_argument("--filter-land-type", type=int, default=0,
                    help="Keep parcels with this land_type (200=畑/upland). 0 disables.")
    ap.add_argument("--min-area-m2", type=float, default=2000)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--clean", action="store_true")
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

    log(f"STAC Landsat search: {args.start} → {args.end}, cloud<{args.max_cloud}%")
    items = search_items(bbox_lonlat, args.start, args.end, args.max_cloud)
    log(f"Found {len(items)} Landsat C2 L2 items total")
    pf = pd.Series([it.properties.get("platform", "?") for it in items]).value_counts().to_dict()
    log(f"  platform mix: {pf}")

    csv_paths = {}
    seen_keys: dict[str, set] = {}   # set of "date|sensor" tuples
    HEADER = "date,ndvi_mean,n_clear_pixels,sensor\n"
    for pid in parcel_ids:
        p = out_dir / f"{pid}.csv"
        csv_paths[pid] = p
        if p.exists():
            try:
                df = pd.read_csv(p)
                if "sensor" not in df.columns:
                    df["sensor"] = ""
                seen_keys[pid] = set(
                    f"{d}|{s}" for d, s in zip(df["date"].astype(str),
                                                df["sensor"].astype(str))
                )
            except Exception:
                seen_keys[pid] = set()
        else:
            p.write_text(HEADER)
            seen_keys[pid] = set()

    labels = None
    n_obs_added = 0
    n_skipped_dates = 0
    n_err = 0
    t_start = datetime.now()
    for i, item in enumerate(items, 1):
        date_str = item.datetime.strftime("%Y-%m-%d")
        platform = item.properties.get("platform", "")
        key = f"{date_str}|{platform}"
        if all(key in seen_keys[pid] for pid in parcel_ids):
            n_skipped_dates += 1
            continue
        try:
            ndvi, _ = fetch_ndvi(item, bbox_lonlat)
        except Exception as exc:
            n_err += 1
            log(f"[{i}/{len(items)}] {date_str} {platform} FETCH-ERR {exc}")
            continue
        if labels is None:
            labels = rasterize_labels(parcels, ndvi)
            log(f"Rasterized parcels onto {labels.shape} grid (n_parcels={n_parcels})")
        try:
            means, counts = parcel_means_bincount(ndvi.values, labels, n_parcels)
        except Exception as exc:
            n_err += 1
            log(f"[{i}/{len(items)}] {date_str} {platform} ZONAL-ERR {exc}")
            continue

        n_ok = 0
        for j, pid in enumerate(parcel_ids):
            if key in seen_keys[pid]:
                continue
            if not np.isfinite(means[j]) or counts[j] == 0:
                continue
            with open(csv_paths[pid], "a") as fh:
                fh.write(f"{date_str},{float(means[j]):.5f},"
                          f"{int(counts[j])},{platform}\n")
            seen_keys[pid].add(key)
            n_ok += 1
            n_obs_added += 1
        if i % 20 == 0 or i == len(items):
            elapsed = (datetime.now() - t_start).total_seconds()
            rate = i / max(elapsed, 1)
            eta_s = (len(items) - i) / max(rate, 0.001)
            log(f"[{i}/{len(items)}] {date_str} {platform} +{n_ok}/{n_parcels} "
                f"rate={rate:.2f}/s eta={eta_s/60:.1f}m cum_obs={n_obs_added}")

    log(f"DONE. items={len(items)} skipped={n_skipped_dates} "
        f"errors={n_err} added_obs={n_obs_added}")


if __name__ == "__main__":
    main()
