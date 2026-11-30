"""TE02 - Filter 2 hazard scoring, authority gate and the safe-window logic."""
import json
import os

import numpy as np
import pytest

from backend.filter2_safety import hazard_score
from backend.ingest_bmd import evaluate
from backend.harmonize import parse_time

ROOT = os.environ["JB_ROOT"]


def _cfg(n):
    with open(os.path.join(ROOT, "config", n + ".json"), encoding="utf8") as f:
        return json.load(f)


def test_hazard_score_at_the_limits():
    assert hazard_score(1.0, 1.0, 2.5) == 1.0
    assert hazard_score(2.5, 1.0, 2.5) == 0.0
    assert hazard_score(1.75, 1.0, 2.5) == pytest.approx(0.5)
    assert hazard_score(9.0, 1.0, 2.5) == 0.0


def test_hazard_score_for_visibility_smaller_is_worse():
    safe, stop = 2000.0, 500.0
    assert hazard_score(5000.0, safe, stop) == 1.0
    assert hazard_score(500.0, safe, stop) == 0.0
    assert 0 < hazard_score(1000.0, safe, stop) < 1


def test_every_vessel_class_has_all_six_hazards_with_safe_before_stop():
    r = _cfg("safety_rules")
    for name, v in r["vessel_classes"].items():
        for h in ("hs", "wind", "gust", "vis", "ts", "cur"):
            safe, stop = v["limits"][h]
            assert safe != stop, (name, h)
    assert r["status"].upper().startswith("PROVISIONAL")


def test_trawler_is_never_less_tolerant_than_country_boat_for_waves():
    r = _cfg("safety_rules")["vessel_classes"]
    assert r["TRAWLER"]["limits"]["hs"][1] >= r["COUNTRY"]["limits"]["hs"][1]


def test_gate_table_matches_thesis_table_3_28():
    s = _cfg("bmd_mapping")["states"]
    assert s["NONE_FRESH"]["gate"] == {"nearshore": 1, "deep": 1}
    assert s["CAUTIONARY"]["gate"] == {"nearshore": 0.5, "deep": 0}
    assert s["STORM_OR_DANGER"]["gate"] == {"nearshore": 0, "deep": 0}
    assert s["UNKNOWN"]["gate"] == {"nearshore": 0.5, "deep": 0.5}


def test_unknown_warning_is_never_no_warning():
    m = _cfg("bmd_mapping")
    now = parse_time("2026-11-29T10:00:00Z")
    assert evaluate([], now, m)["state"] == "UNKNOWN"
    old = dict(issued_utc="2026-11-28T00:00:00Z", valid_until_utc="2026-11-30T00:00:00Z", signal_type="NONE", verified=True)
    assert evaluate([old], now, m)["state"] == "UNKNOWN"                       # older than the stale limit
    unver = dict(issued_utc="2026-11-29T09:00:00Z", valid_until_utc="2026-11-30T00:00:00Z", signal_type="NONE", verified=False)
    assert evaluate([unver], now, m)["state"] == "UNKNOWN"
    expired = dict(issued_utc="2026-11-29T08:00:00Z", valid_until_utc="2026-11-29T09:00:00Z", signal_type="NONE", verified=True)
    assert evaluate([expired], now, m)["state"] == "UNKNOWN"


def test_only_verified_fresh_bulletin_gives_none_fresh():
    m = _cfg("bmd_mapping")
    now = parse_time("2026-11-29T10:00:00Z")
    ok = dict(issued_utc="2026-11-29T08:00:00Z", valid_until_utc="2026-11-29T20:00:00Z", signal_type="NONE", verified=True)
    assert evaluate([ok], now, m)["state"] == "NONE_FRESH"


def test_signal_numbers_map_to_cautionary_or_danger():
    m = _cfg("bmd_mapping")
    now = parse_time("2026-11-29T10:00:00Z")
    base = dict(issued_utc="2026-11-29T08:00:00Z", valid_until_utc="2026-11-29T20:00:00Z", verified=True, signal_type="LOCAL")
    assert evaluate([dict(base, signal_number=2)], now, m)["state"] == "CAUTIONARY"
    assert evaluate([dict(base, signal_number=7)], now, m)["state"] == "STORM_OR_DANGER"
    assert evaluate([dict(base, signal_number="x")], now, m)["state"] == "UNKNOWN"


def test_decision_never_exceeds_caution_without_release_gates():
    from backend.decision_engine import CAUTION, FAVOURABLE, decide
    pai = np.full((2, 3), 4)                                                    # very high PAI class
    out2 = np.full((2, 3), 2)                                                   # Safe
    cls3 = np.zeros((2, 3), int)                                                # PASS
    s = decide(pai, out2, cls3, 0, favourable_allowed=False)
    assert (s == CAUTION).all()
    s = decide(pai, out2, cls3, 0, favourable_allowed=True)
    assert (s == FAVOURABLE).all()
