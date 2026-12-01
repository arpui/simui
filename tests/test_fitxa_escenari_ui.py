"""test_fitxa_escenari_ui.py — FITXA-ESCENARI (coordinador amb Albert, 1-12): la fitxa d'un candidat de resultats no dibuixa amb codi propi
(anells, params.tpe, params.c1 òrbites): demana a neudet l'`escenari_expandit` del candidat i el pinta amb el MATEIX component del formulari
(`escResHtml` + `escDibuixa`: planta, alçat, perfil, 3D i llesques derivades dels cossos de neudet).
Test bessó: es genera amb el codi de neudet (mb10a_03p, que té domini.peces), no amb dades inventades.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import campanya_check as CC  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")
_CAMP = Path.home() / "projects" / "neudet" / "disseny" / "campanyes"


def test_la_fitxa_no_te_dibuix_propi_i_fa_servir_el_component_del_formulari():
    for mort in ("cpPosicions", "cpPlana", "cpC1Llesques", "cpNum", 'id="d-pos"'):
        assert mort not in INDEX, mort
    assert "escDibuixa(w, r, 'fx')" in INDEX and "escResHtml(r, r.font || '', true)" in INDEX
    assert "/api/campanya/candidat_escenari?id=" in INDEX and "dEscenari(c);" in INDEX
    assert "if(dEsCandidat()) return;" in INDEX                                   # el visor propi no dibuixa la fitxa d'un candidat
    esc = INDEX[INDEX.index("function escPinta"):INDEX.index("function escLlesques")]
    assert "escDibuixa(w, r, 'esc')" in esc                                       # i el formulari fa servir el mateix


def test_l_endpoint_i_l_api_estan_connectats():
    assert "/api/campanya/candidat_escenari" in (ROOT / "src/simui/server.py").read_text(encoding="utf-8")
    assert "CC.escenari_de_candidat(" in (ROOT / "src/simui/api.py").read_text(encoding="utf-8")


def _cap(r):
    return r["cossos"], r["geometria"]["tpe"]


@pytest.mark.parametrize("camp,cand", [("mb10a_03p", "p8P_00225"), ("mb10a_02", "82c35ab39742"), ("mb10a_01", "3b3e28308a0e")])
def test_besso_escenari_de_candidat_amb_peces(camp, cand):
    d = _CAMP / camp
    if not (d / "campanya.yaml").is_file():
        pytest.skip(f"{d} no existeix")
    r = CC.escenari_de_candidat(d, cand)
    assert r["hash"].startswith(cand) or r["nom"] == cand or cand in (r["nom"], r["hash"])
    g = r["geometria"]
    assert g["cossos"] and "candidat_obj" not in r and r["font"] and r["etapa"]
    assert bool(g["tpe"]) == (camp != "mb10a_01")                                  # A (anells) no té petjades tPE; B i C sí


@pytest.mark.parametrize("camp,cand,n,origen", [("mb10a_03p", "p8P_00225", 8, "peces"), ("mb10a_02", "tpe2P_0001", 2, "tpe_lliure"), ("mb10a_01", "3b3e28308a0e", 0, None)])
def test_besso_peces_dibuix_de_neudet_arriben_a_la_geometria(camp, cand, n, origen):
    """neudet c433934f: `peces_dibuix` (centre, eix, mides girades) és la font de les petjades i de l'extensió en z; la UI no la calcula."""
    d = _CAMP / camp
    if not (d / "campanya.yaml").is_file():
        pytest.skip(f"{d} no existeix")
    r = CC.escenari_de_candidat(d, cand)
    if "peces_dibuix" not in r:
        pytest.skip("aquest neudet no té peces_dibuix")
    pd = r["peces_dibuix"]
    assert len(pd) == n and r["geometria"]["peces_dibuix"] == pd
    assert {q["origen"] for q in pd} <= {origen}
    for q in pd:
        assert q["eix"] == "z" and len(q["centre"]) == 3 and len(q["mides"]) == 3
    if origen == "tpe_lliure":
        assert all(q["llarg_de"] == "alçada del bloc" for q in pd)             # la llargada és l'alçada del bloc, no una peça pròpia


def test_la_ui_dibuixa_les_peces_de_neudet_amb_llargada():
    g = INDEX[INDEX.index("function g10Escena"):INDEX.index("function g10Vista")]
    assert "peces_dibuix" in g and "llargDe" in g
    assert "G10_TPE" in INDEX[INDEX.index("function v3dSvg"):INDEX.index("function v3dSvg") + 6000]


def test_candidat_inexistent_diu_on_buscar_ho():
    d = _CAMP / "mb10a_03p"
    if not (d / "campanya.yaml").is_file():
        pytest.skip("mb10a_03p no existeix")
    with pytest.raises(ValueError, match="cap etapa"):
        CC.escenari_de_candidat(d, "no_existeix_zzz")


def _llesques(geo):
    blk = INDEX[INDEX.index("function escLlesques"):INDEX.index("\n}\n", INDEX.index("function escLlesques")) + 3]
    js = ("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));" + blk
          + "console.log(JSON.stringify(escLlesques(" + json.dumps(geo) + ")));")
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-600:]
    return json.loads(p.stdout)


GEO = {"bloc": {"material": "PE", "mides_cm": [30, 30, 40]},
       "tpe": [{"centre": [0, 0], "rot": 0, "w": 6, "h": 6}, {"centre": [10, 0], "rot": 0, "w": 6, "h": 6}],
       "cossos": [{"nom": "malla_t00_k0_1", "material": "Air", "forma": "caixa", "pos_cm": [0, 0, 5], "mides_cm": [5, 5, 10]},
                  {"nom": "malla_t00_k1_2", "material": "Air", "forma": "caixa", "pos_cm": [0, 0, 12], "mides_cm": [5, 5, 4]},
                  {"nom": "cosX", "material": "Air", "forma": "caixa", "pos_cm": [-20, 0, 0], "mides_cm": [2, 2, 2]}]}


@node
def test_les_llesques_surten_dels_cossos_d_aire_dins_de_cada_peta_i_no_de_params():
    h = _llesques(GEO)
    assert "data-esc-llesques" in h and h.count('data-llesca="peça"') == 2
    assert h.count('data-llesca="buit"') == 1 and 'data-col="1"' in h                          # només el tPE 1 té forat: z 0..10 i 10..14 són contigus → un de sol
    assert "tPE 1: buit z ∈ [0, 14]" in h and "tPE 2: tota peça" in h
    assert "cosX" not in h                                                                      # un cos fora de les petjades no és cap llesca


@node
def test_sense_petjades_no_hi_ha_vista_de_llesques_i_sense_aire_tot_es_peca():
    assert _llesques({**GEO, "tpe": []}) == ""
    h = _llesques({**GEO, "cossos": []})                                    # el control «tot peça»: les petjades hi són, cap forat d'aire
    assert "tPE 1: tota peça" in h and "tPE 2: tota peça" in h and 'data-llesca="buit"' not in h
