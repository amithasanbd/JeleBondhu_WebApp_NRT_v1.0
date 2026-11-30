"""JeleBondhu backend — Filter 2: marine safety screening (thesis Eqs. 3.101-3.111, Tables 3.27-3.29).

For every station, vessel class and departure hour of the next 72 h:
  s_k  = clip((stop - h) / (stop - safe), 0, 1)            hazard scores (Eq. 3.101); worst model, agreement index (Eq. 3.102)
  s_phys = min_k s_k, binding hazard = argmin                (Eq. 3.103)
  G_BMD from the official-warning state (Eq. 3.104, Table 3.28) — never overridden; UNKNOWN warning state -> 0.5 and the class can never be Safe in the decision engine
  nearest landing station by great-circle distance x 1.25 routing factor (Eq. 3.105); R_T, safe window W, margin M (Eq. 3.106)
  S = G * min(s_phys, clip(M / M_ok, 0, 1)); class (Eq. 3.108); confidence C2 (Eq. 3.110); output rule (Eq. 3.111)
Limits are PROVISIONAL, author-defined values from other national contexts (config/safety_rules.json) and are not official standards.
Filter 2 uses no ocean-state variable of the PAI, so the three filters stay independent.
Output: data_cache/filter2.npz and data_cache/filter2_meta.json
"""
from __future__ import annotations

import argparse
import sys

import numpy as np

from backend.harmonize import CACHE, HAZARDS, SPATIAL, STAGING, cfg, gc_km, iso, jdump, jload, load_stations, log, utcnow

CLS_CODE = {"No-Go": 0, "Caution": 1, "Safe": 2, "No advisory": -1}


def hazard_score(h, safe, stop):
    """Eq. 3.101 — the sign of the denominator handles hazards where smaller is worse (visibility)."""
    return np.clip((stop - h) / (stop - safe), 0.0, 1.0)


def load_landing():
    gj = jload(SPATIAL / "landing_stations.geojson", {"features": []})
    rows = [(f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0], f["properties"].get("site_id"), f["properties"].get("name") or f["properties"].get("site_name")) for f in gj["features"]]
    return np.array([r[0] for r in rows]), np.array([r[1] for r in rows]), [r[2] for r in rows], [r[3] for r in rows]


