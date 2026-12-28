"""test_passos_campanya_ui.py — Laboratori · «Campanya pas a pas» (contracte `neudet_passos_v1`).

Què es fixa
-----------
- **Test bessó:** es llegeixen els fitxers reals de `fin_caixa_01` (`NEUDET_ROOT/disseny/campanyes/fin_caixa_01/passos/`):
  set passos, amb els estats que diu el seu índex (des de neudet f6259901, tots fets); s'obre el darrer que no és pendent. El cas
  «pendent» es prova amb una còpia on el 7è s'hi posa a mà.
- **La UI no calcula res:** el lector només passa el que hi ha a les fitxes. La mida del tub surt del catàleg de neudet
  (`Rcan`), i el `radi` de la geometria és el de la **corona** (distància a la font), no el del tub: divergència fixada.
- **Les altres campanyes no canvien:** només surten les que tenen `passos/index.json`.
- **Res en silenci:** un `schema` o un `tipus` desconeguts viatgen amb un avís amb el nom i la resta es veu igual; un
  índex il·legible peta amb on mirar.
- El tros pur de la pàgina (`PASSOS-UI`) s'executa amb node sobre les fitxes reals.
"""
from __future__ import annotations

import json
import re
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import api, passos_campanya as PC  # noqa: E402
from simui.esp3_ui import Esp3Error  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
_NEU = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
real = pytest.mark.skipif(not (_NEU / PC.CAMP_REL / "fin_caixa_01" / PC.PASSOS_DIR / PC.INDEX_FITXER).is_file(),
                          reason="no hi ha neudet amb fin_caixa_01/passos/ (branca claude/task-6jn58g)")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")

_STUB = (
    "const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
    "const fmtNum = x => { if(x === null || x === undefined || Number.isNaN(x)) return '—'; if(x === 0) return '0';"
    " const a = Math.abs(x); return (a < 1e-3 || a >= 1e4) ? x.toExponential(2) : String(Number(x.toPrecision(4))); };"
    "const e3K = x => String(x);"
    "const Q = () => null, QA = () => [];"
    "const api = () => { throw new Error('la vista de passos no demana res al pintar'); };"
)


