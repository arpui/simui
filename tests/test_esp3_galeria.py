"""test_esp3_galeria.py — LAB-D3C: el banc de geometries d'una campanya d'ESP-3 al Laboratori (només lectura).

Font: `NEUDET_ROOT/disseny/campanyes/<id>/` amb `geometries.json`, `resultats/R_*/R.npz` i els agregats de
`resultats/<subdir>/*.json`. La campanya pilot real que llista geometries és
`disseny/campanyes/c_d3c/` (20 geometries × 2 realitzacions independents); l'esquema del banc
(`esp3_d3c_geometries_v1`) el escriu neudet.

Què es fixa
-----------
- La detecció és genèrica: una carpeta és una campanya si té demanda i **una de les dues** estructures de
  detectores (`agrupacions.json` o `geometries.json`). Cap id concret codificat al lector.
- `geometries()` valida el banc sense inventar res: claus, quadre de longituds, ids únics. Els camps
  `proxy_*` viatgen etiquetats i no es confonen amb una FOM de transport.
- `banc()` uneix cada exportació amb la seva geometria pel `geometria_id` que escriu la pròpia fitxa; el
  que no quadra surt a `fora_del_banc` amb el motiu, mai es descarta en silenci.
- `matriu()` llegeix l'`npz` amb `numpy` i atura si hi falta `E`, `R` o `sig`: no'n dedueix cap.
- **Divergència fixada:** dins d'una mateixa exportació, `R.json` diu «xarxa B1» i `R.meta.json` diu
  «B1g». Les dues coses es mostren; no s'unifiquen aquí (regla de CLAUDE.md: la divergència queda escrita).
- **Test bessó:** el tros pur de la pàgina s'executa amb node sobre la payload real i la galeria pinta les
  20 geometries amb els 24 tubs de cadascuna, agafa la selecció de neudet (no una llista fixa), mostra
  `G_fiable` tal qual i diu on seria el diàmetre dels tubs i la posició al rànquing en lloc de calcular-los.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import esp3_campanya as EC  # noqa: E402
from simui import esp3_galeria as EG  # noqa: E402
from simui.esp3_ui import Esp3Error  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
_SERVER = (ROOT / "src" / "simui" / "server.py").read_text(encoding="utf-8")
_NEU = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
_D3C = _NEU / EC.CAMP_REL / "c_d3c"
real = pytest.mark.skipif(not (_D3C / EC.GEOMETRIES_FITXER).is_file(),
                          reason="no hi ha neudet amb la campanya que llista geometries")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _faux_banc(tmp_path: Path) -> Path:
    """Un arbre mínim de neudet amb una campanya que llista geometries, sense dependre del que hi hagi a
    la màquina: una geometria, dos tubs, dues realitzacions i un agregat."""
    neu = tmp_path / "neudet"
    (neu / "src" / "neudet" / "disseny").mkdir(parents=True)   # el que exigeix `simphy.mcgen.design.neudet_root`
    camp = neu / EC.CAMP_REL / "fauna"
    (camp / "resultats" / "d3b").mkdir(parents=True)
    (camp / "resultats" / "R_G01_r1").mkdir(parents=True)
    (camp / "resultats" / "R_G01_r2").mkdir(parents=True)
    (camp / EC.DEMANDA_FITXER).write_text("id: fauta_v1\n", encoding="utf-8")
    (camp / "campanya.yaml").write_text(
        "domini:\n  bloc:\n    material: PE\n    mides_cm: [30, 30, 80]\n"
        "  font:\n    tipus: iso\n    pos_cm: [-70, 0, 0]\n", encoding="utf-8")
    (camp / EC.GEOMETRIES_FITXER).write_text(json.dumps({
        "schema": "esp3_d3c_geometries_v1", "G_fiable": "no_calculat", "avis": "cerca exploratòria",
        "geometries": [{"id": "G01", "familia": "original", "descripcio": "fauta",
                        "posicions": [[-12.0, -12.0], [12.0, 12.0]],
                        "noms_tubs": ["x-12.00_y-12.00", "x+12.00_y+12.00"],
                        "k4_geometric": [0, 1], "mides_k4": [1, 1], "proxy_lnG_inf_min": 1.0}]}),
        encoding="utf-8")
    (camp / "resultats" / "d3b" / "d3b.json").write_text(json.dumps(
        {"G_fiable": "no_calculat", "avis": "fauta",
         "taula": [{"id": "G01", "familia": "original", "id_R": ["R_G01_r1", "R_G01_r2"],
                    "r1": {"G_inf_min": 1e-6, "N_req": None, "N_req_tipus": "inassolible",
                           "finestra_G_inf": 0, "finestres": [{"finestra": 0, "G_min": 1e-9,
                                                               "estat": "limitacio_sistematica",
                                                               "limitant": "fissio[T=1.3]"}]},
                    "r2": {"G_inf_min": 2e-6, "N_req": None, "N_req_tipus": "inassolible",
                           "finestra_G_inf": 1, "finestres": []}}]}), encoding="utf-8")
    return neu


# ── Detecció genèrica ─────────────────────────────────────────────────────────────────────────────────────
def test_una_carpeta_amb_geometries_surt_a_la_llista(tmp_path, monkeypatch):
    """Una campanya sense `agrupacions.json` però amb `geometries.json` és una campanya: surt i ho diu."""
    neu = _faux_banc(tmp_path)
    (neu / EC.CAMP_REL / "seleccio_nomes").mkdir(parents=True)
    (neu / EC.CAMP_REL / "seleccio_nomes" / EC.DEMANDA_FITXER).write_text("id: fauta_v1\n", encoding="utf-8")
    (neu / EC.CAMP_REL / "seleccio_nomes" / EC.AGRUPACIONS_FITXER).write_text(
        json.dumps({"tubs": {}, "agrupacions": {}}), encoding="utf-8")
    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    c = {x["id"]: x for x in EC.campanyes()["campanyes"]}
    assert set(c) == {"fauna", "seleccio_nomes"}
    assert c["fauna"]["te_geometries"] is True and c["fauna"]["te_seleccio"] is False
    assert c["seleccio_nomes"]["te_geometries"] is False and c["seleccio_nomes"]["te_seleccio"] is False
    # `te_seleccio` és la selecció §7.1, no l'estructura de detectores: sense ella la campanya surt igual
    assert c["fauna"]["seleccio_rel"] is None and any("selecció" in m for m in c["fauna"]["motius"])
    assert c["fauna"]["geometries_rel"].endswith(EC.GEOMETRIES_FITXER)
    assert c["seleccio_nomes"]["geometries_rel"] is None


def test_sense_cap_estructura_de_detectores_no_surte(tmp_path, monkeypatch):
    neu = _faux_banc(tmp_path)
    (neu / EC.CAMP_REL / "buida").mkdir(parents=True)
    (neu / EC.CAMP_REL / "buida" / EC.DEMANDA_FITXER).write_text("id: fauta_v1\n", encoding="utf-8")
    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    assert [c["id"] for c in EC.campanyes()["campanyes"]] == ["fauna"]


def test_el_lector_de_la_galeria_no_codifica_cap_campanya(tmp_path):
    """Genèric per a futures campanyes de disseny: cap id concret al lector ni a la vista."""
    for fitxer in ("esp3_campanya.py", "esp3_galeria.py"):
        cos = (ROOT / "src" / "simui" / fitxer).read_text(encoding="utf-8")
        for id_ in ("c_ref", "c_d3c", "G01", "G13"):
            assert id_ not in cos, f"{fitxer} codifica {id_}: qualsevol banc de geometries ha de valdre"


# ── Lectura del banc ──────────────────────────────────────────────────────────────────────────────────────
def test_geometries_valida_el_banc_sense_inventar(tmp_path, monkeypatch):
    neu = _faux_banc(tmp_path)
    ruta = neu / EC.CAMP_REL / "fauna" / EC.GEOMETRIES_FITXER
    doc = json.loads(ruta.read_text(encoding="utf-8"))

    def re_escriu(canvia):
        d = json.loads(json.dumps(doc))
        canvia(d["geometries"][0])
        ruta.write_text(json.dumps(d), encoding="utf-8")

    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    g = EC.geometries("fauna")
    assert g["n_geometries"] == 1 and g["ids"] == ["G01"] and g["G_fiable"] == "no_calculat"
    # els camps proxy es llisten com a tals: són estratificació prèvia, no una FOM de transport
    assert g["proxy_prefix"] == ["proxy_lnG_inf_min"]
    re_escriu(lambda g: g.pop("posicions"))
    with pytest.raises(Esp3Error) as exc:
        EC.geometries("fauna")
    assert "posicions" in str(exc.value) and EC.GEOMETRIES_FITXER in str(exc.value)   # MAI INVENTIS
    re_escriu(lambda g: g.update({"noms_tubs": ["a"], "k4_geometric": [0, 1]}))
    with pytest.raises(Esp3Error) as exc:
        EC.geometries("fauna")
    assert "no quadra el nombre de tubs" in str(exc.value)
    ruta.write_text(json.dumps({"geometries": [dict(doc["geometries"][0], id="G01"),
                                                 dict(doc["geometries"][0])]}), encoding="utf-8")
    with pytest.raises(Esp3Error, match="repetits"):
        EC.geometries("fauna")


def test_domini_diu_on_buscar_si_no_hi_es(monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    with pytest.raises(Esp3Error) as exc:
        EC.domini("no_hi_es")
    assert "NEUDET_ROOT" in str(exc.value) and EC.CAMP_REL in str(exc.value)


@pytest.mark.parametrize("dolent", ["../../etc", "a/b", "..", "", "."])
def test_un_directori_de_resultat_fora_es_rebutja(dolent):
    with pytest.raises(Esp3Error):
        EG.matriu("fauna", dolent)


@real
def test_el_banc_real_es_llegeix_sencera(monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    assert g["falten"] == [], f"el banc real ha de llegir-se sencer, falta: {g['falten']}"
    assert g["geometries"]["n_geometries"] == 20 and len(set(g["geometries"]["ids"])) == 20
    assert g["geometries"]["G_fiable"] == "no_calculat"        # viatja literal, no es posa un valor nou
    assert g["geometries"]["proxy_prefix"]                       # els proxy es reconeixen com a tals
    assert g["domini"]["bloc"]["mides_cm"] == [30, 30, 80]
    # cada geometria té 24 tubs, 24 noms i 24 kanals: la UI pinta 24 punts i no'n perd cap
    for geo in g["geometries"]["doc"]["geometries"]:
        assert len(geo["posicions"]) == len(geo["noms_tubs"]) == len(geo["k4_geometric"]) == 24, geo["id"]
        assert sorted(set(geo["k4_geometric"])) == [0, 1, 2, 3] and sorted(geo["mides_k4"]) == [6, 6, 6, 6]
    # els agregats es llisten per patró i cap fitxa `R_*` no es duplica com a agregat
    noms = [a["fitxer"] for a in g["agregats"]]
    assert "d3b.json" in noms and not any(n.startswith("R.") for n in noms)


def api_galeria(id_: str):
    from simui import api
    return api.esp3_galeria(id_)


def api_matriu(id_: str, dir_: str):
    from simui import api
    return api.esp3_matriu(id_, dir_)


@real
def test_el_banc_unioni_les_exportacions_amb_la_seva_geometria(monkeypatch):
    """La unió la fa el backend pel `geometria_id` de la fitxa: la UI no reconstrueix cap nom de directori."""
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    bn = g["banc"]
    assert bn["fora_del_banc"] == [], "cap exportació hauria de quedar fora del banc sense dir-ho"
    assert bn["realitzacions"] == ["r1", "r2"]
    assert set(bn["per_geometria"]) == set(g["geometries"]["ids"])
    for gid, exps in bn["per_geometria"].items():
        assert len(exps) == 2 and all(e["npz"] for e in exps), gid
        assert {e["etiqueta"] for e in exps} == {"r1", "r2"}, gid     # les dues realitzacions, mai barrejades
        for e in exps:
            assert e["geometria_id"].startswith(gid + "_"), (gid, e)


@real
def test_la_matriu_real_es_llegeix_de_l_npz(monkeypatch):
    """`E`, `R` i `sig` surten de l'`npz` tal com els va escriure neudet: cap valor recalculat aquí."""
    import numpy as np
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    dir_ = g["banc"]["per_geometria"]["G01"][0]["dir"]
    m = api_matriu("c_d3c", dir_)
    z = np.load(_D3C / "resultats" / dir_ / "R.npz", allow_pickle=False)
    assert m["claus_npz"] == ["E", "R", "sig"] and (m["n_tubs"], m["nE"]) == (24, 28)
    assert m["R"][0][0] == z["R"][0][0].item() and m["sig"][3][7] == z["sig"][3][7].item()
    assert m["E"][0] == z["E"][0].item() and m["E"][-1] == z["E"][-1].item()
    assert m["fitxa"]["geometria_id"].startswith("G01_")


