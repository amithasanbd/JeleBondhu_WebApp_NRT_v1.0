"""JeleBondhu backend — ingest hourly marine and weather forecasts from Open-Meteo for the Filter 2 hazards.

Marine API : wave_height, wave_period, ocean_current_velocity (and direction), sea_level_height_msl, swell_wave_height, swell_wave_period, wind_wave_height — several wave models.
Weather API: wind_speed_10m (knots), wind_gusts_10m (knots), wind_direction_10m, visibility, weather_code.
Requests use a 0.25 degree safety grid over the EEZ (the corners of the cells that contain the station lattice) and comma-separated locations.
Units are READ from `hourly_units` and converted; an unexpected unit stops the run (a silent unit error would corrupt every hazard score).
Writes data_cache/weather_forecast.json (hours in UTC) and data_cache/weather_ingest_status.json.
Open-Meteo is free for non-commercial use and requires attribution (CC BY 4.0); a commercial deployment needs a licence and API key.
`--demo` builds an isolated, clearly labelled DEMO scenario (calm, then a squall arrives).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
import urllib.parse
import urllib.request

import numpy as np

from backend.harmonize import CACHE, cfg, iso, jdump, load_stations, log, parse_time, utcnow

MARINE_HOURLY = ["wave_height", "wave_period", "ocean_current_velocity", "ocean_current_direction", "sea_level_height_msl", "swell_wave_height", "swell_wave_period", "wind_wave_height"]
WEATHER_HOURLY = ["wind_speed_10m", "wind_direction_10m", "wind_gusts_10m", "visibility", "weather_code"]
SPEED_TO_MS = {"km/h": 1 / 3.6, "m/s": 1.0, "mp/h": 0.44704, "mph": 0.44704, "kn": 0.514444}


def safety_grid(step=0.25):
    """Corner points of every 0.25-degree cell that contains at least one station (bilinear interpolation needs the four corners)."""
    st = load_stations()
    la0, lo0 = np.floor(st.latitude.to_numpy() / step) * step, np.floor(st.longitude.to_numpy() / step) * step
    pts = {(round(a + da, 4), round(b + db, 4)) for a, b in zip(la0, lo0) for da in (0, step) for db in (0, step)}
    return sorted(pts)


def http_json(url, params, retries=3, timeout=60):
    q = url + "?" + urllib.parse.urlencode(params, safe=",")
    last = None
    for k in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(q, headers={"User-Agent": "JeleBondhu-NRT/1.0 (academic project)"}), timeout=timeout) as r:
                return json.loads(r.read().decode("utf8"))
        except Exception as e:                 # network errors, 429, 5xx
            last = e
            time.sleep(2 ** k * 2)
    raise RuntimeError(f"request failed after {retries} attempts: {last}")


def speed_factor(unit: str, want="m/s") -> float:
    if unit not in SPEED_TO_MS:
        raise ValueError(f"unexpected speed unit {unit!r}")
    return SPEED_TO_MS[unit] / SPEED_TO_MS[want]


def fetch_live(reg: dict, pts, days: int):
    """Returns (hours_utc, point_records, report)."""
    om = reg["open_meteo"]
    batch = int(om.get("batch_size", 50))
    models = om.get("wave_models") or ["best_match"]
    records = {p: {"lat": p[0], "lon": p[1], "marine": {}, "weather": {}} for p in pts}
    hours, report = None, dict(marine="FAILED", weather="FAILED", units={}, errors=[])
    for i in range(0, len(pts), batch):
        chunk = pts[i:i + batch]
        lat, lon = ",".join(str(p[0]) for p in chunk), ",".join(str(p[1]) for p in chunk)
        # ---- marine (one request per model keeps the response keys simple)
        for mod in models:
            try:
                resp = http_json(om["marine_url"], dict(latitude=lat, longitude=lon, hourly=",".join(MARINE_HOURLY), models=mod, forecast_days=days, timezone="GMT", cell_selection="sea"))
                resp = resp if isinstance(resp, list) else [resp]
                for p, r in zip(chunk, resp):
                    h, u = r["hourly"], r.get("hourly_units", {})
                    hours = hours or [iso(parse_time(t)) for t in h["time"]]
                    vu = u.get("ocean_current_velocity", "km/h")
                    k = speed_factor(vu, "m/s")
                    report["units"]["ocean_current_velocity"] = vu
                    if u.get("wave_height", "m") != "m":
                        raise ValueError(f"unexpected wave_height unit {u.get('wave_height')}")
                    records[p]["marine"][mod] = dict(wave_height=h.get("wave_height"), wave_period=h.get("wave_period"),
                                                     current_ms=[None if x is None else x * k for x in h.get("ocean_current_velocity", [])],
                                                     current_dir=h.get("ocean_current_direction"), sea_level_msl=h.get("sea_level_height_msl"),
                                                     swell_height=h.get("swell_wave_height"), swell_period=h.get("swell_wave_period"), wind_wave_height=h.get("wind_wave_height"))
                report["marine"] = "OK"
            except Exception as e:
                report["errors"].append(f"marine {mod} batch {i}: {str(e)[:200]}")
        # ---- weather (primary, then backup model)
        for mdl in [None] + list(om.get("weather_backup_models", [])):
            try:
                prm = dict(latitude=lat, longitude=lon, hourly=",".join(WEATHER_HOURLY), wind_speed_unit="kn", forecast_days=days, timezone="GMT")
                if mdl:
                    prm["models"] = mdl
                resp = http_json(om["weather_url"], prm)
                resp = resp if isinstance(resp, list) else [resp]
                for p, r in zip(chunk, resp):
                    h, u = r["hourly"], r.get("hourly_units", {})
                    if u.get("wind_speed_10m") != "kn" or u.get("wind_gusts_10m") != "kn":
                        raise ValueError(f"wind unit is not knots: {u.get('wind_speed_10m')}/{u.get('wind_gusts_10m')}")
                    if u.get("visibility", "m") != "m":
                        raise ValueError(f"unexpected visibility unit {u.get('visibility')}")
                    hours = hours or [iso(parse_time(t)) for t in h["time"]]
                    records[p]["weather"] = dict(wind_kn=h.get("wind_speed_10m"), wind_dir=h.get("wind_direction_10m"), gust_kn=h.get("wind_gusts_10m"), visibility_m=h.get("visibility"), weather_code=h.get("weather_code"),
                                                 source_model=mdl or "best_match")
                report["weather"] = "OK" if mdl is None else f"OK (backup model {mdl})"
                break
            except Exception as e:
                report["errors"].append(f"weather {mdl or 'primary'} batch {i}: {str(e)[:200]}")
        time.sleep(float(om.get("pause_s", 0.5)))
    return hours, list(records.values()), report


def make_demo(now: dt.datetime, pts, days: int):
    """DEMO scenario: calm sea with a squall line arriving from the north around +54 h. Deterministic; not a forecast."""
    rng = np.random.default_rng(20261203)
    t0 = now.replace(minute=0, second=0, microsecond=0)
    n = days * 24
    hours = [iso(t0 + dt.timedelta(hours=k)) for k in range(n)]
    k = np.arange(n)
    squall = np.exp(-((k - 54) / 7.0) ** 2)
    recs = []
    for lat, lon in pts:
        north = np.clip((lat - 19.5) / 3.0, 0, 1)
        arrive = np.exp(-((k - (54 - 10 * (1 - north))) / 7.0) ** 2) * (0.6 + 0.4 * north)
        base_hs, base_w = 0.35 + 0.15 * np.sin(k / 9.0 + lon), 7 + 2 * np.sin(k / 11.0)
        m = {}
        for j, mod in enumerate(("ecmwf_wam025", "ncep_gfswave025")):
            hs = base_hs * (1 + 0.1 * j) + 2.4 * arrive * (1 + 0.15 * j) + rng.normal(0, 0.02, n)
            m[mod] = dict(wave_height=np.round(hs, 2).tolist(), wave_period=np.round(5 + 2 * arrive, 1).tolist(), current_ms=np.round(0.25 + 0.5 * arrive + 0.05 * np.sin(k / 6.0), 2).tolist())
        wind = base_w + 21 * arrive
        recs.append(dict(lat=lat, lon=lon, marine=m, weather=dict(wind_kn=np.round(wind, 1).tolist(), wind_dir=np.round(200 + 60 * arrive, 0).tolist(), gust_kn=np.round(wind * 1.35, 1).tolist(),
                                                                  visibility_m=np.round(24000 - 21000 * arrive, 0).tolist(), weather_code=[95 if v > 0.75 else (3 if v > 0.2 else 1) for v in arrive], source_model="DEMO")))
    return hours, recs, dict(marine="DEMO", weather="DEMO", units={}, errors=[])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--days", type=int, default=4, help="forecast days (4 days cover a 72 h window starting at any hour of day 1)")
    args = ap.parse_args(argv)
    now = utcnow()
    CACHE.mkdir(parents=True, exist_ok=True)
    pts = safety_grid()
    status = dict(run_utc=iso(now), mode="DEMO" if args.demo else "NRT", status="FAILED", n_points=len(pts), note="")
    try:
        if args.demo:
            hours, recs, rep = make_demo(now, pts, args.days)
        else:
            hours, recs, rep = fetch_live(cfg("source_registry"), pts, args.days)
        status["report"] = rep
        ok = hours is not None and rep["weather"].startswith(("OK", "DEMO")) and rep["marine"] in ("OK", "DEMO")
        if ok or (hours is not None and rep["weather"].startswith("OK")):
            models = sorted({m for r in recs for m in r["marine"]}) or ["none"]
            out = dict(schema="weather_forecast/1", retrieved_utc=iso(now), data_mode=status["mode"], hours_utc=hours, wave_models=models, points=recs,
                       attribution="Weather data by Open-Meteo.com (CC BY 4.0) and the underlying national weather services/models", units=dict(hs="m", wind="kn", gust="kn", vis="m", cur="m/s"))
            jdump(CACHE / "weather_forecast.json", out)
            status["status"] = "OK" if ok else "PARTIAL"
        else:
            status["note"] = "no usable response; previous file kept and treated as stale"
    except Exception as e:
        status["note"] = f"{type(e).__name__}: {str(e)[:300]}"
    jdump(CACHE / "weather_ingest_status.json", status, indent=1)
    log(f"weather ingest: {status['status']} {status.get('note', '')}")
    return 0 if status["status"] in ("OK", "PARTIAL") else 1


if __name__ == "__main__":
    sys.exit(main())
