"""JeleBondhu backend — official Bangladesh Meteorological Department (BMD) warning state.

The authority gate G_BMD (Eq. 3.104, Table 3.28) needs a verified, fresh bulletin. The state is computed from
  1. config/bmd_signal.json   — a bulletin entered by an authorised editor (signal, zone, issue/valid times, editor, source), and/or
  2. an automatic JSON feed   — only if config/source_registry.json marks the feed `verified: true` (none is assumed).
RULES (never relaxed): no bulletin, an unverified bulletin, an expired bulletin or a bulletin older than the staleness limit (12 h) give UNKNOWN —
NEVER "no warning". Only an explicit, verified, fresh 'NONE' bulletin gives NONE_FRESH. The web app cannot override the gate.
Output: data_cache/staging/warnings/active_warnings.json (published by backend/publish.py).
"""
from __future__ import annotations

import argparse
import sys
import urllib.request
import json

from backend.harmonize import CACHE, CFG, STAGING, cfg, iso, jdump, jload, log, parse_time, utcnow


def fetch_auto(reg: dict):
    feed = (reg.get("bmd") or {}).get("auto_feed") or {}
    if not (feed.get("url") and feed.get("verified") is True):
        return [], "no verified automatic BMD feed configured"
    try:
        with urllib.request.urlopen(feed["url"], timeout=30) as r:
            obj = json.loads(r.read().decode("utf8"))
        return obj.get("entries", []), "automatic feed read"
    except Exception as e:
        return [], f"automatic feed failed: {type(e).__name__}"


def evaluate(entries, now, mapping):
    """Return the warning state dict for the given bulletin entries."""
    stale_h = float(mapping.get("stale_hours", 12))
    cmax = int(mapping.get("cautionary_max_signal", 3))
    good = [e for e in entries if e.get("issued_utc")]
    good.sort(key=lambda e: e["issued_utc"])
    base = dict(schema="active_warnings/1", generated_utc=iso(now), rules_version=mapping.get("rules_version"), stale_after_hours=stale_h, never_no_warning_when_unknown=True)
    if not good:
        return dict(base, state="UNKNOWN", reason_codes=["BMD_NO_BULLETIN"], signal=None, issued_utc=None, valid_until_utc=None, age_hours=None, zones=["ALL"], source=None, editor=None, verified=False)
    e = [x for x in good if parse_time(x["issued_utc"]) <= now][-1:] or good[-1:]
    e = e[0]
    issued = parse_time(e["issued_utc"])
    age_h = (now - issued).total_seconds() / 3600.0
    until = parse_time(e["valid_until_utc"]) if e.get("valid_until_utc") else None
    rec = dict(base, signal=dict(type=e.get("signal_type"), number=e.get("signal_number"), text=e.get("text")), issued_utc=iso(issued), valid_until_utc=iso(until) if until else None,
               age_hours=round(age_h, 2), zones=e.get("zones") or ["ALL"], source=e.get("source"), editor=e.get("editor"), verified=bool(e.get("verified")))
    reasons = []
    if not e.get("verified"):
        reasons.append("BMD_UNVERIFIED")
    if age_h < 0:
        reasons.append("BMD_ISSUE_TIME_IN_FUTURE")
    if until is not None and now > until:
        reasons.append("BMD_EXPIRED")
    if age_h > stale_h:
        reasons.append("BMD_STALE")
    if reasons:
        return dict(rec, state="UNKNOWN", reason_codes=reasons)
    typ = str(e.get("signal_type", "")).upper()
    num = e.get("signal_number")
    if typ == "NONE":
        return dict(rec, state="NONE_FRESH", reason_codes=["BMD_NO_WARNING_VERIFIED"])
    try:
        n = int(num)
    except (TypeError, ValueError):
        return dict(rec, state="UNKNOWN", reason_codes=["BMD_UNPARSED_SIGNAL"])
    return dict(rec, state="CAUTIONARY" if n <= cmax else "STORM_OR_DANGER", reason_codes=["BMD_CAUTIONARY_SIGNAL" if n <= cmax else "BMD_DANGER_SIGNAL"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--demo", action="store_true", help="DEMO: a verified fresh 'no warning' bulletin so the demo chain can run (never published as real)")
    args = ap.parse_args(argv)
    now = utcnow()
    mapping = cfg("bmd_mapping")
    reg = cfg("source_registry")
    manual = (jload(CFG / "bmd_signal.json", {}) or {}).get("entries", [])
    auto, note = fetch_auto(reg)
    entries = list(manual) + list(auto)
    if args.demo:
        entries = [dict(issued_utc=iso(now), valid_until_utc=iso(now.replace(hour=23, minute=59)), signal_type="NONE", verified=True, source="DEMO", editor="DEMO")]
    out = evaluate(entries, now, mapping)
    out["data_mode"] = "DEMO" if args.demo else "NRT"
    out["gate"] = mapping["states"][out["state"]]["gate"]
    out["auto_feed_note"] = note
    jdump(STAGING / "warnings" / "active_warnings.json", out, indent=1)
    log(f"BMD state: {out['state']} {out['reason_codes']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