def test_un_npz_sense_claus_atura_i_diu_què_hi_ha(tmp_path, monkeypatch):
    neu = _faux_banc(tmp_path)
    import numpy as np
    np.savez(neu / EC.CAMP_REL / "fauna" / "resultats" / "R_G01_r1" / "R.npz", E=np.zeros(2))
    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    with pytest.raises(Esp3Error) as exc:
        EG.matriu("fauna", "R_G01_r1")
    assert "'R'" in str(exc.value) and "R.npz" in str(exc.value)     # diu què falta i on és


@real
def test_la_divergencia_b1_i_b1g_queda_escrita(monkeypatch):
    """Dins d'una exportació, `R.json` diu «xarxa B1» i `R.meta.json` diu «B1g» (alias històric).
    Les dues fonts es mostren tal com són: aquí no s'unifiquen (CLAUDE.md: la divergència queda fixada)."""
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    dir_ = g["banc"]["per_geometria"]["G01"][0]["dir"]
    m = api_matriu("c_d3c", dir_)
    assert "B1" in str(m["fitxa"]["normalitzacio"]["motor"])
    assert "B1g" in str(m["meta"]["extra"]["que"])
    assert m["fitxa"]["normalitzacio"]["motor"] != m["meta"]["extra"]["que"]


@real
def test_les_provenancies_es_moisten_tals_i_no_s_unifiqueixen(monkeypatch):
    """Divergència fixada: els agregats de la campanya es van generar amb l'arbre net i les fitxes per
    exportació no (`campanya.yaml` sense commatar). Les dues provenances viatgen amb el seu avís; la UI no
    les unifica ni en fa una mitjana — cadascuna es cita pel seu camí."""
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    for a in g["agregats"]:
        assert isinstance(a["citables"], tuple) and len(a["citables"]) == 2, a["rel"]
        assert a["meta"], a["rel"]
    for exps in g["banc"]["per_geometria"].values():
        for e in exps:
            m = api_matriu("c_d3c", e["dir"])
            assert m["meta"], "la fitxa de cada exportació porta la seva pròpia provenance"
            assert "git" in m["meta"], m["meta"].keys()


