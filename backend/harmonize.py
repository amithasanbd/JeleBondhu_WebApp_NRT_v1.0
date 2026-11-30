"""JeleBondhu backend — harmonize step and shared data model.

This module is imported by every other backend script. It provides:
  * repository paths, atomic JSON writing and strict-JSON cleaning;
  * the 2,125-station lattice (station_id is preserved everywhere);
  * time helpers (all published times are UTC ISO strings; Asia/Dhaka is added for display);
  * regridding of the ocean (CMEMS) and weather (Open-Meteo) feeds onto the station lattice.

Run as a script it reads data_cache/ocean_forecast.nc and data_cache/weather_forecast.json and writes
data_cache/harmonized.npz. Climatology is NEVER used to fill a forecast: a missing lead stays missing.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(os.environ.get("JB_ROOT", Path(__file__).resolve().parents[1]))
CFG = ROOT / "config"
MODELS = ROOT / "models"
DOCS = ROOT / "docs"
DATA = DOCS / "data"
CACHE = ROOT / "data_cache"
STAGING = CACHE / "staging"
SPATIAL = ROOT / "scientific_data" / "spatial"
CLIM = ROOT / "scientific_data" / "climatology"
UTC = dt.timezone.utc
DHAKA = dt.timezone(dt.timedelta(hours=6))
R_EARTH_KM = 6371.007
HAZARDS = ["hs", "wind", "gust", "vis", "ts", "cur"]      # Table 3.27 order
OCEAN_VARS = ["sst", "sss", "ssh", "mld_product", "u_surface", "v_surface", "chlorophyll", "npp", "oxygen", "nitrate", "phosphate", "silicate", "pH", "kd490"]


# --------------------------------------------------------------------------- time and I/O helpers
def utcnow() -> dt.datetime:
    fixed = os.environ.get("JB_NOW")          # tests and demo runs may pin the clock
    return dt.datetime.fromisoformat(fixed).astimezone(UTC) if fixed else dt.datetime.now(UTC)


def iso(t: dt.datetime) -> str:
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(s: str) -> dt.datetime:
    t = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def to_dhaka(t: dt.datetime) -> str:
    return t.astimezone(DHAKA).strftime("%Y-%m-%d %H:%M")


def clean(o):
    """Replace NaN/inf by None so the JSON is strict (the browser rejects NaN)."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    if isinstance(o, (np.floating, float)):
        return None if not math.isfinite(float(o)) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def jload(path, default=None):
    try:
        with open(path, encoding="utf8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def jdump(path, obj, indent=None) -> Path:
    """Atomic strict-JSON write (a failed run never leaves a half-written file)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf8") as f:
        json.dump(clean(obj), f, ensure_ascii=False, allow_nan=False, indent=indent, separators=(",", ":") if indent is None else None)
    os.replace(tmp, path)
    return path


def sha256(path, n=1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(n):
            h.update(chunk)
    return h.hexdigest()


def cfg(name: str) -> dict:
    p = CFG / f"{name}.json"
    obj = jload(p)
    if obj is None:
        raise FileNotFoundError(f"missing or invalid configuration file: {p}")
    return obj


def log(msg: str) -> None:
    print(f"[{iso(utcnow())}] {msg}", flush=True)


# --------------------------------------------------------------------------- stations
def load_stations():
    """station_grid.parquet sorted by station_id (the master spatial reference, JB01)."""
    import pandas as pd
    df = pd.read_parquet(SPATIAL / "station_grid.parquet").sort_values("station_id").reset_index(drop=True)
    assert len(df) == 2125 and df.station_id.is_unique, "station lattice must hold 2,125 unique stations"
    return df


def lattice(st):
    """Row/column index arrays and the regular lat/lon axes of the station lattice."""
    r, c = st.grid_row.to_numpy(int), st.grid_col.to_numpy(int)
    nr, nc = r.max() + 1, c.max() + 1
    lat = np.full(nr, np.nan)
    lon = np.full(nc, np.nan)
    lat[r] = st.latitude.to_numpy()
    lon[c] = st.longitude.to_numpy()
    for ax in (lat, lon):                                  # fill axis gaps by linear interpolation
        bad = ~np.isfinite(ax)
        if bad.any():
            ax[bad] = np.interp(np.where(bad)[0], np.where(~bad)[0], ax[~bad])
    return r, c, lat, lon


def to_grid(vec, r, c, shape):
    g = np.full(shape, np.nan)
    g[r, c] = vec
    return g


def gc_km(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lon2 - lon1) / 2) ** 2
    return 2 * R_EARTH_KM * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


# --------------------------------------------------------------------------- NetCDF helpers (xarray when available, scipy NetCDF-3 otherwise)
def write_nc(path, times, lat, lon, arrays, attrs):
    """arrays: name -> (time, lat, lon). times: list of aware datetimes."""
    path = str(path)
    secs = np.array([t.astimezone(UTC).timestamp() for t in times], float)
    try:
        import xarray as xr
        ds = xr.Dataset({k: (("time", "latitude", "longitude"), np.asarray(v, "float32")) for k, v in arrays.items()},
                        coords={"time": np.array([np.datetime64(t.astimezone(UTC).replace(tzinfo=None)) for t in times]), "latitude": np.asarray(lat, float), "longitude": np.asarray(lon, float)})
        ds.attrs.update({k: str(v) for k, v in attrs.items()})
        ds.to_netcdf(path)
    except ImportError:
        from scipy.io import netcdf_file
        f = netcdf_file(path, "w")
        f.createDimension("time", len(secs)); f.createDimension("latitude", len(lat)); f.createDimension("longitude", len(lon))
        for nm, arr, dim in (("time", secs, "time"), ("latitude", np.asarray(lat, float), "latitude"), ("longitude", np.asarray(lon, float), "longitude")):
            v = f.createVariable(nm, "d", (dim,)); v[:] = arr
        f.variables["time"].units = "seconds since 1970-01-01 00:00:00"
        for k, a in arrays.items():
            v = f.createVariable(k, "f", ("time", "latitude", "longitude")); v[:] = np.asarray(a, "float32")
        for k, val in attrs.items():
            setattr(f, k, str(val))
        f.close()


def read_nc(path):
    path = str(path)
    try:
        import xarray as xr
        ds = xr.open_dataset(path)
        times = [dt.datetime.fromtimestamp((t - np.datetime64("1970-01-01T00:00:00")) / np.timedelta64(1, "s"), UTC) for t in ds["time"].values]
        lat = ds["latitude"].values if "latitude" in ds else ds["lat"].values
        lon = ds["longitude"].values if "longitude" in ds else ds["lon"].values
        arrays = {k: np.asarray(ds[k].values, float) for k in ds.data_vars}
        attrs = dict(ds.attrs)
        ds.close()
    except ImportError:
        from scipy.io import netcdf_file
        f = netcdf_file(path, "r", mmap=False)
        times = [dt.datetime.fromtimestamp(float(s), UTC) for s in f.variables["time"][:]]
        lat, lon = np.array(f.variables["latitude"][:]), np.array(f.variables["longitude"][:])
        arrays = {k: np.array(v[:], float) for k, v in f.variables.items() if k not in ("time", "latitude", "longitude")}
        attrs = {k: (v.decode() if isinstance(v, bytes) else v) for k, v in f._attributes.items()}
        f.close()
    for k in list(arrays):
        arr = arrays[k][:, 0] if arrays[k].ndim == 4 else arrays[k]
        arrays[k] = np.where(np.abs(arr) > 1e20, np.nan, arr)
    return dict(times=times, lat=np.asarray(lat, float), lon=np.asarray(lon, float), arrays=arrays, attrs=attrs)


# --------------------------------------------------------------------------- regridding
def fill_nearest(grid):
    """Fill NaN cells from the nearest valid cell; returns (filled, filled_mask)."""
    from scipy import ndimage as ndi
    bad = ~np.isfinite(grid)
    if not bad.any() or bad.all():
        return grid, np.zeros_like(bad)
    idx = ndi.distance_transform_edt(bad, return_distances=False, return_indices=True)
    return grid[tuple(idx)], bad


def regrid(values, src_lat, src_lon, dst_lat, dst_lon, fill=True):
    """Bilinear interpolation of values[..., lat, lon] to scattered points. NaN cells are filled from the nearest wet cell and flagged."""
    from scipy.interpolate import RegularGridInterpolator
    src_lat = np.asarray(src_lat, float)
    src_lon = np.asarray(src_lon, float)
    v = np.asarray(values, float)
    if src_lat[0] > src_lat[-1]:
        src_lat, v = src_lat[::-1], v[..., ::-1, :]
    lead = v.shape[:-2]
    v2 = v.reshape((-1,) + v.shape[-2:])
    out = np.full((v2.shape[0], len(dst_lat)), np.nan)
    flag = np.zeros(len(dst_lat), bool)
    pts = np.c_[dst_lat, dst_lon]
    for i in range(v2.shape[0]):
        g = v2[i]
        if fill:
            g, bad = fill_nearest(g)
            if i == 0:
                f0 = RegularGridInterpolator((src_lat, src_lon), bad.astype(float), bounds_error=False, fill_value=0.0)
                flag = f0(pts) > 0
        f = RegularGridInterpolator((src_lat, src_lon), g, bounds_error=False, fill_value=np.nan)
        out[i] = f(pts)
    return out.reshape(lead + (len(dst_lat),)), flag


# --------------------------------------------------------------------------- feeds -> stations
def harmonize_weather(st, wx):
    """wx = data_cache/weather_forecast.json -> hazard arrays on the station lattice (models x hours x stations)."""
    hours = [parse_time(h) for h in wx["hours_utc"]]
    pts = wx["points"]
    lats = sorted({round(p["lat"], 4) for p in pts})
    lons = sorted({round(p["lon"], 4) for p in pts})
    li = {v: i for i, v in enumerate(lats)}
    lj = {v: i for i, v in enumerate(lons)}
    models = wx.get("wave_models") or ["default"]
    T = len(hours)
    out = {}
    for p in pts:                                           # wind components (kn) so that direction is never averaged as an angle
        w = p.get("weather") or {}
        if w.get("wind_kn") and w.get("wind_dir"):
            sp = np.array([np.nan if x is None else x for x in w["wind_kn"]], float)
            dr = np.radians(np.array([np.nan if x is None else x for x in w["wind_dir"]], float))
            w["wu_kn"], w["wv_kn"] = (-sp * np.sin(dr)).tolist(), (-sp * np.cos(dr)).tolist()      # meteorological convention: direction the wind blows FROM
    keys = {"hs": ("marine", "wave_height"), "cur": ("marine", "current_ms"), "wave_period": ("marine", "wave_period"), "wind": ("weather", "wind_kn"),
            "gust": ("weather", "gust_kn"), "wu": ("weather", "wu_kn"), "wv": ("weather", "wv_kn"), "vis": ("weather", "visibility_m"), "wcode": ("weather", "weather_code")}
    for name, (grp, key) in keys.items():
        M = len(models) if grp == "marine" else 1
        grid = np.full((M, T, len(lats), len(lons)), np.nan)
        for p in pts:
            a, b = li[round(p["lat"], 4)], lj[round(p["lon"], 4)]
            blk = p.get(grp, {})
            if grp == "marine":
                for m, mod in enumerate(models):
                    s = blk.get(mod, {}).get(key)
                    if s is not None:
                        grid[m, :, a, b] = np.array([np.nan if x is None else x for x in s], float)[:T]
            else:
                s = blk.get(key)
                if s is not None:
                    grid[0, :, a, b] = np.array([np.nan if x is None else x for x in s], float)[:T]
        if name == "wcode":
            grid = np.where(np.isfinite(grid), grid, np.nan)
        arr, flag = regrid(grid, lats, lons, st.latitude.to_numpy(), st.longitude.to_numpy(), fill=True)
        out[name] = arr if grp == "marine" else arr[0:1]
        out[name + "_filled"] = flag
    # thunderstorm: WMO codes 95, 96, 99 (nearest cell semantics: any neighbouring code counts)
    wc = out["wcode"][0]
    out["ts"] = np.where(np.isfinite(wc), np.isin(np.rint(wc), (95, 96, 99)).astype(float), np.nan)[None]
    out["wave_models"] = models
    out["hours_utc"] = [iso(h) for h in hours]
    return out


def harmonize_ocean(st, nc_path):
    """ocean_forecast.nc -> station arrays (valid_times x stations) for the 14 ocean variables. Missing variables stay NaN."""
    d = read_nc(nc_path)
    res = {"times_utc": [iso(t) for t in d["times"]], "mode": str(d["attrs"].get("data_mode", "NRT"))}
    for v in OCEAN_VARS:
        if v in d["arrays"]:
            arr, _ = regrid(d["arrays"][v], d["lat"], d["lon"], st.latitude.to_numpy(), st.longitude.to_numpy(), fill=True)
            res[v] = arr
        else:
            res[v] = np.full((len(d["times"]), len(st)), np.nan)
    res["retrieved_utc"] = str(d["attrs"].get("retrieved_utc", ""))
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ocean", default=str(CACHE / "ocean_forecast.nc"))
    ap.add_argument("--weather", default=str(CACHE / "weather_forecast.json"))
    args = ap.parse_args(argv)
    st = load_stations()
    meta = {"created_utc": iso(utcnow()), "inputs": {}, "status": "OK", "notes": []}
    arrays = {}
    wxj = jload(args.weather)
    if wxj and os.path.exists(args.weather):
        w = harmonize_weather(st, wxj)
        for k, v in w.items():
            if isinstance(v, np.ndarray):
                arrays["wx_" + k] = v
        meta["weather_hours_utc"] = w["hours_utc"]
        meta["wave_models"] = w["wave_models"]
        meta["inputs"]["weather"] = dict(sha256=sha256(args.weather), retrieved_utc=wxj.get("retrieved_utc"), mode=wxj.get("data_mode", "NRT"))
    else:
        meta["notes"].append("weather_forecast.json missing: hazard inputs unavailable")
        meta["status"] = "DEGRADED"
    if os.path.exists(args.ocean):
        o = harmonize_ocean(st, args.ocean)
        for v in OCEAN_VARS:
            arrays["oc_" + v] = o[v]
        meta["ocean_times_utc"] = o["times_utc"]
        meta["inputs"]["ocean"] = dict(sha256=sha256(args.ocean), retrieved_utc=o["retrieved_utc"], mode=o["mode"])
    else:
        meta["notes"].append("ocean_forecast.nc missing: Filter 1 unavailable")
        meta["status"] = "DEGRADED"
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(CACHE / "harmonized.npz", **arrays)
    jdump(CACHE / "harmonized_meta.json", meta, indent=1)
    log(f"harmonized {len(arrays)} arrays; status {meta['status']}")
    return 0 if arrays else 1


if __name__ == "__main__":
    sys.exit(main())
