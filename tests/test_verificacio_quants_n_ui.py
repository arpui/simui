"""`verificacio.quants` i `verificacio.n_per_energia` (enters ≥ 1), editables al formulari. Opcionals aquí: absents, no s'envien
(neudet `fitxa.py` ja demana `n_per_energia` si hi ha bloc `verificacio`; `verifica_g4.py` en fa `int(n)` i `limita(quants)`)."""
from __future__ import annotations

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


def _amb(tmp_path, **ver):
    d = yaml.safe_load(_b01().read_text(encoding="utf-8"))
    d.setdefault("verificacio", {}).update(ver)
    q = tmp_path / "campanya.yaml"
    q.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return q


def test_yaml_amb_quants_i_n_valida_i_es_conserva(tmp_path):
    form = CF.de_fitxer(_amb(tmp_path, quants=7, n_per_energia=50000), marca=True)
    assert form["verificacio"]["quants"] == 7 and form["verificacio"]["n_per_energia"] == 50000
    assert CF._errors(form) == []
    ver = yaml.safe_load(CF.to_yaml(form))["verificacio"]
    assert ver["quants"] == 7 and ver["n_per_energia"] == 50000


def test_quants_absent_no_s_envia():
    form = CF.de_fitxer(_b01(), marca=True)
    form["verificacio"].pop("quants", None)                      # el front fa `delete` d'un camp opcional buit
    assert CF._errors(form) == []
    assert "quants" not in yaml.safe_load(CF.to_yaml(form))["verificacio"]


@pytest.mark.parametrize("clau", ["quants", "n_per_energia"])
@pytest.mark.parametrize("dolent", [0, -1, 1.5, "5", True, ""])
def test_han_de_ser_enters_positius(clau, dolent):
    f = CF.de_fitxer(_b01(), marca=True)
    f.setdefault("verificacio", {})[clau] = dolent
    assert any(clau in e for e in CF._errors(f)), dolent


def test_el_front_les_edita():
    assert "cNumIn('verificacio.quants'" in INDEX and "cNumIn('verificacio.n_per_energia'" in INDEX


def test_anclatges_a_neudet_son_reals():
    try:
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    s = CF._schema_verificacio()
    assert s["quants"]["llegit"] and s["n_per_energia"]["llegit"]
