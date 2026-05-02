#!/usr/bin/env python3
"""
02_smooth_fit.py — Per-parcel time-series → cycle-level double-logistic fit.

Pipeline per parcel (Joshi 2024 + Castro Manrique 2024 + Yang 2025):
  1. BISE downward-spike filter (Viovy 1992; Joshi 2024 §2.8)
  2. Linear interpolation onto a 1-day grid
  3. Savitzky-Golay smoothing (window 31 d, order 2)
  4. Trough-based cycle decomposition (find_peaks on −smoothed)
  5. Per cycle: 6-parameter double-logistic fit (Yang 2025 Eq. 7, Beck form)
  6. Analytical Yang 2025 Points A–F from the fit parameters
       Point B = T_a   (max growing rate, from sigmoid inflection)
       Point E = T_b   (max aging rate)
       Point A = T_a − 1.317 / S_a   (start green-up; CCR zero on rising side)
       Point C = T_a + 1.317 / S_a   (end peak-rise / start plateau)
       Point D = T_b − 1.317 / S_b   (start senescence)
       Point F = T_b + 1.317 / S_b   (end accelerating senescence)

Output: one JSON per parcel with all cycles + their fit params + stage dates.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit
from scipy.signal import find_peaks, savgol_filter


def bise_filter(days: np.ndarray, ndvi: np.ndarray,
                window_days: int = 30, threshold: float = 0.20) -> np.ndarray:
    """BISE (Best Index Slope Extraction; Viovy 1992; Joshi 2024 §2.8).

    A downward step from the last-kept value is treated as cloud noise and
    dropped IF a later observation within `window_days` recovers to within
    `threshold` × drop of the prior high. Sustained drops (no recovery) are
    real and kept.
    """
    n = len(ndvi)
    keep = np.ones(n, dtype=bool)
    if n < 2:
        return keep
    last_kept_val = float(ndvi[0])
    for i in range(1, n):
        if ndvi[i] >= last_kept_val:
            last_kept_val = float(ndvi[i])
            continue
        drop = last_kept_val - ndvi[i]
        # Look ahead within window for a recovery
        recovery = False
        for j in range(i + 1, n):
            if days[j] - days[i] > window_days:
                break
            if ndvi[j] >= last_kept_val - threshold * drop:
                recovery = True
                break
        if recovery:
            keep[i] = False
        else:
            last_kept_val = float(ndvi[i])
    return keep


def double_logistic(t, vmin_a, vmin_b, vmax, ta, tb, sa, sb):
    """Yang 2025 / Beck-style asymmetric double-logistic.

    V(t) = vmin_a + (vmax − vmin_a)·σ(s_a(t−t_a))
                  − (vmax − vmin_b)·σ(s_b(t−t_b))

    Approaches vmin_a as t → −∞, peaks near vmax for t_a < t < t_b, then
    relaxes to vmin_b as t → +∞.
    """
    asc = (vmax - vmin_a) / (1.0 + np.exp(-sa * (t - ta)))
    dsc = (vmax - vmin_b) / (1.0 + np.exp(-sb * (t - tb)))
    return vmin_a + asc - dsc


def yang_points(params):
    """Return cycle-relative day offsets for Yang 2025 Points A–F."""
    vmin_a, vmin_b, vmax, ta, tb, sa, sb = params
    da = 1.317 / max(abs(sa), 1e-6)
    db = 1.317 / max(abs(sb), 1e-6)
    return {"A": ta - da, "B": ta, "C": ta + da,
            "D": tb - db, "E": tb, "F": tb + db}


def split_cycles(grid_days: np.ndarray, smoothed: np.ndarray,
                 min_cycle_days: int = 270, prominence: float = 0.20):
    """Find trough indices bounding individual cycles.

    Sugarcane cycles are 12–18 months with a single annual peak; we want at
    most ⌈span/365⌉ cycles. Trough detection uses a high prominence (0.20) to
    avoid spurious mid-cycle dips and a long minimum distance (≥9 months)
    between troughs.
    """
    troughs, _ = find_peaks(-smoothed,
                            prominence=prominence,
                            distance=max(min_cycle_days, 30))
    boundaries = [0] + sorted(int(t) for t in troughs) + [len(grid_days) - 1]
    cycles = []
    for i in range(len(boundaries) - 1):
        a, b = boundaries[i], boundaries[i + 1]
        if (grid_days[b] - grid_days[a]) >= min_cycle_days // 2:
            cycles.append((a, b))
    return cycles


def fit_one_cycle(t_days_local: np.ndarray, ndvi: np.ndarray):
    """Fit asymmetric double-logistic to one cycle. t_days_local must start at 0."""
    vmax_obs = float(np.nanmax(ndvi))
    vmin_obs = float(np.nanmin(ndvi))
    if vmax_obs - vmin_obs < 0.05:
        return None
    imax = int(np.nanargmax(ndvi))
    n = len(t_days_local)
    ta0 = t_days_local[max(imax // 2, 1)]
    tb0 = t_days_local[min(imax + max((n - imax) // 2, 1), n - 1)]
    p0 = [vmin_obs, vmin_obs, vmax_obs, float(ta0), float(tb0), 0.05, 0.05]
    lo = [0.0, 0.0, 0.05,
          float(t_days_local[0]), float(t_days_local[0]),
          0.005, 0.005]
    hi = [0.7, 0.7, 1.0,
          float(t_days_local[-1] + 30), float(t_days_local[-1] + 60),
          0.5, 0.5]
    try:
        popt, _ = curve_fit(double_logistic, t_days_local, ndvi,
                            p0=p0, bounds=(lo, hi), maxfev=6000)
    except Exception:
        return None
    # Sanity: ta should precede tb
    if popt[3] >= popt[4]:
        return None
    # Sanity: vmax saturated against upper bound on a short cycle is a
    # partial-cycle artifact (insufficient descending-side data)
    cycle_span = t_days_local[-1] - t_days_local[0]
    if popt[2] >= 0.95 and cycle_span < 240:
        return None
    return popt


def process_parcel(csv_path: Path, out_path: Path,
                   sg_window: int = 31, sg_order: int = 2,
                   min_obs: int = 15, min_clear_pixels: int = 5) -> dict | None:
    df = pd.read_csv(csv_path)
    df = df.dropna(subset=["ndvi_mean"])
    if df.empty:
        return None
    if "n_clear_pixels" in df.columns:
        df = df[df["n_clear_pixels"] >= min_clear_pixels]
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").drop_duplicates("date").reset_index(drop=True)
    if len(df) < min_obs:
        return None

    t0 = df["date"].iloc[0]
    days = (df["date"] - t0).dt.days.to_numpy()
    ndvi = df["ndvi_mean"].to_numpy(dtype=float)

    # 1. BISE
    keep = bise_filter(days, ndvi)
    days_k = days[keep]
    ndvi_k = ndvi[keep]
    if len(days_k) < min_obs:
        return None

    # 2. Daily grid via linear interpolation
    grid = np.arange(int(days_k[0]), int(days_k[-1]) + 1, dtype=int)
    ndvi_grid = np.interp(grid, days_k, ndvi_k)

    # 3. Savitzky-Golay
    win = sg_window if sg_window % 2 == 1 else sg_window + 1
    if len(grid) < win + 5:
        return None
    smoothed = savgol_filter(ndvi_grid, window_length=win, polyorder=sg_order)

    # 4. Cycle decomposition
    cycles = split_cycles(grid, smoothed)
    cycle_records = []
    for (a, b) in cycles:
        if b - a < 120:
            continue
        t_seg = grid[a:b + 1].astype(float)
        v_seg = smoothed[a:b + 1]
        t_local = t_seg - t_seg[0]
        params = fit_one_cycle(t_local, v_seg)
        if params is None:
            continue
        pts = yang_points(params)
        cycle_start = t0 + pd.Timedelta(days=int(t_seg[0]))
        pts_dates = {
            k: (cycle_start + pd.Timedelta(days=int(round(v)))).strftime("%Y-%m-%d")
            for k, v in pts.items()
        }
        # 4 BBCH stages from Yang 2025 §3.4.1
        # Enforce ordering: germ ≤ till ≤ elong ≤ mat. When sa is high
        # (steep ascent), Point A and Point B converge to <20 d apart, so
        # the +20-d offset for tillering would push it past elongation.
        # Cap till at elong-1 d in that case (stages indistinguishable).
        d_germ = pts["A"] - 25
        d_till = min(pts["A"] + 20, pts["B"] - 1)
        d_elong = pts["B"]
        d_mat   = max(pts["E"], d_elong + 1)
        stage_dates = {
            "germination":  (cycle_start + pd.Timedelta(days=int(round(d_germ)))).strftime("%Y-%m-%d"),
            "tillering":    (cycle_start + pd.Timedelta(days=int(round(d_till)))).strftime("%Y-%m-%d"),
            "elongation":   (cycle_start + pd.Timedelta(days=int(round(d_elong)))).strftime("%Y-%m-%d"),
            "maturity":     (cycle_start + pd.Timedelta(days=int(round(d_mat)))).strftime("%Y-%m-%d"),
        }
        cycle_records.append({
            "cycle_start": cycle_start.strftime("%Y-%m-%d"),
            "cycle_end":   (cycle_start + pd.Timedelta(days=int(t_seg[-1] - t_seg[0]))).strftime("%Y-%m-%d"),
            "cycle_length_days": int(t_seg[-1] - t_seg[0]),
            "params": dict(zip(
                ["vmin_a", "vmin_b", "vmax", "ta", "tb", "sa", "sb"],
                map(float, params),
            )),
            "yang_points": pts_dates,
            "bbch_stage_dates": stage_dates,
            "vmin_obs": float(v_seg.min()),
            "vmax_obs": float(v_seg.max()),
            "amplitude": float(v_seg.max() - v_seg.min()),
        })

    result = {
        "polygon_uu": csv_path.stem,
        "n_obs_raw": int(len(df)),
        "n_obs_after_bise": int(len(days_k)),
        "first_obs": df["date"].iloc[0].strftime("%Y-%m-%d"),
        "last_obs":  df["date"].iloc[-1].strftime("%Y-%m-%d"),
        "cycles": cycle_records,
    }
    out_path.write_text(json.dumps(result, indent=2))
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--in-dir",  default="sugarcane_phenology/output/ndvi_timeseries")
    ap.add_argument("--out-dir", default="sugarcane_phenology/output/fits")
    ap.add_argument("--sg-window", type=int, default=31)
    ap.add_argument("--sg-order",  type=int, default=2)
    ap.add_argument("--min-obs",   type=int, default=15,
                    help="Minimum observations after quality+BISE to attempt fit.")
    ap.add_argument("--min-clear-pixels", type=int, default=5,
                    help="Drop obs with fewer than this many SCL-clear pixels in the parcel.")
    args = ap.parse_args()

    in_dir = Path(args.in_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    csvs = sorted(in_dir.glob("*.csv"))
    print(f"Processing {len(csvs)} parcels from {in_dir}")
    n_ok = n_no_cycle = n_too_short = n_err = 0
    for csv in csvs:
        out = out_dir / f"{csv.stem}.json"
        try:
            res = process_parcel(csv, out, args.sg_window, args.sg_order,
                                 args.min_obs, args.min_clear_pixels)
        except Exception as exc:
            print(f"  {csv.stem}: ERR {exc}")
            n_err += 1
            continue
        if res is None:
            n_too_short += 1
        elif not res["cycles"]:
            n_no_cycle += 1
        else:
            n_ok += 1
            print(f"  {csv.stem}: {len(res['cycles'])} cycles, "
                  f"{res['n_obs_after_bise']}/{res['n_obs_raw']} after BISE")
    print(f"Done. ok={n_ok}, no_cycle={n_no_cycle}, too_short={n_too_short}, err={n_err}")


if __name__ == "__main__":
    main()
