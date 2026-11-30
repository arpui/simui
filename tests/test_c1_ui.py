"""test_c1_ui.py — MB10A-C1 (neudet 55be2999, coordinador 30-11): `domini.c1` i la font `c1` (malla 3D de peces: patró per òrbita D2,
peça = material PE|aire), campanya `mb10a_03`.

Test bessó: la plantilla és el `mb10a_03` de neudet (3 bases de B, 600 candidats mostrejats de 8448). El formulari l'obre sense errors,
el desa sense perdre res, el recompte és el de neudet (`recompte_etapa`) i cada regla bloquejant porta la seva línia real de neudet.
La UI no calcula res: les claus, `nz`, els materials i els 16 patrons de `schema().c1` són els de `neudet.disseny.malla_peces`; el que és
vàlid ho diu `violacions_c1_yaml`. Sense un neudet amb C1 (`malla_peces.py`), els tests amb dades reals es salten.

Què es fixa
-----------
- Les referències `fitxer:línia` (`C1_*_LINIA`) són les reals de neudet.
- `_EDITABLE["domini"]["c1"]` té exactament les claus de `CLAUS_C1` / `CLAUS_BASE` de neudet (si neudet n'afegeix una, peta aquí).
- `mb10a_03` obre sense errors, i el desat conserva `domini.c1` i les tongades tal com són.
- Cada mutació (nz, materials, variant, rotació, sense `domini.c1`, dos tipus, eix x, inventari…) la rebutja amb el missatge de neudet.
- Un candidat de `mb10a_03`: `n_buits` = nombre de 0 dels patrons de les columnes; la geometria porta els patrons per a la fitxa.
- JS pur (node): `c1PatronsHtml`, `c1Html`, `cC1TongadaHtml`, `cpC1Llesques`.
"""
from __future__ import annotations

import copy
import importlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from simui import campanya_check as CK
from simui import campanya_form as CF
from simui import campanya_geometria as GEO
from simphy.mcgen import design as DES

