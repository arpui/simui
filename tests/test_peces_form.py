"""test_peces_form.py — DOMINI-PECES al formulari (contracte de neudet v1.35 §31): `domini.peces` i la tongada `font: peces`.

La UI no calcula res: les claus, simetries, tipus de peça i patrons surten de `neudet.disseny.peces`; les violacions les diu
`peces.violacions_peces_yaml` (la mateixa funció que `fitxa.falten`) i es mostren tal com són. Les línies `fitxer:línia` són àncores
(`ancores_neudet.py`), mai números a mà.

Test bessó: la plantilla és la `domini.peces` de `mb10a_03p` de neudet (migració de C1; es llegeix de la versió confirmada `HEAD`, perquè
el yaml de treball pot estar a mig fusionar a neudet) i la de `c04_draft` (sense peces: no s'inventa res).
Sense neudet amb DOMINI-PECES, els tests es salten.
"""
from __future__ import annotations

import copy
import subprocess
from pathlib import Path

import pytest
import yaml
from simphy.mcgen import design as DES

from simui import ancores_neudet as ANC
from simui import campanya_form as CF


def _root() -> Path:
    try:
        DES._neudet()
        r = Path(DES.neudet_root())
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    if not (r / "src" / "neudet" / "disseny" / "peces.py").is_file():
        pytest.skip("aquest neudet no té DOMINI-PECES (peces.py)")
    return r


def _plantilla() -> dict:
    """`domini.peces` de mb10a_03p tal com és a `HEAD` de neudet (o el fitxer de treball si és net)."""
    r = _root()
    rel = "disseny/campanyes/mb10a_03p/campanya.yaml"
    out = subprocess.run(["git", "-C", str(r), "show", f"HEAD:{rel}"], capture_output=True, text=True)
    if out.returncode != 0:
        pytest.skip(f"no puc llegir {rel} de HEAD: {out.stderr[-200:]}")
    d = yaml.safe_load(out.stdout)
    if "peces" not in (d.get("domini") or {}):
        pytest.skip("mb10a_03p no porta domini.peces en aquest neudet")
    return d


def test_l_esquema_dona_les_claus_de_neudet_i_les_linies_son_les_ancores():
    r = _root()
    s = CF.schema()["peces"]
    assert s is not None
    import importlib
    P = importlib.import_module("neudet.disseny.peces")
    assert s["claus"] == list(P.CLAUS_PECES) and s["claus_opc"] == list(P.CLAUS_PECES_OPC)
    assert s["claus_posicio"] == list(P.CLAUS_POSICIO) and s["claus_posicio_opc"] == list(P.CLAUS_POSICIO_OPC)
    assert s["simetries"] == list(P.SIMETRIES) and s["tipus_peca"] == list(P.TIPUS_PECA) and s["npat"] == P.NPAT
    assert len(s["patrons_tots"]["4"]) == 16 and len(s["patrons_tots"]["7"]) == 128
    v = CF.ancores_valors()
    for k in ("PECES_CLAUS_LINIA", "PECES_VALIDA_LINIA", "PECES_CTX_LINIA", "PECES_FITXA_LINIA"):
        assert k in ANC.ANCORES and isinstance(v[k], int) and v[k] > 0
    assert s["linies"]["claus"] == v["PECES_CLAUS_LINIA"] and s["linies"]["valida"] == v["PECES_VALIDA_LINIA"]
    # cada camp que el formulari explica és una clau que neudet coneix (no s'inventa cap ajuda)
    conegudes = set(P.CLAUS_PECES) | set(P.CLAUS_POSICIO) | set(P.CLAUS_POSICIO_OPC) | {"var", "patrons"}
    assert set(s["ajuda"]) <= conegudes


def test_les_ancores_de_peces_es_troben_a_neudet():
    r = _root()
    res = CF.ancores_resoltes(r)
    assert all(res[k] is not None for k in res if k.startswith("PECES_")), {k: v for k, v in res.items() if k.startswith("PECES_")}


def test_la_plantilla_mb10a_03p_satisfa_els_checks_de_la_ui():
    d = _plantilla()
    assert CF._errors_domini_peces(d["domini"]) == []


def test_peces_i_c1_alhora_es_un_error():
    d = _plantilla()
    d["domini"]["c1"] = {"bases": []}
    e = CF._errors_domini_peces(d["domini"])
    assert any("domini.peces i domini.c1 alhora" in x for x in e)


