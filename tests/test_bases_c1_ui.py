"""test_bases_c1_ui.py — MB10A-C1 (D, coordinador 30-11): les bases de `domini.c1.bases` dibuixades, cada una com un candidat.

La UI no calcula res: `campanya_check.bases_c1` és `generadors._c1_bases` de neudet (`base_c1` + `malla_de_candidat`, amb el bloc, el tPE i el
tipus de tub/Cd de la tongada `font: c1`); les posicions (x, y), els tubs, les barres i la caixa surten de neudet i es passen a
`campanya_geometria.geometria_de_candidat`, el mateix que dibuixa un candidat.

Test bessó: la plantilla és `mb10a_03` de neudet (3 bases de B, 8 tPE per base = les òrbites D2, 2 tubs per tPE).

Què es fixa
-----------
- `mb10a_03`: 3 bases, cadascuna amb la geometria completa (bloc, tubs, tpe, cossos) i el nombre de tPE/tubs de la fitxa.
- Un error de neudet (variant que no existeix) arriba tal com és, sense reinterpretar-lo.
- Una campanya sense `domini.c1` no inventa res: `bases` buit i el motiu en paraules, o l'error de neudet.
- L'endpoint `/api/campanya/bases_c1` existeix.
- JS pur (node): el selector de base (només si n'hi ha més d'una), la fitxa de la base triada, l'error i el «cap base» en paraules.
- **El hash és el del candidat «tot peça» (HASH-C1, neudet 946ac3e0):** `Campanya.bases_c1(etapa)["tot_peca_hash"]` = el finalista de B
  (els tres de mb10a_02 S1 que el yaml cita: e44e51cb4216…). El `base_hash` (la base sense els cossos del bloc) és diagnosi interna de neudet i no es mostra.
Sense neudet amb C1, els tests amb dades reals es salten.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from simphy.mcgen import design as DES

from simui import campanya_check as CK

INDEX = (Path(__file__).resolve().parents[1] / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _yaml(camp: str) -> str:
    try:
        DES._neudet()
        root = DES.neudet_root()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    if not (Path(root) / "src" / "neudet" / "disseny" / "malla_peces.py").is_file():
        pytest.skip("aquest neudet no té MB10A-C1 (malla_peces.py)")
    p = Path(root) / "disseny" / "campanyes" / camp / "campanya.yaml"
    if not p.is_file():
        pytest.skip(f"{p} no existeix")
    return p.read_text()


@pytest.fixture(scope="module")
def bases():
    return CK.bases_c1(_yaml("mb10a_03"))


def test_mb10a_03_dona_tres_bases_amb_la_geometria_completa(bases):
    d = yaml.safe_load(_yaml("mb10a_03"))
    assert len(bases["bases"]) == len(d["domini"]["c1"]["bases"]) == 3
    assert bases["etapa"] == "S1" and bases["tongada"] == "c1"
    for b in bases["bases"]:
        g = b["geometria"]
        assert b["n_tpe"] == len(g["tpe"]) == 8 and b["n_tubs"] == len(g["tubs"]) == 16
        assert g["bloc"] and g["cossos"] and g["params"]["tpe"]
        assert len(b["hash"]) >= 12 and b["nom"]


def test_les_tres_bases_son_detectors_diferents(bases):
    assert len({b["hash"] for b in bases["bases"]}) == 3
    assert len({b["nom"] for b in bases["bases"]}) == 3


def test_el_hash_de_cada_base_es_el_del_finalista_de_b_dels_comentaris_del_yaml(bases):
    """Test bessó de neudet `tests/test_c1_font.py` (HASHOS_B): el hash que la UI mostra és `tot_peca_hash`, el de B (P1: «tot peça = B»)."""
    assert [b["hash"][:12] for b in bases["bases"]] == ["e44e51cb4216", "49f0c63c8cd1", "2490cb222bf8"]


def test_la_ui_no_mostra_el_base_hash_de_diagnosi(bases):
    """`base_hash` (sense els cossos del bloc) ≠ `tot_peca_hash`: si algú tornés a posar `b.hash()` de la base, aquest test peta."""
    assert not ({b["hash"][:12] for b in bases["bases"]} & {"d7651bac3c23", "69ab995c2915", "cd80fea69758"})
    assert "base_hash" not in json.dumps(bases)


def test_si_neudet_no_te_bases_c1_es_diu_on_buscar_ho(monkeypatch):
    import neudet.disseny.campanya as NC
    monkeypatch.delattr(NC.Campanya, "bases_c1")
    with pytest.raises(ValueError) as e:
        CK.bases_c1(_yaml("mb10a_03"))
    assert "Campanya.bases_c1" in str(e.value) and "946ac3e0" in str(e.value)


def test_un_error_de_neudet_arriba_tal_com_es():
    d = yaml.safe_load(_yaml("mb10a_03"))
    d["domini"]["c1"]["bases"][0]["variant"] = "inexistent"
    with pytest.raises(ValueError) as e:
        CK.bases_c1(yaml.safe_dump(d))
    assert "'inexistent' no és una variant de domini.tpe.variants" in str(e.value)


def test_sense_yaml_peta_en_paraules():
    with pytest.raises(ValueError, match="buit"):
        CK.bases_c1("  ")


def test_una_campanya_sense_c1_no_inventa_cap_base():
    try:
        r = CK.bases_c1(_yaml("mb10a_02"))
    except ValueError as e:                                              # neudet pot negar-se: el seu missatge, verbatim
        assert str(e).strip()
        return
    assert r["bases"] == [] and r["motiu"]


def test_l_endpoint_existeix_i_el_full_l_usa():
    srv = (Path(__file__).resolve().parents[1] / "src" / "simui" / "server.py").read_text()
    assert "/api/campanya/bases_c1" in srv and "campanya_bases_c1" in (Path(__file__).resolve().parents[1] / "src" / "simui" / "api.py").read_text()
    assert "api('/api/campanya/bases_c1'" in INDEX and "act === 'c1sel'" in INDEX
    assert "function geoVistes(" in INDEX and "geoVistes(" in INDEX[INDEX.index("function dDibuixaGeometria"):]


# ── JS (node) ───────────────────────────────────────────────────────────────────────────────────

def _js(expr: str, abans: str = ""):
    a = INDEX.index("const cTxt"), INDEX.index("// Dimensions aproximades d'un tub")
    c1 = INDEX.index("// C1-FORM-BEGIN"), INDEX.index("// C1-FORM-END")
    js = ("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
          + INDEX[INDEX.index("function fmtNum"):INDEX.index("// ── Neudet: els tres nivells")]
          + INDEX[a[0]:a[1]] + abans + INDEX[c1[0]:c1[1]] + "console.log(JSON.stringify(" + expr + "));")
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout)


def _base(k):
    return {"i": k, "nom": f"b{k}P8", "hash": f"{k}" * 12 + "abcd", "de": f"B{k}", "n_tpe": 8, "n_tubs": 16, "geometria": {}}


@node
def test_js_el_selector_de_base_surt_nomes_si_n_hi_ha_mes_d_una():
    tres = _js("c1BasesVistaHtml()", "var CP = {c1sel: 1, c1b: {res: " + json.dumps({"etapa": "S1", "tongada": "c1", "bases": [_base(0), _base(1), _base(2)]}) + "}};")
    assert tres.count('data-act="c1sel"') == 3 and "Base 2 de 3" in tres and "8 tPE · 16 tubs" in tres and "b1P8" in tres
    una = _js("c1BasesVistaHtml()", "var CP = {c1b: {res: " + json.dumps({"etapa": "S1", "tongada": "c1", "bases": [_base(0)]}) + "}};")
    assert "data-c1-bases-sel" not in una and "Base 1 de 1" in una


@node
def test_js_l_error_i_el_cap_base_es_diuen_en_paraules():
    err = _js("c1BasesVistaHtml()", "var CP = {c1b: {error: '⛔ neudet diu <això>'}};")
    assert "data-c1-bases-error" in err and "neudet diu" in err and "&lt;això&gt;" in err
    buit = _js("c1BasesVistaHtml()", "var CP = {c1b: {res: {etapa: 'S1', bases: [], motiu: 'el yaml no porta domini.c1'}}};")
    assert "data-c1-bases-buit" in buit and "el yaml no porta domini.c1" in buit
    assert "muntant" in _js("c1BasesVistaHtml()", "var CP = {};")