INDEX = (Path(__file__).resolve().parents[1] / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _neudet_c1() -> Path:
    try:
        root = DES.neudet_root()
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    if not (Path(root) / "src" / "neudet" / "disseny" / "malla_peces.py").is_file():
        pytest.skip("aquest neudet no té MB10A-C1 (malla_peces.py): cal 55be2999 o posterior")
    p = Path(root) / "disseny" / "campanyes" / "mb10a_03" / "campanya.yaml"
    if not p.is_file():
        pytest.skip(f"{p} no existeix: neudet encara no té mb10a_03")
    return p


def _linia(fitxer: str, n: int) -> str:
    p = next((DES.neudet_root() / "src").rglob(fitxer), None)
    if p is None:
        pytest.skip(f"neudet no té {fitxer}")
    return p.read_text().splitlines()[n - 1]


# ── referències i claus de neudet ───────────────────────────────────────────────────────

def test_les_referencies_c1_son_les_reals_de_neudet():
    _neudet_c1()
    assert "NZ_C1 = 7" in _linia("malla_peces.py", CF.C1_NZ_LINIA)
    assert "CLAUS_C1 = " in _linia("malla_peces.py", CF.C1_CLAUS_LINIA)
    assert "CLAUS_BASE = " in _linia("malla_peces.py", CF.C1_CLAUS_BASE_LINIA)
    assert "def violacions_c1_yaml" in _linia("malla_peces.py", CF.C1_VALIDA_LINIA)
    assert "demana `domini.c1`" in _linia("generadors.py", CF.C1_CTX_LINIA)
    assert "un sol `tipus` a la tongada" in _linia("generadors.py", CF.C1_TIPUS_LINIA)
    assert "només eix z" in _linia("generadors.py", CF.C1_EIX_LINIA)
    assert 'font == "c1"' in _linia("fitxa.py", CF.C1_FITXA_LINIA)


def test_el_formulari_edita_exactament_les_claus_de_c1_de_neudet():
    _neudet_c1()
    M = importlib.import_module("neudet.disseny.malla_peces")
    ed = CF._EDITABLE["domini"]["c1"]
    assert set(ed) == set(M.CLAUS_C1)
    assert set(ed["bases"][0]) == set(M.CLAUS_BASE)
    assert set(ed["bases"][0]["orbites"][0]) == {"tipus", "x", "y", "rot"}


def test_schema_c1_es_llegit_de_neudet_i_la_font_c1_es_coneguda():
    _neudet_c1()
    M = importlib.import_module("neudet.disseny.malla_peces")
    gen = importlib.import_module("neudet.disseny.generadors")
    s = CF.schema()
    assert "c1" in gen.FONTS and "c1" in CF.FONTS_TEXT and "c1" in [f["valor"] for f in s["tongades"]["fonts"]]
    c = s["c1"]
    assert (c["nz"], c["claus"], c["claus_base"], c["materials"]) == (M.NZ_C1, list(M.CLAUS_C1), list(M.CLAUS_BASE), [M.PE, M.AIR])
    assert len(c["patrons"]) == 16 == len(set(c["patrons"]))
    assert all(len(p) == M.NZ_C1 and set(p) <= {"0", "1"} and p == p[::-1] for p in c["patrons"])      # z-simètrics
    assert "1" * M.NZ_C1 in c["patrons"] and "0" * M.NZ_C1 in c["patrons"]
    assert CF._schema_plantilles()["c1"]["posicions"] == {"font": "c1"}


def test_sense_c1_a_neudet_el_schema_no_n_ofereix_l_edicio(monkeypatch):
    monkeypatch.setattr(CF, "_malla_peces", lambda: None)
    assert CF._schema_c1() is None
    e = CF._errors_domini_c1({"c1": {"font": "x"}})
    assert e and "malla de peces C1" in e[0] and "55be2999" in e[0]


# ── mb10a_03: la plantilla ─────────────────────────────────────────────────────────────────

def test_mb10a_03_obre_sense_errors_i_el_desat_ho_conserva_tot():
    p = _neudet_c1()
    form = CF.de_fitxer(p, marca=True)
    assert CF._errors(form) == []
    out = yaml.safe_load(CF.to_yaml_i_avisos(form, original=p)[0])
    orig = yaml.safe_load(p.read_text(encoding="utf-8"))
    assert out["domini"]["c1"] == orig["domini"]["c1"]
    assert out["etapes"] == orig["etapes"]
    assert out["domini"]["c1"]["nz"] == 7 and len(out["domini"]["c1"]["bases"]) == 3


def test_el_recompte_de_mb10a_03_es_el_de_neudet():
    p = _neudet_c1()
    r = CK.compta(p.read_text(encoding="utf-8"))
    assert r["n"] == 600 and r["tongades"] == [{"nom": "c1", "recompte": 600}]         # {mostres: 600, llavor: 20261130} de 8448
    sense = yaml.safe_load(p.read_text(encoding="utf-8"))
    sense["domini"].pop("c1")
    with pytest.raises(ValueError, match=r"domini\.c1"):
        CK.compta(yaml.safe_dump(sense, allow_unicode=True, sort_keys=False))


def _tongada(f):
    return f["etapes"]["S1"]["tongades"][0]


@pytest.mark.parametrize("nom, retoc, tros", [
    ("nz", lambda f: f["domini"]["c1"].update(nz=6), "nz"),
    ("materials", lambda f: f["domini"]["c1"].update(materials=["PE", "Steel"]), "materials"),
    ("clau_desconeguda", lambda f: f["domini"]["c1"].update(inventada=1), "inventada"),
    ("variant", lambda f: f["domini"]["c1"]["bases"][0].update(variant="no_hi_es"), "variant"),
    ("rot", lambda f: f["domini"]["c1"]["bases"][0]["orbites"][0].update(rot=45), "rot"),
    ("orbita_tipus", lambda f: f["domini"]["c1"]["bases"][0]["orbites"][0].update(tipus="z"), "tipus"),
    ("sense_bases", lambda f: f["domini"]["c1"].update(bases=[]), "bases"),
    ("sense_c1", lambda f: f["domini"].pop("c1"), "demana `domini.c1`"),
    ("sense_col_locacio", lambda f: f["domini"].pop("col_locacio"), "col_locacio"),
    ("sense_rho", lambda f: f["domini"]["bloc"].pop("densitat_gcm3"), "densitat_gcm3"),
    ("dos_tipus", lambda f: _tongada(f).update(tipus=["lnd_252399", "he3_x"]), "un sol tipus"),
    ("eix_x", lambda f: _tongada(f).update(eix="x"), "només z"),
    ("inventari", lambda f: _tongada(f).update(inventari=[1]), "no admet inventari"),
])
def test_cada_regla_de_c1_porta_el_missatge_de_neudet(nom, retoc, tros):
    p = _neudet_c1()
    form = CF.de_fitxer(p, marca=True)
    retoc(form)
    errs = [e for e in CF._errors(form) if tros in e]
    assert errs, (nom, CF._errors(form))
    if nom in ("sense_c1", "dos_tipus", "eix_x"):
        assert "generadors.py:" in errs[0] or "fitxa.py:" in errs[0]


def test_una_campanya_sense_c1_no_canvia(monkeypatch):
    """Una campanya sense `domini.c1` (mb10a_02, c04…) no veu cap error nou ni cap clau c1 al desat."""
    p = _neudet_c1()
    form = CF.de_fitxer(p, marca=True)
    form["domini"].pop("c1")
    form["etapes"]["S1"]["tongades"][0]["posicions"] = {"font": "punts", "punts": [{"x": 0, "y": 0, "z": 0, "tipus": ["lnd_252399"], "eix": "z"}]}
    assert not any("c1" in e for e in CF._errors(form))


# ── un candidat de mb10a_03 (neudet de veritat; ~1 min) ────────────────────────────────────────

@pytest.fixture(scope="module")
def candidat_c1():
    p = _neudet_c1()
    from neudet.disseny.campanya import Campanya
    C = Campanya(p.parent)
    valids, _ = C.candidats("S1")
    return C, valids[0][0]


def test_n_buits_es_el_nombre_de_zeros_dels_patrons_de_les_columnes(candidat_c1):
    C, c = candidat_c1
    c1 = c.params["c1"]
    assert set(c1["patrons"]) == {str(o) for o in c1["orbites"]}
    zeros = sum(c1["patrons"][str(c1["tpe_orbita"][f"t{i:02d}"])].count("0") for i in range(len(c.params["tpe"])))
    assert zeros == c1["n_buits"]
    g = GEO.geometria_de_candidat(c, C.tpe)
    assert g["params"]["c1"] == c1 and len(g["tpe"]) == len(c.params["tpe"])


@node
def test_el_js_dibuixa_la_vista_lateral_amb_les_llesques_presents_i_buides(candidat_c1):
    C, c = candidat_c1
    g = GEO.geometria_de_candidat(c, C.tpe)
    c1 = g["params"]["c1"]
    r = _js("(() => { const h = cpC1Llesques(G); const m = h.match(/data-estat=\"buit\"/g); return {n: (h.match(/data-c1-cel/g) || []).length, buits: m ? m.length : 0, svg: h.includes('data-c1-svg'), llegenda: h.includes('data-c1-llegenda')}; })()",
            "const G = " + json.dumps({"params": g["params"], "tpe": g["tpe"]}) + ";")
    assert r["n"] == 7 * len(g["tpe"]) and r["svg"] and r["llegenda"]
    assert r["buits"] >= c1["n_buits"]                                  # les cel·les buides del SVG + la llegenda


# ── JS (node) ───────────────────────────────────────────────────────────────────────────────────

def _js(expr: str, abans: str = ""):
    a = INDEX.index("const cTxt"), INDEX.index("// Dimensions aproximades d'un tub")
    c1 = INDEX.index("// C1-FORM-BEGIN"), INDEX.index("// C1-FORM-END")
    cp = INDEX.index("// CAND-POS-BEGIN"), INDEX.index("// CAND-POS-END")
    js = ("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
          + INDEX[INDEX.index("function fmtNum"):INDEX.index("// ── Neudet: els tres nivells")]
          + INDEX[a[0]:a[1]] + INDEX[c1[0]:c1[1]] + INDEX[cp[0]:cp[1]] + abans + "console.log(JSON.stringify(" + expr + "));")
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout)