def _js(expr: str, payload, tmp_path: Path):
    """Executa el tros pur `PASSOS-UI` de la pàgina amb `R` = payload."""
    a, b = INDEX.index("// PASSOS-UI-BEGIN"), INDEX.index("// PASSOS-UI-END")
    js = (_STUB + INDEX[a:b].split("\n", 1)[1]
          + "const R = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));"
          + "console.log(JSON.stringify(" + expr + "));")
    fit, pgs = tmp_path / "ps.json", tmp_path / "ps.js"
    fit.write_text(json.dumps(payload), encoding="utf-8")
    pgs.write_text(js, encoding="utf-8")
    p = subprocess.run(["node", str(pgs), str(fit)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-2000:]
    return json.loads(p.stdout)


@pytest.fixture(scope="module")
def tot():
    return PC.passos("fin_caixa_01")


# ── el test bessó, amb els fitxers reals ─────────────────────────────────────────────────────────────
@real
def test_fin_caixa_01_set_passos_amb_els_estats_reals(tot):
    idx = json.loads((_NEU / PC.CAMP_REL / "fin_caixa_01" / PC.PASSOS_DIR / PC.INDEX_FITXER).read_text(encoding="utf-8"))
    assert [p["id"] for p in tot["passos"]] == [e["id"] for e in sorted(idx["passos"], key=lambda e: e["ordre"])]
    ordre = sorted(idx["passos"], key=lambda e: e["ordre"])
    assert [p["estat"] for p in tot["passos"]] == [e["estat"] for e in ordre]
    assert [p["estat_text"] for p in tot["passos"]] == [e["estat"].replace("_", " ") for e in ordre]   # text, no només color
    # el pas 5 diu que la porta és invalidada (és d'on ho llegeix el comparador del perfil)
    assert any("invalidada" in x for x in tot["passos"][4]["fitxa"]["surt"])
    assert tot["regla"] == idx["regla"] and tot["titol"] == idx["titol"]
    assert not tot["avisos"] and all(not p["avisos"] for p in tot["passos"])


@real
def test_obre_el_darrer_pas_que_no_es_pendent(tot):
    assert tot["obre"] == max(i for i, p in enumerate(tot["passos"]) if p["estat"] != "pendent")


@real
def test_la_procedencia_neta_es_citable_i_ve_de_meta_json(tot):
    assert tot["citable"] is True and tot["avisos_meta"] == []
    assert tot["meta"]["git"]["neudet"]["dirty"] is False


@real
def test_les_vistes_reals_son_dels_tres_tipus_i_no_porten_avisos(tot):
    tipus = {v["tipus"] for p in tot["passos"] if p["fitxa"] for v in p["fitxa"]["vistes"]}
    assert tipus == {"corbes", "taula", "geometria"}
    for p in tot["passos"]:
        for v in (p["fitxa"] or {}).get("vistes", []):
            assert "avis" not in v and "avis_escala" not in v, (p["id"], v.get("titol"))


@real
def test_la_fitxa_conserva_els_camps_de_neudet_sense_tocar_res(tot):
    p2 = tot["passos"][1]
    f = json.loads((_NEU / PC.CAMP_REL / "fin_caixa_01" / PC.PASSOS_DIR / p2["fitxer"]).read_text(encoding="utf-8"))
    for k_ui, k in (("fet", "fet"), ("surt", "surt"), ("aprenem", "aprenem"), ("limits", "limits"),
                    ("seguent", "seguent"), ("fonts", "fonts")):
        assert p2["fitxa"][k_ui] == f[k]
    # les sèries de les corbes passen tal com són (la UI no les recalcula)
    corbes = [v for v in p2["fitxa"]["vistes"] if v["tipus"] == "corbes"][0]
    orig = [v for v in f["vistes"] if v["tipus"] == "corbes"][0]
    assert corbes["series"] == orig["series"] and corbes["ratlles_y"] == orig["ratlles_y"]


@real
def test_els_pendents_porten_la_pregunta_i_cap_figura(tot):
    for p in [p for p in tot["passos"] if p["estat"] == "pendent"]:
        assert p["pregunta"]
        assert p["fitxa"]["vistes"] == [] and p["fitxa"]["fet"] == [] and p["fitxa"]["aprenem"] is None


@real
def test_geometria_la_mida_del_tub_es_del_cataleg_i_el_radi_es_de_la_corona(tot):
    g = [v for v in tot["passos"][1]["fitxa"]["vistes"] if v["tipus"] == "geometria"][0]
    cat = json.loads((_NEU / PC.CATALEG_REL).read_text(encoding="utf-8"))["tubs"]
    rcan = {t["nom"]: t["Rcan"] for t in cat}
    assert {k: v["Rcan"] for k, v in g["cataleg"].items()} == {k: rcan[k] for k in g["cataleg"]}
    # DIVERGÈNCIA fixada: `tubs[].radi` (9/18/28 cm) és la distància a la font; el radi del tub (1,27 cm) és al catàleg
    assert {t["radi"] for t in g["tubs"]} == {9, 18, 28}
    assert rcan["lnd_252285"] == 1.27
    # i cada tub és a la distància que diu `radi` (la xifra de la fitxa no s'inventa)
    for t in g["tubs"]:
        assert abs((t["x"] ** 2 + t["y"] ** 2) ** 0.5 - t["radi"]) < 0.6, t


@real
def test_la_llista_porta_fin_caixa_01_i_cap_campanya_sense_passos():
    ll = api.passos_llista()["campanyes"]
    ids = [c["id"] for c in ll]
    assert "fin_caixa_01" in ids
    for c in (_NEU / PC.CAMP_REL).iterdir():
        if c.is_dir():
            assert (c.name in ids) == (c / PC.PASSOS_DIR / PC.INDEX_FITXER).is_file()


# ── la pàgina, amb node, sobre les fitxes reals ──────────────────────────────────────────────────────
@real
@node
def test_pagina_els_set_passos_en_linia_amb_estat_en_text(tot, tmp_path):
    h = _js("psLinia(R, R.obre)", tot, tmp_path)
    assert h.count('data-pas="') == 7 and h.count('aria-current="step"') == 1
    assert f'data-pas="{tot["obre"]}"' in h.split('aria-current="step"')[0].rsplit("<li>", 1)[1]
    for e in ("fet", "en curs", "pendent"):
        assert h.count(f">{e}<") == sum(p["estat_text"] == e for p in tot["passos"])


@real
@node
def test_pagina_pas_2_geometria_amb_corones_i_corbes_de_la_fitxa(tot, tmp_path):
    h = _js("psPas(R, 1)", tot, tmp_path)
    for c in ("tubs a 9 cm de la font", "tubs a 18 cm de la font", "tubs a 28 cm de la font"):
        assert c in h
    assert h.count("<circle") == 18 and "<polyline" in h and "escala log" in h   # 18 tubs; N en log
    assert "Neutrons emesos" in h and "Límits" in h and "Pas següent" in h
    assert "Què hem fet" in h and "Què surt" in h and "Què n&#39;aprenem" in h or "Què n'aprenem" in h
    # l'ordre del contracte: pregunta, què hem fet, vistes, què surt, què n'aprenem, límits, següent, fonts
    ordre = [h.index(x) for x in ("Pregunta", "Què hem fet", "ps-vista", "Què surt", "Límits", "Pas següent", "Fonts a neudet")]
    assert ordre == sorted(ordre)


@real
@node
def test_pagina_pas_4_els_dos_finalistes_i_amb_les_seves_corones(tot, tmp_path):
    h = _js("psPas(R, 3)", tot, tmp_path)
    assert h.count("<circle") == 36 and "Candidat I" in h and "Candidat A" in h   # 18 tubs per finalista
    for c in (9, 15, 18, 30):   # A
        assert f"tubs a {c} cm de la font" in h
    for c in ("14,5", "17,5", "28", "31"):   # I: la fitxa les porta amb decimals
        assert f"tubs a {c} cm de la font" in h or f"tubs a {c.replace(',', '.')} cm de la font" in h
    assert "<table" in h


@real
@node
def test_pagina_pendent_diu_encara_no_s_ha_fet_i_mostra_la_pregunta(tot, tmp_path):
    d = json.loads(json.dumps(tot))   # fin_caixa_01 ja no té cap pas pendent: se n'hi posa un a la còpia
    d["passos"][6].update(estat="pendent", estat_text="pendent")
    d["passos"][6]["fitxa"].update(vistes=[], fet=[], surt=[], aprenem=None)
    h = _js("psPas(R, 6)", d, tmp_path)
    assert "Encara no s&#39;ha fet" in h or "Encara no s'ha fet" in h
    assert tot["passos"][6]["pregunta"].split()[0] in h and "Límits" in h


@node
def test_pagina_boto_del_perfil_nomes_si_la_fitxa_porta_detector(tmp_path):
    base = {"estat": "fet", "estat_text": "fet", "pregunta": "p", "titol": "t", "avisos": []}
    f = {"fet": [], "surt": [], "aprenem": None, "limits": [], "seguent": None, "fonts": [], "vistes": []}
    d = {"passos": [dict(base, ordre=2, fitxa=dict(f, detector=None)), dict(base, ordre=3, fitxa=dict(f, detector="c1"))]}
    sense, amb = _js("psPas(R, 0)", d, tmp_path), _js("psPas(R, 1)", d, tmp_path)
    assert "data-perfil" not in sense and "Perfil de capacitat" not in sense and "falta el camp" not in sense
    assert 'data-perfil="c1"' in amb and "Obre el perfil de c1" in amb


@node
def test_pagina_s_obre_la_campanya_vigent_i_sense_cap_com_abans(tmp_path):
    cs = [{"id": "a"}, {"id": "fin_caixa_01", "vigent": False}, {"id": "fin_caixa_02", "vigent": True}]
    assert _js("psPerDefecte(R)", cs, tmp_path) == "fin_caixa_02"
    assert _js("psPerDefecte(R)", cs[:2], tmp_path) == "fin_caixa_01"
    assert _js("psPerDefecte(R)", cs[:1], tmp_path) == "a"


def test_llista_passa_el_camp_vigent(tmp_path, monkeypatch):
    idx = {"schema": PC.SCHEMA_INDEX, "campanya": "c1", "titol": "C1", "vigent": True, "passos": []}
    _faux(tmp_path, monkeypatch, index=idx)
    assert PC.llista()["campanyes"][0]["vigent"] is True
    _faux(tmp_path / "b", monkeypatch)
    assert PC.llista()["campanyes"][0]["vigent"] is False


def _geo(radis):
    return {"tipus": "geometria", "bloc": [70, 70, 80], "forat": [10, 10], "cataleg": {},
            "tubs": [{"x": r, "y": 0, "z": 0, "tipus": "t", "radi": r} for r in radis]}


def _colors(h):
    return re.findall(r'<circle [^>]*fill="([^"]+)"', h)


@node
def test_pagina_fins_a_8_radis_un_color_per_radi_i_llegenda_per_radi(tmp_path):
    h = _js("psGeometria(R)", _geo([9, 12, 15, 18, 21, 24, 27, 30]), tmp_path)
    assert _colors(h) == ["#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#b07aa1", "#76b7b2", "#edc949", "#9c755f"]
    assert h.count("tubs a 9 cm de la font") == 2 and "ps-barra" not in h and "corona" not in h


@node
def test_pagina_9_radis_o_mes_escala_continua_sense_colors_repetits(tmp_path):
    for radis in ([8.1, 10, 12, 14, 16, 18, 20, 22, 27.9], [8 + 0.5 * k for k in range(18)]):
        h = _js("psGeometria(R)", _geo(radis), tmp_path)
        c = _colors(h)
        assert len(c) == len(radis) == len(set(c))
        assert "ps-barra" in h and "corona" not in h
        llegenda = h.split("</svg>")[1]
        for r in (radis[0], radis[-1]):                                  # coma decimal
            assert f"tubs a {f'{r:g}'.replace('.', ',')} cm de la font" in llegenda
        assert llegenda.count("cm de la font") == 2


@real
@node
@pytest.mark.skipif(not (_NEU / PC.CAMP_REL / "fin_caixa_02" / PC.PASSOS_DIR / PC.INDEX_FITXER).is_file(),
                    reason="no hi ha neudet amb fin_caixa_02/passos/")
def test_pagina_fin_caixa_02_cap_geometria_repeteix_color_entre_radis(tmp_path):
    n = 0
    for p in PC.passos("fin_caixa_02")["passos"]:
        for v in (p["fitxa"] or {}).get("vistes", []):
            if v["tipus"] != "geometria":
                continue
            parelles = set(zip([t["radi"] for t in v["tubs"]], _colors(_js("psGeometria(R)", v, tmp_path))))
            assert len({c for _, c in parelles}) == len({r for r, _ in parelles}), v["titol"]
            n += len({r for r, _ in parelles}) > 8
    assert n, "cap geometria amb més de 8 radis: el cas que es volia provar ja no hi és"


@node
def test_pagina_cap_cel_la_buida_i_un_avis_si_la_vista_no_es_pot_dibuixar(tmp_path):
    h = _js("psTaula({columnes: ['a', 'b'], files: [[1, null], ['', 'x']]})", {}, tmp_path)
    assert h.count("sense dada a la fitxa") == 2
    h = _js("psVista({tipus: 'mapa3d', titol: 'Una vista nova', avis: \"tipus de vista desconegut: 'mapa3d'\"})", {}, tmp_path)
    assert "mapa3d" in h and "panel warn" in h and "Una vista nova" in h


@node
def test_pagina_avisos_de_procedencia_no_neta(tmp_path):
    d = {"campanya": "x", "titol": "X", "regla": {}, "citable": False, "avisos_meta": ["la procedència és bruta"],
         "avisos": [], "passos": [{"ordre": 1, "titol": "t", "estat": "fet", "estat_text": "fet", "pregunta": "p",
                                   "avisos": [], "fitxa": None}]}
    h = _js("psTot(R, 0)", d, tmp_path)
    assert "la procedència és bruta" in h


@real
@node
def test_pagina_capcalera_mostra_regla_text_i_no_objectes(tmp_path, tot):
    """L'objectiu que s'ensenya és `regla.text` (mai l'eficiència mitjana); la tolerància i N_comuna es llegeixen bé."""
    r = tot["regla"]
    h = _js("psTot(R, 0)", tot, tmp_path)
    assert r["text"] in h.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
    for malament in ("[object Object]", "undefined", "NaN"):
        assert malament not in h
    assert f"tolerància relativa {r['tolerancia']['relativa']}" in h and f"mínima {r['tolerancia']['minima']}" in h
    assert "neutrons emesos" in h
    assert "Objectiu:" in h   # l'eficiència mitjana només hi surt dins del text de la regla («no és cap objectiu»)


# ── avisos i errors del lector (amb un neudet de mentida) ────────────────────────────────────────────
def _faux(tmp_path, monkeypatch, index=None, pas=None):
    neu = tmp_path / "neu"
    d = neu / PC.CAMP_REL / "c1" / PC.PASSOS_DIR
    d.mkdir(parents=True)
    (neu / "src" / "neudet" / "disseny").mkdir(parents=True)   # el que `neudet_root()` exigeix per creure's que és neudet
    idx = index or {"schema": PC.SCHEMA_INDEX, "campanya": "c1", "titol": "C1", "regla": {}, "passos": [
        {"id": "01", "ordre": 1, "titol": "u", "estat": "fet", "pregunta": "?", "fitxer": "01.json"}]}
    (d / PC.INDEX_FITXER).write_text(json.dumps(idx), encoding="utf-8")
    if pas is not None:
        (d / "01.json").write_text(json.dumps(pas), encoding="utf-8")
    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    return neu


def _fitxa(**kw):
    f = {"schema": PC.SCHEMA_PAS, "campanya": "c1", "id": "01", "ordre": 1, "titol": "u", "estat": "fet", "pregunta": "?",
         "fet": ["a"], "surt": [], "aprenem": None, "limits": [], "seguent": None, "vistes": [], "fonts": []}
    f.update(kw)
    return f


def test_tipus_de_vista_desconegut_avisa_amb_el_nom_i_la_resta_es_veu(tmp_path, monkeypatch):
    _faux(tmp_path, monkeypatch, pas=_fitxa(vistes=[
        {"tipus": "mapa3d", "titol": "nova", "que_mires": "x"},
        {"tipus": "taula", "titol": "t", "que_mires": "y", "columnes": ["a"], "files": [["1"]]}]))
    t = PC.passos("c1")
    v = t["passos"][0]["fitxa"]["vistes"]
    assert "mapa3d" in v[0]["avis"] and "avis" not in v[1] and t["passos"][0]["fitxa"]["fet"] == ["a"]


def test_schema_desconegut_avisa_amb_el_nom_i_no_atura(tmp_path, monkeypatch):
    _faux(tmp_path, monkeypatch, index={"schema": "neudet_passos_v9", "campanya": "c1", "titol": "C1", "regla": {}, "passos": [
        {"id": "01", "ordre": 1, "titol": "u", "estat": "fet", "pregunta": "?", "fitxer": "01.json"}]},
        pas=_fitxa(schema="neudet_pas_v7"))
    t = PC.passos("c1")
    assert any("neudet_passos_v9" in a for a in t["avisos"])
    assert any("neudet_pas_v7" in a for a in t["passos"][0]["avisos"]) and t["passos"][0]["fitxa"]["fet"] == ["a"]


def test_sense_meta_no_es_citable(tmp_path, monkeypatch):
    _faux(tmp_path, monkeypatch, pas=_fitxa())
    t = PC.passos("c1")
    assert t["citable"] is False and t["avisos_meta"]


def test_estat_que_no_quadra_mana_l_index_i_es_diu(tmp_path, monkeypatch):
    _faux(tmp_path, monkeypatch, pas=_fitxa(estat="pendent"))
    p = PC.passos("c1")["passos"][0]
    assert p["estat"] == "fet" and any("mana l'índex" in a for a in p["avisos"])


def test_fitxa_que_falta_no_atura_el_pas(tmp_path, monkeypatch):
    _faux(tmp_path, monkeypatch)   # sense 01.json
    p = PC.passos("c1")["passos"][0]
    assert p["fitxa"] is None and "01.json" in p["avisos"][0]


def test_estat_invalid_peta_amb_on_mirar(tmp_path, monkeypatch):
    _faux(tmp_path, monkeypatch, index={"schema": PC.SCHEMA_INDEX, "passos": [
        {"id": "01", "ordre": 1, "titol": "u", "estat": "fet?", "pregunta": "?", "fitxer": "01.json"}]})
    with pytest.raises(Esp3Error, match="NEUDET_ROOT"):
        PC.passos("c1")


def test_campanya_sense_passos_no_surt_ni_es_pot_obrir(tmp_path, monkeypatch):
    neu = _faux(tmp_path, monkeypatch, pas=_fitxa())
    (neu / PC.CAMP_REL / "altra").mkdir()
    assert [c["id"] for c in PC.llista()["campanyes"]] == ["c1"]
    with pytest.raises(Esp3Error, match="no té vista de passos"):
        PC.passos("altra")
    with pytest.raises(Esp3Error, match="no vàlid"):
        PC.passos("../c1")


def test_tub_que_no_es_al_cataleg_es_dibuixa_sense_escala_i_es_diu(tmp_path, monkeypatch):
    neu = _faux(tmp_path, monkeypatch, pas=_fitxa(vistes=[{
        "tipus": "geometria", "titol": "g", "que_mires": "m", "bloc": [70, 70, 80], "forat": [7, 7, 80], "font": [0, 0, 0],
        "tubs": [{"x": 9, "y": 0, "z": 0, "tipus": "tub_estrany", "radi": 9}]}]))
    v = PC.passos("c1")["passos"][0]["fitxa"]["vistes"][0]
    assert "tub_estrany" in v["avis_escala"]


def test_rutes_de_l_api(tmp_path, monkeypatch):
    _faux(tmp_path, monkeypatch, pas=_fitxa())
    assert api.passos_llista()["campanyes"][0]["id"] == "c1"
    assert api.passos("c1")["passos"][0]["id"] == "01"
    srv = (ROOT / "src" / "simui" / "server.py").read_text(encoding="utf-8")
    assert "/api/passos/llista" in srv and "/api/passos" in srv


# ── què és fix i què és lliure (`parametres` de l'índex) ─────────────────────────────────────────────
def _index_real(camp):
    f = _NEU / PC.CAMP_REL / camp / PC.PASSOS_DIR / PC.INDEX_FITXER
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}


