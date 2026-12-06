"""JeleBondhu v3: day-specific, uncalibrated research PFZ maps, NEVER fishing trip clearance.

Source: the existing Filter-1 NRT daily arrays. No new weights, historical thresholds
or invented fish catches. The five colours are within-scene *relative quintiles*
across scored Bangladesh EEZ research cells, not independently validated
probabilities, operationally-calibrated habitat classes or official PFZ advisories.
"""
from __future__ import annotations
import datetime as dt
import sys
import numpy as np
from backend.harmonize import CACHE, STAGING, jdump, jload, iso, parse_time, utcnow, log

N_STATIONS = 2125
LEADS = {0: "now", 24: "24h", 48: "48h", 72: "72h"}
COMPONENTS = ("pai", "ppi", "pfzi", "ohi", "vi", "nsuit")
RELATIVE_LABELS = ["VERY_LOW", "LOW", "MODERATE", "HIGH", "VERY_HIGH"]


def relative_quintile(values: np.ndarray):
    a = np.asarray(values, dtype=float)
    good = np.isfinite(a)
    q = [None] * 4
    classes = np.full(a.shape, -1, dtype=np.int8)
    if int(good.sum()) >= 20:
        cuts = np.quantile(a[good], [.2, .4, .6, .8])
        # Equal values remain in the same class. No forced 'favourable' quota.
        classes[good] = np.searchsorted(cuts, a[good], side="left")
        q = [float(v) for v in cuts]
    return q, classes


def choose_date(times: list, target: dt.datetime):
    if not times:
        raise ValueError("No ocean valid times")
    distances = [abs((parse_time(t) - target).total_seconds()) for t in times]
    pos = int(np.argmin(distances))
    if distances[pos] > 18 * 3600:
        raise ValueError("No day-specific model valid time within 18 hours of " + iso(target))
    return pos


def main():
    fpath = CACHE / "filter1.npz"
    meta = jload(CACHE / "filter1_meta.json", {}) or {}
    if meta.get("status") != "OK" or not fpath.exists():
        raise RuntimeError("No successful Filter-1 output, refusing PFZ forecast generation")
    ocean_times = meta.get("times_utc") or []
    if not ocean_times:
        raise RuntimeError("Missing provenance: filter1 times_utc")
    arr = np.load(fpath, allow_pickle=False)
    if any(key not in arr.files or arr[key].shape != (len(ocean_times), N_STATIONS) for key in COMPONENTS):
        raise RuntimeError("PAI component matrices missing, incompatible shape or station count")
    run = utcnow()
    if str(meta.get("mode", "")).upper() == "DEMO":
        raise RuntimeError("No DEMO data may be published as an NRT PFZ forecast")
    output = {}
    for lead, suffix in LEADS.items():
        pos = choose_date(ocean_times, run + dt.timedelta(hours=lead))
        pai = arr["pai"][pos]
        cuts, relative_classes = relative_quintile(pai)
        score_count = int(np.isfinite(pai).sum())
        if score_count == 0:
            raise RuntimeError(f"No valid PAI cells for lead +{lead}h")
        vals = {}
        for variable in COMPONENTS:
            v = np.asarray(arr[variable][pos], dtype=float)
            vals[variable] = [round(float(x), 4) if np.isfinite(x) else None for x in v]
        payload = {
            "schema": "pfz_relative_research/1",
            "data_mode": "NRT",
            "run_utc": iso(run),
            "requested_horizon_hours": lead,
            "ocean_valid_utc": ocean_times[pos],
            "source": "JeleBondhu Filter-1, Copernicus Marine day-specific ocean arrays",
            "scientific_status": "EXPERIMENTAL_UNCALIBRATED",
            "monthly_thresholds_used": False,
            "calibration": meta.get("calibration", "UNCALIBRATED"),
            "temporal_compatibility": meta.get("temporal_compatibility", "NOT_ESTABLISHED"),
            "class_method": "within-forecast-day quintiles of finite PAI scores; relative EEZ ranking ONLY",
            "class_labels": RELATIVE_LABELS,
            "relative_cutpoints": cuts,
            "reference": "Current scene of Bangladesh EEZ research grid, not fish catch or trip clearance",
            "station_order": "station_id ascending, 1..2125",
            "station_count": N_STATIONS,
            "valid_pai_cells": score_count,
            "relative_class": [int(c) for c in relative_classes],
            "components": vals,
            "safety_decision_not_inferred": True,
        }
        rel = f"pfz/forecast_{suffix}.json"
        jdump(STAGING / rel, payload)
        output[suffix] = {"valid": ocean_times[pos], "scored": score_count, "quintiles": cuts}
    log("PFZ research maps generated: " + str(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
