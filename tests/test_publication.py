"""TE06 - publication gate: invariants that must hold before anything reaches the public site."""
import hashlib
import json
import os

import pytest

from backend.publish import FILES, N_STATIONS, check_advisory

ROOT = os.environ["JB_ROOT"]
DATA = os.path.join(ROOT, "docs", "data")


def _doc(states, bmd="NONE_FRESH", fav_allowed=False, calendar=True):
    cls = {c: dict(now={k: [states] * N_STATIONS if k == "st" else [0] * N_STATIONS for k in ("st", "s", "u", "a", "b", "c", "w", "rs")}) for c in ("COUNTRY", "MECH", "TRAWLER")}
    return {"fisher_lite/latest_advisory.json": dict(classes=cls, bmd=dict(state=bmd), closures_calendar_current=calendar, release=dict(favourable_allowed=fav_allowed))}


def test_clean_advisory_passes():
    p = []
    check_advisory(_doc(3), {}, p)
    assert p == []


def test_state_better_than_caution_is_refused_when_warning_is_unknown():
    p = []
    check_advisory(_doc(4, bmd="UNKNOWN"), {}, p)
    assert any("official-warning" in x for x in p)


def test_state_better_than_caution_is_refused_when_calendar_not_current():
    p = []
    check_advisory(_doc(4, calendar=False), {}, p)
    assert any("calendar" in x for x in p)


def test_favourable_is_refused_without_release_gates():
    p = []
    check_advisory(_doc(5, fav_allowed=False), {}, p)
    assert any("FAVOURABLE" in x for x in p)


def test_wrong_station_count_is_refused():
    d = _doc(3)
    d["fisher_lite/latest_advisory.json"]["classes"]["COUNTRY"]["now"]["st"] = [3] * 10
    p = []
    check_advisory(d, {}, p)
    assert any("stations" in x for x in p)


def test_all_planned_published_files_are_listed():
    names = set(FILES)
    for need in ("warnings/active_warnings.json", "warnings/closure_status.json", "fisher_lite/latest_advisory.json", "forecasts/forecast_72h.json", "forecasts/best_windows.json"):
        assert need in names


def test_release_gates_forbid_favourable_by_default():
    g = json.load(open(os.path.join(ROOT, "config", "release_gates.json"), encoding="utf8"))
    assert g["gates"]["pai_nrt_calibrated"]["value"] is False
    assert set(g["favourable_requires"]) <= set(g["gates"])


@pytest.mark.skipif(not os.path.exists(os.path.join(DATA, "manifest.json")), reason="nothing published yet")
def test_manifest_hashes_match_the_published_files():
    man = json.load(open(os.path.join(DATA, "manifest.json"), encoding="utf8"))
    for f in man["files"]:
        p = os.path.join(DATA, f["path"])
        assert os.path.exists(p), f["path"]
        assert hashlib.sha256(open(p, "rb").read()).hexdigest() == f["sha256"], f["path"]


@pytest.mark.skipif(not os.path.exists(os.path.join(DATA, "manifest.json")), reason="nothing published yet")
def test_demo_data_are_always_labelled_in_every_published_advisory():
    man = json.load(open(os.path.join(DATA, "manifest.json"), encoding="utf8"))
    if man["data_mode"] == "DEMO":
        adv = json.load(open(os.path.join(DATA, "fisher_lite", "latest_advisory.json"), encoding="utf8"))
        assert adv["data_mode"] == "DEMO"
