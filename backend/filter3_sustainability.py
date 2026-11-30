"""JeleBondhu backend — Filter 3: fisheries sustainability and regulatory screening (thesis Eqs. 3.112-3.118, Tables 3.33-3.36).

State algebra  PASS < CAUTION < UNKNOWN < NO-GO, sigma3 = max over rules (Eq. 3.112); applicability is three-valued (match / no match / undecidable, Eq. 3.113);
temporal overlap with the whole trip including the return (Eq. 3.114); MPA rule with tolerance epsilon (Eq. 3.115); soft terms (Eq. 3.116); U and class (Eqs. 3.117-3.118).
Principles that are never relaxed:
  * a missing, unverified, projected or overdue rule gives UNKNOWN (never PASS); with kappa_U = 0.5 an UNKNOWN cell can only be CAUTION and is labelled 'unverified';
  * candidate MPA boundaries, the IFA project layer and the four fishing-ground rectangles are spatial tags, NOT legal exclusions, unless a boundary is marked verified in config/regulatory_rules.json;
  * closure dates are year-specific and never auto-carried; if the calendar does not cover the current year the annual regimes are UNKNOWN;
  * the web app displays this result and cannot switch it off.
Trip target species and gear are undeclared in the static advisory, so species- and gear-specific rules that are active give UNKNOWN ('declare gear/target').
Output: data_cache/filter3.npz and data_cache/filter3_meta.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys

import numpy as np

from backend.harmonize import CACHE, DHAKA, SPATIAL, cfg, iso, jdump, jload, load_stations, log, parse_time, utcnow
from backend.ingest_regulations import calendar_state, rule_is_verified

PASS, CAUTION, UNKNOWN, NOGO = 0, 1, 2, 3
STATE_NAME = {0: "PASS", 1: "CAUTION", 2: "UNKNOWN", 3: "NO-GO"}
Q = "?"                                                      # undecidable (bottom)


def alpha(rule: dict, vclass: str, tmap: dict, target=None, gear=None):
    """Three-valued applicability (1, 0 or '?') of a rule to the vessel class, gear and target (Eq. 3.113)."""
    vals = [tmap["vessel"].get(tok, {}).get(vclass, Q) for tok in rule["vessel_tokens"]] or [Q]
    v = 1 if 1 in vals else (Q if Q in vals else 0)
    if v == 0:
        return 0
    gt = rule["gear_tokens"]
    if any(t in tmap["gear_all"] for t in gt):
        g = 1
    else:
        g = Q if gear is None else (1 if gear in gt else 0)
    if g == 0:
        return 0
    tt = rule["target_tokens"]
    if any(t in tmap["target_all"] for t in tt):
        s = 1
    else:
        s = Q if target is None else (1 if target in tt else 0)
    if s == 0:
        return 0
    return Q if Q in (v, g, s) else 1


def scope_mask(rule, st, mpa_sets):
    sc = rule["scope"]
    t = sc["type"]
    if t == "all_eez":
        return st.inside_eez.to_numpy(bool)
    if t == "depth_gt":
        return st.depth_m.to_numpy(float) > sc["value"]
    if t == "depth_lt":
        return st.depth_m.to_numpy(float) < sc["value"]
    if t == "ifa":
        return st.ifa_status.astype(str).str.startswith("INSIDE").to_numpy()
    if t == "mpa":
        return np.array([sc["id"] in s for s in mpa_sets])
    return np.zeros(len(st), bool)                          # 'not_in_lattice' (river/estuary sanctuaries): recorded, not modelled on the marine lattice


def to_np_time(s: str):
    return np.datetime64(parse_time(s).replace(tzinfo=None), "s")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--target", default=None)
    ap.add_argument("--gear", default=None)
    args = ap.parse_args(argv)
    now = utcnow()
    rules_cfg, reg = cfg("ban_rules_bd"), cfg("regulatory_rules")
    st = load_stations()
    S = len(st)
    f2 = np.load(CACHE / "filter2.npz")
    m2 = jload(CACHE / "filter2_meta.json", {})
    if m2.get("status") != "OK":
        jdump(CACHE / "filter3_meta.json", dict(status="NO_FILTER2", run_utc=iso(now)), indent=1)
        return 1
    classes, dep = m2["classes"], [to_np_time(h) for h in m2["dep_hours_utc"]]
    n, nC = len(dep), len(classes)
    dep = np.array(dep, "datetime64[s]")
    today = now.astimezone(DHAKA).date()
    current, through = calendar_state(rules_cfg, now)
    mpa_sets = [set(filter(None, (str(a) + ";" + str(b)).split(";"))) for a, b in zip(st.mpa_ids.fillna(""), st.mpa_driver_ids.fillna(""))]
    R = rules_cfg["rules"]
    nbits = len(R) + 4
    assert nbits < 63
    extra = ["OUT_OF_COVERAGE", "GEOMETRY_OR_DEPTH_MISSING", "BAN_CALENDAR_NOT_CURRENT", "MPA_VERIFIED_BUFFER"]
    codes = [r["rule_id"] for r in R] + extra
    sigma = np.zeros((nC, n, S), np.int8)
    reasons = np.zeros((nC, n, S), np.int64)
    inside = st.inside_eez.to_numpy(bool)
    depth_ok = np.isfinite(st.depth_m.to_numpy(float)) & (st.qc_status.astype(str) == "OK").to_numpy()
    skipped = []
    for ci, cname in enumerate(classes):
        t0 = dep[:, None]
        t1 = t0 + (f2["RT"][ci][None, :] * 3600).astype("timedelta64[s]")
        sg = np.zeros((n, S), np.int8)
        rb = np.zeros((n, S), np.int64)
        for bi, r in enumerate(R):
            m = scope_mask(r, st, mpa_sets)
            if not m.any():
                if r["scope"]["type"] == "not_in_lattice" and cname == classes[0]:
                    skipped.append(r["rule_id"])
                continue
            a = np.datetime64(dt.datetime.fromisoformat(r["start_date"]) - dt.timedelta(hours=6), "s")
            b1 = np.datetime64(dt.datetime.fromisoformat(r["end_date"]) + dt.timedelta(days=1) - dt.timedelta(hours=6), "s")
            omega = (t0 < b1) & (t1 >= a)                                    # Eq. 3.114
            al = alpha(r, cname, rules_cfg["token_maps"], args.target, args.gear)
            if al == 0:
                continue
            verified = rule_is_verified(r, today) and (r["scope"].get("boundary_verified", True) or (r["scope"]["type"] == "mpa" and reg["mpa_registry"].get(r["scope"]["id"], {}).get("verified", False)))
            eff = {"NO-GO": NOGO, "CAUTION": CAUTION}[r["effect"]]
            state = UNKNOWN if (al == Q or not verified) else eff           # Eq. 3.113
            hit = omega & m[None, :]
            sg = np.where(hit, np.maximum(sg, state), sg).astype(np.int8)
            rb = np.where(hit, rb | (1 << bi), rb)
        if not current:                                                       # annual calendars not published for this year
            sg = np.where(inside[None, :], np.maximum(sg, UNKNOWN), sg).astype(np.int8)
            rb = np.where(inside[None, :], rb | (1 << (len(R) + 2)), rb)
        sg = np.where(~depth_ok[None, :], np.maximum(sg, UNKNOWN), sg).astype(np.int8)
        rb = np.where(~depth_ok[None, :], rb | (1 << (len(R) + 1)), rb)
        sg = np.where(~inside[None, :], NOGO, sg).astype(np.int8)
        rb = np.where(~inside[None, :], rb | (1 << len(R)), rb)
        sigma[ci], reasons[ci] = sg, rb
    # ---- soft terms (Eq. 3.116): buffer to verified MPAs only; no users -> u_crowd = 1; life-stage layer missing -> 1 (logged)
    ubuf = np.ones(S)
    ver_mpas = [k for k, v in reg["mpa_registry"].items() if v.get("verified")]
    if ver_mpas:
        import pandas as pd
        sm = pd.read_parquet(SPATIAL / "spatial_membership.parquet")
        sm = sm[(sm.layer_type == "MPA") & sm.layer_id.isin(ver_mpas)]
        for lid, g in sm.groupby("layer_id"):
            d = g.sort_values("station_id").distance_to_boundary_km.to_numpy(float)
            ubuf = np.minimum(ubuf, np.clip((d - reg["eps_km"]) / reg["d_buf_km"], 0, 1))
    ucrowd, ulife = np.ones(S), np.ones(S)
    softmean = (ubuf * ucrowd * ulife) ** (1 / 3)
    kU = reg["kappa_U"]
    kappa = np.select([sigma <= CAUTION, sigma == UNKNOWN], [1.0, kU], 0.0)
    U = (kappa * softmean[None, None, :]).astype(np.float32)
    cls3 = np.where((sigma == NOGO) | ((sigma == UNKNOWN) & (kU == 0)), NOGO, np.where((sigma >= CAUTION) | (U < reg["u_class_cut"]), CAUTION, PASS)).astype(np.int8)
    np.savez_compressed(CACHE / "filter3.npz", sigma=sigma, U=U, cls3=cls3, reasons=reasons, ubuf=ubuf)
    jdump(CACHE / "filter3_meta.json", dict(status="OK", run_utc=iso(now), classes=classes, reason_codes=codes, state_names=STATE_NAME, calendar_current=current, calendar_valid_through=through,
                                            rules_version=rules_cfg.get("rules_version"), kappa_U=kU, eps_km=reg["eps_km"], profile=dict(target=args.target, gear=args.gear),
                                            rules_not_modelled_on_lattice=skipped, mpa_verified=ver_mpas, soft_terms_missing=["life_stage_layer"], soft_term_note="missing life-stage layer sets u_life = 1 and is logged",
                                            share=dict(zip(STATE_NAME.values(), [float((sigma[0, 0] == k).mean()) for k in STATE_NAME]))), indent=1)
    log(f"Filter 3 done: calendar_current={current}; share of cells now (class 1): " + ", ".join(f"{STATE_NAME[k]} {(sigma[0, 0] == k).mean():.2f}" for k in STATE_NAME))
    return 0


if __name__ == "__main__":
    sys.exit(main())