def test_les_violacions_de_neudet_arriben_tal_com_son():
    d = _plantilla()
    dom = copy.deepcopy(d["domini"])
    dom["peces"]["simetria"] = "diagonal"
    e = CF._errors_domini_peces(dom)
    assert e and any("simetria" in x for x in e)


def test_sense_tpe_o_densitat_la_ui_ho_diu():
    d = _plantilla()
    dom = copy.deepcopy(d["domini"])
    dom.pop("tpe", None)
    dom["bloc"] = {k: v for k, v in dom["bloc"].items() if k != "densitat_gcm3"}
    e = CF._errors_domini_peces(dom)
    assert any("domini.tpe" in x for x in e) and any("densitat_gcm3" in x for x in e)


def test_una_campanya_sense_peces_no_en_diu_res():
    assert CF._errors_domini_peces({"tpe": {}}) == []


def test_la_tongada_peces_demana_domini_peces_i_un_sol_tipus_i_no_inventari():
    e = CF._errors_peces_tongada({"tipus": ["a", "b"], "inventari": {}}, "tongades[0]", {})
    assert any("domini.peces" in x for x in e) and any("un sol tipus" in x for x in e) and any("inventari" in x for x in e)
    assert CF._errors_peces_tongada({"tipus": "a"}, "t", {"peces": {}}) == []
    assert any("tipus" in x for x in CF._errors_peces_tongada({}, "t", {"peces": {}}))


# ── L'escenari expandit (un sol component per a A, B i C): `/api/campanya/escenari` = Campanya.escenari_expandit de neudet ─────────────────

import json
import shutil

from simui import api as API
from simui import campanya_check as CK

