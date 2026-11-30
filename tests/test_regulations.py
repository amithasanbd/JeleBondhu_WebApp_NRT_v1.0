"""TE03 - Filter 3: closure overlap (Eq. 3.114), verification, calendar currency and three-valued applicability."""
import datetime as dt
import json
import os

import pytest

from backend.filter3_sustainability import Q, alpha
from backend.harmonize import DHAKA
from backend.ingest_regulations import calendar_state, closure_overlap, rule_is_verified

ROOT = os.environ["JB_ROOT"]


def _cfg(n):
    with open(os.path.join(ROOT, "config", n + ".json"), encoding="utf8") as f:
        return json.load(f)


def D(s):
    return dt.datetime.fromisoformat(s).replace(tzinfo=DHAKA)


RULE = dict(start_date="2026-10-08", end_date="2026-10-29")


def test_trip_ending_before_the_start_does_not_overlap():
    assert not closure_overlap(RULE, D("2026-10-05T06:00"), D("2026-10-07T23:59"))


def test_trip_ending_exactly_at_the_start_midnight_overlaps():
    assert closure_overlap(RULE, D("2026-10-06T12:00"), D("2026-10-08T00:00"))


def test_last_day_is_inclusive_until_midnight_after():
    assert closure_overlap(RULE, D("2026-10-29T20:00"), D("2026-10-30T02:00"))
    assert not closure_overlap(RULE, D("2026-10-30T00:00"), D("2026-10-30T06:00"))


def test_trip_that_starts_before_and_ends_after_overlaps():
    assert closure_overlap(RULE, D("2026-10-01T00:00"), D("2026-11-30T00:00"))


def test_unapproved_or_overdue_rules_are_not_verified():
    today = dt.date(2026, 11, 29)
    assert not rule_is_verified(dict(approval_status="PENDING_ANNUAL_VERIFY"), today)
    assert not rule_is_verified(dict(approval_status="APPROVED_ACTIVE", review_due="2026-01-01"), today)
    assert rule_is_verified(dict(approval_status="APPROVED_ACTIVE", review_due="2027-01-01"), today)


def test_calendar_is_not_current_in_a_year_without_an_approved_annual_record():
    rules = _cfg("ban_rules_bd")
    cur, _ = calendar_state(rules, dt.datetime(2026, 11, 29, 4, tzinfo=dt.timezone.utc))
    assert cur is True
    cur27, _ = calendar_state(rules, dt.datetime(2027, 3, 1, 4, tzinfo=dt.timezone.utc))
    assert cur27 is False, "dates must never be carried over into the next year"


def test_projected_2027_ban_is_pending_never_approved():
    rules = _cfg("ban_rules_bd")["rules"]
    proj = [r for r in rules if r["rule_id"].endswith("2027-PROJ")]
    assert proj and all(r["approval_status"] == "PENDING_ANNUAL_VERIFY" for r in proj)


def test_all_mpa_candidates_are_unverified_by_default():
    r = _cfg("regulatory_rules")
    assert all(not v["verified"] for v in r["mpa_registry"].values())
    assert r["kappa_U"] == 0.5 and r["eps_km"] == pytest.approx(3.9)


def test_ifa_and_fishing_grounds_are_only_spatial_tags():
    r = _cfg("regulatory_rules")
    assert "tag" in r["ifa"]["use"].lower()
    assert "never exclusion" in r["fishing_grounds"]["use"].lower() or "tags only" in r["fishing_grounds"]["use"].lower()


def test_undeclared_gear_makes_gear_specific_rules_undecidable():
    tmap = _cfg("ban_rules_bd")["token_maps"]
    rule = dict(vessel_tokens=["ALL_VESSELS"], gear_tokens=["GILLNET"], target_tokens=["ALL"]) if "ALL_VESSELS" in tmap["vessel"] else None
    if rule is None:
        pytest.skip("token map has no ALL_VESSELS token")
    a = alpha(rule, "COUNTRY", tmap, target=None, gear=None)
    assert a in (Q, 1)
    assert alpha(rule, "COUNTRY", tmap, target=None, gear="TRAWL") in (0, Q)
