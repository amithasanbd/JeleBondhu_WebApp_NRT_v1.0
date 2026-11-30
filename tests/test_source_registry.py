"""The CMEMS registry must only name variables that the named dataset really contains (Copernicus Marine product user manuals
PUM 001-024 and 001-028, checked 30 Nov 2026). A wrong dataset/variable pair makes the live ocean download return nothing."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REG = json.load(open(ROOT / "config" / "source_registry.json", encoding="utf8"))["cmems"]
CONTENT = {
    "cmems_mod_glo_phy-thetao_anfc_0.083deg_P1D-m": ("thetao",), "cmems_mod_glo_phy-so_anfc_0.083deg_P1D-m": ("so",),
    "cmems_mod_glo_phy-cur_anfc_0.083deg_P1D-m": ("uo", "vo"), "cmems_mod_glo_phy_anfc_0.083deg_P1D-m": ("zos", "mlotst"),
    "cmems_mod_glo_bgc-bio_anfc_0.25deg_P1D-m": ("nppv", "o2"), "cmems_mod_glo_bgc-pft_anfc_0.25deg_P1D-m": ("chl",),
    "cmems_mod_glo_bgc-nut_anfc_0.25deg_P1D-m": ("no3", "po4", "si"), "cmems_mod_glo_bgc-car_anfc_0.25deg_P1D-m": ("ph",),
    "cmems_mod_glo_bgc-optics_anfc_0.25deg_P1D-m": ("kd",)}


def test_every_registry_variable_is_in_its_dataset():
    for prod in REG["products"]:
        assert prod["dataset_id"] in CONTENT, f"dataset {prod['dataset_id']} is not a checked dataset"
        for var in prod["variables"]:
            assert var in CONTENT[prod["dataset_id"]], f"{var} is not in {prod['dataset_id']}"


def test_every_jelebondhu_ocean_variable_is_covered():
    from backend.harmonize import OCEAN_VARS
    covered = {v for p in REG["products"] for v in p["variables"].values()}
    assert set(OCEAN_VARS) <= covered, f"not downloaded by any product: {sorted(set(OCEAN_VARS) - covered)}"


def test_two_dimensional_dataset_is_not_asked_for_depth():
    two_d = [p for p in REG["products"] if p["dataset_id"] == "cmems_mod_glo_phy_anfc_0.083deg_P1D-m"]
    assert two_d and all(p.get("has_depth") is False for p in two_d)
