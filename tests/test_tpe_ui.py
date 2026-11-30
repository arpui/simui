"""MB10A-B (neudet, 29-11): la font `tpe_lliure`, `domini.tpe` / `domini.col_locacio` / `domini.referencia_10a` i la petjada del tPE.

Test bessó: la plantilla és el `mb10a_02` de neudet (4000 posicions de tPE amb `seleccio: {mostres}`); el formulari l'accepta sense
errors, el recompte per etapa el dona `recompte_etapa` (⛔ explícit si falta `tpe`/`col_locacio` al context) i la petjada dibuixada és
la de `modular._empremta`. Les referències `fitxer:línia` són les reals de neudet.
"""
from __future__ import annotations

import copy
import importlib
from pathlib import Path

import pytest
import yaml

from simui import campanya_check as CK
from simui import campanya_form as CF
from simui import campanya_geometria as GEO
from simphy.mcgen import design as DES

INDEX = (Path(__file__).resolve().parents[1] / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")


def _mb10a_02() -> Path:
    try:
        root = DES.neudet_root()
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    p = Path(root) / "disseny" / "campanyes" / "mb10a_02" / "campanya.yaml"
    if not p.is_file():
        pytest.skip(f"{p} no existeix: neudet encara no té mb10a_02")
    return p


def _linia(fitxer: str, n: int) -> str:
    p = next((DES.neudet_root() / "src").rglob(fitxer), None)
    if p is None:
        pytest.skip(f"neudet no té {fitxer}")
    return p.read_text().splitlines()[n - 1]


def test_les_referencies_tpe_son_les_reals_de_neudet():
    assert "demana `domini.tpe` i `domini.col_locacio`" in _linia("generadors.py", CF.TPE_CTX_LINIA)
    assert "cal `seleccio: {mostres: N}`" in _linia("generadors.py", CF.TPE_MOSTRES_LINIA)
    assert "seleccio.llavor %s" in _linia("generadors.py", CF.TPE_LLAVOR_LINIA)
    assert "un sol `tipus` a la tongada" in _linia("generadors.py", CF.TPE_TIPUS_LINIA)
    assert "només eix z" in _linia("generadors.py", CF.TPE_EIX_LINIA)
    assert 'font == "tpe_lliure"' in _linia("fitxa.py", CF.TPE_FITXA_LINIA)


def test_la_font_tpe_lliure_es_de_neudet_i_el_formulari_la_coneix():
    _mb10a_02()
    gen = importlib.import_module("neudet.disseny.generadors")
    assert "tpe_lliure" in gen.FONTS and "tpe_lliure" in CF.FONTS_TEXT
    assert CF.schema()["tongades"]["tpe_ctx"].endswith(f":{CF.TPE_CTX_LINIA}")


def test_mb10a_02_obre_sense_errors_i_conserva_les_claus_noves():
    p = _mb10a_02()
    form = CF.de_fitxer(p, marca=True)
    assert CF._errors(form) == []
    out = yaml.safe_load(CF.to_yaml_i_avisos(form, original=p)[0])
    orig = yaml.safe_load(p.read_text(encoding="utf-8"))
    for k in ("tpe", "col_locacio", "referencia_10a"):
        assert out["domini"][k] == orig["domini"][k]
    assert out["etapes"]["S1"]["tongades"] == orig["etapes"]["S1"]["tongades"]


def test_divergencia_n_tubs_no_es_exigeix_amb_col_locacio():
    """neudet no llegeix `restriccions.n_tubs` a `tpe_lliure` (el nombre de tPE surt de `col_locacio`): la UI no el demana."""
    p = _mb10a_02()
    form = CF.de_fitxer(p, marca=True)
    assert "n_tubs" not in (form["domini"].get("restriccions") or {})
    assert not any("n_tubs" in e for e in CF._errors(form))
    sense = copy.deepcopy(form)
    sense["domini"].pop("col_locacio")
    assert any("domini.col_locacio" in e or "col_locacio" in e for e in CF._errors(sense))


@pytest.mark.parametrize("retoc, tros", [
    (lambda t: t.pop("seleccio", None) or t.update(seleccio={}), "{mostres: N}"),
    (lambda t: t.update(seleccio={"mostres": 10, "llavor": 123456789}), "seleccio.llavor"),
    (lambda t: t.update(eix="x"), "només z"),
    (lambda t: t.update(inventari=[1]), "no admet inventari"),
])
def test_cada_regla_de_tpe_lliure_porta_el_missatge_i_la_linia_de_neudet(retoc, tros):
    p = _mb10a_02()
    form = CF.de_fitxer(p, marca=True)
    retoc(form["etapes"]["S1"]["tongades"][0])
    errs = [e for e in CF._errors(form) if tros in e]
    assert errs, CF._errors(form)
    if tros != "no admet inventari":
        assert "generadors.py:" in errs[0] or "fitxa.py:" in errs[0]


def test_el_recompte_per_etapa_de_mb10a_02_es_el_de_neudet_i_sense_tpe_es_un_error_explicit():
    p = _mb10a_02()
    text = p.read_text(encoding="utf-8")
    r = CK.compta(text)
    assert r["n"] == sum(t["recompte"] for t in r["tongades"]) == 200   # neudet `05e3e9fa` (30-11): S1 de 200 candidats
    sense = yaml.safe_load(text)
    sense["domini"].pop("tpe")
    sense["domini"].pop("col_locacio")
    with pytest.raises(ValueError) as e:
        CK.compta(yaml.safe_dump(sense, allow_unicode=True, sort_keys=False))
    assert "tpe" in str(e.value)


def test_la_petjada_del_tpe_es_la_d_empremta_de_neudet(tmp_path):
    p = _mb10a_02()
    from neudet.disseny.campanya import Campanya
    from neudet.disseny import modular as M
    C = Campanya(p.parent)
    valids, _ = C.candidats("S1")
    c = valids[0][0]
    g = GEO.geometria_de_candidat(c, C.tpe)
    assert len(g["tpe"]) == len(c.params["tpe"]) >= 1
    assert g["barres"] == []                                     # UNIF-XARXA: les barres dels tPE ara són dins `cossos`
    tpe_barres = [x for x in g["cossos"] if x["nom"].startswith("tpe_barra_")]
    assert len(tpe_barres) == 2 * len(g["tpe"])                  # 2 barres per tPE
    assert len(g["cossos"]) == 5 + 2 * len(g["tpe"])             # 5 cossos del domini + 2 barres per tPE
    for q, f in zip(c.params["tpe"], g["tpe"]):
        w, h = M._empremta(C.tpe, q["rot"])
        assert (f["w"], f["h"]) == (w, h) and f["centre"] == [q["centre"][0], q["centre"][1]] and f["rot"] == q["rot"]
        assert sorted((f["w"], f["h"])) == [7.0, 10.0]             # 10×7 (rot 0) o 7×10 (rot 90)
    with pytest.raises(ValueError, match="domini.tpe"):
        GEO.geometria_de_candidat(c, None)


def test_el_js_dibuixa_la_petjada_del_tpe_i_no_en_inventa_l_extensio_en_z():
    assert 'data-g10="tpe"' in INDEX and "G.tpe" in INDEX and "g.tpe" in INDEX
    assert "data-g10-leg=\"tpe\"" in INDEX
    assert "tpe_lliure" in INDEX


def test_el_js_dibuixa_les_barres_del_bloc_a_la_planta_al_lateral_i_al_3d():
    """Barres de la campanya A (`domini.bloc.barres`, fixes al bloc): una marca per posició a les tres vistes."""
    assert 'data-g10="barra"' in INDEX                   # planta (cercle) i lateral (rect)
    assert "esc.g10.barres.forEach((c, i) => { tag = 'barra:' + i;" in INDEX
    assert 'data-g10-3d="${f.t}"' in INDEX               # 3D: cada polígon del cilindre duu `barra:<i>`


def test_tpe_lliure_no_es_converteix_a_recursos_ni_s_obre_en_nomes_lectura():
    """Trobat al navegador amb mb10a_02: `a_inventari` el prenia per «format antic» («fa servir mostres») i el deixava en només lectura."""
    p = _mb10a_02()
    form = CF.a_inventari(CF.de_fitxer(p, marca=True))
    c = form.get(CF.CONVERSIO) or {}
    assert not c.get("nomes_lectura") and not c.get("convertida"), c
    assert "inventari" not in form["etapes"]["S1"]["tongades"][0]