@node
@pytest.mark.parametrize("camp, lliures", [("fin_caixa_01", 2), ("fin_caixa_02", 4)])
def test_pagina_parametres_dels_fitxers_reals(camp, lliures, tmp_path):
    idx = _index_real(camp)
    if "parametres" not in idx:
        pytest.skip(f"el neudet de NEUDET_ROOT no porta `parametres` a {camp} (branca claude/festive-wright-29pcdd)")
    tot = PC.passos(camp)
    assert tot["parametres"] == idx["parametres"] and not tot["avisos"]
    h = _js("psTot(R, 0)", tot, tmp_path)
    bloc = h[h.index('<details class="ps-par" open>'):h.index("</details>")]
    assert bloc.count('class="ps-lliure"') == bloc.count(">lliure<") == lliures
    assert bloc.count("<li") == len(idx["parametres"])
    titols = re.findall(r"<h6>(.*?)</h6>", bloc)
    assert titols == ["He-3", "Caixa de PE", "Finestres", "Font"]
    for p in idx["parametres"]:
        assert p["nom"].split("'")[0] in bloc
    assert h.index("Objectiu:") < h.index("ps-par") < h.index("ps-linia")


def _idx_param(**kw):
    return dict({"schema": PC.SCHEMA_INDEX, "campanya": "c1", "titol": "C1", "regla": {}, "passos": [
        {"id": "01", "ordre": 1, "titol": "u", "estat": "fet", "pregunta": "?", "fitxer": "01.json"}]}, **kw)


