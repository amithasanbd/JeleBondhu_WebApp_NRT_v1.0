"""JeleBondhu backend — Triple-Filter decision engine (thesis Section 3.9.6).

Final ranking value  A(x, t) = PAI(x, t) * min( S(x, t), U(x, t) )  — published only when no filter suppresses the advisory.
Hard gates are applied BEFORE the ranking and are non-compensatory:
  Filter 3 NO-GO  -> NO_GO (binding filter 3); Filter 2 No-Go -> NO_GO (binding filter 2); Filter 2 withdrawn (low confidence / data gap) -> NO_ADVISORY;
  PAI missing for the valid time -> UNKNOWN (climatology is never substituted);
  Filter 2 Safe + Filter 3 PASS + PAI >= P60 -> FAVOURABLE, but only if the release gates for the PAI-NRT are satisfied (config/release_gates.json); otherwise CAUTION (experimental);
  Filter 2 Safe + Filter 3 PASS + PAI < P60 -> LOW_POTENTIAL;  any Caution / unverified rule -> CAUTION.
The word 'safe' is never used for a fishing recommendation: the best state is FAVOURABLE (conditions and rules permit, suitability high), not a guarantee of safety.
Outputs (staged): fisher_lite/latest_advisory.json, scientific/latest_advisory.geojson, forecasts/forecast_{24,48,72}h.json, scientific/station_details.json, scientific/model_agreement.json
"""
from __future__ import annotations

import argparse
import sys

import numpy as np

from backend.harmonize import CACHE, HAZARDS, STAGING, cfg, iso, jdump, jload, load_stations, log, parse_time, to_dhaka, utcnow

NO_GO, NO_ADVISORY, UNKNOWN, CAUTION, LOW_POTENTIAL, FAVOURABLE = range(6)
STATE_NAMES = ["NO_GO", "NO_ADVISORY", "UNKNOWN", "CAUTION", "LOW_POTENTIAL", "FAVOURABLE"]
MAX_PAI_GAP_H = 36.0


def gates_ok(gates: dict, needed):
    return all(gates["gates"].get(g, {}).get("value") is True for g in needed)


def decide(pai_cls, out2, cls3, sigma, favourable_allowed):
    """Vectorised decision rule. Arrays broadcast to (hours, stations); returns int8 state codes."""
    st = np.full(out2.shape, CAUTION, np.int8)
    permitted = (out2 == 2) & (cls3 == 0)
    fav = permitted & (pai_cls >= 3)
    low = permitted & (pai_cls >= 0) & (pai_cls < 3)
    st = np.where(fav, FAVOURABLE if favourable_allowed else CAUTION, st)
    st = np.where(low, LOW_POTENTIAL, st)
    st = np.where(pai_cls < 0, np.where(out2 >= 0, UNKNOWN, st), st)
    st = np.where(out2 == 0, NO_GO, st)
    st = np.where(out2 == -1, NO_ADVISORY, st)
    st = np.where(cls3 == 3, NO_GO, st)
    return st.astype(np.int8)


def reason_lists(ci, h, f2, f3, f3meta, rc_index, warn, extra_global, state_h, pai_h, pai_cls_h):
    """Reason-code indices per station for one snapshot."""
    S = state_h.shape[0]
    out = [[] for _ in range(S)]
    mask = f3["reasons"][ci, h]
    codes = f3meta["reason_codes"]
    for bi, code in enumerate(codes):
        if code in rc_index:
            for s in np.where((mask >> bi) & 1)[0]:
                out[s].append(rc_index[code])
    for s in np.where(state_h != FAVOURABLE)[0]:
        o2 = f2["out_cls"][ci, h, s]
        if o2 == -1:
            out[s].append(rc_index.get("ADVISORY_WITHDRAWN", 0))
        elif f2["cls"][ci, h, s] < 2:
            out[s].append(rc_index.get("HAZ_" + HAZARDS[int(f2["binding"][ci, h, s])].upper(), 0) if f2["s_phys"][ci, h, s] < 0.7 else rc_index.get("RETURN_MARGIN", 0))
        if not np.isfinite(pai_h[s]):
            out[s].append(rc_index.get("PAI_MISSING", 0))
    for c in extra_global:
        if c in rc_index:
            for s in range(S):
                out[s].append(rc_index[c])
    return [sorted(set(x)) for x in out]


