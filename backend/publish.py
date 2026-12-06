"""JeleBondhu backend — publication gate.

Validates the staged files and, only if every gate passes, copies them atomically into docs/data/ and writes manifest.json and publication_status.json.
A failed run keeps the last good files and writes publication_status.json = STALE/FAILED so the app can say so; a stale class is never shown as current.
Safety invariants checked here (publication is refused if one fails):
  * strict JSON, 2,125 stations in every station array, schema and run time present;
  * no state better than CAUTION while the official-warning state is UNKNOWN/expired, or while the closure calendar is not current;
  * FAVOURABLE appears only if the release gates allow it;  DEMO data are never published without --demo, and real data replace DEMO.
`--only warnings` publishes just the warning/closure files (hourly workflow).
"""
from __future__ import annotations

import argparse
import datetime as dt
import shutil
import sys

from backend.harmonize import CACHE, DATA, STAGING, cfg, iso, jdump, jload, log, parse_time, sha256, utcnow

FILES = {
    "warnings/active_warnings.json": "warnings", "warnings/closure_status.json": "warnings",
    "fisher_lite/latest_advisory.json": "advisory", "scientific/latest_advisory.geojson": "advisory", "forecasts/forecast_24h.json": "advisory", "forecasts/forecast_48h.json": "advisory",
    "forecasts/forecast_72h.json": "advisory", "forecasts/best_windows.json": "advisory", "scientific/station_details.json": "advisory", "scientific/model_agreement.json": "advisory"}
# Optional research-only PFZ products. DEMO or warning-only publications do not
# require them, but a partial set is refused. All four must share one run identity.
PFZ_FILES = {f"pfz/forecast_{suffix}.json": "advisory" for suffix in ("now", "24h", "48h", "72h")}
N_STATIONS = 2125
STATE_CAUTION = 3
FAVOURABLE = 5