@node
def test_parametre_amb_estat_grup_o_clau_desconeguts_avisa_i_la_resta_es_veu(tmp_path, monkeypatch):
    _faux(tmp_path, monkeypatch, pas=_fitxa(), index=_idx_param(parametres=[
        {"grup": "he3", "nom": "Tubs", "estat": "mig", "valor": "18"},
        {"grup": "sostre", "nom": "Sostre", "estat": "fix", "valor": "no"},
        {"grup": "font", "nom": "Font", "estat": "lliure"}]))
    t = PC.passos("c1")
    a = " ".join(t["avisos"])
    assert "'mig'" in a and "'sostre'" in a and "['valor']" in a
    h = _js("psTot(R, 0)", t, tmp_path)
    assert ">mig<" in h and "Grup desconegut: sostre" in h and "sense dada a la fitxa" in h
    assert h.count('class="ps-lliure"') == 1 and "ps-linia" in h


@node
def test_index_sense_parametres_no_pinta_res_ni_avisa(tmp_path, monkeypatch):
    _faux(tmp_path, monkeypatch, pas=_fitxa(), index=_idx_param())
    t = PC.passos("c1")
    assert t["parametres"] is None and not any("paràmetre" in a or "`parametres`" in a for a in t["avisos"])
    h = _js("psTot(R, 0)", t, tmp_path)
    assert "ps-par" not in h and "fix i què és lliure" not in h


