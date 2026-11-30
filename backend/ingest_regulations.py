"""JeleBondhu backend — fisheries closure calendar status (Filter 3 inputs).

Reads config/ban_rules_bd.json (the year-specific official calendar supplied by the project) and evaluates every rule against the next 72 h in Asia/Dhaka.
Equation 3.114:  omega_time = [ t0 < b + 1 day  AND  t1 >= a ]  with a, b the inclusive start/end dates.
Closure dates are year-specific and are NEVER carried forward automatically: a rule applies only for the dates written in the calendar, and a rule that is not
approved, past its review date or only 'projected' gives UNKNOWN (never PASS) while it overlaps the trip.
Output: data_cache/staging/warnings/closure_status.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys

from backend.harmonize import DHAKA, STAGING, cfg, iso, jdump, log, utcnow

APPROVED = {"APPROVED_ACTIVE", "APPROVED_PERMANENT"}


def dhaka_day(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s).replace(tzinfo=DHAKA)


def closure_overlap(rule: dict, t0: dt.datetime, t1: dt.datetime) -> bool:
    """Eq. 3.114 (half-open interval from 00:00 on the start date to 00:00 on the day after the end date, Asia/Dhaka)."""
    a = dhaka_day(rule["start_date"])
    b = dhaka_day(rule["end_date"]) + dt.timedelta(days=1)
    return (t0 < b) and (t1 >= a)


def rule_is_verified(rule: dict, today: dt.date) -> bool:
    if rule.get("approval_status") not in APPROVED:
        return False
    due = rule.get("review_due")
    return not (due and dt.date.fromisoformat(due) < today)


def calendar_state(rules_cfg: dict, now: dt.datetime):
    """The calendar is 'current' only if every annual regime (e.g. the 58-day and 22-day bans) has an APPROVED record that starts in the current Asia/Dhaka year.
    Returns (current: bool, valid_through: str | None)."""
    year = now.astimezone(DHAKA).year
    keys = rules_cfg.get("annual_regime_keys", [])
    ok = all(any(r.get("regime_key") == k and r.get("approval_status") in APPROVED and int(r["start_date"][:4]) == year for r in rules_cfg["rules"]) for k in keys)
    ends = [r["end_date"] for r in rules_cfg["rules"] if r.get("approval_status") in APPROVED and r.get("regime_key") in keys]
    return (bool(keys) and ok), (max(ends) if ends else None)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hours", type=int, default=72)
    args = ap.parse_args(argv)
    now = utcnow()
    rules_cfg = cfg("ban_rules_bd")
    t0, t1 = now, now + dt.timedelta(hours=args.hours)
    today = now.astimezone(DHAKA).date()
    current, through = calendar_state(rules_cfg, now)
    rows = []
    for r in rules_cfg["rules"]:
        om_now = closure_overlap(r, t0, t0)
        om_win = closure_overlap(r, t0, t1)
        ver = rule_is_verified(r, today)
        state = "INACTIVE"
        if om_win:
            state = ("ACTIVE_NOW" if om_now else "STARTS_WITHIN_WINDOW") if ver else "UNVERIFIED_OVERLAP"
        rows.append(dict(rule_id=r["rule_id"], regime=r["regime_name"], effect=r["effect"], start_date=r["start_date"], end_date=r["end_date"], scope_id=r["scope_id"], state=state, verified=ver,
                         approval_status=r.get("approval_status"), review_due=r.get("review_due"), review_overdue=bool(r.get("review_due") and dt.date.fromisoformat(r["review_due"]) < today),
                         spatial_scope=r.get("scope_type"), source_ref=r.get("official_notice_no")))
    active = [x["rule_id"] for x in rows if x["state"] in ("ACTIVE_NOW", "STARTS_WITHIN_WINDOW") and x["effect"] == "NO-GO"]
    unknown = [x["rule_id"] for x in rows if x["state"] == "UNVERIFIED_OVERLAP"]
    reasons = []
    if not current:
        reasons.append("BAN_CALENDAR_NOT_CURRENT")
    out = dict(schema="closure_status/1", generated_utc=iso(now), timezone="Asia/Dhaka", window_hours=args.hours, rules_version=rules_cfg.get("rules_version"), calendar_current=current,
               calendar_valid_through=through, reason_codes=reasons, rules=rows, summary=dict(active_no_go=active, unverified_overlap=unknown, n_rules=len(rows)),
               note="Closure dates are year-specific and are never carried forward. When the calendar is not current, annual closures are UNKNOWN, not PASS.")
    jdump(STAGING / "warnings" / "closure_status.json", out, indent=1)
    log(f"closures: active/starting NO-GO = {active}; unverified overlaps = {unknown}; calendar_current = {current}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
