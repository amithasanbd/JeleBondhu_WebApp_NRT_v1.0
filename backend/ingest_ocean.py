"""JeleBondhu backend — ingest ocean analysis/forecast fields from the Copernicus Marine Service (CMEMS).

Writes data_cache/ocean_forecast.nc (surface fields on the native CMEMS lat/lon grid, daily valid times) and
data_cache/ocean_ingest_status.json. Credentials are read from the environment (GitHub Actions secrets
COPERNICUSMARINE_SERVICE_USERNAME / COPERNICUSMARINE_SERVICE_PASSWORD); nothing is stored in the repository.

A failed or partial run NEVER overwrites a previous good file with an empty one; the status file says what is stale.
`--demo` builds an isolated, clearly labelled DEMO file from the historical monthly means (data_mode = DEMO).
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sys

import numpy as np

from backend.harmonize import (CACHE, CLIM, OCEAN_VARS, cfg, iso, jdump, lattice, load_stations, log, parse_time, to_grid, utcnow, write_nc)


def fetch_cmems(reg: dict, now: dt.datetime, horizon_days: int):
    """Open each configured CMEMS product lazily, subset in space/time, take the surface layer and merge."""
    import copernicusmarine as cm
    import pandas as pd
    import xarray as xr
    user = os.environ.get("COPERNICUSMARINE_SERVICE_USERNAME")
    pwd = os.environ.get("COPERNICUSMARINE_SERVICE_PASSWORD")
    if not (user and pwd):
        raise RuntimeError("CMEMS credentials are not set in the environment")
    bb = reg["bbox"]
    t0 = (now - dt.timedelta(days=reg.get("lookback_days", 1))).replace(hour=0, minute=0, second=0, microsecond=0)
    t1 = now + dt.timedelta(days=horizon_days)
    parts, report = [], []
    for prod in reg["products"]:
        rec = dict(id=prod["id"], dataset_id=prod["dataset_id"], status="FAILED", error=None)
        try:
            args = dict(dataset_id=prod["dataset_id"], variables=list(prod["variables"]), minimum_longitude=bb["lon"][0], maximum_longitude=bb["lon"][1],
                        minimum_latitude=bb["lat"][0], maximum_latitude=bb["lat"][1], start_datetime=t0.strftime("%Y-%m-%dT%H:%M:%S"),
                        end_datetime=t1.strftime("%Y-%m-%dT%H:%M:%S"), username=user, password=pwd)
            if prod.get("has_depth", True):                      # the 2D physics dataset has no depth axis: do not ask for one
                args.update(minimum_depth=0, maximum_depth=2)
            ds = cm.open_dataset(**args)
            if "depth" in ds.dims:
                ds = ds.isel(depth=0)
            absent = [k for k in prod["variables"] if k not in ds]
            if absent:
                raise KeyError(f"variables {absent} are not in {prod['dataset_id']}")
            ds = ds.rename({k: v for k, v in prod["variables"].items() if k in ds})
            ds = ds.load()
            ds = ds.assign_coords(time=pd.DatetimeIndex(ds["time"].values).floor("D"))    # daily means carry 00:00 or 12:00 stamps: put every product on the same calendar day or the merge interleaves NaN rows
            ds = ds.rename({d: {"latitude": "latitude", "lat": "latitude", "longitude": "longitude", "lon": "longitude"}.get(d, d) for d in ds.dims})
            parts.append(ds)
            rec.update(status="OK", n_times=int(ds.sizes.get("time", 0)), variables=list(ds.data_vars))
        except Exception as e:       # one failing product must not stop the others
            rec["error"] = f"{type(e).__name__}: {str(e)[:300]}"
        report.append(rec)
    if not parts:
        return None, report
    # put every product on the grid of the first one (nearest) and merge on the union of valid times
    parts.sort(key=lambda p: -(p.sizes.get("latitude", p.sizes.get("lat", 0)) * p.sizes.get("longitude", p.sizes.get("lon", 0))))   # finest grid first = base grid
    base = parts[0]
    merged = [base] + [p.interp(latitude=base.latitude, longitude=base.longitude, method="nearest") if not (p.latitude.size == base.latitude.size and p.longitude.size == base.longitude.size) else p for p in parts[1:]]
    ds = xr.merge(merged, join="outer", compat="override")
    times = [parse_time(str(t)[:10] + "T12:00:00Z") for t in ds["time"].values]          # daily products are valid at 12:00 UTC
    arrays = {v: ds[v].values for v in OCEAN_VARS if v in ds}
    return dict(times=times, lat=ds["latitude"].values, lon=ds["longitude"].values, arrays=arrays), report


def make_demo(now: dt.datetime, horizon_days: int):
    """DEMO ONLY — smooth fields from the historical monthly mean (1996-2022) of the current month; not an observation or a forecast."""
    import pandas as pd
    st = load_stations()
    r, c, lat, lon = lattice(st)
    env = pd.read_parquet(CLIM / "environment_climatology.parquet", columns=["station_id", "month", "reference_period"] + [f"{v}_mean" for v in OCEAN_VARS])
    env = env[(env.reference_period == "1996-2022") & (env.month == now.month)].sort_values("station_id")
    days = [now.replace(hour=12, minute=0, second=0, microsecond=0) + dt.timedelta(days=d) for d in range(-1, horizon_days + 1)]
    arrays = {}
    for v in OCEAN_VARS:
        g0 = to_grid(env[f"{v}_mean"].to_numpy(float), r, c, (len(lat), len(lon)))
        arrays[v] = np.stack([g0 * (1 + 0.03 * np.sin(2 * np.pi * k / 7.0)) for k in range(len(days))])
    return dict(times=days, lat=lat, lon=lon, arrays=arrays)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--demo", action="store_true", help="build an isolated DEMO file (no network)")
    ap.add_argument("--horizon-days", type=int, default=4)
    args = ap.parse_args(argv)
    now = utcnow()
    CACHE.mkdir(parents=True, exist_ok=True)
    out = CACHE / "ocean_forecast.nc"
    status = dict(run_utc=iso(now), mode="DEMO" if args.demo else "NRT", status="FAILED", products=[], note="")
    try:
        if args.demo:
            ds, rep = make_demo(now, args.horizon_days), [dict(id="demo", status="OK")]
        else:
            ds, rep = fetch_cmems(cfg("source_registry")["cmems"], now, args.horizon_days)
        status["products"] = rep
        if ds is None:
            status["note"] = "no CMEMS product could be read; previous file (if any) is kept and will be marked stale"
        else:
            attrs = dict(retrieved_utc=iso(now), data_mode=status["mode"], source="DEMO" if args.demo else "Copernicus Marine Service (E.U.)")
            tmp = out.with_suffix(".tmp.nc")
            write_nc(tmp, ds["times"], ds["lat"], ds["lon"], ds["arrays"], attrs)
            os.replace(tmp, out)
            have = [v for v in OCEAN_VARS if v in ds["arrays"]]
            status.update(status="OK" if all(p.get("status") == "OK" for p in rep) else "PARTIAL", variables=have, missing=[v for v in OCEAN_VARS if v not in ds["arrays"]],
                          valid_times=[iso(t) for t in ds["times"]])
    except Exception as e:
        status["note"] = f"{type(e).__name__}: {str(e)[:300]}"
    jdump(CACHE / "ocean_ingest_status.json", status, indent=1)
    log(f"ocean ingest: {status['status']} {status.get('note', '')}")
    return 0 if status["status"] in ("OK", "PARTIAL") else 1


if __name__ == "__main__":
    sys.exit(main())