# ── Provenance bruta del banc (el que demana el coordinador: que es vegi) ─────────────────────────────────
def _exportacio(neu: Path, tag: str, dirty: bool, commit: str = "494d359263eb" * 4):
    """Escriu una fitxa `R_*` mínima amb el seu `.meta.json`: `dirty` marca si l'arbre de neudet tenia
    canvis sense commatar en generar-la (el cas de les 40 R de la campanya pilot)."""
    d = neu / EC.CAMP_REL / "fauna" / "resultats" / f"R_G01_{tag}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "R.json").write_text(json.dumps({
        "schema": "resposta_tubs_v1", "id_R": f"R_G01_{tag}", "geometria_id": f"G01_{tag}@b1",
        "noms_tubs": ["x-12.00_y-12.00", "x+12.00_y+12.00"], "n_tubs": 2, "nE": 3,
        "normalitzacio": {"motor": "xarxa B1"}}), encoding="utf-8")
    (d / "R.meta.json").write_text(json.dumps({
        "schema": "meta_v1", "git": {"neudet": {"commit": commit, "dirty": dirty,
                                                "dirty_files": ["disseny/campanyes/fauna/campanya.yaml"]
                                                if dirty else []}}}), encoding="utf-8")


def test_la_provenanca_bruta_es_llegeix_del_meta_i_es_resumeix(tmp_path, monkeypatch):
    """Cada exportació porta la seva provenance i el banc en fa un resum: la vista ho pot dir de cara
    sense recórrer les exportacions una a una, i sense decidir res aquí."""
    neu = _faux_banc(tmp_path)
    _exportacio(neu, "r1", dirty=True)
    _exportacio(neu, "r2", dirty=True)
    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    b = EG.galeria("fauna")["banc"]
    assert b["bruts"]["n_exportacions"] == 2 and b["bruts"]["n_brutes"] == 2
    assert sorted(b["bruts"]["bruts"]) == ["R_G01_r1", "R_G01_r2"]
    assert len(b["bruts"]["avis"]) == 1 and len(b["bruts"]["avis"][0]["dirs"]) == 2
    assert "bruta" in b["bruts"]["avis"][0]["avis"]
    assert b["bruts"]["repos"] == [{"repo": "neudet", "commit": "494d359263eb" * 4,
                                    "fitxers": ["disseny/campanyes/fauna/campanya.yaml"]}]
    for exps in b["per_geometria"].values():
        for e in exps:
            assert e["citables"] is False and e["avis"], e


