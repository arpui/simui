"""test_perfil_finestres_ui.py — Laboratori · «Perfil de capacitat» amb els perfils reals de finestres (neudet 1b2d7358).

Què es fixa
-----------
- **Test bessó:** es llegeixen els fitxers reals de `NEUDET_ROOT/disseny/finestres/` (`perfils/`, `perfils_previsio_fin_caixa_01/`,
  `lectures_W3/`, `dimensionament_fin_caixa_01/`, `judici_prova/`) i el lector no en canvia res: vuit detectors en tres grups
  (Geant4, xarxa, previsió del mapa), sense rànquing comú; A i I porten l'origen `previsio` (no són Geant4).
- **L'objectiu és `regla.text`** de `passos/index.json` (mai l'eficiència mitjana): la llista i la pàgina el porten tal com és.
- **Tres nivells sempre junts:** u agregada, u per família i pitjor espectre; `u ≤ 1` en l'agregada no vol dir que totes les
  famílies compleixin (i la pàgina ho diu).
- **Dues preguntes que no es barregen:** «compleix la demanda» (u ≤ 1) i «millora el C1» (quocient ≤ 0,95).
- **Pendent és pendent:** els 18 canals d'A i I (el mapa fa iguals tots els tubs d'una corona) i les quatre lectures d'A i I del
  judici (no simulats) surten com a *pendents* amb el seu motiu; mai omplerts amb el mapa. **Divergència fixada:** `lectures.json`
  porta xifres per als 18 canals del mapa, però el contracte (§3.2) diu que no diuen res; es guarden a `valor_fitxer_no_usat`
  i no es mostren.
- **Divergència fixada:** la tolerància del perfil és `{relativa, minima_pp}` (punts percentuals) i la de la regla
  `{relativa, minima, nivell}` (fracció); cadascuna es mostra amb el seu nom, sense convertir-les.
- Les vistes del tros pur de la pàgina (`PERFIL-UI`) s'executen amb node sobre els fitxers reals.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import api, perfil_capacitat as PCAP, perfil_finestres as PF  # noqa: E402
from simui.esp3_ui import Esp3Error  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
_NEU = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
_FIN = _NEU / PF.BASE
real = pytest.mark.skipif(not (_NEU / PF.PERFILS / "index.json").is_file()
                          or not (_NEU / PF.PREVISIO / "index.json").is_file()
                          or not (_NEU / PF.JUDICI).is_file(),
                          reason="no hi ha neudet amb disseny/finestres/perfils (branca claude/task-6jn58g, mínim 1b2d7358)")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")

NOMS = ["B3", "cleanA", "C1 caixa", "PORTA_0", "c_d3c G01", "c_d3c G02", "A", "I"]
GRUP_G4, GRUP_XARXA, GRUP_PREV = ("Geant4, font al centre", "XARXA, font externa a 70 cm",
                                  "MAPA per radi, sense ombres: previsió, no Geant4")


def _raw(rel: str):
    return json.loads((_NEU / rel).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def tot():
    return {"llista": PF.llista(), "fd": {n: PF.detector(n) for n in NOMS}, "cmp": PF.comparador(),
            "rep": PCAP.llista()}


# ── el test bessó: el lector, amb els fitxers reals ──────────────────────────────────────────────────
@real
def test_vuit_detectors_en_tres_grups_sense_rankings(tot):
    ll = tot["llista"]
    assert [d["nom"] for d in ll["detectors"]] == NOMS
    assert [(g["motor"], g["detectors"]) for g in ll["grups"]] == [
        (GRUP_G4, NOMS[:4]), (GRUP_XARXA, NOMS[4:6]), (GRUP_PREV, ["A", "I"])]
    assert [g["origen"] for g in ll["grups"]] == ["geant4", "xarxa", "previsio"]
    assert {d["nom"]: d["origen"] for d in ll["detectors"]} == {
        "B3": "geant4", "cleanA": "geant4", "C1 caixa": "geant4", "PORTA_0": "geant4",
        "c_d3c G01": "xarxa", "c_d3c G02": "xarxa", "A": "previsio", "I": "previsio"}
    assert not ll["avisos"]


@real
def test_a_i_i_son_previsio_del_mapa_no_geant4(tot):
    for n in ("A", "I"):
        d = tot["fd"][n]
        assert d["origen"] == "previsio" and d["condicions"] == "previsio_mapa" and d["rel"].startswith(PF.PREVISIO)
    for n in ("B3", "cleanA", "C1 caixa", "PORTA_0"):
        assert tot["fd"][n]["origen"] == "geant4" and tot["fd"][n]["condicions"] == "font_interna_geant4"
    # C1 (Geant4) i C1 (mapa) no es confonen: el comparador porta C1 amb origen geant4 i A, I amb previsio
    assert [(g["nom"], g["origen"]) for g in tot["cmp"]["geometries"]] == [("C1 caixa", "geant4"), ("A", "previsio"), ("I", "previsio")]


@real
def test_l_objectiu_es_regla_text_de_passos_index(tot):
    idx = _raw("disseny/campanyes/fin_caixa_01/passos/index.json")
    o = tot["llista"]["objectiu"]
    assert o["estat"] == {"estat": "valor"} and o["text"] == idx["regla"]["text"]
    assert o["font"].endswith("fin_caixa_01/passos/index.json") and o["campanya"] == "fin_caixa_01"


@real
def test_el_perfil_llegit_es_el_del_fitxer_sense_tocar_res(tot):
    for n in NOMS:
        e = next(x for x in tot["llista"]["detectors"] if x["nom"] == n)
        raw, d = _raw(e["rel"]), tot["fd"][n]
        for k, v in raw.items():
            assert d[k] == v, (n, k)
        assert set(d) - set(raw) == {"origen", "rel", "grup"}   # només s'hi afegeix l'origen, el camí i el grup
        assert d["N"][-1] is None and len(d["N"]) == 17   # graella de 17 N, l'última és N infinita
        assert len(d["families"]) == 5 and d["estats"] == ["valida", "fora_de_regles", "no_mesurada"]


@real
def test_particions_de_2_3_4_amb_w4_sense_particions_i_sigma_en_quadratura(tot):
    for n in NOMS:
        d = tot["fd"][n]
        assert set(d["particions"]) >= {"2", "3", "4"}
        assert d["particions"]["4"]["talls"] == [] and not d["particions"]["4"]["estat"][0]   # W = 4: cap partició vàlida
        for W in ("2", "3"):
            P = d["particions"][W]
            assert P["talls"] and "recuperat_pp" in P
            nW = int(W)
            assert all(len(c) == nW * (nW - 1) // 2 for c in P["corr"][5][:3])   # parelles (1,2), (1,3), (2,3)…
            for iN in (0, 5, 10, 15):
                for i in (0, len(P["talls"]) // 2, len(P["talls"]) - 1):
                    for k in range(nW):
                        s = P["sigma_pp"][iN][i][k]
                        q = math.sqrt(P["ambiguitat_pp"][iN][i][k] ** 2 + P["comptes_pp"][iN][i][k] ** 2
                                      + P["error_R_pp"][iN][i][k] ** 2)
                        assert abs(s - q) <= 0.02 + 0.002 * s, (n, W, iN, i, k, s, q)   # arrodoniment del fitxer


@real
def test_la_u_agregada_es_la_pitjor_finestra_i_u_per_familia_es_al_fitxer(tot):
    d = tot["fd"]["C1 caixa"]
    P = d["particions"]["3"]
    # el fitxer porta els tres nivells junts per a cada N i partició: no se'n calcula cap
    assert len(P["u"]) == len(P["u_familia"]) == len(P["u_pitjor_espectre"]) == len(P["pitjor_espectre"]) == 17
    assert all(len(f) == len(d["families"]) for f in P["u_familia"][5])
    j = d["N"].index(1e6)
    assert P["estat"][j].count(0) > 0   # hi ha particions vàlides a N = 10⁶
    # el pitjor espectre és l'extrem: mai per sota de la u agregada (el fitxer ho porta, no es recalcula)
    i = P["estat"][j].index(0)
    assert P["u_pitjor_espectre"][j][i] >= max(P["u"][j][i]) - 1e-9


@real
def test_comparador_c1_amb_geant4_no_es_c1_del_mapa(tot):
    L = tot["cmp"]["lectures"]
    c1 = [c for c in L["casos"] if c["geometria"] == "C1"]
    assert c1 and all(c["resposta"] == "Geant4" and c["origen"] == "geant4" for c in c1)
    ai = [c for c in L["casos"] if c["geometria"] in ("A", "I")]
    assert ai and all(c["resposta"] == "mapa" and c["origen"] == "previsio" for c in ai)
    assert {c["canals"] for c in L["casos"]} >= {3, 4, 5, 18}
    # el C1 de 3 canals és el mateix que el judici (u del model corona)
    j = tot["cmp"]["judici"]["detectors"]["C1"]
    c3 = next(c for c in c1 if c["canals"] == 3)
    assert abs(c3["error_R"]["corona"]["u"] - j["u"]) < 1e-3


@real
def test_k18_d_a_i_i_es_pendent_i_el_valor_del_fitxer_no_es_mostra(tot):
    raw = {(c["geometria"], c["canals"]): c for c in _raw(PF.LECTURES)["casos"]}
    for g in ("A", "I"):
        c = next(x for x in tot["cmp"]["lectures"]["casos"] if x["geometria"] == g and x["canals"] == 18)
        assert c["estat"]["estat"] == "pendent" and "tubs d'una corona" in c["estat"]["motiu"] and "Geant4" in c["estat"]["motiu"]
        assert c["u_R_perfecta"] is None and c["error_R"] is None
        assert c["valor_fitxer_no_usat"] == raw[(g, 18)].get("u_R_perfecta")   # el fitxer en porta; no s'usa
    # el C1 (Geant4) de 18 canals sí que és un valor
    c = next(x for x in tot["cmp"]["lectures"]["casos"] if x["geometria"] == "C1" and x["canals"] == 18)
    assert c["estat"]["estat"] == "valor" and c["error_R"]


@real
def test_n_necessaria_nomes_al_model_corona(tot):
    for c in tot["cmp"]["lectures"]["casos"]:
        if c["error_R"]:
            assert [("N_necessaria" in c["error_R"][m]) for m in ("radi", "corona", "tub")] == [False, True, False], c["geometria"]


@real
def test_judici_a_i_i_pendents_amb_motiu_i_les_quatre_categories(tot):
    J = tot["cmp"]["judici"]
    assert [c["categoria"] for c in J["categories"]] == ["previsio", "transferencia", "recalibratge", "reoptimitzada"]
    assert "A" not in J["detectors"] and "I" not in J["detectors"]
    for n in ("A", "I"):
        ls = J["pendents"][n]["lectures"]
        assert [l["categoria"] for l in ls] == ["previsio", "transferencia", "recalibratge", "reoptimitzada"]
        assert all(l["u"] is None and l["estat"]["estat"] == "pendent" and "pendent de Geant4" in l["estat"]["motiu"] for l in ls)
    for n, d in J["detectors"].items():   # els simulats porten les quatre
        assert [l["categoria"] for l in d["lectures"]] == ["previsio", "transferencia", "recalibratge", "reoptimitzada"]
        assert all(l["estat"]["estat"] == "valor" and l["u"] is not None for l in d["lectures"]), n


@real
def test_dimensionament_r_1_2_3_i_dos_indicadors_separats(tot):
    D = tot["cmp"]["dimensionament"]
    assert D["llindar"] == 0.95
    for n in ("A", "I"):
        ks = set(D["escenari_R"][n])
        assert {f"{m} {r}%" for m in ("radi", "corona", "tub") for r in (1, 2, 3)} <= ks, n
    assert {q["candidat"] for q in D["quocients"]} == {"A", "I"}


@real
def test_dades_pendents_i_previsions_amb_nom(tot):
    dd = {x[0]: x for x in tot["llista"]["dades"]}
    assert dd["Perfils d'A i I"][1] == "previsió del mapa, no Geant4"
    assert dd["18 canals d'A i I"][1].startswith("pendent de Geant4")
    assert dd["Previsió, transferència directa, recalibratge i capacitat: A i I"][1] == "pendent de Geant4"
    assert tot["cmp"]["dades"] == tot["llista"]["dades"]


# ── errors del lector (amb un neudet de mentida) ──────────────────────────────────────────────────────
def _faux(tmp_path, monkeypatch):
    neu = tmp_path / "neu"
    (neu / PF.PERFILS).mkdir(parents=True)
    (neu / "src" / "neudet" / "disseny").mkdir(parents=True)
    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    return neu


def test_sense_perfils_peta_amb_on_mirar(tmp_path, monkeypatch):
    _faux(tmp_path, monkeypatch)
    with pytest.raises(Esp3Error, match="NEUDET_ROOT"):
        PF.llista()


def test_condicions_desconegudes_no_s_inventen_el_grup(tmp_path, monkeypatch):
    neu = _faux(tmp_path, monkeypatch)
    (neu / PF.PERFILS / "index.json").write_text(json.dumps({"schema": PF.SCHEMA_INDEX, "detectors": [
        {"detector": "X", "condicions": "alguna_cosa", "motor": "m", "fitxer": "X.json"}]}), encoding="utf-8")
    with pytest.raises(Esp3Error, match="alguna_cosa"):
        PF.llista()


def test_objectiu_sense_regla_text_es_pendent_amb_motiu(tmp_path, monkeypatch):
    _faux(tmp_path, monkeypatch)
    o = PF.objectiu()
    assert o["estat"]["estat"] == "pendent" and o["estat"]["motiu"] and "text" not in o   # no s'inventa cap objectiu


def test_detector_que_no_hi_es_peta(tot_=None):
    with pytest.raises(Esp3Error, match="no hi ha el detector"):
        PF.detector("no_existeix")


def test_rutes_de_l_api():
    srv = (ROOT / "src" / "simui" / "server.py").read_text(encoding="utf-8")
    for r in ("/api/perfil/finestres/llista", "/api/perfil/finestres", "/api/perfil/comparador"):
        assert r in srv
    assert api.perfil_finestres_llista and api.perfil_finestres and api.perfil_comparador


# ── la pàgina (tros pur PERFIL-UI) amb node, sobre els fitxers reals ──────────────────────────────────
_STUB = (
    "const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
    "const fmtNum = x => { if(x === null || x === undefined || Number.isNaN(x)) return '—'; if(x === 0) return '0';"
    " const a = Math.abs(x); return (a < 1e-3 || a >= 1e4) ? x.toExponential(2) : String(Number(x.toPrecision(4))); };"
    "const e3K = x => String(x);"
    "const Q = () => null, QA = () => [];"
    "const api = () => { throw new Error('la vista no demana res al pintar'); };"
)
_PREP = (
    "const R = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));"
    "PF.llista = R.llista; PF.fd = R.fd; PF.cmp = R.cmp; PF.rep = R.rep;"
    "const strip = h => h.replace(/<[^>]+>/g, ' ').replace(/\\s+/g, ' ');"
    # el mateix que fa `pfIniDet` (fora del tros pur)
    "function ini(nom, vista, W){ const d = PF.fd[nom]; PF.det = nom; PF.vista = vista; PF.W = W || 3; PF.p = null; PF.bloq = {};"
    " PF.iN = pfIN1e6(d); PF.esp = null; PF.ini = nom; }\n"
)


def _tros(a: str, b: str) -> str:
    return INDEX[INDEX.index(a):INDEX.index(b)].split("\n", 1)[1]


def _js(expr: str, tot, tmp_path: Path):
    js = (_STUB + _tros("// PASSOS-UI-BEGIN", "// PASSOS-UI-END") + _tros("// PERFIL-UI-BEGIN", "// PERFIL-UI-END")
          + _PREP + "console.log(JSON.stringify(" + expr + "));")
    fit, pgs = tmp_path / "pf.json", tmp_path / "pf.js"
    fit.write_text(json.dumps(tot), encoding="utf-8")
    pgs.write_text(js, encoding="utf-8")
    p = subprocess.run(["node", str(pgs), str(fit)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-2000:]
    return json.loads(p.stdout)


def _text(nom, vista, tot, tmp_path, pre="", W=3):
    return _js(f"(() => {{ ini({nom!r}, {vista!r}, {W}); {pre} return strip(pfDetall(PF.fd[{nom!r}])); }})()", tot, tmp_path)


@node
def test_pagina_temps_i_n_son_l_unic_calcul(tmp_path):
    t = _js("[pfTemps(1e5, 1000), pfTemps(1e6, 1000), pfTemps(null, 1000), pfTemps(1e6, 0), pfTemps(3e8, 1000),"
            " pfTemps(5e4, 1000), pfTemps(1e7, 1000), pfTemps(1e11, 1000)]", {"llista": {}, "fd": {}, "cmp": {}, "rep": {}}, tmp_path)
    assert t == ["1 min 40 s", "16 min 40 s", "sense límit", "indica la taxa (n/s)", "3,5 dies", "50 s", "2 h 47 min", "sense límit"]
    n = _js("[pfN(null), pfN(1e6), pfN(562341.3), pfN(1e11), pfN(1000), pfN(undefined)]",
            {"llista": {}, "fd": {}, "cmp": {}, "rep": {}}, tmp_path)
    assert n == ["∞", "10⁶", "5,62·10⁵", "∞", "10³", "—"]


@real
@node
def test_pagina_galeria_objectiu_tres_grups_i_a_i_pendents(tot, tmp_path):
    h = _js("strip(pfGaleria())", tot, tmp_path)
    assert tot["llista"]["objectiu"]["text"] in h.replace("&amp;", "&").replace("&#39;", "'")
    assert "regla.text" in h
    for g in (GRUP_G4, GRUP_XARXA, GRUP_PREV):
        assert g in h
    assert h.index(GRUP_G4) < h.index(GRUP_XARXA) < h.index(GRUP_PREV)   # l'ordre dels fitxers
    assert "sense rànquing comú" in h and "no és Geant4" in h
    assert "previsió d'A i I: no és a representatius" in h.replace("&#39;", "'")   # A i I: N necessària pendent, amb motiu
    assert "Comparador C1" in h
    for mal in ("NaN", "undefined", "[object"):
        assert mal not in h


@real
@node
def test_pagina_u_en_tres_nivells_junts_i_el_pitjor_espectre(tot, tmp_path):
    for n in ("C1 caixa", "A"):
        h = _text(n, "espectre", tot, tmp_path)
        h = h.replace("&#39;", "'")
        low = h.lower()
        assert "agregada" in low and "família" in low and "pitjor espectre" in low, n
    # el comparador els porta junts per a C1, A i I
    h = _text("C1 caixa", "comp", tot, tmp_path)
    assert all(x in h for x in ("u agregada", "u per família", "pitjor espectre"))
    assert "u ≤ 1 en la u agregada no vol dir que totes les famílies compleixin" in h
    # C1 (Geant4) a N = 10⁶: u agregada 0,951 (judici) i pitjor espectre Z_Li_Li3N, família limitant Li
    assert "0,951" in h and "Z_Li_Li3N" in h


@real
@node
def test_pagina_comparador_dues_preguntes_que_no_es_barregen(tot, tmp_path):
    h = _text("C1 caixa", "comp", tot, tmp_path).replace("&#39;", "'")
    assert "Pregunta 1 · Compleix la demanda? (u ≤ 1)" in h
    assert "Pregunta 2 · Millora el C1? (quocient ≤ 0,95)" in h
    assert "És una pregunta diferent" in h and "no se suma a l'altre" in h
    assert h.index("Pregunta 1") < h.index("Pregunta 2")
    # sensibilitat a R (1, 2 i 3 %) i models de correlació
    for c in ("A · R 1 %", "A · R 2 %", "A · R 3 %", "I · R 1 %", "I · R 2 %", "I · R 3 %"):
        assert c in h
    for m in ("radi", "corona", "tub"):
        assert f"data-pf-model=\"{m}\"" in _js("(() => { ini('C1 caixa', 'comp'); return pfCompGuany(); })()", tot, tmp_path)
    # la mateixa xifra té dos colors independents: u (pf-ok/pf-no) i quocient (pf-g-si/pf-g-no)
    import re
    cls = lambda h: {c for x in re.findall(r'class="([^"]*)"', h) for c in x.split()}
    g = cls(_js("(() => { ini('C1 caixa', 'comp'); return pfCompGuany(); })()", tot, tmp_path))
    # la porta és invalidada (neudet 83937650): cap quocient no té el color de «millora» ni el de «no millora»
    assert "pf-reg" in g and not ({"pf-g-si", "pf-g-no"} & g) and not ({"pf-ok", "pf-no"} & g)
    n = cls(_js("(() => { ini('C1 caixa', 'comp'); return pfCompNivells(); })()", tot, tmp_path))
    assert {"pf-ok", "pf-no"} <= n and not ({"pf-g-si", "pf-g-no"} & n)


# ── la porta invalidada (neudet 83937650, pas 05_geant4): quocients «registre, no vàlid» i cap guanyador ─
@real
def test_porta_es_llegeix_del_pas_05_real_i_diu_que_esta_invalidada(tot):
    p = tot["cmp"]["porta"]
    d = _raw("disseny/campanyes/fin_caixa_01/passos/05_geant4.json")
    assert p["font"] == "disseny/campanyes/fin_caixa_01/passos/05_geant4.json" and p["passos"] == d["surt"]
    assert p["invalidada"] is True and p["motiu"] == d["surt"][0] and "invalidada" in p["motiu"]
    # la taula del pas ho diu igual: el motiu no surt d'un altre lloc
    assert any("invalidada" in v["titol"].lower() for v in d["vistes"])
    assert {r[-1] for v in d["vistes"] for r in v.get("files", []) if v["titol"].startswith("Porta")} == {"referència", "invalidat"}
    # els fitxers de xifres no porten cap camp d'invalidació: la UI no se'l pot inventar d'enlloc més
    assert "invalidada" not in json.dumps(tot["cmp"]["dimensionament"]).lower()
    assert "invalidada" not in json.dumps(tot["cmp"]["judici"]).lower()


def _fals_pas(tmp_path, monkeypatch, surt, titol="Porta (invalidada)"):
    neu = _faux(tmp_path, monkeypatch)
    d = neu / "disseny" / "campanyes" / "x" / "passos"
    d.mkdir(parents=True)
    (d / "05_geant4.json").write_text(json.dumps({"surt": surt, "vistes": [{"titol": titol, "files": []}]}), encoding="utf-8")


def test_porta_no_invalidada_si_el_pas_no_ho_diu(tmp_path, monkeypatch):
    _fals_pas(tmp_path, monkeypatch, ["Ha passat la porta."], titol="Porta")
    p = PF.porta("x")
    assert p["invalidada"] is False and p["motiu"] is None


def test_porta_marcada_a_la_taula_sense_motiu_peta_amb_on_mirar(tmp_path, monkeypatch):
    _fals_pas(tmp_path, monkeypatch, ["Ha passat la porta."])
    with pytest.raises(Esp3Error, match="cap `surt` en diu el motiu"):
        PF.porta("x")
    with pytest.raises(Esp3Error, match="no és un nom de directori"):
        PF.porta("../x")


@real
@node
def test_pagina_quocients_antics_son_registre_no_valid_i_cap_candidat_guanya(tot, tmp_path):
    import re
    cls = lambda h: {c for x in re.findall(r'class="([^"]*)"', h) for c in x.split()}
    for f in ("pfCompGuany", "pfCompJudici"):
        raw = _js(f"(() => {{ ini('C1 caixa', 'comp'); return {f}(); }})()", tot, tmp_path)
        h = _js(f"(() => {{ ini('C1 caixa', 'comp'); return strip({f}()); }})()", tot, tmp_path).replace("&#39;", "'")
        assert "Porta invalidada." in h and "registre, no vàlid" in h and tot["cmp"]["porta"]["motiu"] in h.replace("'", "'")
        assert "cap candidat no hi surt com a guanyador" in h
        c = cls(raw)
        assert "pf-reg" in c and not ({"pf-g-si", "pf-g-no"} & c)
        assert 't-ok">sí' not in raw and ">sí<" not in raw and "guanyador validat" not in h
    g = _js("(() => { ini('C1 caixa', 'comp'); return strip(pfCompGuany()); })()", tot, tmp_path)
    # la columna «millora el C1» ja no diu sí/no: diu registre, una vegada per candidat
    assert g.count("registre, no vàlid") >= len(tot["cmp"]["dimensionament"]["quocients"]) + 1
    j = _js("(() => { ini('C1 caixa', 'comp'); return strip(pfCompJudici()); })()", tot, tmp_path)
    assert j.count("registre, no vàlid") >= len(tot["cmp"]["judici"]["detectors"])
    # u ≤ 1 (pregunta 1) segueix tenint el seu color: la invalidació és del quocient, no de la u
    n = cls(_js("(() => { ini('C1 caixa', 'comp'); return pfCompNivells(); })()", tot, tmp_path))
    assert {"pf-ok", "pf-no"} <= n and "pf-reg" not in n


@real
@node
def test_pagina_si_la_porta_no_fos_invalidada_els_quocients_tornarien_als_seus_colors(tot, tmp_path):
    import copy
    t = copy.deepcopy(tot)
    t["cmp"]["porta"] = {"invalidada": False, "motiu": None, "font": "x", "passos": []}
    raw = _js("(() => { ini('C1 caixa', 'comp'); return pfCompGuany(); })()", t, tmp_path)
    assert "pf-g-si" in raw and "pf-reg" not in raw and "registre, no vàlid" not in raw


@real
@node
def test_pagina_comparador_geometria_distribucio_radial_i_incerteses(tot, tmp_path):
    h = _js("(() => { ini('C1 caixa', 'comp'); return strip(pfCompGeom()); })()", tot, tmp_path)
    for n in ("C1 caixa", "A", "I"):
        assert n in h
    assert "Una corona per radi" in h and "corones (radi × tubs)" in h and "El mapa fa iguals tots els tubs d'una corona" in h.replace("&#39;", "'")
    assert "r9×2, r18×8, r28×8" in h and "r9×2, r15×2, r18×6, r30×8" in h and "r14.5×2, r17.5×4, r28×8, r31×2" in h
    assert "previsió" in h   # A i I amb l'origen a la vista
    g = _js("(() => { ini('C1 caixa', 'comp'); return pfCompGuany(); })()", tot, tmp_path)
    assert "Soroll Monte Carlo" in g and "<table" in g and "σ congelat" in g


@real
@node
def test_pagina_k3_k4_k5_i_k18_segons_disponibilitat(tot, tmp_path):
    raw18 = {(c["geometria"], c["canals"]): c for c in _raw(PF.LECTURES)["casos"]}
    nofitxer = f"{raw18[('A', 18)]['u_R_perfecta']:.3f}".replace(".", ",")
    for K in (3, 4, 5, 18):
        h = _js(f"(() => {{ ini('C1 caixa', 'comp'); PF.K = '{K}'; return strip(pfCompLectures()); }})()", tot, tmp_path)
        assert f"K: " in h and "Resposta: Geant4 (C1) o mapa (previsió)" in h
        assert "NaN" not in h and "undefined" not in h and "[object" not in h
        assert "C1" in h
        if K == 18:
            assert "no diuen res" in h and "pendent" in h
            assert "el mapa fa iguals tots els tubs d'una corona" in h.replace("&#39;", "'")
            # el valor que el fitxer porta per a A/I de 18 canals no es mostra, ni substituït per les corones
            assert nofitxer not in h
        else:
            assert "no diuen res" not in h
    # un K sense casos és pendent, no es deixa buit
    h = _js("(() => { ini('C1 caixa', 'comp'); PF.K = '7'; return strip(pfCompLectures()); })()", tot, tmp_path)
    assert "pendent" in h and "no hi ha cap cas de 7 canals" in h


@real
@node
def test_pagina_judici_diferencia_les_quatre_categories_i_deixa_a_i_i_pendents(tot, tmp_path):
    raw = _js("(() => { ini('C1 caixa', 'comp'); return pfCompJudici(); })()", tot, tmp_path)
    for c in ("pf-c-previsio", "pf-c-transferencia", "pf-c-recalibratge", "pf-c-reoptimitzada"):
        assert c in raw
    h = _js("(() => { ini('C1 caixa', 'comp'); return strip(pfCompJudici()); })()", tot, tmp_path).replace("&#39;", "'")
    for nom in ("Previsió del mapa", "Transferència directa", "Recalibratge amb Geant4", "Capacitat reoptimitzada amb Geant4"):
        assert nom in h
    assert "Dues preguntes: u ≤ 1" in h and "quocient ≤ 0,95" in h
    assert "pendent de Geant4: A no és als detectors simulats" in h and "pendent de Geant4: I no és als detectors simulats" in h
    assert h.count("pendent") >= 8   # les quatre lectures d'A i d'I
    assert "prova d'eina" in h   # el judici és de la prova de l'eina: s'ensenya com a tal
    # un valor del judici amb u > 1 és «no compleix» encara que el quocient sigui ≤ 0,95 (i al revés): colors independents
    assert "pf-ok" in raw and "pf-no" in raw


@real
@node
def test_pagina_cap_vista_peta_ni_diu_nan_per_a_cap_detector(tot, tmp_path):
    problemes = _js(
        "(() => { const m = []; for(const nom of Object.keys(PF.fd)) for(const v of ['espectre', 'n', 'corr', 'comp', 'camp'])"
        " for(const W of [2, 3, 4]){ ini(nom, v, W); let h; try{ h = pfDetall(PF.fd[nom]); }catch(e){ m.push(nom + '/' + v + '/' + W + ': ' + e.message); continue; }"
        " const t = strip(h); for(const x of ['NaN', 'undefined', '[object', 'Infinity']) if(t.includes(x)) m.push(nom + '/' + v + '/' + W + ' porta ' + x);"
        " if(h.includes('panel bad')) m.push(nom + '/' + v + '/' + W + ' és un error'); } return m; })()", tot, tmp_path)
    assert problemes == []


@real
@node
def test_pagina_w4_diu_que_no_hi_ha_particions(tot, tmp_path):
    h = _text("C1 caixa", "espectre", tot, tmp_path, W=4).replace("&#39;", "'")
    assert "W = 4" in h or "W=4" in h or "4 finestres" in h
    assert "cap partició" in h.lower() or "no n'hi ha cap" in h.lower() or "sense partició" in h.lower()


@real
@node
def test_pagina_vista_camp_reservada_sense_accions(tot, tmp_path):
    h = _text("C1 caixa", "camp", tot, tmp_path)
    assert "reservat" in h and "fin_caixa_01" in h and "primer exemple complet" in h
    assert "encara no hi ha cap acció ni cap càlcul" in h
