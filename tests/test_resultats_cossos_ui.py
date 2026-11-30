"""test_resultats_cossos_ui.py — resultats de mb10a_01/02 amb cossos (coordinador 2026-11-30).

Què es fixa
-----------
- `_parella_de_tubs`: el forat i el costat de cada tub es DERIVEN de les posicions de neudet només quan no hi ha
  ambigüitat (parells al mateix (x, y), z oposades); si no, o si neudet ja escriu `forat`, no es posa res (mai s'inventa).
- `_eixos`/`metriques` del cicle nou (`objectius.finalitat`) són els de `objectius.normalitza` de neudet; el cicle llegat
  (`objectius.pareto`) no canvia.
- Els yaml reals de mb10a_01/02 donen un pla de Pareto ε_av_5 contra F_5 (a la B, les informatives hi són a les mètriques).
- La UI: la vista de campanya carrega l'esquema (columna `buit_parella`), el buit es llegeix també d'un paràmetre
  escalar de primer nivell, la fitxa acota l'espai entre tubs de la parella, els paràmetres no pinten «[object Object]»,
  `rTaula` identifica el forat i el costat, i `nzFull` troba el candidat també dins `motors[]`.
Sense neudet, els tests amb dades reals es salten.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import campanya_vista as CV  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")


def _tub(x, y, z):
    return {"x": x, "y": y, "z": z}


# ── forat i costat derivats ─────────────────────────────────────────────────────────

def test_parella_de_tubs_deriva_forat_i_costat():
    tubs = [_tub(0.0, 10.22, 18.5), _tub(0.0, 10.22, -18.5), _tub(0.0, -10.22, 18.5), _tub(0.0, -10.22, -18.5)]
    r = CV._parella_de_tubs(tubs)
    assert [p["parella"] for p in r] == [1, 1, 2, 2]
    assert [p["costat"] for p in r] == ["+z", "−z", "+z", "−z"]


def test_parella_de_tubs_tolera_el_soroll_de_coma_flotant_a_x():
    """x = 3.67e-16 i −1.1e-15 són el mateix 0 (a 1e-4 cm): el mateix forat."""
    r = CV._parella_de_tubs([_tub(3.67e-16, 5.0, 9.0), _tub(-1.1e-15, 5.0, -9.0)])
    assert [p["parella"] for p in r] == [1, 1]


@pytest.mark.parametrize("tubs", [
    [_tub(0.0, 1.0, 5.0)],                                                    # un sol tub
    [_tub(0.0, 1.0, 5.0), _tub(0.0, 1.0, -5.0), _tub(0.0, 1.0, 6.0)],         # tres al mateix (x, y)
    [_tub(0.0, 1.0, 5.0), _tub(0.0, 1.0, -4.0)],                              # z no oposades
    [_tub(0.0, 1.0, 0.0), _tub(0.0, 1.0, 0.0)],                               # z = 0: no hi ha costat
    [_tub(0.0, 1.0, 5.0), _tub(0.0, 1.0, -5.0), _tub(2.0, 1.0, 5.0)],         # un forat bo i un tub orfe
])
def test_parella_de_tubs_ambigua_no_posa_res_a_cap_tub(tubs):
    assert CV._parella_de_tubs(tubs) == [{} for _ in tubs]


def test_parella_de_tubs_si_neudet_escriu_forat_no_es_deriva_res():
    tubs = [dict(_tub(0.0, 1.0, 5.0), forat=3), _tub(0.0, 1.0, -5.0)]
    assert CV._parella_de_tubs(tubs) == [{}, {}]
    assert CV._parella_de_tubs([]) == []


# ── eixos i mètriques del cicle nou (de neudet) i del llegat (tal qual) ────────────────

def test_eixos_cicle_llegat_no_canvia():
    y = {"objectius": {"pareto": [["eps_av_5", "max"], ["F_5", "max"]]}}
    eix, motiu = CV._eixos(y, ["eps_av_5", "F_5"])
    assert [e["metrica"] for e in eix] == ["eps_av_5", "F_5"] and motiu is None


def _yaml_real(camp):
    yaml = pytest.importorskip("yaml")
    try:
        from simphy.mcgen import design as DES
        p = DES.neudet_root() / "disseny" / "campanyes" / camp / "campanya.yaml"
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"neudet no és present: {e}")
    if not p.is_file():
        pytest.skip(f"{p} no existeix: neudet ha mogut la campanya")
    return yaml.safe_load(p.read_text(encoding="utf-8"))


@pytest.mark.parametrize("camp", ["mb10a_01", "mb10a_02"])
def test_eixos_de_les_campanyes_reals_son_els_de_normalitza(camp):
    """Pareto = primer i últim objectiu de neudet (ε_av_5 contra F_5); un error de neudet no es mostra com a «sense pareto»."""
    y = _yaml_real(camp)
    nou = CV._objectiu_de_neudet(y)
    assert nou is not None, "el yaml real té objectius.finalitat"
    objs, mets = nou
    eix, motiu = CV._eixos(y, [])
    assert [e["metrica"] for e in eix] == [objs[0][0], objs[-1][0]]
    assert {objs[0][0], objs[-1][0]} <= set(mets)
    assert (eix[0]["metrica"], eix[1]["metrica"]) == ("eps_av_5", "F_5")


def test_mb10a_02_porta_les_informatives_a_les_metriques():
    y = _yaml_real("mb10a_02")
    _, mets = CV._objectiu_de_neudet(y)
    assert {"eps_av_10", "F_8", "F_10"} <= set(mets)


# ── la UI (index.html) ────────────────────────────────────────────────────────────────

def test_kCarrega_carrega_l_esquema_perque_hi_surti_buit_parella():
    assert "if(!CP.schema) CP.schema = await api('/api/campanya/schema');" in INDEX


def test_buit_parella_es_llegeix_tambe_d_un_parametre_de_primer_nivell():
    assert "const kBuitDeclarat = " in INDEX or "function kBuitDeclarat" in INDEX
    assert "kBuitDeclarat(e.nom, e.hash)" in INDEX            # rLateralZ
    assert "kBuitDeclarat(NZ.dis && NZ.dis.nom, NZ.dis && NZ.dis.hash)" in INDEX   # fitxa


def test_la_fitxa_acota_l_espai_entre_tubs_de_la_parella():
    assert "data-cota-buit" in INDEX
    assert "espai ${" in INDEX or "`espai " in INDEX or "espai '" in INDEX


def test_els_parametres_no_pinten_object_object():
    """Les llistes de diccionaris (`orbites`, `tpe`) es formategen `{k=v …}`; els parells, `(x, y)`."""
    assert "const pl = " in INDEX or "function pl(" in INDEX
    assert "'{' + pl(y) + '}'" in INDEX and "'(' + x.map(pl).join(', ') + ')'" in INDEX


def test_rTaula_identifica_forat_i_costat():
    assert "data-parella" in INDEX and "data-costat" in INDEX
    assert "t.parella !== undefined" in INDEX


def test_nzFull_busca_el_candidat_tambe_dins_els_motors():
    i = INDEX.index("nzFull")
    assert ".motors" in INDEX[i:i + 6000]
