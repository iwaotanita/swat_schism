#!/usr/bin/env python3
"""
test_synthetic.py — Unit-style test of the smoothing/fit pipeline using
synthetic NDVI traces with known ground-truth Yang points. Run before
trusting real-data output.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from importlib import import_module

# Import 02_smooth_fit by file path (filename starts with digit so import-as-module fails)
import importlib.util
spec = importlib.util.spec_from_file_location("smooth_fit",
                                              Path(__file__).parent / "02_smooth_fit.py")
sf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sf)


def synth_cycle(t_days, ta, tb, sa=0.05, sb=0.05, vmax=0.85, vmin_a=0.18, vmin_b=0.22, noise=0.04):
    """Create a synthetic NDVI cycle from the same double-logistic model."""
    rng = np.random.default_rng(0)
    clean = sf.double_logistic(t_days, vmin_a, vmin_b, vmax, ta, tb, sa, sb)
    return clean + rng.normal(0, noise, size=len(t_days))


def add_cloud_spikes(values, n_spikes=8, depth=0.3, rng_seed=1):
    rng = np.random.default_rng(rng_seed)
    idx = rng.choice(len(values), n_spikes, replace=False)
    out = values.copy()
    out[idx] = np.maximum(out[idx] - depth, 0.05)
    return out, idx


def test_double_logistic_roundtrip():
    """Synthetic curve → fit → recover ta, tb within 5 d."""
    days = np.arange(0, 365, 5).astype(float)
    truth = dict(vmin_a=0.18, vmin_b=0.22, vmax=0.85, ta=80, tb=260, sa=0.06, sb=0.05)
    clean = sf.double_logistic(days, **truth)
    fit = sf.fit_one_cycle(days, clean)
    assert fit is not None, "fit failed on clean synthetic"
    err_ta = abs(fit[3] - truth["ta"])
    err_tb = abs(fit[4] - truth["tb"])
    print(f"  roundtrip ta err={err_ta:.1f}d  tb err={err_tb:.1f}d  vmax={fit[2]:.3f}")
    assert err_ta < 5 and err_tb < 5, "ta/tb recovery error > 5 days"


def test_bise_removes_spikes():
    """BISE should drop downward cloud-spike points, keep real seasonal drops."""
    days = np.arange(0, 365, 5).astype(int)
    clean = sf.double_logistic(days.astype(float), 0.18, 0.22, 0.85, 80, 260, 0.06, 0.05)
    spiked, spike_idx = add_cloud_spikes(clean, n_spikes=8, depth=0.35, rng_seed=2)
    keep = sf.bise_filter(days, spiked)
    n_dropped = (~keep).sum()
    n_spikes_caught = sum(1 for i in spike_idx if not keep[i])
    print(f"  BISE dropped {n_dropped} pts; caught {n_spikes_caught}/{len(spike_idx)} cloud spikes")
    assert n_spikes_caught >= len(spike_idx) // 2, "BISE caught fewer than half the spikes"


def test_yang_points_ordering():
    """A < B < C (rising side); D < E < F (descending side); B < E."""
    truth = dict(vmin_a=0.2, vmin_b=0.25, vmax=0.8, ta=100, tb=280, sa=0.05, sb=0.04)
    params = (truth["vmin_a"], truth["vmin_b"], truth["vmax"],
              truth["ta"], truth["tb"], truth["sa"], truth["sb"])
    pts = sf.yang_points(params)
    print(f"  pts={ {k: round(v,1) for k,v in pts.items()} }")
    assert pts["A"] < pts["B"] < pts["C"], "rising side ordering broken"
    assert pts["D"] < pts["E"] < pts["F"], "descending side ordering broken"
    assert pts["C"] < pts["D"], "rising side must precede descending side"


def test_full_pipeline_on_two_cycles():
    """Synthetic 2.5-year trace with two cycles → process_parcel finds 2 cycles."""
    import tempfile, os
    days = np.arange(0, 900, 5)
    t0 = pd.Timestamp("2022-01-01")
    cycle1 = sf.double_logistic(days.astype(float), 0.20, 0.22, 0.85, 100, 280, 0.06, 0.05)
    cycle2 = sf.double_logistic(days.astype(float), 0.20, 0.22, 0.85, 480, 660, 0.06, 0.05)
    # Combine: take the higher of the two so each cycle peaks separately
    combined = np.maximum(cycle1, cycle2)
    # Add noise + cloud spikes
    rng = np.random.default_rng(3)
    noisy = combined + rng.normal(0, 0.03, size=len(days))
    noisy, _ = add_cloud_spikes(noisy, n_spikes=10, depth=0.25, rng_seed=4)
    dates = [t0 + pd.Timedelta(days=int(d)) for d in days]
    df = pd.DataFrame({"date": dates, "ndvi_mean": noisy, "n_clear_pixels": 50})

    with tempfile.TemporaryDirectory() as td:
        csv = Path(td) / "synth_parcel.csv"
        df.to_csv(csv, index=False)
        out = Path(td) / "synth_parcel.json"
        res = sf.process_parcel(csv, out)
        assert res is not None and res["cycles"], "no cycles detected"
        n = len(res["cycles"])
        print(f"  detected {n} cycles in synthetic 2.5y trace")
        for i, c in enumerate(res["cycles"]):
            print(f"    cycle {i}: start={c['cycle_start']} len={c['cycle_length_days']}d "
                  f"vmax={c['params']['vmax']:.3f} stages={c['bbch_stage_dates']}")
        assert n >= 2, f"expected >=2 cycles, got {n}"


if __name__ == "__main__":
    print("test_double_logistic_roundtrip:")
    test_double_logistic_roundtrip()
    print("\ntest_bise_removes_spikes:")
    test_bise_removes_spikes()
    print("\ntest_yang_points_ordering:")
    test_yang_points_ordering()
    print("\ntest_full_pipeline_on_two_cycles:")
    test_full_pipeline_on_two_cycles()
    print("\nAll synthetic tests passed.")