def snapshot(ci, h, name, st, ctx):
    f2, f3, A, state, pai, S2, U = ctx["f2"], ctx["f3"], ctx["A"], ctx["state"], ctx["pai"], ctx["f2"]["S"], ctx["f3"]["U"]
    return dict(valid_utc=ctx["dep"][h], valid_dhaka=to_dhaka(parse_time(ctx["dep"][h])), lead_hours=h,
                st=state[ci, h].tolist(), s=np.round(S2[ci, h] * 100).astype(int).tolist(), u=np.round(U[ci, h] * 100).astype(int).tolist(),
                a=np.where(np.isfinite(A[ci, h]), np.round(A[ci, h] * 1000), -1).astype(int).tolist(), b=f2["binding"][ci, h].astype(int).tolist(),
                c=np.round(f2["C2"][ci] * 100).astype(int).tolist(), w=np.clip(np.round(f2["W"][ci, h]), 0, 999).astype(int).tolist(),
                rs=reason_lists(ci, h, f2, f3, ctx["f3meta"], ctx["rc_index"], ctx["warn"], ctx["extra"], state[ci, h], pai[h], ctx["pai_cls"][h]))



def environmental_snapshot(h, dep, m1, f1, harmonized=None):
    """Publish genuine time-matched experimental ocean/PAI fields, never extrapolate from the current map.

    Six PAI bins are per-forecast *spatial sextiles* (descriptive only), NOT a calibrated
    catch-probability or the frozen historical P20/P40/P60/P80 thresholds.
    """
    tvals = m1.get("times_utc") or []
    if h >= len(dep) or not tvals or m1.get("status") != "OK":
        return dict(status="UNAVAILABLE", note="No valid oceanographic PAI forecast for this lead.")
    d = [abs((parse_time(dep[h]) - parse_time(v)).total_seconds()) / 3600 for v in tvals]
    k = int(np.argmin(d))
    if d[k] > MAX_PAI_GAP_H:
        return dict(status="UNAVAILABLE", note="Ocean forecast too far from requested valid time.",
                    target_valid_utc=dep[h], nearest_valid_utc=tvals[k], gap_hours=round(d[k], 1))
    def values(x, digits=3):
        a = np.asarray(x, dtype=float)
        return [None if not np.isfinite(v) else round(float(v), digits) for v in a]
    pv = np.asarray(f1["pai"][k], dtype=float)
    ok = pv[np.isfinite(pv)]
    if len(ok) >= 30:
        edges = np.quantile(ok, [1/6, 2/6, 3/6, 4/6, 5/6])
        six = np.where(np.isfinite(pv), np.digitize(pv, edges), -1).astype(int).tolist()
        thresholds = [round(float(e), 5) for e in edges]
    else:
        six, thresholds = [-1] * len(pv), []
    result = dict(
        status="EXPERIMENTAL_UNCALIBRATED" if m1.get("calibration") != "CALIBRATED" else "RESEARCH_CALIBRATED",
        source_valid_utc=tvals[k], target_valid_utc=dep[h], gap_hours=round(d[k], 2),
        reference="PAI-NRT (daily, frozen weights; NRT compatibility pending)",
        method="EEZ-wide within-forecast empirical sextile ranks; display only; not catch probability",
        class_names=["VERY_LOW", "LOW", "FAIR", "MODERATE", "HIGH", "VERY_HIGH"],
        class_edges=thresholds, six_class=six, valid_count=int(len(ok)),
        pai=values(pv), ppi=values(f1["ppi"][k]), pfzi=values(f1["pfzi"][k]),
        ohi=values(f1["ohi"][k]), vi=values(f1["vi"][k]))
    if harmonized is not None:
        fields = dict(sst="oc_sst", sss="oc_sss", chlorophyll="oc_chlorophyll",
                      oxygen="oc_oxygen", current_u="oc_u_surface", current_v="oc_v_surface")
        for name, col in fields.items():
            if col in harmonized and len(harmonized[col]) > k:
                result[name] = values(harmonized[col][k], 2 if name in ("sst", "sss") else 3)
    return result