@node
def test_gas_color_per_lectura(tmp_path):
    g = _geo([8, 8, 12, 14])
    g.update(forat=[0,0], forat_radi_cm=2)
    for t,j in zip(g["tubs"], [1,2,1,2]):
        t["lectura"] = j
    h = _js("psGeometria(R)",g,tmp_path)
    assert _colors(h)[-4:] == ["#4e79a7","#f28e2b"]*2
    assert h.count("lectura 1")==3 and "forat de radi 2 cm" in h


@node
def test_sense_forat_es_diu_i_no_es_pinta_un_zero(tmp_path):
    g = _geo([8, 8, 12, 14])
    g.update(forat=[0, 0], forat_radi_cm=0)
    h = _js("psGeometria(R)", g, tmp_path)
    assert "sense forat" in h and "0 × 0" not in h and "forat cilíndric" not in h


@node
@pytest.mark.parametrize("lectures", [[1, 2, 1, None], [0, 1, 0, 1]])
def test_una_lectura_que_falta_o_comenca_per_zero_s_avisa(tmp_path, lectures):
    g = _geo([8, 8, 12, 14])
    abans = _js("psGeometria(R)", g, tmp_path)
    for t, j in zip(g["tubs"], lectures):
        if j is not None:
            t["lectura"] = j
    h = _js("psGeometria(R)", g, tmp_path)
    assert _colors(h) == _colors(abans) and "no per lectura" in h and "no per lectura" not in abans


