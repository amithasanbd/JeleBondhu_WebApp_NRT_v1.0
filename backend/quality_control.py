"""JeleBondhu backend — quality control of the harmonised feeds.

Checks physical ranges (out-of-range values are set to missing, never clipped), hazard gaps inside the 72 h window, and the age of every critical input.
Writes data_cache/harmonized_qc.npz, data_cache/qc_report.json. A QC FAIL stops the advisory chain (publish.py keeps the previous files and marks them stale).
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys

import numpy as np

from backend.harmonize import CACHE, HAZARDS, cfg, iso, jdump, jload, log, parse_time, utcnow

RANGES = dict(hs=(0, 25), cur=(0, 5), wind=(0, 150), gust=(0, 200), vis=(0, 200000), wave_period=(0, 30),
              sst=(5, 40), sss=(0, 42), ssh=(-3, 3), mld_product=(0, 2000), u_surface=(-5, 5), v_surface=(-5, 5), chlorophyll=(0, 100), npp=(0, 5000),
              oxygen=(0, 500), nitrate=(0, 100), phosphate=(0, 10), silicate=(0, 200), pH=(7.0, 8.6), kd490=(0, 10))


def window_start(hours, now: dt.datetime) -> int:
    """Index of the first forecast hour >= the current hour (UTC)."""
    cur = now.replace(minute=0, second=0, microsecond=0)
    for i, h in enumerate(hours):
        if parse_time(h) >= cur:
            return i
    return len(hours)


def max_gap(valid: np.ndarray) -> np.ndarray:
    """Longest run of consecutive missing hours per station. valid: (hours, stations) boolean."""
    gap = np.zeros(valid.shape[1], int)
    run = np.zeros(valid.shape[1], int)
    for t in range(valid.shape[0]):
        run = np.where(valid[t], 0, run + 1)
        gap = np.maximum(gap, run)
    return gap


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--window-hours", type=int, default=73, help="departure hours 0..72 (73 values) so the 72 h snapshot exists")
    args = ap.parse_args(argv)
    now = utcnow()
    conf = cfg("confidence_rules")
    meta = jload(CACHE / "harmonized_meta.json", {})
    z = np.load(CACHE / "harmonized.npz", allow_pickle=False)
    A = {k: z[k].astype(float) for k in z.files}
    counts, reasons = {}, []
    for k in list(A):
        base = k.split("_", 1)[1] if k.startswith(("wx_", "oc_")) else k
        if base in RANGES and not base.endswith("filled"):
            lo, hi = RANGES[base]
            bad = np.isfinite(A[k]) & ((A[k] < lo) | (A[k] > hi))
            if bad.any():
                counts[k] = int(bad.sum())
                A[k] = np.where(bad, np.nan, A[k])
    report = dict(schema="qc_report/1", run_utc=iso(now), out_of_range=counts, status="OK", reasons=reasons)
    # ---- hazards: window, gaps, completeness
    hours = meta.get("weather_hours_utc") or []
    if hours and "wx_hs" in A:
        i0 = window_start(hours, now)
        n = min(args.window_hours, len(hours) - i0)
        report.update(window_start_index=i0, window_hours=int(n), window_start_utc=hours[i0] if i0 < len(hours) else None)
        if n < 24:
            reasons.append("HORIZON_TOO_SHORT")
        gaps, avail = [], []
        for h in HAZARDS:
            key = "wx_" + h
            arr = A[key][:, i0:i0 + n, :] if A[key].ndim == 3 else None
            if arr is None or arr.shape[1] == 0:
                continue
            any_model = np.isfinite(arr).any(axis=0)                  # (hours, stations): at least one model has the value
            gaps.append(max_gap(any_model))
            avail.append(any_model.mean(axis=0))
        gap = np.max(gaps, axis=0) if gaps else np.full(A["wx_hs"].shape[-1], 99)
        a2 = np.mean(avail, axis=0) if avail else np.zeros_like(gap, float)
        A["qc_gap_max_h"], A["qc_a2"] = gap.astype(float), a2
        report.update(stations_with_gap_gt_6h=int((gap > 6).sum()), mean_availability=float(np.nanmean(a2)))
        if (gap > 6).mean() > 0.5:
            reasons.append("HAZARD_GAPS_WIDESPREAD")
    else:
        reasons.append("NO_WEATHER_FEED")
    # ---- ages
    ages = {}
    for name, node in (meta.get("inputs") or {}).items():
        if node.get("retrieved_utc"):
            ages[name] = round((now - parse_time(node["retrieved_utc"])).total_seconds() / 3600, 2)
    report["ages_hours"] = ages
    limits = conf["max_age_hours"]
    for name, a in ages.items():
        if a > limits.get(name, 48):
            reasons.append(f"STALE_{name.upper()}")
    if "ocean" not in ages:
        reasons.append("NO_OCEAN_FEED")
    report["stale_flags"] = [r for r in reasons if r.startswith("STALE")]
    modes = {n: node.get("mode") for n, node in (meta.get("inputs") or {}).items()}
    report["data_modes"] = modes
    report["status"] = "FAIL" if any(r in ("NO_WEATHER_FEED", "HORIZON_TOO_SHORT") for r in reasons) else ("DEGRADED" if reasons else "OK")
    np.savez_compressed(CACHE / "harmonized_qc.npz", **A)
    jdump(CACHE / "qc_report.json", report, indent=1)
    log(f"QC {report['status']} {reasons}")
    return 0 if report["status"] != "FAIL" else 1


if __name__ == "__main__":
    sys.exit(main())