def test_una_exportacio_neta_no_es_com_bruta(tmp_path, monkeypatch):
    """El resum no és sempre «tot és brut»: una exportació amb l'arbre net compte com a citable."""
    neu = _faux_banc(tmp_path)
    _exportacio(neu, "r1", dirty=True)
    _exportacio(neu, "r2", dirty=False)
    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    b = EG.galeria("fauna")["banc"]
    assert b["bruts"]["n_brutes"] == 1 and b["bruts"]["bruts"] == ["R_G01_r1"]
    per_dir = {e["dir"]: e for exps in b["per_geometria"].values() for e in exps}
    assert per_dir["R_G01_r1"]["citables"] is False and per_dir["R_G01_r2"]["citables"] is True


def test_l_acceptacio_nomes_cobreix_el_commit_quadant(tmp_path, monkeypatch):
    """Albert va acceptar unes exportacions **concretes** (les generades al commit `494d359263eb`). La nota
    s'adjunta només si tot el banc és d'aquell commit: una campanya futura amb provenance bruta diferent no
    s'ha d'endur una acceptació que no li va dirigida."""
    neu = _faux_banc(tmp_path)
    _exportacio(neu, "r1", dirty=True, commit="494d359263eb")
    _exportacio(neu, "r2", dirty=True, commit="494d359263eb")
    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    b = EG.galeria("fauna")["banc"]["bruts"]
    assert b["acceptacio"] == EG.ACCEPTACIO_PROVENANCE
    assert b["acceptacio"]["annex"] is None, "l'annex encara no és publicat: no s'inventa cap enllaç"

    # quan neudet publica l'annex al directori de la campanya, el camí surt sol: no hi ha cap campanya
    # escrivida al codi, el camí es deriva del directori que ja es llegeix.
    (neu / EC.CAMP_REL / "fauna" / EG.PROCEDENCIA_REL).write_text("# annex\n", encoding="utf-8")
    b = EG.galeria("fauna")["banc"]["bruts"]
    assert b["acceptacio"]["annex"] == f"{EC.CAMP_REL}fauna/{EG.PROCEDENCIA_REL}"

    _exportacio(neu, "r3", dirty=True, commit="000000000000")
    b = EG.galeria("fauna")["banc"]["bruts"]
    assert b["n_brutes"] == 3 and b["acceptacio"] is None, "una sola exportació d'altre commit ho trenca tot"