# ── vista `visor` (handoff 2026-12-28): la pàgina de neudet dins d'un iframe ─────────────────────────
_VISOR = {"tipus": "visor", "titol": "He-3 i talls", "que_mires": "x", "fitxer": PC.VISOR_REL, "alt_px": 1500}


def _faux_visor(tmp_path, monkeypatch, fitxer=True, **vista):
    neu = _faux(tmp_path, monkeypatch, pas=_fitxa(vistes=[{**_VISOR, **vista}]))
    if fitxer:
        d = neu / PC.CAMP_REL / "c1" / "visor"
        d.mkdir()
        (d / "visor.html").write_bytes(b"<p>visor</p>")
    return neu


def test_visor_porta_adreca_i_la_ruta_serveix_el_fitxer_amb_la_politica_del_lab_cp(tmp_path, monkeypatch):
    from simui import atles_cp
    _faux_visor(tmp_path, monkeypatch)
    v = PC.passos("c1")["passos"][0]["fitxa"]["vistes"][0]
    assert v["url"] == "/lab/campanya/c1/visor" and "avis" not in v
    codi, cos, tipus, caps = PC.visor("c1")
    assert (codi, cos, tipus) == (200, b"<p>visor</p>", "text/html; charset=utf-8")
    assert caps == {"Content-Security-Policy": atles_cp.POLICY, "X-Content-Type-Options": "nosniff"}


