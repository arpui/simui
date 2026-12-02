"""Anells editables (coordinador amb Albert, 2-12): a mb10a_B01 `r` i `phi` dels anells (llista) es veien però no s'editaven.
r, n i φ són un valor, una llista o un rang {de, a, pas} (com els punts); simetria, gir i espai_parella_cm ja eren editables.
Test bessó: el yaml real de neudet (B01) s'obre, es canvia cada camp de cada manera i el formulari segueix validant i s'escriu igual."""
from __future__ import annotations

import copy
import re
from pathlib import Path

import pytest
import yaml

from simui import campanya_form as CF
from simphy.mcgen import design as DES

INDEX = (Path(__file__).resolve().parents[1] / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")


def _form():
    try:
        root = DES.neudet_root()
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    p = Path(root) / "disseny" / "campanyes" / "mb10a_B01" / "campanya.yaml"
    if not p.is_file():
        pytest.skip(f"{p} no existeix")
    return CF.de_fitxer(p, marca=True)


def _anells(f):
    return f["etapes"]["S1"]["tongades"][0]["posicions"]["anells"]


def test_b01_te_r_i_phi_en_llista_i_el_front_els_edita_amb_el_mateix_editor_que_els_punts():
    a = _anells(_form())[0]
    assert isinstance(a["r"], list) and isinstance(a["phi"], list) and a["simetria"] == "xy"
    cos = INDEX[INDEX.index("function cAnellsHtml"):INDEX.index("// ── Recursos i assignació")]
    assert "cCoordHtml(`${ap}.${k}`, a[k]" in cos                                   # r i n: valor | llista | rang
    assert "cCoordHtml(`${ap}.phi`, a.phi" in cos
    assert "llista o rang: a neudet" not in cos and "rang: es canvia a neudet" not in INDEX   # cap camp de l'anell (ni r/θ de la malla ni Cd) és només lectura


@pytest.mark.parametrize("camp,valor", [
    ("r", 19.0), ("r", [18.0, 19.0]), ("r", {"de": 16.65, "a": 20.65, "pas": 2}),
    ("phi", 25.8), ("phi", [20.0, 30.0]), ("phi", {"de": 20, "a": 30, "pas": 5}),
    ("simetria", "x"), ("gir", 90), ("gir", [0, 90]), ("espai_parella_cm", 5), ("espai_parella_cm", {"de": 0, "a": 15}),
])
def test_cada_camp_de_l_anell_canvia_valida_i_s_escriu(camp, valor):
    f = _form()
    base = CF._errors(f)
    a = _anells(f)[0]
    a[camp] = copy.deepcopy(valor)
    nous = [e for e in CF._errors(f) if e not in base]
    assert not nous, nous
    out = yaml.safe_load(CF.to_yaml(f))["etapes"]["S1"]["tongades"][0]["posicions"]["anells"][0]
    assert out[camp] == valor


def test_un_rang_dolent_de_r_es_un_error_i_no_es_descarta_en_silenci():
    f = _form()
    _anells(f)[0]["r"] = {"de": 20, "a": 10, "pas": 1}
    assert any(".anells.0.r" in e for e in CF._errors(f))


def test_b01_real_no_es_congela_amb_simetria_sense_n():
    """Coordinador 2-12: B01 (anells amb `simetria`, sense `n`, `exhaustiu`) s'obre editable: cap «només lectura», cap inventari inventat."""
    from simui import campanya_form as CF
    from tests.test_unificar_peces_ui import _b01
    form = CF.de_fitxer(_b01(), marca=True)
    assert not (form.get(CF.CONVERSIO) or {}).get("nomes_lectura")
    assert "inventari" not in form["etapes"]["S1"]["tongades"][0]
