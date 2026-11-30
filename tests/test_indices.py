"""TE01 - frozen PAI configuration: weights, thresholds, normalisation and the Filter 1 helper functions."""
import json
import os

import numpy as np
import pytest

from backend.filter1_pai import N, bounds_of

ROOT = os.environ["JB_ROOT"]


def _j(*p):
    with open(os.path.join(ROOT, *p), encoding="utf8") as f:
        return json.load(f)


def test_weights_are_frozen_and_sum_to_one():
    w = _j("config", "pai_weights.json")
    fin = w["final"]
    assert abs(sum(fin.values()) - 1.0) < 1e-4
    assert fin["PPI"] == pytest.approx(0.3367, abs=1e-3)
    assert fin["PFZI_adv"] == pytest.approx(0.3072, abs=1e-3)


def test_thresholds_are_ordered():
    t = _j("config", "pai_thresholds.json")
    vals = [t[k] for k in ("P20", "P40", "P60", "P80")] if "P20" in t else list(t["thresholds"].values())
    assert vals == sorted(vals)
    assert all(0 < v < 1 for v in vals)


def test_normalisation_is_clipped_to_unit_interval():
    b = (0.0, 10.0, False)
    x = np.array([-5.0, 0.0, 5.0, 10.0, 99.0])
    y = N(x, b)
    assert y.min() >= 0 and y.max() <= 1
    assert y[2] == pytest.approx(0.5)


def test_log_normalisation_never_returns_nan_for_zero():
    y = N(np.array([0.0, 1e-9, 1.0]), (-2.0, 1.0, True))
    assert np.isfinite(y).all()


def test_bounds_cover_every_term_with_lower_below_upper():
    n = _j("config", "normalization_historical.json")
    b = bounds_of(n)
    assert len(b) >= 5
    for lo, hi, _ in b.values():
        assert hi >= lo


def test_nrt_calibration_is_pending_not_claimed():
    n = _j("config", "normalization_nrt.json")
    g = _j("config", "release_gates.json")
    if n["calibration"]["status"] != "CALIBRATED":
        assert g["gates"]["pai_nrt_calibrated"]["value"] is False