INDEX = (Path(__file__).resolve().parents[1] / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _yaml_head(camp: str) -> str:
    """El yaml d'una campanya de neudet tal com és a `HEAD` (el de treball pot estar a mig fusionar)."""
    r = _root()
    out = subprocess.run(["git", "-C", str(r), "show", f"HEAD:disseny/campanyes/{camp}/campanya.yaml"], capture_output=True, text=True)
    if out.returncode != 0:
        pytest.skip(f"no puc llegir {camp} de HEAD: {out.stderr[-200:]}")
    return out.stdout


def _escenari(camp: str, **kw):
    y = _yaml_head(camp)
    try:
        return CK.escenari(y, **kw)
    except ValueError as e:
        if "escenari_expandit" in str(e):
            pytest.skip(str(e))
        raise


def test_escenari_c_peces_mb10a_03p_dona_2_posicions_8_peces_16_tubs_i_el_hash_de_b():
    r = _escenari("mb10a_03p")
    assert (r["n_posicions"], r["n_peces"], r["n_tubs"]) == (2, 8, 16) and r["font"] == "peces"
    assert r["hash"].startswith("e44e51cb4216") and r["valid"] is True
    g = r["geometria"]
    assert len(g["tubs"]) == 16 and g["bloc"] and g["cossos"]
    assert r["cossos"] and any(not c["editable"] and c["camp_yaml"] == "derivat" for c in r["cossos"])
    assert any(c["editable"] for c in r["cossos"])


def _valors_c(patro):
    y = _yaml_head("mb10a_03p")
    ps = yaml.safe_load(y)["domini"]["peces"]["posicions"]
    return y, [{"x": p["x"], "y": p["y"], "z": p["z"], "gir": p["gir"], "patro": patro, "espai": p.get("espai_parella_cm", 0)} for p in ps]


def test_escenari_c_amb_valors_de_prova_neudet_els_aplica_i_els_revalida():
    y, v = _valors_c("1111111")
    r = CK.escenari(y, valors=v)
    assert r["hash"].startswith("e44e51cb4216") and r["valid"] and r["n_tubs"] == 16          # tot peça = el candidat de B bit a bit
    buit = CK.escenari(y, valors=_valors_c("1110111")[1])
    assert buit["hash"] != r["hash"] and len(buit["cossos"]) > len(r["cossos"])             # una llesca buida = més cossos (peça partida)
    v[0]["x"] = 999                                                                          # fora del bloc: neudet ho diu, no peta
    fora = CK.escenari(y, valors=v)
    assert fora["valid"] is False and any("surt del bloc" in x for x in fora["violacions"])


def test_valors_sense_patro_peta_amb_l_error_de_neudet_tal_com_es():
    y, v = _valors_c("1111111")
    for q in v:
        q.pop("patro")
    with pytest.raises(ValueError) as e:
        CK.escenari(y, valors=v)
    assert "patro" in str(e.value)


def test_neudet_ja_rebutja_un_patro_que_no_existeix_i_la_ui_en_porta_el_motiu():
    """Divergència TANCADA (neudet B01-RANGS, 1a4be3c0): `valors[].patro = 'zz'` ja és invàlid a neudet (abans era vàlid amb un altre hash).
    La UI no el corregeix: porta el motiu en paraules (`violacions`, que es pinta a `data-esc-violacions`) i `patrons_tots` no el té."""
    y, v = _valors_c("zz")
    r = CK.escenari(y, valors=v)
    assert r["valid"] is False and any(x.startswith("patró invàlid") and "'zz'" in x for x in r["violacions"])
    assert "zz" not in set(CF.schema()["peces"]["patrons_tots"]["7"])


@pytest.mark.parametrize("camp", ["mb10a_01", "mb10a_02"])
def test_escenari_a_i_b_surten_del_mateix_component(camp):
    r = _escenari(camp)
    assert r["nom"] and r["hash"] and r["cossos"] and r["geometria"]["bloc"]
    assert r["n_posicions"] is None and r["n_peces"] is None                    # A i B no tenen recompte de peces
    assert len(r["geometria"]["tubs"]) == r["n_tubs"] > 0
    assert r["font"] != "peces"


def test_escenari_sense_yaml_peta_en_paraules():
    with pytest.raises(ValueError, match="buit"):
        CK.escenari("  ")


def test_el_yaml_il_legible_arriba_tal_com_es():
    y = _yaml_head("mb10a_03p")
    with pytest.raises(ValueError) as e:
        CK.escenari(y.replace("domini:", "<<<<<<< HEAD\ndomini:", 1))
    assert str(e.value).strip()


def test_yaml_bloc_serialitza_sense_validar_i_diu_els_errors():
    o = {"simetria": "xy", "posicions": [{"peca": "tpe", "x": 1}]}
    t = API.campanya_yaml_bloc({"objecte": o})["text"]
    assert API.campanya_yaml_bloc({"text": t})["objecte"] == o
    with pytest.raises(ValueError, match="il·legible"):
        API.campanya_yaml_bloc({"text": "a: [1, 2"})
    with pytest.raises(ValueError, match="diccionari"):
        API.campanya_yaml_bloc({"text": "- 1\n- 2"})
    with pytest.raises(ValueError):
        API.campanya_yaml_bloc({})


def test_els_endpoints_i_el_full_els_usen():
    srv = (Path(__file__).resolve().parents[1] / "src" / "simui" / "server.py").read_text()
    assert "/api/campanya/escenari" in srv and "/api/campanya/yaml_bloc" in srv
    assert "api('/api/campanya/escenari'" in INDEX and "api('/api/campanya/yaml_bloc'" in INDEX
    assert '"peces"' in (Path(__file__).resolve().parents[1] / "src" / "simui" / "campanya_check.py").read_text()


# ── JS (node): el component d'escenari i el bloc «Peces» ───────────────────────────────────────────────────────────────────────────────────

def _js(expr: str, abans: str = ""):
    a = INDEX.index("const cTxt"), INDEX.index("// Dimensions aproximades d'un tub")
    c1 = INDEX.index("// C1-FORM-BEGIN"), INDEX.index("// C1-FORM-END")
    pc = INDEX.index("// PECES-FORM-BEGIN"), INDEX.index("// PECES-FORM-END")
    js = ("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
          "const Q = s => null; const cTongs = () => (CP.f.etapes[CP.etapa] || {}).tongades || [];"
          + INDEX[INDEX.index("function fmtNum"):INDEX.index("// ── Neudet: els tres nivells")]
          + INDEX[a[0]:a[1]] + abans + INDEX[c1[0]:c1[1]] + INDEX[pc[0]:pc[1]] + "console.log(JSON.stringify(" + expr + "));")
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout)


def _cp(font="peces", **extra):
    f = {"domini": {"peces": {"simetria": "xy", "simetria_z": True, "patrons_per_defecte": "tots",
                              "posicions": [{"peca": "tpe", "x": 1, "y": 2, "z": 0, "eix": "z", "gir": 0}]}},
         "etapes": {"S1": {"tongades": [{"nom": "t", "posicions": {"font": font}}]}}}
    return "var CP = " + json.dumps({"f": f, "etapa": "S1", **extra}) + ";"


