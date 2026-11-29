"""DIBUIX (coordinador, 29-11): barres, reflectors i forat quadrat es VEUEN, no només s'editen.

Test bessó: els cossos que dibuixa la UI són els de neudet (`caixa_10a.cossos_reflectors` / `cossos_barres`, els mateixos que
munta a Geant4); la UI només els posa a les vistes. La plantilla és el `mb10a_01` de neudet: 4 plaques de PE, 20 barres SST_PC
⌀1 × 74 cm, forat quadrat 7×7. Cap material ni mida s'inventa a `index.html`.
"""
from __future__ import annotations

import importlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from simui import campanya_geometria as GEO
from simphy.mcgen import design as DES

INDEX = (Path(__file__).resolve().parents[1] / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")


def _yaml():
    try:
        root = DES.neudet_root()
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    p = Path(root) / "disseny" / "campanyes" / "mb10a_01" / "campanya.yaml"
    if not p.exists():
        pytest.skip(f"falta {p}")
    return yaml.safe_load(p.read_text(encoding="utf-8"))["domini"]["bloc"]


def test_la_geometria_son_els_cossos_de_neudet_de_mb10a_01():
    bloc = _yaml()
    g = GEO.geometria_10a(bloc)
    c = importlib.import_module("neudet.disseny.caixa_10a")
    refl = c.reflectors_del_yaml(bloc["reflectors"])
    barres = c.barres_del_yaml(bloc["barres"])
    assert g["errors"] == []
    assert g["reflectors"] == c.cossos_reflectors(refl, [float(v) for v in bloc["mides_cm"]])
    assert g["barres"] == c.cossos_barres(barres)
    assert len(g["reflectors"]) == len(bloc["reflectors"]["cares"]) == 4
    assert len(g["barres"]) == len(bloc["barres"]["posicions_cm"]) == 20
    assert all(b["radi_cm"] == bloc["barres"]["radi_cm"] and b["alzada_cm"] == bloc["barres"]["alzada_cm"] for b in g["barres"])


def test_una_part_invalida_surt_amb_el_motiu_de_neudet_i_l_altra_es_dibuixa():
    bloc = _yaml()
    mal = json.loads(json.dumps(bloc))
    mal["reflectors"]["cares"] = ["+q"]
    g = GEO.geometria_10a(mal)
    assert g["reflectors"] == [] and len(g["barres"]) == 20 and g["errors"]
    sense = {k: v for k, v in bloc.items() if k not in ("mides_cm",)}
    g = GEO.geometria_10a(sense)
    assert any("mides_cm" in e for e in g["errors"]) and g["barres"] == []


def test_sense_reflectors_ni_barres_no_hi_ha_res_a_dibuixar():
    g = GEO.geometria_10a({"mides_cm": [10, 10, 10]})
    assert g["reflectors"] == [] and g["barres"] == [] and g["errors"] == []


def test_index_no_escriu_materials_de_neudet_i_porta_els_ganxos_del_dibuix():
    for ganxo in ("data-g10=\"reflector\"", "data-g10=\"barra\"", "data-g10=\"davant\"", "data-forat=", "data-forat3d",
                  "/api/campanya/geometria", "data-g10-llegenda", "data-g10-errors"):
        assert ganxo in INDEX, ganxo
    assert "Steel" not in INDEX and "SST_PC" not in INDEX


@pytest.mark.skipif(shutil.which("node") is None, reason="cal node")
def test_el_js_dibuixa_una_barra_per_posicio_i_una_placa_per_cara():
    bloc = _yaml()
    g = GEO.geometria_10a(bloc)
    cos = INDEX.split("// COSSOS-DEF-BEGIN")[1].split("\n", 1)[1].split("// COSSOS-DEF-END")[0]
    g10 = INDEX.split("// G10-DEF-BEGIN")[1].split("\n", 1)[1].split("// G10-DEF-END")[0]
    js = (cos + "\n" + g10 + "\nconst r = " + json.dumps(g) + ";\nconst ordre = " + json.dumps(["Steel", "SST_PC"]) + ";\n"
          "const G = g10Escena(r, ordre), D = {k: 4, fs: 3}, m = " + json.dumps(bloc["mides_cm"]) + ";\n"
          "const out = {ext: g10Ext(G), xy: g10Vista(G, 'xy', D, m), xz: g10Vista(G, 'xz', D, m), yz: g10Vista(G, 'yz', D, m),\n"
          "  leg: g10Llegenda(G), avis: g10Avis(G), nul: g10Escena(null), cols: [...new Set(G.barres.map(b => b.col))]};\n"
          "console.log(JSON.stringify(out));")
    o = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    n = len(g["barres"])
    assert o["xy"]["barres"].count('data-g10="barra"') == n == 20
    assert o["xz"]["barres"].count('data-g10="barra"') == n and o["yz"]["barres"].count('data-g10="barra"') == n
    assert o["xy"]["plaques"].count('data-g10="reflector"') == 4
    # cercles de la planta: x,y de cada posició de neudet (y invertida), radi real
    for b in g["barres"]:
        assert f'cx="{b["pos_cm"][0]:g}" cy="{-b["pos_cm"][1]:g}" r="{b["radi_cm"]:g}"' in o["xy"]["barres"]
    # al lateral, de punta a punta: l'alçada real
    assert f'height="{g["barres"][0]["alzada_cm"]:g}"' in o["xz"]["barres"]
    # el «descobert per davant» surt etiquetat amb la cara i els cm de neudet
    desc = g["reflectors_info"]["descobert_davant_cm"]  # de neudet avui (0 abans d'E12CERT2, 10 després)
    assert f"davant -z · descobert {desc:g} cm" in o["xz"]["davant"] and o["xy"]["davant"] == ""
    # el dibuix cobreix tot el que sobresurt (les barres, 74 cm > 70 cm del bloc)
    assert o["ext"][2] >= 37 and o["ext"][0] >= 25
    assert 'data-g10-leg="reflectors"' in o["leg"] and 'data-g10-leg="barres"' in o["leg"] and "SST_PC" in o["leg"]
    assert o["avis"] == "" and o["nul"] is None and len(o["cols"]) == 1 and o["cols"][0] != "#8a8a8a"


@pytest.mark.skipif(shutil.which("node") is None, reason="cal node")
def test_el_js_mostra_els_errors_de_neudet_tal_com_son():
    g10 = INDEX.split("// G10-DEF-BEGIN")[1].split("\n", 1)[1].split("// G10-DEF-END")[0]
    cos = INDEX.split("// COSSOS-DEF-BEGIN")[1].split("\n", 1)[1].split("// COSSOS-DEF-END")[0]
    js = cos + "\n" + g10 + "\nconsole.log(JSON.stringify(g10Avis(g10Escena({reflectors: [], barres: [], errors: ['domini.bloc.reflectors.cares: <x>']}))));"
    o = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert "domini.bloc.reflectors.cares: &lt;x&gt;" in o and "data-g10-errors" in o
