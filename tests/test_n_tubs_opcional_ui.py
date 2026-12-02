"""n_tubs opcional (coordinador, 1-12): obrir els gràfics de B01/B01b donava «domini.restriccions.n_tubs: un enter ≥ 1».

Causa: no era el front (un camp opcional buit s'omet: `cParse` → `undefined` → `delete`), sinó el validador, més estricte que neudet.
neudet només llegeix `domini.restriccions.n_tubs` per a una malla sense `k` ni `inventari` (`generadors.py:_k`) i per al `generador` antic.
Test bessó: les campanyes B01 i B01b de neudet (anells, sense `n_tubs`) validen i no s'hi introdueix cap `null`/`""`.
"""
from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

from simui import campanya_form as CF
from simphy.mcgen import design as DES

INDEX = (Path(__file__).resolve().parents[1] / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")


def _camp(nom: str) -> Path:
    try:
        root = DES.neudet_root()
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    p = Path(root) / "disseny" / "campanyes" / nom / "campanya.yaml"
    if not p.is_file():
        pytest.skip(f"{p} no existeix")
    return p


def _sense_buits(o, cami=""):
    """Cap `None` ni `""` enlloc del yaml que la UI escriu (un camp opcional buit s'omet)."""
    if isinstance(o, dict):
        for k, v in o.items():
            yield from _sense_buits(v, f"{cami}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from _sense_buits(v, f"{cami}.{i}")
    elif o is None or o == "":
        yield cami


@pytest.mark.parametrize("nom", ["mb10a_B01", "mb10a_B01b"])
def test_besso_b01_sense_n_tubs_valida_i_no_escriu_buits(nom):
    p = _camp(nom)
    orig = yaml.safe_load(p.read_text(encoding="utf-8"))
    nt = orig["domini"]["restriccions"].get("n_tubs")                      # neudet 421cb988: B01 el porta (16), B01b no
    form = CF.de_fitxer(p, marca=True)
    assert form["domini"]["restriccions"].get("n_tubs") == nt              # el formulari ni l'inventa ni l'esborra
    assert CF._errors(form) == []
    out = yaml.safe_load(CF.to_yaml(form))                                 # és el que fa `campanya_escenari` (gràfics)
    assert out["domini"]["restriccions"].get("n_tubs") == nt
    nous = set(_sense_buits(out)) - set(_sense_buits(orig))
    assert not nous, nous


def _form_malla(**pos):
    p = {"font": "malla", "forma": "quadrada", "z": 0, "x": [1], "y": [2]}
    p.update(pos)
    return {"id": "c05_prova", "domini": {
        "bloc": {"material": "PE", "mides_cm": [30, 30, 80], "forat_cm": 0},
        "font": {"tipus": "iso", "pos_cm": [0, 0, 0]}, "energies_MeV": [0.001, 1.0],
        "tipus_tub": ["lnd_252285"], "restriccions": {}},
        "etapes": {"S1": {"tongades": [{"nom": "t", "posicions": p, "tipus": ["lnd_252285"], "cd": {"fraction": 0}, "eix": "z",
                                        "seleccio": "exhaustiu"}]}}}


def test_una_malla_sense_k_ni_inventari_si_que_exigeix_n_tubs():
    """La divergència amb neudet queda fixada: `_k` peta («malla sense k») si no hi ha ni `k` ni `n_tubs`."""
    assert any("n_tubs" in e for e in CF._errors(_form_malla()))


def test_amb_k_o_amb_n_tubs_la_malla_passa_i_un_n_tubs_present_ha_de_ser_valid():
    assert not any("n_tubs" in e for e in CF._errors(_form_malla(k=1)))
    f = _form_malla()
    f["domini"]["restriccions"]["n_tubs"] = 1
    assert not any("n_tubs" in e for e in CF._errors(f))
    for dolent in (0, "", True, 1.5):
        g = copy.deepcopy(f)
        g["domini"]["restriccions"]["n_tubs"] = dolent
        assert any("n_tubs" in e for e in CF._errors(g)), dolent          # present però invàlid: mai com a "" ni 0


def test_el_front_omet_els_camps_opcionals_buits():
    """`cParse`: num / ostr / llista_num / tots_llista buits → `undefined`, i el setter fa `delete` (mai `""` ni `null`)."""
    ini = INDEX.index("function cParse")
    cos = INDEX[ini:INDEX.index("\n}\n", ini)]
    for t in ("num", "ostr", "llista_num", "tots_llista"):
        assert f"case '{t}': return v === '' ? undefined" in cos, t
    assert "else delete o[last]" in INDEX


def test_pista_a_neudet_es_la_real():
    try:
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    assert CF._troba("generadors.py", CF.N_TUBS_PISTA, 'ctx.get("n_tubs")')


@pytest.mark.parametrize("nom", ["mb10a_B01", "mb10a_B01b"])
def test_anells_amb_mostres_no_es_congela_ni_es_converteix(nom):
    """Coordinador 2-12: una tongada d'anells amb `seleccio: {mostres}` (B01 PECA-TUB) és legítima: `a_inventari` no la converteix ni
    la declara «només lectura»; el formulari és editable i el yaml surt amb la mateixa selecció."""
    p = _camp(nom)
    form = CF.de_fitxer(p, marca=True)
    cv = form.get(CF.CONVERSIO) or {}
    assert not cv.get("nomes_lectura"), cv
    ts = [t for e in form["etapes"].values() for t in e["tongades"]
          if "mostres" in (t.get("seleccio") or {}) and t["posicions"]["font"] == "anells"]
    if not ts:                                   # B01b: les seves tongades són `font: peces` (domini.peces, només lectura des d'UNIFICAR-PECES)
        assert nom == "mb10a_B01b"
        return
    t = ts[0]
    assert "inventari" not in t
    assert yaml.safe_load(CF.to_yaml(form))["etapes"]["S1"]["tongades"][0]["seleccio"] == t["seleccio"]


def test_anells_amb_mostres_en_un_yaml_propi_i_l_exhaustiu_segueix_convertint():
    f = _form_malla()
    t = f["etapes"]["S1"]["tongades"][0]
    t["posicions"] = {"font": "anells", "anells": [{"r": 10, "n": 2, "phi": 0}]}
    t["seleccio"] = {"mostres": 50, "llavor": 1}
    out = CF.a_inventari(f)
    assert not (out.get(CF.CONVERSIO) or {}).get("nomes_lectura") and "inventari" not in out["etapes"]["S1"]["tongades"][0]
    t["seleccio"] = "exhaustiu"                                           # sense mostreig, la conversió d'abans continua igual
    out = CF.a_inventari(f)
    assert "inventari" in out["etapes"]["S1"]["tongades"][0]