def test_campanya_sense_visor_avisa_on_es_i_la_ruta_dona_404(tmp_path, monkeypatch):
    _faux_visor(tmp_path, monkeypatch, fitxer=False)
    v = PC.passos("c1")["passos"][0]["fitxa"]["vistes"][0]
    assert "url" not in v and "marc_visor.py c1" in v["avis"]
    codi, cos, _, _ = PC.visor("c1")
    assert codi == 404 and "marc_visor.py" in cos.decode()


@pytest.mark.parametrize("id_", ["..", ".", "", "../c1", "c1/..", "a\\b", "%2e%2e"])
def test_visor_amb_un_id_que_no_es_una_campanya_no_serveix_res(tmp_path, monkeypatch, id_):
    neu = _faux_visor(tmp_path, monkeypatch)
    (neu / "disseny" / "visor").mkdir()
    (neu / "disseny" / "visor" / "visor.html").write_bytes(b"fora")   # on aniria a parar `..`
    codi, cos, _, _ = PC.visor(id_)
    assert codi == 404 and b"fora" not in cos


def test_visor_no_serveix_un_enllac_ni_un_altre_fitxer(tmp_path, monkeypatch):
    neu = _faux_visor(tmp_path, monkeypatch, fitxer=False)
    d = neu / PC.CAMP_REL / "c1" / "visor"
    d.mkdir()
    (tmp_path / "secret").write_bytes(b"secret")
    (d / "visor.html").symlink_to(tmp_path / "secret")
    assert PC.visor("c1")[0] == 404
    v = PC._vista({**_VISOR, "fitxer": "../campanya.yaml"}, {}, "c1")
    assert "url" not in v and PC.VISOR_REL in v["avis"]