def _res(**kw):
    r = {"nom": "p8P", "hash": "e44e51cb4216abcd", "n_posicions": 2, "n_peces": 8, "n_tubs": 16, "font": "peces", "tongada": "c1", "etapa": "S1",
         "avisos": [], "violacions": [], "posicions": [{"x": 1, "y": 2, "z": 0, "gir": 0, "patro": "1111111", "espai": 0}],
         "cossos": [{"component": "tpe", "nom": "tpe_0", "forma": "caixa", "material": "PE", "mides_cm": [10, 7, 70], "pos_cm": [1, 2, 0], "eix": "z",
                     "camp_yaml": "domini.peces.posicions.0", "editable": True},
                    {"component": "tpe", "nom": "tpe_1", "forma": "caixa", "material": "PE", "mides_cm": [10, 7, 70], "pos_cm": [-1, 2, 0], "eix": "z",
                     "camp_yaml": "derivat", "editable": False, "deriva_de": "tpe_0"}]}
    r.update(kw)
    return r


@node
def test_js_la_fitxa_diu_el_recompte_i_distingeix_editable_de_derivat():
    h = _js("escResHtml(R, 'peces')", _cp() + "var R = " + json.dumps(_res()) + ";")
    assert "2 posicions → 8 peces → 16 tubs" in h and "e44e51cb4216" in h and "data-esc-dib" in h
    assert h.count('data-editable="si"') == 1 and h.count('data-editable="no"') == 1
    assert "no editable aquí" in h and "derivat de tpe_0" in h and "data-esc-valors" in h


@node
def test_js_a_i_b_no_tenen_recompte_de_peces_ni_candidat_de_prova():
    r = _res(n_posicions=None, n_peces=None, font="malla", posicions=[], n_tubs=10)
    h = _js("escResHtml(R, 'malla')", _cp("malla") + "var R = " + json.dumps(r) + ";")
    assert "10 tubs" in h and "posicions →" not in h and "data-esc-valors" not in h


@node
def test_js_avisos_i_violacions_de_neudet_tal_com_son():
    h = _js("escResHtml(R, 'peces')", _cp() + "var R = " + json.dumps(_res(avisos=["massa <tubs>"], violacions=["fora del bloc"])) + ";")
    assert "data-esc-avisos" in h and "massa &lt;tubs&gt;" in h and "data-esc-violacions" in h and "fora del bloc" in h


@node
def test_js_la_vista_diu_l_error_de_neudet_i_c1_es_dibuixa_amb_el_seu_selector():
    err = _js("escVistaHtml()", _cp() + "CP.esc = {error: '⛔ neudet diu <això>'};")
    assert "data-esc-error" in err and "&lt;això&gt;" in err
    c1 = _js("escVistaHtml()", _cp("c1"))
    assert "muntant" in c1 and "data-esc-lent" in c1                           # una font que no és «peces»: neudet genera tots els candidats (pot trigar)
    assert "data-c1-bases-vista" not in c1 and "data-c1-bases-det" not in c1   # la vista antiga de bases ja no hi és: un sol gràfic (Albert 1-12)
    assert "muntant" in _js("escVistaHtml()", _cp())


@node
def test_js_els_controls_de_l_escenari_per_font():
    peces = _js("escCtlHtml()", _cp())
    assert "data-esc-cand" not in peces and "data-esc-viu" in peces
    punts = _js("escCtlHtml()", _cp("punts"))
    assert "data-esc-cand" in punts


@node
def test_js_la_tongada_per_defecte_es_la_primera_de_peces():
    cp = _cp().replace('"posicions": {"font": "peces"}', '"posicions": {"font": "peces"}')
    r = _js("[escIx(), escFont()]", "var CP = " + json.dumps({"f": {"domini": {}, "etapes": {"S1": {"tongades": [
        {"nom": "a", "posicions": {"font": "punts"}}, {"nom": "b", "posicions": {"font": "peces"}}]}}}, "etapa": "S1"}) + ";")
    assert r == [1, "peces"]


