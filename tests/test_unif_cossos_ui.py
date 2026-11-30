"""UNIF-COSSOS: contracte UI <-> neudet UNIF-XARXA v2 (`domini.cossos`, aire a MAT_XARXA, plantilles opcionals i comprova).

Comprova sense invents:
1. Carrega/desa de `mb10a_01` i `mb10a_02` idèntics byte a byte quan no es toquen (`ARREL-DESA`), edició, reordenació i `eix` opcional.
2. Claus retirades a `domini.bloc` (`reflectors`, `barres`, `forat_quadrat`, `forat_quadrat_cm`) rebotades amb missatge UNIF-XARXA.
3. Plantilles opcionals (`schema()["cossos"]["plantilles"]`) absents per defecte i segures quan s'afegeixen.
4. Dibuix de tots els cossos (`mb10a_01` 25 cossos, `mb10a_02` tPE + barres, ordre de prioritat i colors live de `neudet`).
5. Portes i avisos de `comprova` verbatim: llista de cossos per motor, `--fum` (OK/fallida/no feta), cota quantitativa de l'aire i material no transportable (`Pb`).
"""
from __future__ import annotations

import copy
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from simui import api as API
from simui import campanya_check as CC
from simui import campanya_form as CF
from simui import campanya_geometria as GEO
from simui import campanya_vista as V
from simphy.mcgen import design as DES