def route_matrix(st, land_idx, step_km, factor):
    """For each station, indices of the stations nearest to points sampled every `step_km` along the great circle to its landing station (padded with S)."""
    from scipy.spatial import cKDTree
    lat, lon = st.latitude.to_numpy(), st.longitude.to_numpy()
    S = len(st)
    la_l, lo_l, _, _ = load_landing()
    d_gc = gc_km(lat, lon, la_l[land_idx], lo_l[land_idx])
    L = int(max(2, np.ceil(d_gc.max() / step_km) + 1))
    tree = cKDTree(np.c_[lon, lat])
    idx = np.full((S, L), S, int)
    for i in range(S):
        n = int(max(2, np.ceil(d_gc[i] / step_km) + 1))
        f = np.linspace(0, 1, n)
        p = tree.query(np.c_[lon[i] + f * (lo_l[land_idx[i]] - lon[i]), lat[i] + f * (la_l[land_idx[i]] - lat[i])])[1]
        idx[i, :n] = p
    return idx, d_gc * factor


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.parse_args(argv)
    now = utcnow()
    rules, mapping = cfg("safety_rules"), cfg("bmd_mapping")
    conf = cfg("confidence_rules")
    st = load_stations()
    S = len(st)
    z = np.load(CACHE / "harmonized_qc.npz")
    qc = jload(CACHE / "qc_report.json", {})
    meta = jload(CACHE / "harmonized_meta.json", {})
    if qc.get("status") == "FAIL" or "wx_hs" not in z.files:
        jdump(CACHE / "filter2_meta.json", dict(status="NO_WEATHER_DATA", run_utc=iso(now)), indent=1)
        log("Filter 2: no usable hazard data")
        return 1
    i0, n = int(qc["window_start_index"]), int(qc["window_hours"])
    sl = slice(i0, i0 + n)
    hours = meta["weather_hours_utc"][sl]
    # ---- hazard values: worst case over models (Eq. 3.102)
    def worst(name, lo_is_bad=False):
        a = z["wx_" + name][:, sl, :]
        h = np.nanmin(a, 0) if lo_is_bad else np.nanmax(a, 0)
        spread = (np.nanmax(a, 0) - np.nanmin(a, 0)) if a.shape[0] > 1 else None
        return h, spread, a.shape[0]
    H = {}
    for k, low in (("hs", False), ("wind", False), ("gust", False), ("vis", True), ("ts", False), ("cur", False)):
        with np.errstate(all="ignore"):
            h, spread, nm = worst(k, low)
        H[k] = (h, spread, nm)
    C = list(rules["vessel_classes"])
    nC = len(C)
    land_la, land_lo, land_id, land_name = load_landing()
    d_all = np.stack([gc_km(st.latitude.to_numpy(), st.longitude.to_numpy(), la, lo) for la, lo in zip(land_la, land_lo)])
    land_idx = d_all.argmin(0)
    route_idx, d_route = route_matrix(st, land_idx, rules["route_step_km"], rules["routing_factor"])
    ifa = st.ifa_status.astype(str).str.startswith("INSIDE").to_numpy()
    ifa_ext = np.r_[ifa, True]                                                    # padding index counts as inshore so it never changes 'all route points inshore'
    nearshore = ifa_ext[route_idx].all(1)
    # ---- BMD gate (Eq. 3.104 / Table 3.28)
    warn = jload(STAGING / "warnings" / "active_warnings.json", {}) or {}
    wstate = warn.get("state", "UNKNOWN")
    gate = mapping["states"].get(wstate, mapping["states"]["UNKNOWN"])["gate"]
    G = np.where(nearshore, gate["nearshore"], gate["deep"]).astype(float)
    # ---- data confidence (Eq. 3.110): data age and agreement
    single_agree = conf["single_model_agreement"]
    age_w = (qc.get("ages_hours") or {}).get("weather", 0.0)
    dt_h = max([age_w] + ([float(warn["age_hours"])] if warn.get("age_hours") is not None and warn.get("state") != "UNKNOWN" else []))
    tau = rules["tau_hours"]
    a2 = np.asarray(z["qc_a2"], float)
    gap = np.asarray(z["qc_gap_max_h"], float)
    out = {k: np.zeros((nC, n, S), np.float32) for k in ("S", "s_phys", "M", "W")}
    out["cls"] = np.zeros((nC, n, S), np.int8)
    out["binding"] = np.zeros((nC, n, S), np.int8)
    out["out_cls"] = np.zeros((nC, n, S), np.int8)
    C2 = np.zeros((nC, S), np.float32)
    RT = np.zeros((nC, S), np.float32)
    Qagree = np.zeros((nC, S), np.float32)
    for ci, cname in enumerate(C):
        vc = rules["vessel_classes"][cname]
        lim = vc["limits"]
        sk, ak = [], []
        for k in HAZARDS:
            h, spread, nm = H[k]
            safe, stop = lim[k]
            s = np.where(np.isfinite(h), hazard_score(h, safe, stop), rules["short_gap_score"])   # a short gap scores 0.5; long gaps withdraw the advisory below
            sk.append(s)
            if spread is not None:                                              # agreement is defined only where several models exist
                ak.append(np.nan_to_num(np.nanmean(1 - np.clip(spread / abs(stop - safe), 0, 1), 0), nan=single_agree))
        sk = np.stack(sk)                                                         # (6, n, S)
        s_phys = sk.min(0)
        binding = sk.argmin(0)
        Q = np.stack(ak).min(0) if ak else np.full(S, single_agree)
        # ---- route minimum, safe window, margin (Eq. 3.106)
        sp_ext = np.concatenate([s_phys, np.ones((n, 1), s_phys.dtype)], 1)       # padding column = 1
        m_route = sp_ext[:, route_idx].min(2)                                     # (n, S)
        bad = m_route < rules["window_s_phys_min"]
        nxt = np.full((n + 1, S), n, int)
        for t in range(n - 1, -1, -1):
            nxt[t] = np.where(bad[t], t, nxt[t + 1])
        W = nxt[:n] - np.arange(n)[:, None]                                       # hours until the first bad hour (or the remaining horizon)
        v = vc["speed_kn"] * 1.852
        rt = 2 * d_route / v + vc["fishing_hours"]
        M = (W - rt[None, :]) / rt[None, :]
        Sx = G[None, :] * np.minimum(s_phys, np.clip(M / rules["m_ok"], 0, 1))     # Eq. 3.107
        cls = np.where(Sx >= rules["class_cut"]["safe"], 2, np.where(Sx >= rules["class_cut"]["caution"], 1, 0)).astype(np.int8)
        c2 = a2 * Q * np.exp(-dt_h / tau)                                           # Eq. 3.110
        oc = cls.copy()
        oc = np.where((c2 < rules["conf_withdraw"])[None, :] | (gap > rules["gap_max_hours"])[None, :], -1, np.where((c2 < rules["conf_cap"])[None, :], np.minimum(cls, 1), cls)).astype(np.int8)
        for key, arr in (("S", Sx), ("s_phys", s_phys), ("M", M), ("W", W)):
            out[key][ci] = arr
        out["cls"][ci], out["binding"][ci], out["out_cls"][ci] = cls, binding.astype(np.int8), oc
        C2[ci], RT[ci], Qagree[ci] = c2, rt, Q
    np.savez_compressed(CACHE / "filter2.npz", **out, C2=C2, RT=RT, Q=Qagree, G=G, nearshore=nearshore, land_idx=land_idx, d_land_km=d_route, gap=gap, a2=a2)
    jdump(CACHE / "filter2_meta.json", dict(status="OK", run_utc=iso(now), classes=C, hazards=HAZARDS, dep_hours_utc=hours, window_hours=n, bmd_state=wstate, bmd_gate=gate, data_age_hours=dt_h,
                                            landing_sites=land_id, landing_names=land_name, landing_verified=False, rules_version=rules["rules_version"], limits_status=rules["status"],
                                            single_model=bool(H["hs"][2] == 1), wave_models=meta.get("wave_models"), routing="great-circle x %.2f (least-cost routing not implemented)" % rules["routing_factor"]), indent=1)
    log(f"Filter 2 done: {nC} vessel classes x {n} departure hours x {S} stations; BMD state {wstate}; share Safe now (country boat) = {(out['out_cls'][0, 0] == 2).mean():.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