def _load_all(path):
    with np.load(path) as z:
        return {k: z[k] for k in z.files}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--top", type=int, default=10)
    args = ap.parse_args(argv)
    now = utcnow()
    gates, rc, rules, conf = cfg("release_gates"), cfg("reason_codes"), cfg("safety_rules"), cfg("confidence_rules")
    st = load_stations()
    S = len(st)
    f1, f2, f3 = (_load_all(CACHE / f"filter{i}.npz") for i in (1, 2, 3))   # read each compressed array ONCE (indexing an NpzFile re-decompresses every time)
    m1, m2, m3 = (jload(CACHE / f"filter{i}_meta.json", {}) for i in (1, 2, 3))
    if m2.get("status") != "OK" or m3.get("status") != "OK":
        jdump(CACHE / "decision_meta.json", dict(status="NO_FILTERS", run_utc=iso(now)), indent=1)
        return 1
    warn = jload(STAGING / "warnings" / "active_warnings.json", {}) or {}
    classes, dep = m2["classes"], m2["dep_hours_utc"]
    n, nC = len(dep), len(classes)
    rc_codes = list(rc["codes"])
    rc_index = {c: i for i, c in enumerate(rc_codes)}
    # ---- PAI mapped to departure hours by ACTUAL valid time (never climatology)
    oc_t = [parse_time(t) for t in (m1.get("times_utc") or [])]
    pai = np.full((n, S), np.nan)
    pai_cls = np.full((n, S), -1)
    for h, t in enumerate(dep):
        if oc_t and m1.get("status") == "OK":
            d = [abs((parse_time(t) - o).total_seconds()) / 3600 for o in oc_t]
            k = int(np.argmin(d))
            if d[k] <= MAX_PAI_GAP_H:
                pai[h], pai_cls[h] = f1["pai"][k], f1["cls"][k]
    calibrated = m1.get("calibration") == "CALIBRATED"
    favourable_allowed = gates_ok(gates, gates["favourable_requires"])
    extra = []
    if not calibrated:
        extra.append("PAI_NRT_UNCALIBRATED")
    if warn.get("state") == "UNKNOWN":
        extra += [c for c in warn.get("reason_codes", []) if c in rc_index]
    state = np.stack([decide(pai_cls, f2["out_cls"][c], f3["cls3"][c], f3["sigma"][c], favourable_allowed) for c in range(nC)])
    Smin = np.minimum(f2["S"], f3["U"])
    A = np.where(np.isin(state, (CAUTION, LOW_POTENTIAL, FAVOURABLE))[...], pai[None] * Smin, np.nan).astype(np.float32)
    ctx = dict(f2=f2, f3=f3, f3meta=m3, A=A, state=state, pai=pai, pai_cls=pai_cls, dep=dep, rc_index=rc_index, warn=warn, extra=extra)
    np.savez_compressed(CACHE / "decision.npz", state=state, A=A, pai=pai)
    common = dict(schema="advisory/1", run_utc=iso(now), run_dhaka=to_dhaka(now), data_mode=m2.get("mode") or m1.get("mode") or "NRT", rules_version=rules["rules_version"], spatial_version=gates.get("spatial_version"),
                  pai_version=gates.get("pai_version"), state_names=STATE_NAMES, class_ids=classes, reason_codes=rc_codes, hazards=HAZARDS, landing_verified=m2.get("landing_verified", False),
                  calibration=m1.get("calibration", "UNCALIBRATED"), release=dict(favourable_allowed=bool(favourable_allowed), gates={k: v.get("value") for k, v in gates["gates"].items()}),
                  bmd=dict(state=warn.get("state", "UNKNOWN"), reason_codes=warn.get("reason_codes", []), issued_utc=warn.get("issued_utc"), valid_until_utc=warn.get("valid_until_utc")),
                  closures_calendar_current=m3.get("calendar_current"), unverified_rules_note="UNKNOWN rules are labelled unverified and can only give CAUTION", station_order="station_id 1..2125")
    # Compact environmental fields drive an independent, research-only six-class PFZ map.
    # They MUST NOT override Filter 2 BMD / vessel checks or Filter 3 legal restrictions.
    hz = None
    hpath = CACHE / "harmonized_qc.npz"
    if hpath.exists():
        try:
            hz = _load_all(hpath)
        except Exception:
            hz = None
    # ---- Fisher lite (h = 0) with ranked picks and zone summary
    zone = st.zone_id.astype(str).to_numpy()
    lat, lon, sid = st.latitude.to_numpy(), st.longitude.to_numpy(), st.station_id.to_numpy()
    fl = dict(common, window=dict(start_utc=dep[0], hours=n), classes={})
    for ci, cname in enumerate(classes):
        snap = snapshot(ci, 0, cname, st, ctx)
        sh = {STATE_NAMES[k]: float((state[ci, 0] == k).mean()) for k in range(6)}
        ok = np.isin(state[ci, 0], (FAVOURABLE, CAUTION, LOW_POTENTIAL)) & np.isfinite(A[ci, 0])
        order = np.argsort(-np.where(ok, A[ci, 0], -1))[:args.top]
        picks = [dict(station_id=int(sid[i]), lat=round(float(lat[i]), 4), lon=round(float(lon[i]), 4), zone=zone[i], a=round(float(A[ci, 0, i]), 3), state=STATE_NAMES[state[ci, 0, i]]) for i in order if ok[i]]
        zs = {}
        for z in sorted(set(zone)):
            m = zone == z
            zs[z] = dict(n=int(m.sum()), shares={STATE_NAMES[k]: round(float((state[ci, 0][m] == k).mean()), 3) for k in range(6) if (state[ci, 0][m] == k).any()})
        win = np.load(CACHE / "windows.npz")
        fl["classes"][cname] = dict(now=snap, shares=sh, top=picks, zones=zs, next_start_h=win["next_start"][ci].tolist(), best_start_h=win["best_start"][ci].tolist(), best_len_h=win["best_len"][ci].tolist(),
                                    experimental_ranking=bool(not calibrated))
    fl["environmental_now"] = environmental_snapshot(0, dep, m1, f1, hz)
    jdump(STAGING / "fisher_lite" / "latest_advisory.json", fl)
    # ---- 24 / 48 / 72 h snapshots at the actual valid hour
    for lead in (24, 48, 72):
        doc = dict(common, lead_hours=lead, classes={})
        if lead < n:
            for ci, cname in enumerate(classes):
                doc["classes"][cname] = snapshot(ci, lead, cname, st, ctx)
            doc["status"] = "OK"
        else:
            doc["status"] = "UNAVAILABLE"
            doc["note"] = f"forecast horizon is {n} h; no value is substituted"
        doc["environmental"] = environmental_snapshot(lead, dep, m1, f1, hz)
        jdump(STAGING / "forecasts" / f"forecast_{lead}h.json", doc)
    # ---- scientific products
    p_now = pai[0]
    feats = []
    for i in range(S):
        props = dict(station_id=int(sid[i]), zone=zone[i], depth_m=None if not np.isfinite(st.depth_m[i]) else round(float(st.depth_m[i])), pai=None if not np.isfinite(p_now[i]) else round(float(p_now[i]), 3),
                     pai_class=None if pai_cls[0, i] < 0 else m1["classes"][int(pai_cls[0, i])])
        for ci, cname in enumerate(classes):
            props[f"state_{cname}"] = STATE_NAMES[state[ci, 0, i]]
            props[f"S_{cname}"] = round(float(f2["S"][ci, 0, i]), 3)
            props[f"U_{cname}"] = round(float(f3["U"][ci, 0, i]), 3)
        feats.append({"type": "Feature", "properties": props, "geometry": {"type": "Point", "coordinates": [round(float(lon[i]), 4), round(float(lat[i]), 4)]}})
    jdump(STAGING / "scientific" / "latest_advisory.geojson", {"type": "FeatureCollection", "name": "latest_advisory", "run_utc": iso(now), "data_mode": common["data_mode"], "calibration": common["calibration"], "features": feats})
    det = dict(common, comp=dict(pfzi=np.round(f1["pfzi"][0], 3).tolist(), ppi=np.round(f1["ppi"][0], 3).tolist(), ohi=np.round(f1["ohi"][0], 3).tolist(), vi=np.round(f1["vi"][0], 3).tolist()) if m1.get("status") == "OK" else None,
               pai_valid_utc=m1.get("times_utc", [None])[0], nearest_landing=dict(index=f2["land_idx"].tolist(), distance_km=np.round(f2["d_land_km"], 1).tolist(), sites=m2.get("landing_sites")),
               nearshore=f2["nearshore"].tolist(), return_time_h={c: np.round(f2["RT"][i], 1).tolist() for i, c in enumerate(classes)}, s_phys_now={c: np.round(f2["s_phys"][i, 0], 3).tolist() for i, c in enumerate(classes)})
    jdump(STAGING / "scientific" / "station_details.json", det)
    ag = dict(schema="model_agreement/1", run_utc=iso(now), wave_models=m2.get("wave_models"), single_model=m2.get("single_model"), q_mean={c: float(np.mean(f2["Q"][i])) for i, c in enumerate(classes)},
              note="Agreement is defined only where several wave/current models exist; with one model the configured single_model_agreement is used and flagged.")
    jdump(STAGING / "scientific" / "model_agreement.json", ag)
    jdump(CACHE / "decision_meta.json", dict(status="OK", run_utc=iso(now), favourable_allowed=bool(favourable_allowed), calibrated=calibrated,
                                              shares_now={c: {STATE_NAMES[k]: float((state[i, 0] == k).mean()) for k in range(6)} for i, c in enumerate(classes)}), indent=1)
    log("decision engine done: " + "; ".join(f"{c}: " + ", ".join(f"{STATE_NAMES[k]} {(state[i, 0] == k).mean():.2f}" for k in range(6) if (state[i, 0] == k).any()) for i, c in enumerate(classes)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