INDEX = (Path(__file__).resolve().parents[1] / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
NODE = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _root() -> Path:
    try:
        r = Path(DES.neudet_root())
        DES._neudet()
        return r
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")


def _camp_dir(camp: str) -> Path:
    d = _root() / "disseny" / "campanyes" / camp
    if not d.is_dir():
        pytest.skip(f"falta {d}")
    return d


@pytest.mark.parametrize("camp", ["mb10a_01", "mb10a_02"])
def test_roundtrip_untouched_es_byte_identical_i_suporta_reordenacio_i_eix(camp):
    d = _camp_dir(camp)
    yaml_path = d / "campanya.yaml"
    original_bytes = yaml_path.read_text(encoding="utf-8")

    form = CF.de_fitxer(yaml_path, marca=True)
    # ARREL-DESA: desar sense tocar torna exactament els bytes originals
    text_out, avisos = CF.to_yaml_i_avisos(copy.deepcopy(form), original=yaml_path)
    assert text_out == original_bytes
    assert avisos == []

    # Reordenar cossos o afegir `eix: x` a un cilindre funciona; `eix` a una caixa rebota
    mod = copy.deepcopy(form)
    cossos = mod["domini"]["cossos"]
    assert len(cossos) >= 5
    mod["domini"]["cossos"] = list(reversed(cossos))
    mod["domini"]["cossos"].append({
        "nom": "cil_x", "material": "SST_PC", "forma": "cilindre",
        "radi_cm": 0.5, "alzada_cm": 30.0, "eix": "x", "pos_cm": [0.0, 0.0, 0.0], "densitat_gcm3": 7.9,
    })
    yaml_mod = CF.to_yaml(mod)
    assert "eix: x" in yaml_mod and "cil_x" in yaml_mod

    bad = copy.deepcopy(mod)
    bad["domini"]["cossos"].append({
        "nom": "caixa_eix", "material": "PE", "forma": "caixa",
        "mides_cm": [2.0, 2.0, 2.0], "eix": "y", "pos_cm": [0.0, 0.0, 0.0], "densitat_gcm3": 0.95,
    })
    with pytest.raises(CF.FormError, match="eix"):
        CF.to_yaml(bad)


def test_claus_retirades_donen_error_clar_a_form_i_index():
    _root()
    for clau in CF.CLAUS_BLOC_RETIRADES:
        f = CF.defaults()
        f["domini"]["bloc"][clau] = {"cares": ["+x"]} if clau in ("reflectors", "barres") else 7.0
        with pytest.raises(CF.FormError, match=f"domini.bloc.{clau}: clau retirada \\(UNIF-XARXA\\)"):
            CF.to_yaml(f)
    assert "cBlocRetiratsHtml" in INDEX and "data-bloc-retirats" in INDEX
    assert "function cCaixa10aHtml" not in INDEX


def test_plantilles_opcionals_del_schema_no_sinventen_en_obrir_ni_desar():
    _root()
    S = CF.schema()["cossos"]
    plantilles = S["plantilles"]
    assert len(plantilles) == 4
    by_id = {p["id"]: p for p in plantilles}
    assert set(by_id) == {"bloc_pe", "reflector_pe", "barra_sst", "forat_aire"}
    # Cap plantilla afegeix res sense acció de l'usuari
    f = CF.defaults()
    assert f["domini"].get("cossos") in (None, [])
    assert "cossos:" not in CF.to_yaml(f)
    # Cada plantilla passa la validació de domini.cossos tal com ve del schema
    for p in plantilles:
        assert CF._errors_cossos([p["cos"]]) == [], p
        assert p["id"] in INDEX or "cos-tpl" in INDEX


def test_geometria_mb10a_01_i_02_i_candidat_tot_de_neudet():
    d1 = _camp_dir("mb10a_01")
    r1 = API.campanya_carrega("mb10a_01")
    g1 = API.campanya_geometria({"domini": r1["form"]["domini"]})
    assert g1["errors"] == [] and len(g1["cossos"]) == 25

    from neudet.disseny.campanya import Campanya
    C1 = Campanya(d1)
    c1, _ = C1.candidats("R1")[0][0]
    cand1 = API.campanya_candidat("mb10a_01", c1.hash(), "R1")
    assert len(cand1["geometria"]["cossos"]) == 25
    fq = cand1["geometria"]["cossos"][0]
    assert fq["nom"] == "forat_quadrat" and fq["material"] == "Air" and fq["mides_cm"] == [7.0, 7.0, 70.0]

    d2 = _camp_dir("mb10a_02")
    r2 = API.campanya_carrega("mb10a_02")
    g2 = API.campanya_geometria({"domini": r2["form"]["domini"]})
    assert g2["errors"] == [] and len(g2["cossos"]) == 5

    C2 = Campanya(d2)
    c2, _ = C2.candidats("S1")[0][0]
    cand2 = API.campanya_candidat("mb10a_02", c2.hash(), "S1")
    cossos2 = cand2["geometria"]["cossos"]
    assert len(cossos2) > 5
    assert any(c["nom"].startswith("tpe_barra_") for c in cossos2)
    assert len(cand2["geometria"]["tpe"]) >= 1
    # L'ordre de prioritat en cossos_efectius manté els 5 primers cossos seguits de les barres tPE
    assert [c["nom"] for c in cossos2[:5]] == [c["nom"] for c in g2["cossos"]]


@NODE
def test_js_renderitza_tots_els_cossos_prioritat_i_colors_de_neudet():
    _root()
    S = CF.schema()["cossos"]
    domini = CF.de_fitxer(_camp_dir("mb10a_01") / "campanya.yaml")["domini"]
    src = INDEX.split("// COSSOS-DEF-BEGIN")[1].split("\n", 1)[1].split("// COSSOS-DEF-END")[0]
    js = (src + "\nconst d = " + json.dumps(domini) + ", S = " + json.dumps(S) + ";\n"
          "const cs = cCossosEscena(d, S);\n"
          "const colAir = cColMat('Air', S), colPE = cColMat('PE', S), colSST = cColMat('SST_PC', S);\n"
          "console.log(JSON.stringify({n: cs.length, colAir, colPE, colSST, "
          "first: cs[0], last: cs[cs.length - 1], matOrdre: cMatOrdre(S)}));")
    o = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert o["n"] == 25
    assert len({o["colAir"], o["colPE"], o["colSST"]}) == 3
    assert o["first"]["lliure"] is True and o["first"]["enXarxa"] is True
    assert o["last"]["lliure"] is False and o["last"]["enXarxa"] is True
    assert set(CF.cosos_info(CF.estat_geometria_neudet()["cossos"])["materials"]).issubset(set(o["matOrdre"]))


@NODE
def test_kPortes_i_cPintaCert_mostren_coherencia_fum_cota_aire_i_material_no_transportable():
    d = _camp_dir("mb10a_01")
    cert = V._certificacio(d, "comprova.json")
    escD = next(l for l in INDEX.splitlines() if l.startswith("const escD"))
    src_p = INDEX.split("// PORTES-DEF-BEGIN")[1].split("\n", 1)[1].split("// PORTES-DEF-END")[0]

    # 1. Cas real mb10a_01 (fum tal com la diu neudet —OK des del 29-11—, cota_aire, coherencia_motors)
    h1 = json.loads(subprocess.run(
        ["node", "-e", escD + "\n" + src_p + "\nconsole.log(JSON.stringify(kPortes(" + json.dumps(cert) + ")));"],
        capture_output=True, text=True, check=True).stdout)
    assert f'data-fum="{cert["fum"]["estat"]}"' in h1 and cert["fum"]["estat"] != "feta"
    assert 'data-cota-aire' in h1 and "0.00120479" in h1
    assert 'data-coherencia-cossos' in h1 and "forat_quadrat: Air" in h1 and "barra_19: SST_PC" in h1

    # 2. Prova de fum OK vs fallida
    for estat, cls in [("OK", "panel ok"), ("fallida", "panel bad")]:
        c2 = copy.deepcopy(cert)
        c2["fum"] = {"estat": estat, "text": f"fum {estat}", "data": "2026-11-29"}
        h2 = json.loads(subprocess.run(
            ["node", "-e", escD + "\n" + src_p + "\nconsole.log(JSON.stringify(kPortes(" + json.dumps(c2) + ")));"],
            capture_output=True, text=True, check=True).stdout)
        assert f'<div class="{cls}" data-fum="{estat}"' in h2

    # 3. Error de material no transportable (`Pb`) en `comprova` surt tal com el torna neudet
    form = CF.de_fitxer(d / "campanya.yaml")
    form["domini"]["cossos"].append({
        "nom": "plom_extra", "material": "Pb", "forma": "caixa",
        "mides_cm": [4.0, 4.0, 4.0], "pos_cm": [0.0, 0.0, 0.0], "densitat_gcm3": 11.35,
    })
    res = CC.comprova(CF.to_yaml(form), "R1")
    elems = res.get("certificacio", {}).get("elements") or []
    assert any(e.get("estat") == "prohibit" and "material no transportable per la xarxa" in e.get("motiu", "")
               for e in elems), elems