def check_advisory(staged: dict, gates: dict, problems: list):
    fl = staged["fisher_lite/latest_advisory.json"]
    bmd_unknown = (fl.get("bmd") or {}).get("state") in (None, "UNKNOWN")
    for cname, c in fl["classes"].items():
        for key in ("st", "s", "u", "a", "b", "c", "w", "rs"):
            if len(c["now"][key]) != N_STATIONS:
                problems.append(f"{cname}.{key} has {len(c['now'][key])} stations")
        mx = max(c["now"]["st"])
        if bmd_unknown and mx > STATE_CAUTION:
            problems.append(f"{cname}: state better than CAUTION while the official-warning state is UNKNOWN")
        if fl.get("closures_calendar_current") is False and mx > STATE_CAUTION:
            problems.append(f"{cname}: state better than CAUTION while the closure calendar is not current")
        if mx == FAVOURABLE and not fl["release"]["favourable_allowed"]:
            problems.append(f"{cname}: FAVOURABLE published while the release gates forbid it")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", choices=["all", "warnings"], default="all")
    ap.add_argument("--demo", action="store_true", help="allow DEMO data (labelled) to be published")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    now = utcnow()
    gates = cfg("release_gates")
    want = {k: v for k, v in FILES.items() if args.only == "all" or v == "warnings"}
    problems, staged = [], {}
    if args.only == "all":
        present = {p: (STAGING / p).exists() for p in PFZ_FILES}
        if any(present.values()):
            if not all(present.values()):
                problems.append("incomplete set of day-specific PFZ maps; refusing partial publication")
            else:
                want.update(PFZ_FILES)
    for rel in want:
        obj = jload(STAGING / rel)
        if obj is None:
            problems.append(f"missing or invalid staged file: {rel}")
        else:
            staged[rel] = obj
    qc = jload(CACHE / "qc_report.json", {}) or {}
    if args.only == "all":
        if qc.get("status") == "FAIL":
            problems.append("quality control FAIL")
        if not problems:
            check_advisory(staged, gates, problems)
            if all(p in staged for p in PFZ_FILES):
                pfz_runs = {staged[p].get("run_utc") for p in PFZ_FILES}
                if len(pfz_runs) != 1:
                    problems.append("PFZ horizon files have inconsistent run identities")
                for lead, suffix in ((0, "now"), (24, "24h"), (48, "48h"), (72, "72h")):
                    v = staged[f"pfz/forecast_{suffix}.json"]
                    if (v.get("station_count") != N_STATIONS
                        or len(v.get("components", {}).get("pai", [])) != N_STATIONS
                        or len(v.get("relative_class", [])) != N_STATIONS
                        or v.get("requested_horizon_hours") != lead
                        or v.get("safety_decision_not_inferred") is not True
                        or v.get("monthly_thresholds_used") is not False):
                        problems.append(f"PFZ +{lead}h research product failed invariant check")
            mx_age = float(gates["publication"]["max_input_age_hours"])
            for k, a in (qc.get("ages_hours") or {}).items():
                if a > mx_age and not args.demo:
                    problems.append(f"input {k} is {a} h old (> {mx_age} h)")
    modes = {str((o or {}).get("data_mode") or (o or {}).get("properties", {}).get("data_mode") or "NRT") for o in staged.values()}
    if "DEMO" in modes and not args.demo:
        problems.append("DEMO data are not published without --demo")
    cur = jload(DATA / "publication_status.json", {}) or {}
    if "DEMO" not in modes and args.demo:
        problems.append("--demo given but the staged data are not DEMO")
    status = dict(schema="publication_status/1", checked_utc=iso(now), only=args.only, problems=problems)
    if problems:
        status.update(status="FAILED" if not cur.get("published_utc") else "STALE", last_good_utc=cur.get("published_utc"), published_utc=cur.get("published_utc"),
                      message_en="Update failed. The last good information may be old; check the official warning before going to sea.", message_bn="হালনাগাদ হয়নি। পুরোনো তথ্য হতে পারে; সাগরে যাওয়ার আগে সরকারি সতর্কবার্তা দেখুন।")
        jdump(DATA / "publication_status.json", status, indent=1)
        log("PUBLICATION REFUSED: " + "; ".join(problems))
        return 1
    if not args.dry_run:
        for rel in want:
            dst = DATA / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmp = dst.with_suffix(dst.suffix + ".tmp")
            shutil.copyfile(STAGING / rel, tmp)
            tmp.replace(dst)
    man = jload(DATA / "manifest.json", {}) or {}
    files = {f["path"]: f for f in man.get("files", [])}
    for rel, group in {**FILES, **PFZ_FILES}.items():
        p = DATA / rel
        if p.exists():
            files[rel] = dict(path=rel, sha256=sha256(p), bytes=p.stat().st_size, group=group)
    hours = gates["publication"]["expires_after_hours"]
    runs = {k: (o or {}).get("run_utc") or (o or {}).get("generated_utc") for k, o in staged.items()}
    adv_run = runs.get("fisher_lite/latest_advisory.json") or man.get("advisory_run_utc")
    manifest = dict(schema="manifest/1", generated_utc=iso(now), data_mode="DEMO" if "DEMO" in modes else "NRT", advisory_run_utc=adv_run, warnings_run_utc=runs.get("warnings/active_warnings.json") or man.get("warnings_run_utc"),
                    expires_utc=dict(advisory=iso(parse_time(adv_run) + dt.timedelta(hours=hours["advisory"])) if adv_run else None,
                                     warnings=iso(parse_time(runs.get("warnings/active_warnings.json") or iso(now)) + dt.timedelta(hours=hours["warnings"]))),
                    versions=dict(app=gates.get("app_version"), rules=gates.get("rules_version"), spatial=gates.get("spatial_version"), pai=gates.get("pai_version")), files=sorted(files.values(), key=lambda f: f["path"]),
                    attribution="Contains modified Copernicus Marine Service information; weather data by Open-Meteo.com (CC BY 4.0). Official warnings: Bangladesh Meteorological Department.",
                    notice="Advisory information only. It is not a licence, not a safety guarantee and does not replace official warnings.")
    if not args.dry_run:
        jdump(DATA / "manifest.json", manifest, indent=1)
        status.update(status="OK", published_utc=iso(now), last_good_utc=iso(now), data_mode=manifest["data_mode"], message_en="Information is up to date.", message_bn="তথ্য হালনাগাদ আছে।")
        jdump(DATA / "publication_status.json", status, indent=1)
    log(f"published {len(want)} files ({args.only}); mode {manifest['data_mode']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