PATRONS = ["1111111", "0111110", "1011101", "0011100", "1101011", "0101010", "1001001", "0001000",
           "1110111", "0110110", "1010101", "0010100", "1100011", "0100010", "1000001", "0000000"]
SCH = {"fitxer": "malla_peces.py", "nz": 7, "patrons": PATRONS, "materials": ["PE", "Air"], "orbites_tipus": ["g", "x", "y"], "orbites_rot": [0, 90],
       "linies": {"nz": 36, "claus": 332, "ctx": "generadors.py:1126", "fitxa": "fitxa.py:528"}, "ajuda": "ajuda C1"}
DOM = {"tpe": {"variants": {"parella": {}}}, "col_locacio": {}, "c1": {"font": "f", "nz": 7, "dz_cm": 10, "materials": ["PE", "Air"], "bases": [
    {"font": "b", "de": "d", "variant": "parella", "buit_parella_cm": 0, "orbites": [{"tipus": "g", "x": 16.79, "y": 8.12, "rot": 0}, {"tipus": "g", "x": 5.83, "y": 7.05, "rot": 90}]},
    {"font": "b2", "orbites": []}]}}


@node
def test_js_els_16_patrons_son_els_de_neudet_i_la_llesca_central_es_marca():
    r = _js("(() => { const h = c1PatronsHtml(S); return {n: (h.match(/data-c1-pat=/g) || []).length, pe: (h.match(/data-estat=\"PE\"/g) || []).length, "
            "cols: [...new Set([...h.matchAll(/data-c1-pat=\"(\\d+)\"/g)].map(m => m[1]))], centre: h.includes('k=3')}; })()", "const S = " + json.dumps(SCH) + ";")
    assert r["n"] == 16 * 7 and r["cols"] == PATRONS and r["centre"]
    assert r["pe"] == sum(p.count("1") for p in PATRONS)                # res d'inventat: les peces són els 1 dels patrons de neudet


