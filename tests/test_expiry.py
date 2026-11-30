"""TE04 - freshness: stale/expired/future inputs must degrade the advisory, never be shown as current."""
import datetime as dt
import json
import os

import numpy as np
import pytest

from backend.harmonize import parse_time
from backend.ingest_bmd import evaluate
from backend.quality_control import max_gap, window_start

ROOT = os.environ["JB_ROOT"]


def _cfg(n):
    with open(os.path.join(ROOT, "config", n + ".json"), encoding="utf8") as f:
        return json.load(f)


def test_bulletin_exactly_at_the_stale_limit_is_still_usable_but_later_is_not():
    m = _cfg("bmd_mapping")
    lim = float(m.get("stale_hours", 12))
    now = parse_time("2026-11-29T20:00:00Z")
    mk = lambda h: dict(issued_utc=(now - dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ"), valid_until_utc="2026-12-01T00:00:00Z", signal_type="NONE", verified=True)
    assert evaluate([mk(lim - 0.5)], now, m)["state"] == "NONE_FRESH"
    assert evaluate([mk(lim + 0.5)], now, m)["state"] == "UNKNOWN"


def test_bulletin_issued_in_the_future_is_rejected():
    m = _cfg("bmd_mapping")
    now = parse_time("2026-11-29T10:00:00Z")
    e = dict(issued_utc="2026-11-29T15:00:00Z", valid_until_utc="2026-11-30T00:00:00Z", signal_type="NONE", verified=True)
    r = evaluate([e], now, m)
    assert r["state"] == "UNKNOWN"


def test_publication_lifetimes_are_defined_and_warnings_expire_after_advisory():
    g = _cfg("release_gates")["publication"]
    assert g["expires_after_hours"]["advisory"] > 0
    assert g["expires_after_hours"]["warnings"] >= g["expires_after_hours"]["advisory"]
    assert g["max_input_age_hours"] >= 24


def test_confidence_rules_withdraw_below_threshold():
    c = _cfg("confidence_rules")
    assert c["withdraw_below"] < c["cap_caution_below"]
    assert c["gap_hours_withdraw"] == 6
    assert c["single_model_agreement"] <= 1


def test_max_gap_counts_the_longest_run_of_missing_hours():
    valid = np.array([[1, 1, 0, 0, 0, 1, 0, 1]], bool).T                      # one station, hours as rows
    g = max_gap(valid)
    assert int(np.ravel(g)[0]) == 3


def test_window_starts_at_the_current_hour_not_in_the_past():
    hours = [f"2026-11-29T{h:02d}:00:00Z" for h in range(0, 24)]
    now = dt.datetime(2026, 11, 29, 10, 30, tzinfo=dt.timezone.utc)
    i = window_start(hours, now)
    assert hours[i] >= "2026-11-29T10:00:00Z" and hours[i] <= "2026-11-29T11:00:00Z"