def test_la_ruta_del_visor_per_http(tmp_path, monkeypatch):
    import threading
    import urllib.request
    from http.server import ThreadingHTTPServer

    from simui.server import Handler
    _faux_visor(tmp_path, monkeypatch)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/lab/campanya/c1/visor") as r:
            assert r.read() == b"<p>visor</p>" and r.headers["X-Content-Type-Options"] == "nosniff"
            assert r.headers["Content-Security-Policy"].startswith("sandbox allow-scripts")
    finally:
        srv.shutdown()
        srv.server_close()


@node
def test_pagina_visor_iframe_aillat_amb_l_alcada_de_neudet_i_enllac_per_obrir_lo_sol(tmp_path):
    h = _js("psVista(R)", {**_VISOR, "url": "/lab/campanya/c1/visor"}, tmp_path)
    assert 'sandbox="allow-scripts"' in h and 'src="/lab/campanya/c1/visor"' in h and "height:1500px" in h
    assert 'target="_blank"' in h and "Obre'l sol" in h
    assert "<iframe" not in _js("psVista(R)", {**_VISOR, "avis": "no hi és"}, tmp_path)


@pytest.mark.skipif(not (_NEU / PC.CAMP_REL / "fin_caixa_03" / PC.VISOR_REL).is_file(),
                    reason="no hi ha neudet amb fin_caixa_03/visor/ (branca claude/festive-wright-29pcdd)")
def test_fin_caixa_03_porta_el_visor_sense_avisos():
    vs = [v for p in PC.passos("fin_caixa_03")["passos"] for v in (p["fitxa"] or {}).get("vistes", [])
          if v.get("tipus") == "visor"]
    assert vs and all(v["url"] == "/lab/campanya/fin_caixa_03/visor" and "avis" not in v for v in vs)
    assert PC.visor("fin_caixa_03")[0] == 200