@real
def test_totes_les_exportacions_reals_porten_la_provenanca_bruta(monkeypatch):
    """Facte fixat: les R de la campanya pilot es van generar amb `campanya.yaml` sense commatar. La UI ho
    mostra; qui ho descommata és neudet. El test no fixa cap nombre de directoris, sinó que **totes** van
    brutes i totes pel mateix motiu."""
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    b = g["banc"]["bruts"]
    assert b["n_exportacions"] == b["n_brutes"] and b["n_exportacions"] > 0
    assert sorted(b["bruts"]) == sorted(e["dir"] for exps in g["banc"]["per_geometria"].values() for e in exps)
    assert len(b["repos"]) == 1, "un sol motiu compartit per totes les exportacions"
    r = b["repos"][0]
    assert r["repo"] == "neudet" and r["fitxers"], r
    assert any("campanya.yaml" in f for f in r["fitxers"]), r
    # Albert les ha acceptades com a citables el 21-12 (tauler de neudet `bf76ca62`): el banc és exactament
    # el que ell va acceptar, així que la nota hi va, i ara neudet ha publicat l'annex al directori de la
    # campanya: el camí que es mostra és el de veritat, no un inventat.
    assert {k: v for k, v in b["acceptacio"].items() if k != "annex"} == {
        k: v for k, v in EG.ACCEPTACIO_PROVENANCE.items() if k != "annex"}
    assert b["acceptacio"]["annex"] == g["rel"] + EG.PROCEDENCIA_REL
    assert (_NEU / b["acceptacio"]["annex"]).is_file()
    for exps in g["banc"]["per_geometria"].values():
        for e in exps:
            assert e["citables"] is False and e["bruts"], e["dir"]


