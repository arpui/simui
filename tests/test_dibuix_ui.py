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


def _domini():
    try:
        root = DES.neudet_root()
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    p = Path(root) / "disseny" / "campanyes" / "mb10a_01" / "campanya.yaml"
    if not p.exists():
        pytest.skip(f"falta {p}")
    return yaml.safe_load(p.read_text(encoding="utf-8"))["domini"]


def test_la_geometria_son_els_cossos_de_neudet_de_mb10a_01():
    domini = _domini()
    g = GEO.geometria_cossos(domini)
    c = importlib.import_module("neudet.disseny.cossos")
    assert g["errors"] == []
    esperats = [c.a_dict(c.de_dict(d)) for d in domini["cossos"]]
    assert g["cossos"] == esperats
    assert len(g["cossos"]) == 25
    assert sum(1 for x in g["cossos"] if x["nom"].startswith("reflector_")) == 4
    assert sum(1 for x in g["cossos"] if x["nom"].startswith("barra_")) == 20
    assert [x for x in g["cossos"] if x["nom"] == "forat_quadrat"][0]["material"] == "Air"


def test_un_cos_invalid_surt_amb_el_motiu_de_neudet():
    domini = _domini()
    mal = json.loads(json.dumps(domini))
    mal["cossos"][0]["forma"] = "cub"
    g = GEO.geometria_cossos(mal)
    assert g["errors"] and "forma" in g["errors"][0]


def test_geometria_10a_legacy_continua_amb_bloc_sintetic():
    bloc = {"mides_cm": [50, 50, 70],
            "reflectors": {"material": "PE", "gruix_cm": 5, "llarg_cm": 60, "cares": ["+x", "-x", "+y", "-y"],
                           "davant": "-z", "descobert_davant_cm": 10, "densitat_gcm3": 0.95, "font": "ref"},
            "barres": {"material": "SST_PC", "radi_cm": 0.5, "alzada_cm": 74,
                       "posicions_cm": [[-10, -10], [10, 10]], "densitat_gcm3": 7.9, "font": "ref"}}
    g = GEO.geometria_10a(bloc)
    assert g["errors"] == []
    assert len(g["reflectors"]) == 4 and len(g["barres"]) == 2
    assert GEO.geometria_10a({"mides_cm": [10, 10, 10]})["reflectors"] == []


def test_index_no_escriu_materials_de_neudet_i_porta_els_ganxos_del_dibuix():
    for ganxo in ("data-cos", "data-cos-nom", "data-cos-mat", "data-forat=", "data-forat3d",
                  "/api/campanya/geometria", "data-cossos-llegenda", "data-g10-errors"):
        assert ganxo in INDEX, ganxo
    assert "Steel" not in INDEX and "SST_PC" not in INDEX


@pytest.mark.skipif(shutil.which("node") is None, reason="cal node")
def test_el_js_dibuixa_tots_els_cossos_de_mb10a_01_a_totes_les_vistes():
    domini = _domini()
    from simui import campanya_form as CF
    S = CF.schema()["cossos"]
    cos = INDEX.split("// COSSOS-DEF-BEGIN")[1].split("\n", 1)[1].split("// COSSOS-DEF-END")[0]
    js = (cos + "\nconst d = " + json.dumps(domini) + ", S = " + json.dumps(S) + ";\n"
          "const cs = cCossosEscena(d, S), b = cBlocExt(d);\n"
          "console.log(JSON.stringify({n: cs.length, mats: [...new Set(cs.map(c => c.material))], "
          "cols: [...new Set(cs.map(c => c.color))], lliure: cs.filter(c => c.lliure).map(c => c.nom), "
          "enXarxa: cs.filter(c => c.enXarxa).map(c => c.nom), noms: cs.map(c => c.nom), m: b.m}));")
    o = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert o["n"] == 25
    assert o["lliure"] == ["forat_quadrat"]
    assert set(o["mats"]) == {"Air", "PE", "SST_PC"}
    assert o["noms"][0] == "forat_quadrat" and o["noms"][-1] == "barra_19"
    assert len(o["cols"]) == 3


@pytest.mark.skipif(shutil.which("node") is None, reason="cal node")
def test_el_js_mostra_els_errors_de_neudet_tal_com_son():
    g10 = INDEX.split("// G10-DEF-BEGIN")[1].split("\n", 1)[1].split("// G10-DEF-END")[0]
    cos = INDEX.split("// COSSOS-DEF-BEGIN")[1].split("\n", 1)[1].split("// COSSOS-DEF-END")[0]
    js = cos + "\n" + g10 + "\nconsole.log(JSON.stringify(g10Avis(g10Escena({reflectors: [], barres: [], errors: ['domini.cossos[0].forma: <x>']}))));"
    o = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert "domini.cossos[0].forma: &lt;x&gt;" in o and "data-g10-errors" in o
