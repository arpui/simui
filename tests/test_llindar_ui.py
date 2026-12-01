"""test_llindar_ui.py — UI-LLINDAR (coordinador, 1-12): cada ε porta el llindar d'edep; selector només al bloc de Geant4.

Contracte: neudet `docs/site/detector/llindar_edep.md`; el JSON el fa `resultats_tub.fitxa` + `afegeix_llindars` (bessó: es genera amb el codi de neudet).
Sense llindar declarat (fitxers anteriors a LLINDAR) la pàgina diu «llindar no declarat», mai 0.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from simui import campanya_llindar as LL  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
_NEU = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
_PY = os.environ.get("NEUDET_PYTHON", sys.executable)
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")
neu = pytest.mark.skipif(not (_NEU / "src" / "neudet" / "disseny" / "resultats_tub.py").is_file(), reason="neudet no és present")

_GEN = r'''
import sys, json, numpy as np
from neudet.disseny import resultats_tub as rt
E = [0.001, 1.0]
def c(h, comptes):
    tubs = [dict(i=0, x=3.0, y=0.0, z=0.0, tipus="t"), dict(i=1, x=-3.0, y=4.0, z=0.0, tipus="t")]
    return dict(hash=h, nom="c", ronda="final", n=1000, pareto_rang=0, robusta=1, tubs=tubs, comptes=np.asarray(comptes))
base = rt.fitxa(etapa="S", campanya="c", motor="geant4", energies=E, font={}, candidats=[c("h", [[100, 200], [50, 0]])], llindar_keV=0.0)
alts = {L: rt.fitxa(etapa="S", campanya="c", motor="geant4", energies=E, font={}, candidats=[c("h", [[d, 2 * d], [d, 0]])], llindar_keV=L)
        for L, d in ((150.0, 40), (200.0, 10))}
rt.afegeix_llindars(base, alts, nominal_keV=150.0)
rt.escriu(sys.argv[1], base)
'''


def _fets(tmp: Path, mut=None) -> Path:
    tmp.mkdir(parents=True, exist_ok=True)
    s = tmp / "gen.py"
    s.write_text(_GEN, encoding="utf-8")
    p = subprocess.run([_PY, str(s), str(tmp)], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(_NEU / "src")})
    assert p.returncode == 0, p.stderr[-600:]
    if mut:
        d = json.loads((tmp / "resultats_tub.json").read_text(encoding="utf-8"))
        mut(d)
        (tmp / "resultats_tub.json").write_text(json.dumps(d), encoding="utf-8")
    return tmp


@neu
def test_besso_el_json_de_neudet_es_llegeix_tal_com_es(tmp_path):
    r = LL.de_entrada(_fets(tmp_path), "h")
    assert (r["llindar_keV"], r["llindar_aplicat"], r["llindar_nominal_keV"]) == (0.0, True, 150.0) and "error" not in r
    assert [b["llindar_keV"] for b in r["llindars"]] == [150.0, 200.0]
    assert r["etiqueta"] == "llindar 0 keV" and r["llindars"][0]["etiqueta"] == "llindar 150 keV"
    assert r["nom"] == "ε_capt" and [b["nom"] for b in r["llindars"]] == ["ε_det(150 keV)", "ε_det(200 keV)"]
    assert [b["definicio"] for b in r["llindars"]] == [None, None]           # neudet encara no l'escriu: no s'inventa
    assert LL.de_entrada(tmp_path, "altre")["llindars"] == []


def test_sense_llindar_declarat_no_es_suposa_0(tmp_path):
    (tmp_path / "resultats_tub.json").write_text(json.dumps({"energies_MeV": [1.0], "candidats": {}}), encoding="utf-8")
    r = LL.de_entrada(tmp_path, "h")
    assert r["llindar_keV"] is None and r["etiqueta"] == "llindar no declarat"


@neu
def test_llistes_mal_alineades_i_claus_incoherents_diuen_on_buscar_ho(tmp_path):
    r = LL.de_entrada(_fets(tmp_path / "a", lambda d: d["llindars"]["150"]["candidats"]["h"]["tubs"][0].update(eps=[1.0])), "h")
    assert "energies_MeV" in r["error"] and "150" in r["error"]
    r = LL.de_entrada(_fets(tmp_path / "b", lambda d: d["llindars"]["200"].update(llindar_keV=7)), "h")
    assert "no coincideix" in r["error"]


def test_l_api_posa_el_llindar_a_cada_entrada_i_el_full_el_pinta():
    api = (ROOT / "src" / "simui" / "api.py").read_text(encoding="utf-8")
    assert 'x["llindar"] = LL.de_entrada(' in api
    for marca in ("llHint(e)", "data-ll-sel", "// LLSEL-DEF-BEGIN", "cpEpsGraf(g, hash, (x.llindar"):
        assert marca in INDEX, marca


def _js(expr: str, dades):
    blk = INDEX[INDEX.index("// LLSEL-DEF-BEGIN"):INDEX.index("// LLSEL-DEF-END")]
    js = ("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
          + INDEX[INDEX.index("function fmtNum"):INDEX.index("function fmtNum") + 330].split("\n}")[0] + "\n}" + blk
          + "const D = " + json.dumps(dades) + "; console.log(JSON.stringify(" + expr + "));")
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-600:]
    return json.loads(p.stdout)


def _e(es_g4=True, llindars=True):
    ll = {"nom": "ε_capt", "llindar_keV": 0.0, "llindar_aplicat": es_g4, "etiqueta": "llindar 0 keV",
          "llindars": [{"llindar_keV": 0.0, "nom": "ε_det(0 keV)", "etiqueta": "llindar 0 keV", "definicio": "edep al gas actiu > 0", "tubs": [{"i": 0, "eps": [0.3, 0.4], "sig": [0.01, 0.02]}]},
                 {"llindar_keV": 150.0, "nom": "ε_det(150 keV)", "definicio": "edep al gas actiu > 150 keV", "etiqueta": "llindar 150 keV", "tubs": [{"i": 0, "eps": [0.5, 0.6], "sig": [0.01, 0.02]}]}] if llindars else []}
    return {"path": "p", "es_g4": es_g4, "energies_MeV": [0.1, 1.0], "tubs": [{"i": 0, "tipus": "t", "eps": [0.1, 0.2], "sig": [0.01, 0.01]}], "llindar": ll}


@node
def test_cada_eps_porta_el_llindar_i_el_selector_nomes_es_a_geant4():
    assert "ε_capt · llindar 0 keV" in _js("llHint(D)", _e())
    assert "data-ll-sel" in _js("llSelG4(D)", _e()) and "150 keV" in _js("llSelG4(D)", _e())
    assert _js("llSelG4(D)", _e(es_g4=False)) == "" and _js("llSelG4(D)", _e(llindars=False)) == ""
    sense = _e(); sense["llindar"] = {"llindar_keV": None, "etiqueta": "llindar no declarat", "llindars": []}
    assert "llindar no declarat" in _js("llHint(D)", sense)
    assert "0.5 ± 0.01" in _js("(LLSEL.p = 2, llSelG4(D))", _e())          # triat el llindar 150: els seus valors, no els principals
    h = _js("llSelG4(D)", _e())
    assert "ε_capt (principal)" in h and "ε_det(0 keV)" in h and "ε_det(150 keV)" in h   # el 0 és ε_det(0), no la principal
    d = _js("(LLSEL.p = 2, llSelG4(D))", _e())
    assert "edep al gas actiu &gt; 150 keV" in d and "ε_det(150 keV) · llindar 150 keV" in d


# ---- traçabilitat (coordinador 1-12): eps_mitja de la taula de campanya i «ε dins W» de DIEAWAY també porten llindar ----

def test_de_motor_declarat_xarxa_0_i_g4_sense_declarar_mai_0():
    assert LL.de_motor({"llindar_keV": 150.0}, "geant4") == {"llindar_keV": 150.0, "etiqueta": "llindar 150 keV", "font": "neudet"}
    x = LL.de_motor({}, "xarxa")
    assert x == {"llindar_keV": 0.0, "etiqueta": "llindar 0 keV", "font": "xarxa"}
    g = LL.de_motor({}, "B1_g4")
    assert g["llindar_keV"] is None and g["etiqueta"] == "llindar no declarat" and g["font"] == "no declarat"
    assert LL.de_motor({}, None)["llindar_keV"] is None


def test_la_taula_i_dieaway_pinten_el_llindar():
    assert "kLlHint" in INDEX and "data-llindar" in INDEX
    cv = (ROOT / "src" / "simui" / "campanya_vista.py").read_text(encoding="utf-8")
    assert '"llindar": LL.de_motor(doc, e.get("motor"))' in cv and 'g.get("llindar")' in cv
    assert 'LL.de_motor(doc, doc.get("motor")' in (ROOT / "src" / "simui" / "campanya_dieaway.py").read_text(encoding="utf-8")