# ── Test bessó de la galeria ──────────────────────────────────────────────────────────────────────────────
def _js_gal(expr: str, r: dict, tmp_path: Path):
    """Executa el tros pur de la pàgina amb `E3_GAL` posat a la payload de `/api/esp3/galeria`."""
    a, b = INDEX.index("// ESP3-UI-BEGIN"), INDEX.index("// ESP3-UI-END")
    js = ("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
          "const fmtNum = x => { if(x === null || x === undefined || Number.isNaN(x)) return '—'; if(x === 0) return '0';"
          " const a = Math.abs(x); return (a < 1e-3 || a >= 1e4) ? x.toExponential(2) : String(Number(x.toPrecision(4))); };"
          "const Q = () => null, QA = () => [];"
          "const CSS = {escape: s => String(s)};"
          + INDEX[a:b].split("\n", 1)[1]
          + "const R = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));"
          "E3_GAL = R;"
          "E3_GAL_MAT = R._matrius || {};"
          "console.log(JSON.stringify(" + expr + "));")
    fit = tmp_path / "galeria.json"
    fit.write_text(json.dumps(r), encoding="utf-8")
    # El programa també va a un fitxer: el tros pur de la pàgina (ara amb el banc C-FAST dins) no cap a
    # l'argv d'un `node -e`.
    pgs = tmp_path / "galeria.js"
    pgs.write_text(js, encoding="utf-8")
    p = subprocess.run(["node", str(pgs), str(fit)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-1500:]
    return json.loads(p.stdout)


@real
@node
def test_besso_la_galeria_pinta_els_24_tubs_de_cada_geometria(tmp_path, monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    html = _js_gal("e3GalCel(E3_GAL.geometries.doc.geometries[0], {})", g, tmp_path)
    assert html.count("<circle") == 24, "un tub per posició: ni'n perd cap ni'n inventa"
    geo = g["geometries"]["doc"]["geometries"][0]
    for nom in geo["noms_tubs"]:
        assert nom in html, nom                      # els ids reals dels tubs hi han d'aparèixer
    assert "font" in html                            # la direcció lateral de la font, marcada


@real
@node
def test_besso_la_selecció_inicial_es_la_de_neudet(tmp_path, monkeypatch):
    """Les geometries assenyalades les tria neudet (`variabilitat.assenyalades`), no una llista de la UI."""
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    ass = _js_gal("e3GalAssenyalades()", g, tmp_path)
    var = next(a for a in g["agregats"] if a["fitxer"] == "variabilitat.json")["doc"]
    assert ass == list(var["assenyalades"])
    assert "G13" in ass and "G01" in ass


@real
@node
def test_besso_l_escalat_de_les_geometries_es_comu_i_no_distorsion(tmp_path, monkeypatch):
    """Un sol marc per a totes les miniatures i la mateixa escala als dos eixos: els tubs no es deformen."""
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    mk = _js_gal("e3GalMarc()", g, tmp_path)
    assert mk["mida"] == [30, 30, 80]                     # el bloc del domini, tal com l'escriu neudet
    assert abs(mk["ex"] - mk["ey"]) < 1e-9                # escala igual als dos eixos
    assert mk["ex"] >= 15.0                               # el bloc de 30 cm hi cabu sense retallar


@real
@node
def test_besso_la_taula_r1_r2_porta_els_valors_de_neudet(tmp_path, monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    html = _js_gal("e3GalTaulaR12(null)", g, tmp_path)
    d3b = next(a for a in g["agregats"] if a["fitxer"] == "d3b.json")["doc"]
    for fila in d3b["taula"]:
        assert fila["id"] in html, fila["id"]
    # el que neudet escriu com a «inassolible» i el `N_req` nul viatgen literals: cap 0 al seu lloc
    assert "inassolible" in html and "no disponible" in html
    assert "limitacio_sistematica" in html
    # les finestres surten numerades com les numera neudet: no s'hi infereix cap vora en MeV
    assert "índex" not in html or "no s'infereix" in html


def test_la_galeria_diu_on_són_el_diàmetre_i_el_rànquing():
    """El que no és al contracte es diu on seria, no es calcula: MAI INVENTIS.

    El panell dels forats es pinta des del DOM, però els dos forats del banc de geometries han de quedar
    escrits a la pàgina amb el camí on neudet els escriuria.
    """
    assert "Diàmetre dels tubs" in INDEX and EC.GEOMETRIES_FITXER in INDEX
    assert "Posició al rànquing" in INDEX and "top_a" in INDEX
    assert "infereixen" in INDEX                         # cap vora de finestra inventada des de `domini`
    assert "no_calculat" in INDEX                        # `G_fiable` viatja tal qual


@real
@node
def test_besso_les_corbes_porten_un_punt_per_tub_i_per_energia(tmp_path, monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    dir_ = g["banc"]["per_geometria"]["G01"][0]["dir"]
    m = api_matriu("c_d3c", dir_)
    g2 = {**g, "_matrius": {dir_: m}}
    html = _js_gal("e3GalCorba(E3_GAL_MAT['" + dir_ + "'], {noms: e3GalGeo()[0].noms_tubs})", g2, tmp_path)
    assert html.count("<path") == 24, "una corba per tub"
    assert html.count("<title>") == 24


@real
@node
def test_besso_el_panell_de_provenanca_bruta_es_veu(tmp_path, monkeypatch):
    """El coordinador demana que es vegi: les R brutes, i ara també l'acceptació d'Albert. El panell surt
    amb el recompte real del banc, el repo, el commit i el fitxer sense commatar — tot llegit del
    `.meta.json`, res inventat."""
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    html = _js_gal("e3GalBruts()", g, tmp_path)
    b = g["banc"]["bruts"]
    assert "PROVENIÈNCIA BRUTA" in html
    assert f"{b['n_brutes']} de {b['n_exportacions']} exportacions" in html
    r = b["repos"][0]
    assert r["repo"] in html and r["commit"][:12] in html
    for f in r["fitxers"]:
        assert f in html, f
    assert "sense commatar" in html                # el «dirty» es continua mostrant tal com és
    # i no es diu quan no n'hi ha: sense brut, cap panell
    net = {**g, "banc": {**g["banc"], "bruts": {"n_brutes": 0}}}
    assert _js_gal("e3GalBruts()", net, tmp_path) == ""


@real
@node
def test_besso_la_nota_de_l_acceptacio_d_albert(tmp_path, monkeypatch):
    """Albert ha acceptat les 40 R el 21-12 (tauler de neudet `bf76ca62`): el panell ho diu amb les seves
    paraules, cita la font i enllaça l'annex de procedència que neudet ja publica dins la campanya."""
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    a = g["banc"]["bruts"]["acceptacio"]
    html = _js_gal("e3GalBruts()", g, tmp_path)
    assert "Acceptat per Albert el 21-12-2026" in html
    assert "annex de procedència" in html
    assert "bf76ca62" in html, "la font de la decisió es cita, no es deixa com a fait divers"
    assert "no són citables" not in html, "ja no és el veredicte: l'acceptació ha canviat el títol"
    assert f'href="{a["annex"]}"' in html, "l'enllaç és el camí que escriu neudet, no un inventat"
    assert "neudet encara no el publica" not in html

    # en una campanya sense annex publicat, la nota ho diu i no s'inventa cap enllaç
    g2 = {**g, "banc": {**g["banc"], "bruts": {**g["banc"]["bruts"],
            "acceptacio": {**a, "annex": None}}}}
    html2 = _js_gal("e3GalBruts()", g2, tmp_path)
    assert "neudet encara no el publica" in html2 and "<a href" not in html2


def test_el_panell_de_provenanca_es_pinta_abans_de_cap_xifra():
    """Ha de quedar visible abans de la galeria i de les corbes, no amagat al peu."""
    pinta = INDEX.index("function e3GaleriaPinta(){")
    assert INDEX.index("out.push(e3GalBruts());", pinta) < INDEX.index('grid-template-columns:repeat(auto-fill', pinta)
    assert "data-gal-bruts" in INDEX and "PROVENIÈNCIA BRUTA" in INDEX


# ── L'export que neudet escriu per a la UI (fila ESP3-D3C-EXPORT) ──────────────────────────────────────────
def test_l_export_per_a_la_ui_es_llegeix_per_patrons_i_no_per_nom(tmp_path, monkeypatch):
    """L'export viu **fora** de `resultats/`, per això té el seu propi patró: qualsevol JSON sota
    `export_simui/` surt, sense cap nom de campanya ni de fitxer codificat. Si la campanya encara no l'ha
    fet, la llista és buida i la vista continua dient on buscar cada dada: no s'inventa res."""
    neu = _faux_banc(tmp_path)
    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    assert EG.galeria("fauna")["export"] == []

    exp = neu / EC.CAMP_REL / "fauna" / EG.EXPORT_REL
    exp.mkdir()
    (exp / "ordre_G.json").write_text(json.dumps(
        {"magnitud": "ordre_G", "n_geometries": 1,
         "geometries": [{"id": "G01", "rang_r1": 3, "rang_r2": 1, "canvi_posicio": 2}],
         "veredicte_FOM": {"FOM_estable": "no_estable",
                           "nota": "la FOM no és estable: l'ordre és una observació, no un rànquing validat"}}),
        encoding="utf-8")
    e = EG.galeria("fauna")["export"]
    assert [x["fitxer"] for x in e] == ["ordre_G.json"]
    assert e[0]["rel"] == f"{EC.CAMP_REL}fauna/{EG.EXPORT_REL}ordre_G.json"
    assert e[0]["doc"]["veredicte_FOM"]["FOM_estable"] == "no_estable"
    assert e[0]["citables"][0] is False, "sense fitxa `.meta.json` al costat, no és citable"


@real
@node
def test_besso_el_veredicte_de_la_fom_viatja_literal(tmp_path, monkeypatch):
    """El veredicte és dades de l'export, no una valoració de la UI: les quatre claus i la nota hi surten
    tal com les escriu neudet, i el top-k que ell mateix publica."""
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    ordre = next(a["doc"] for a in g["export"] if a["fitxer"] == "ordre_G.json")
    html = _js_gal("e3GalVeredicte()", g, tmp_path)
    assert "Veredicte de la FOM" in html
    for k, v in ordre["veredicte_FOM"].items():
        assert str(v) in html, (k, v)
    assert ", ".join(ordre["top4_r1"]) in html and ", ".join(ordre["top4_r2"]) in html
    # sense export, cap veredicte: la vista no n'inventa cap
    assert _js_gal("e3GalVeredicte()", {**g, "export": []}, tmp_path) == ""


@real
@node
def test_besso_les_columnes_de_ranquing_son_les_de_l_export(tmp_path, monkeypatch):
    """«Canvi de posició» i els rànquings són els camps `rang_r1`, `rang_r2` i `canvi_posicio` de
    `ordre_G.json`: es citen. Sense l'export, les columnes i l'ordenació no hi són."""
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    ordre = next(a["doc"] for a in g["export"] if a["fitxer"] == "ordre_G.json")
    taula = _js_gal("e3GalTaulaR12(null)", g, tmp_path)
    assert "rang r1" in taula and "canvi de posició" in taula
    for gid in ("G13", "G01"):
        fila = taula.split(f"<b>{gid}</b>", 1)[1].split("</tr>", 1)[0]
        o = next(x for x in ordre["geometries"] if x["id"] == gid)
        assert str(o["rang_r1"]) in fila and str(o["rang_r2"]) in fila, gid
        assert str(o["canvi_posicio"]) in fila, gid
    assert len(ordre["geometries"]) == taula.count("<tr") - 1, "una fila per geometria, ni'n perd cap"

    g2 = {**g, "export": []}
    assert "rang r1" not in _js_gal("e3GalTaulaR12(null)", g2, tmp_path)
    assert _js_gal("e3GalOrdFiles().length", g2, tmp_path) == len(ordre["geometries"])
    n = "E3_GAL_ORDS.filter(([k]) => k !== 'canvi' || e3GalOrdre()).length"
    assert _js_gal(n, g2, tmp_path) == _js_gal(n, g, tmp_path) - 1, "l'ordenació «canvi» només hi és amb export"


@real
@node
def test_besso_les_dades_de_l_export_surten_tal_com_les_escriu_neudet(tmp_path, monkeypatch):
    """Vores de finestra, seccions dels tubs i hash del motor: es llegeixen i es presenten, sense recalcular
    res. El recompte de files és el que prova que no se'n perd cap."""
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    g = api_galeria("c_d3c")
    doc = {a["fitxer"]: a["doc"] for a in g["export"]}

    fin = _js_gal("e3GalFinestres()", g, tmp_path)
    assert fin.count("<tr") - 1 == len(doc["finestres_MeV.json"]["finestres"])
    assert "Finestres en MeV" in fin

    diam = _js_gal("e3GalDiametres()", g, tmp_path)
    n_tubs = sum(len(x["tubs"]) for x in doc["diametres_tubs.json"]["geometries"])
    # una taula per geometria, cadascuna amb la seva fila de capçalera
    n_geo = len(doc["diametres_tubs.json"]["geometries"])
    assert diam.count("<tr") - n_geo == n_tubs
    assert "Ø actiu (cm)" in diam and doc["diametres_tubs.json"]["unitat"] in diam

    mot = _js_gal("e3GalMotor()", g, tmp_path)
    assert doc["identitat_motor_B1.json"]["hash_B1"]["complet"][:12] in mot
    assert "retrospectiu" in mot

    ex = _js_gal("e3GalExportats()", g, tmp_path)
    assert "EXPORT PER A LA UI" in ex
    for a in g["export"]:
        assert a["fitxer"] in ex
    assert _js_gal("e3GalExportats()", {**g, "export": []}, tmp_path) == ""


def test_la_connexio_de_la_galeria_esta_als_dos_costats():
    assert "/api/esp3/galeria" in _SERVER and "/api/esp3/matriu" in _SERVER
    assert 'id="e-sub-galeria"' in INDEX and 'data-e-sub="galeria"' in INDEX
    # la sub-pestanya és condicional: només surt si la campanya porta `geometries.json`
    assert "e3GalBoto" in INDEX and "e3OriCanvia" in INDEX


def test_la_galeria_no_es_una_sub_pestanya_paral_lela():
    """Decisió amb Albert: reutilitza el selector d'origen i les sub-pestanyes existents del Laboratori."""
    subs = re.findall(r'data-sub="([\w-]+)"', INDEX)
    assert len(subs) == len(set(subs)), "sub-pestanyes duplicades"
    assert "galeria" in subs and "lab" in subs and "comparacio" in subs