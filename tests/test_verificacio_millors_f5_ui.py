"""REGLA-VERIF (neudet de2289fe, 3-12): `verificacio.millors_F5` (enter) i `verificacio.control` (hash o nom), opcionals.
La UI els conserva i edita; absents, no s'escriuen. Test bessó: un yaml de neudet (B01) amb les claus, tal com les diu `disseny/README.md`."""
from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

from simui import campanya_form as CF
from simphy.mcgen import design as DES

INDEX = (Path(__file__).resolve().parents[1] / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")


def _b01() -> Path:
    try:
        root = DES.neudet_root()
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    p = Path(root) / "disseny/campanyes/mb10a_B01/campanya.yaml"
    if not p.is_file():
        pytest.skip(f"{p} no existeix")
    return p


def _amb_claus(tmp_path, **ver):
    d = yaml.safe_load(_b01().read_text(encoding="utf-8"))
    d.setdefault("verificacio", {}).update(ver)
    q = tmp_path / "campanya.yaml"
    q.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return q


def test_un_yaml_amb_millors_f5_i_control_valida_i_es_conserva(tmp_path):
    q = _amb_claus(tmp_path, millors_F5=5, control="abc123def456")
    form = CF.de_fitxer(q, marca=True)
    assert form["verificacio"]["millors_F5"] == 5 and form["verificacio"]["control"] == "abc123def456"
    assert CF._errors(form) == []
    ver = yaml.safe_load(CF.to_yaml(form))["verificacio"]
    assert ver["millors_F5"] == 5 and ver["control"] == "abc123def456"


def test_absents_no_s_envien():
    form = CF.de_fitxer(_b01(), marca=True)
    ver = yaml.safe_load(CF.to_yaml(form)).get("verificacio") or {}
    assert "millors_F5" not in ver and "control" not in ver


@pytest.mark.parametrize("dolent", [0, -1, 1.5, "5", True, ""])
def test_millors_f5_ha_de_ser_enter_positiu(dolent):
    f = CF.de_fitxer(_b01(), marca=True)
    f.setdefault("verificacio", {})["millors_F5"] = dolent
    assert any("millors_F5" in e for e in CF._errors(f)), dolent


@pytest.mark.parametrize("dolent", [3, "", "  ", True])
def test_control_ha_de_ser_text(dolent):
    f = CF.de_fitxer(_b01(), marca=True)
    f.setdefault("verificacio", {})["control"] = dolent
    assert any("control" in e for e in CF._errors(f)), dolent


def test_schema_i_front_les_ofereixen_editables():
    sv = CF.schema()["verificacio"]
    for k in ("millors_F5", "control"):
        assert sv[k]["llegit"] and sv[k]["fitxer"] == CF.VERIFICA_G4_PY and isinstance(sv[k]["linia"], int)
    assert "verificacio.millors_F5" in INDEX and "verificacio.control" in INDEX


def test_les_ancores_son_les_reals_de_neudet():
    sv = CF.schema()["verificacio"]
    lines = (Path(DES.neudet_root()) / "scripts/disseny/verifica_g4.py").read_text(encoding="utf-8").splitlines()
    assert 'ver.get("millors_F5")' in lines[sv["millors_F5"]["linia"] - 1]
    assert 'ver.get("control")' in lines[sv["control"]["linia"] - 1]
