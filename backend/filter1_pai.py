"""JeleBondhu backend — Filter 1: fishing suitability (PAI-NRT) from the frozen historical PAI definition.

The four sub-indices (PPI, PFZI_adv, OHI, VI) are computed from the NRT ocean fields with the FROZEN normalisation bounds (config/normalization_historical.json),
combined with the FROZEN weights by fixed-reference TOPSIS (config/pai_weights.json) and compared with the FROZEN development-period thresholds.
Front strength, Ekman pumping and convergence are computed on the station lattice from the daily fields.

HONEST STATUS: NRT analysis fields differ in bias from the reprocessed series that produced the frozen bounds. The empirical quantile mapping of Eq. (3.100) must be calibrated on
the NRT/reprocessed overlap (config/normalization_nrt.json). Until `calibration.status` is CALIBRATED, every output carries calibration = UNCALIBRATED and the decision engine cannot
publish FAVOURABLE. The monthly thresholds are also not yet validated for daily fields (temporal compatibility).
Output: data_cache/filter1.npz and data_cache/filter1_meta.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys

import numpy as np

from backend.harmonize import CACHE, CLIM, cfg, iso, jdump, jload, lattice, load_stations, log, parse_time, to_grid, utcnow

OMEGA = 7.2921e-5
RHO_AIR, CD, RHO0 = 1.2, 1.3e-3, 1025.0
KN = 0.514444


def bounds_of(norm):
    return {b["term"]: (b["lower_L"], b["upper_U"], bool(b["log10_transform"])) for b in norm["bounds"]}


def N(x, b):
    lo, hi, lg = b
    x = np.log10(np.clip(x, 1e-6, None)) if lg else x
    hi = hi if hi > lo else lo + 1e-12
    return np.clip((x - lo) / (hi - lo), 0, 1)


def km_grid(lat_axis, lon_axis):
    dy = np.gradient(lat_axis) * 111.195 * 1000.0                                 # m per row
    dx = np.gradient(lon_axis)[None, :] * 111.195 * 1000.0 * np.cos(np.radians(lat_axis))[:, None]
    return dy, dx


def d_dy(g, dy):
    return np.gradient(g, axis=0) / dy[:, None]


def d_dx(g, dx):
    return np.gradient(g, axis=1) / dx


def lattice_fields(sst, chl, u, v, wu, wv, r, c, lat_axis, lon_axis, shape):
    """Front strengths (per km), Ekman pumping (m/s) and positive convergence (1/s) on the lattice. Inputs are station vectors."""
    dy, dx = km_grid(lat_axis, lon_axis)
    G = lambda a: to_grid(a, r, c, shape)
    gs, gc = G(sst), G(chl)
    sst_f = np.hypot(d_dy(gs, dy), d_dx(gs, dx)) * 1000.0                         # degC per km
    chl_f = np.hypot(d_dy(gc, dy), d_dx(gc, dx)) * 1000.0                         # mg m-3 per km
    gu, gv = G(u), G(v)
    div = d_dx(gu, dx) + d_dy(gv, dy)
    conv = np.clip(-div, 0, None)
    spd = np.hypot(wu, wv) * KN
    ux, vy = wu * KN, wv * KN
    tx, ty = RHO_AIR * CD * spd * ux, RHO_AIR * CD * spd * vy
    f = 2 * OMEGA * np.sin(np.radians(lat_axis))[:, None] * np.ones(shape)
    f = np.where(np.abs(f) < 1e-5, 1e-5, f)
    gtx, gty = G(tx) / (RHO0 * f), G(ty) / (RHO0 * f)
    ek = d_dx(gty, dx) - d_dy(gtx, dy)
    pick = lambda g: g[r, c]
    return pick(sst_f), pick(chl_f), pick(ek), pick(conv)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.parse_args(argv)
    now = utcnow()
    norm, wts, thr, nrt = cfg("normalization_historical"), cfg("pai_weights"), cfg("pai_thresholds"), cfg("normalization_nrt")
    st = load_stations()
    r, c, lat_axis, lon_axis = lattice(st)
    shape = (len(lat_axis), len(lon_axis))
    meta = jload(CACHE / "harmonized_meta.json", {})
    z = np.load(CACHE / "harmonized_qc.npz")
    times = meta.get("ocean_times_utc") or []
    if not times or "oc_sst" not in z.files:
        jdump(CACHE / "filter1_meta.json", dict(status="NO_OCEAN_DATA", run_utc=iso(now)), indent=1)
        log("Filter 1: no ocean data")
        return 1
    B = bounds_of(norm)
    W = np.array([wts["final"][k] for k in wts["order"]])
    W = W / W.sum()
    hsi = st.hsi.to_numpy(float)
    mu, sd = norm["thermal_niche"]["mu_T"], norm["thermal_niche"]["sigma_T"]
    hyp, ok = norm["oxygen"]["hypoxic_mmol_m3"], norm["oxygen"]["sufficient_mmol_m3"]
    q75 = np.array([np.nan if v is None else v for v in norm["sst_front_q75_by_station"]["values"]], float)
    zmax = norm["vi"]["z_max"]
    clim = None
    want = ["station_id", "month", "reference_period"] + [f"{v}_{s}" for v in ("sst", "sss", "mld_product") for s in ("mean", "std")]
    try:
        import pandas as pd
        path = CLIM / "environment_climatology.parquet"
        try:                                                     # name the missing columns instead of a cryptic schema dump
            import pyarrow.parquet as pq
            have = set(pq.read_schema(path).names)
            lack = [c for c in want if c not in have]
            if lack:
                raise KeyError(f"environment_climatology.parquet lacks columns {lack}")
        except ImportError:
            pass
        clim = pd.read_parquet(path, columns=want)
        clim = clim[clim.reference_period == "1996-2022"]
    except Exception as e:
        log(f"ERROR climatology for the variability index (VI) unavailable: {e}")
    wx_hours = meta.get("weather_hours_utc") or []
    T, S = len(times), len(st)
    out = {k: np.full((T, S), np.nan) for k in ("pai", "pfzi", "ppi", "ohi", "vi", "nsuit")}
    for k, tstr in enumerate(times):
        t = parse_time(tstr)
        g = lambda name: z["oc_" + name][k]
        sst, chl = g("sst"), g("chlorophyll")
        wu = np.zeros(S) * np.nan
        wv = wu.copy()
        if "wx_wu" in z.files and wx_hours:                                       # daily mean wind for the valid day
            idx = [i for i, h in enumerate(wx_hours) if parse_time(h).date() == t.date()]
            if idx:
                wu, wv = np.nanmean(z["wx_wu"][0][idx], 0), np.nanmean(z["wx_wv"][0][idx], 0)
        sst_f, chl_f, ek, conv = lattice_fields(sst, chl, g("u_surface"), g("v_surface"), wu, wv, r, c, lat_axis, lon_axis, shape)
        nsuit = np.exp(-((sst - mu) ** 2) / (2 * sd ** 2))
        ppi = np.nanmean(np.stack([N(chl, B["chl_log"]), N(g("npp"), B["npp_log"]),
                                   np.fmin(np.fmin(N(g("nitrate"), B["nitrate"]), N(g("phosphate"), B["phosphate"])), N(g("silicate"), B["silicate"]))]), 0)
        front_ind = np.where(np.isfinite(sst_f), (sst_f >= q75).astype(float), np.nan)
        t1 = np.nanmean(np.stack([N(sst_f, B["sst_front"]), front_ind]), 0)          # persistence term: current day only in NRT (no 3-month memory)
        t2, t3, t4 = N(chl_f, B["chl_front"]), N(np.clip(ek, 0, None), B["upwelling"]), N(conv, B["convergence"])
        gh = np.sqrt(np.clip(hsi * nsuit, 0, 1))
        pfzi = gh * np.nanmean(np.stack([t1, t2, t3, t4]), 0)
        sdo = np.clip((g("oxygen") - hyp) / (ok - hyp), 0, 1)
        ohi = np.nanmean(np.stack([sdo, N(g("pH"), B["pH"]), 1 - N(g("kd490"), B["kd490"])]), 0)
        vi = np.full(S, np.nan)
        if clim is not None:
            cm = clim[clim.month == t.month].sort_values("station_id")
            ss = []
            for v, arr in (("sst", sst), ("sss", g("sss")), ("mld_product", g("mld_product"))):
                mu_v, sd_v = cm[f"{v}_mean"].to_numpy(float), cm[f"{v}_std"].to_numpy(float)
                ss.append(np.minimum(np.abs((arr - mu_v) / np.where(sd_v > 0, sd_v, np.nan)) / zmax, 1))
            ss = np.stack(ss)
            vi = np.where(np.isfinite(ss).sum(0) >= 2, np.nanmean(ss, 0), np.nan)
        Z = np.stack([pfzi, ppi, ohi, 1 - vi], -1)
        v_ = Z * W
        dp, dm = np.sqrt(((v_ - W) ** 2).sum(-1)), np.sqrt((v_ ** 2).sum(-1))
        pai = np.where(np.isfinite(Z).all(-1), dm / (dp + dm), np.nan)
        for name, arr in (("pai", pai), ("pfzi", pfzi), ("ppi", ppi), ("ohi", ohi), ("vi", vi), ("nsuit", nsuit)):
            out[name][k] = arr
    P = [thr["P20"], thr["P40"], thr["P60"], thr["P80"]]
    cls = np.where(np.isfinite(out["pai"]), np.digitize(out["pai"], P), -1)         # 0..4; >=3 means PAI >= P60 (PFZ), 4 hotspot
    calibrated = (nrt.get("calibration") or {}).get("status") == "CALIBRATED"
    np.savez_compressed(CACHE / "filter1.npz", **out, cls=cls)
    jdump(CACHE / "filter1_meta.json", dict(status="OK", run_utc=iso(now), times_utc=times, thresholds=thr, classes=thr["classes"], weights=wts["final"],
                                            calibration="CALIBRATED" if calibrated else "UNCALIBRATED", temporal_compatibility=(nrt.get("temporal_compatibility") or {}).get("status", "NOT_ESTABLISHED"),
                                            mode=meta.get("inputs", {}).get("ocean", {}).get("mode"), valid_stations=int(np.isfinite(out["pai"]).any(0).sum())), indent=1)
    log(f"Filter 1 done: {T} valid days; stations with PAI = {int(np.isfinite(out['pai']).any(0).sum())}; calibration = {'CALIBRATED' if calibrated else 'UNCALIBRATED'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