@node
def test_js_el_formulari_de_peces_te_taula_ajuda_yaml_i_recompte():
    sch = {"peces": {"tipus_peca": ["tpe"], "simetries": ["cap", "x", "y", "xy"], "npat": 7, "limit_tubs_avis": 16,
                     "patrons_tots": {"4": ["0000000", "1111111"], "7": ["0000000"]}, "linies": {"claus": 44, "valida": 107, "ctx": 1180, "fitxa": 540},
                     "ajuda": {k: "ajuda " + k for k in ["x", "y", "z", "var", "eix", "gir", "patrons", "espai_parella_cm", "simetria", "simetria_z", "patrons_per_defecte"]}}}
    d = {"peces": {"simetria": "xy", "simetria_z": True, "patrons_per_defecte": "tots",
                   "posicions": [{"peca": "tpe", "x": 1, "y": 2, "z": 0, "eix": "z", "gir": [0, 90], "espai_parella_cm": {"de": 0, "a": 3}}]}}
    h = _js("pecesHtml(D)", "var CP = " + json.dumps({"schema": sch}) + "; var D = " + json.dumps(d) + ";")
    assert "data-pc-pos=\"0\"" in h and 'data-pc-yaml-det' in h and 'id="pc-yaml"' in h and "data-pc-compte" in h and 'data-pc-ajuda' in h
    assert 'value="0, 90"' in h and 'value="0..3"' in h and "ajuda espai_parella_cm" in h and 'data-act="pc+"' in h and 'data-act="pc-"' in h
    assert "Patrons possibles (2" in h
    sense = _js("pecesHtml(D)", "var CP = {schema: {}}; var D = " + json.dumps(d) + ";")
    assert "encara no el coneix" in sense


@node
def test_js_el_parseig_dels_camps_de_posicio():
    r = _js("[pcParseJ('0'), pcParseJ('0, 90'), pcParseJ('0..90'), pcParseJ(''), pcParsePatrons('tots'), pcParsePatrons('0101010, 1111111'), pcDeText({de:0,a:3}), pcDeText([0,90])]")
    assert r == [0, [0, 90], {"de": 0, "a": 90}, None, "tots", ["0101010", "1111111"], "0..3", "0, 90"]


@node
def test_js_var_admet_nombre_o_rang_asimetric_de_a():
    """B01-RANGS (neudet 1a4be3c0): `var_x|var_y|var_z` és un nombre n (= ±n) o un rang `{de, a}`; la taula els llegeix i els torna tal com són."""
    sch = {"peces": {"tipus_peca": ["tpe"], "simetries": ["cap"], "npat": 7, "limit_tubs_avis": 16, "patrons_tots": {"7": ["0000000"]},
                     "linies": {}, "ajuda": {"var": "ajuda var"}}}
    d = {"peces": {"simetria_z": False, "posicions": [{"peca": "tpe", "x": 11.97, "y": 4.27, "z": 0, "var_x": {"de": -3, "a": 0}, "var_y": 2.5,
                                                    "eix": "z"}]}}
    h = _js("pecesHtml(D)", "var CP = " + json.dumps({"schema": sch}) + "; var D = " + json.dumps(d) + ";")
    assert 'data-p="peces.posicions.0.var_x" data-t="jval"' in h.replace("domini.", "") or 'var_x" data-t="jval"' in h
    assert 'value="-3..0"' in h and 'value="2.5"' in h and "[object Object]" not in h
    r = _js("[pcParseJ('-3..0'), pcParseJ('2.5'), pcDeText({de: -3, a: 0}), pcDeText(2.5)]")
    assert r == [{"de": -3, "a": 0}, 2.5, "-3..0", "2.5"]


@node
def test_js_un_patro_que_neudet_no_llista_s_avisa_sense_corregir_res():
    sch = {"peces": {"npat": 7, "patrons_tots": {"7": ["1111111", "0000000"]}, "ajuda": {}, "linies": {}}}
    ps = [{"x": 1, "y": 2, "z": 0, "gir": 0, "patro": "zz", "espai": 0}, {"x": 1, "y": 2, "z": 0, "gir": 0, "patro": "1111111", "espai": 0}]
    h = _js("escValorsHtml(R)", _cp() + "CP.schema = " + json.dumps(sch) + "; var R = " + json.dumps(_res(posicions=ps)) + ";")
    assert "data-esc-patro-mal" in h and "<code>zz</code>" in h and 'value="zz"' in h and "posició 1:" in h and "2: <code>1111111" not in h
    bo = _js("escValorsHtml(R)", _cp() + "CP.schema = " + json.dumps(sch) + "; var R = " + json.dumps(_res(posicions=ps[1:])) + ";")
    assert "data-esc-patro-mal" not in bo