@node
def test_js_l_editor_de_domini_c1_mostra_bases_orbites_i_patrons():
    h = _js("c1Html(D)", "const CP = {schema: {c1: " + json.dumps(SCH) + "}}; const D = " + json.dumps(DOM) + ";")
    assert h.count("data-c1-base=") == 2 and h.count("data-c1-orbita=") == 2
    assert "16^2" in h and "data-c1-patrons" in h and "domini.c1.bases.0.orbites.1.rot" in h
    for act in ("c1b+", "c1b-", "c1o+", "c1o-"):
        assert f'data-act="{act}"' in h
    assert "malla_peces.py:36" in h and "ajuda C1" in h


@node
def test_js_sense_domini_c1_no_surt_res_i_sense_c1_a_neudet_ho_diu():
    sch = "const CP = {schema: {c1: " + json.dumps(SCH) + "}};"
    assert _js("c1Html({})", sch) == ""
    h = _js("c1Html(D)", "const CP = {schema: {c1: null}}; const D = " + json.dumps(DOM) + ";")
    assert "panel bad" in h and "55be2999" in h


@node
def test_js_la_tongada_c1_diu_què_manca_i_no_inventa():
    ok = _js("cC1TongadaHtml()", "const CP = {schema: {c1: " + json.dumps(SCH) + "}, f: {domini: " + json.dumps(DOM) + "}};")
    assert "<b>2</b> base(s)" in ok and "16^2" in ok and "generadors.py:1126" in ok
    sense = _js("cC1TongadaHtml()", "const CP = {schema: {c1: " + json.dumps(SCH) + "}, f: {domini: {}}};")
    assert "panel bad" in sense and "domini.c1" in sense and "fitxa.py:528" in sense


def test_el_html_tracta_c1_com_a_font_sense_inventari_ni_avis_de_format_antic():
    assert "font === 'c1' ? cC1TongadaHtml()" in INDEX
    assert "font === 'malla' || font === 'tpe_lliure' || font === 'c1'" in INDEX
    assert "el.value === 'c1'" in INDEX and "act === 'c1b+'" in INDEX and "act === 'c1o-'" in INDEX
    assert "${c1Html(d)}" in INDEX
