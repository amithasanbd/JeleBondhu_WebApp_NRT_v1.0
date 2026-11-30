"""OPTIONAL offline check (not run by the workflows; needs xarray): the CMEMS download logic with a fake `copernicusmarine` module (no network, no credentials).
It checks the three things that broke a live run on paper: (1) every variable comes from a dataset that really holds it,
(2) 00:00 and 12:00 daily stamps land on the same calendar day, (3) the 2D dataset is never asked for a depth axis."""
import datetime as dt
import json
import sys
import types
from pathlib import Path

import numpy as np
import xarray as xr

ROOT = Path(__file__).resolve().parents[1]   # run with: python -m pytest -q dev_checks
REG = json.load(open(ROOT / "config" / "source_registry.json", encoding="utf8"))["cmems"]
NOW = dt.datetime(2026, 11, 30, 6, 0, tzinfo=dt.timezone.utc)
CONTENT = {   # what each dataset really contains (Copernicus Marine product user manuals 001-024 and 001-028)
    "cmems_mod_glo_phy-thetao_anfc_0.083deg_P1D-m": ("thetao",), "cmems_mod_glo_phy-so_anfc_0.083deg_P1D-m": ("so",),
    "cmems_mod_glo_phy-cur_anfc_0.083deg_P1D-m": ("uo", "vo"), "cmems_mod_glo_phy_anfc_0.083deg_P1D-m": ("zos", "mlotst"),
    "cmems_mod_glo_bgc-bio_anfc_0.25deg_P1D-m": ("nppv", "o2"), "cmems_mod_glo_bgc-pft_anfc_0.25deg_P1D-m": ("chl",),
    "cmems_mod_glo_bgc-nut_anfc_0.25deg_P1D-m": ("no3", "po4", "si"), "cmems_mod_glo_bgc-car_anfc_0.25deg_P1D-m": ("ph",),
    "cmems_mod_glo_bgc-optics_anfc_0.25deg_P1D-m": ("kd",)}
CALLS = []


def fake_open_dataset(dataset_id, variables, **kw):
    CALLS.append((dataset_id, kw))
    have = CONTENT[dataset_id]
    fine = "0.083" in dataset_id
    lat = np.linspace(16.5, 23.9, 9 if fine else 4); lon = np.linspace(85.5, 93.6, 11 if fine else 5)
    hour = 0 if fine else 12
    times = np.array([np.datetime64(f"2026-11-{d:02d}T{hour:02d}:00:00") for d in (29, 30)] + [np.datetime64("2026-12-01T%02d:00:00" % hour)])
    data = {}
    for v in variables:
        if v in have:
            shape = (3, 2, len(lat), len(lon)) if dataset_id != "cmems_mod_glo_phy_anfc_0.083deg_P1D-m" else (3, len(lat), len(lon))
            dims = ("time", "depth", "latitude", "longitude") if len(shape) == 4 else ("time", "latitude", "longitude")
            data[v] = (dims, np.full(shape, 1.0, dtype="float32"))
    coords = dict(time=times, latitude=lat, longitude=lon)
    if "depth" in str(data):
        coords["depth"] = [0.5, 1.5]
    ds = xr.Dataset(data, coords=coords)
    return ds


def test_fetch_merges_on_calendar_days(monkeypatch):
    sys.modules["copernicusmarine"] = types.SimpleNamespace(open_dataset=fake_open_dataset)
    monkeypatch.setenv("COPERNICUSMARINE_SERVICE_USERNAME", "x"); monkeypatch.setenv("COPERNICUSMARINE_SERVICE_PASSWORD", "x")
    sys.path.insert(0, str(ROOT))
    from backend.ingest_ocean import fetch_cmems
    from backend.harmonize import OCEAN_VARS
    CALLS.clear()
    out, report = fetch_cmems(REG, NOW, 5)
    assert out is not None and all(r["status"] == "OK" for r in report), report
    assert len(out["times"]) == 3, f"expected 3 daily steps, got {len(out['times'])}: 00:00 and 12:00 stamps were not unified"
    for v in OCEAN_VARS:
        assert v in out["arrays"], f"{v} missing"
        assert not np.isnan(out["arrays"][v]).any(), f"{v} has NaN rows after the merge"
    assert out["arrays"]["sst"].shape[1:] == (9, 11), "the finest grid must be the base grid"
    for ds_id, kw in CALLS:
        if ds_id == "cmems_mod_glo_phy_anfc_0.083deg_P1D-m":
            assert "minimum_depth" not in kw, "the 2D dataset must not be asked for a depth range"
        else:
            assert kw.get("minimum_depth") == 0


def test_a_wrong_variable_marks_the_product_failed_not_the_run(monkeypatch):
    sys.modules["copernicusmarine"] = types.SimpleNamespace(open_dataset=lambda dataset_id, variables, **kw: fake_open_dataset(dataset_id, [v for v in variables if v != "chl"], **kw))
    monkeypatch.setenv("COPERNICUSMARINE_SERVICE_USERNAME", "x"); monkeypatch.setenv("COPERNICUSMARINE_SERVICE_PASSWORD", "x")
    sys.path.insert(0, str(ROOT))
    from backend.ingest_ocean import fetch_cmems
    out, report = fetch_cmems(REG, NOW, 5)
    bad = [r for r in report if r["status"] != "OK"]
    assert [r["id"] for r in bad] == ["bgc_pft"] and "chlorophyll" not in out["arrays"]
