"""test_perfil_ui.py — Laboratori · «Perfil de capacitat» (maqueta; contracte `neudet_finestres_perfil_v1`).

Què es fixa
-----------
- **Test bessó:** es llegeix el `representatius.json` real de neudet (`NEUDET_ROOT/disseny/finestres/representatius/`):
  sis detectors en dos grups (un per `motor`, en l'ordre del fitxer, **sense rànquing comú**), la graella de 17 N, les
  N necessàries i els estats (`inassolible`, `no aplicable`, `pendent`) amb el seu motiu: mai una cel·la buida.
- **La UI no calcula res**, tret de temps = N / taxa. σ (`sigma_pp`, `punts`), límit, u (σ / tolerància) i G no es barregen.
- **Dades de prova:** tot el que neudet encara no publica surt de `perfil_prova`, sempre `prova: true` i etiquetat
  «dades de prova» a la mateixa figura; el valor real té prioritat quan la partició és una de publicada.
- **Divergències fixades:** el `perfil[]` de la xarxa porta `null` a N < 10⁴ (sense `N`): la graella és la del document;
  `regla` `null` (W = 4, diagnòstic) és `no aplicable`; `N_estrella: null` és `inassolible`.
- El tros pur de la pàgina (`PERFIL-UI`) s'executa amb node sobre el payload real.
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

from simui import api, perfil_capacitat as PC, perfil_prova as PP  # noqa: E402
from simui.esp3_ui import Esp3Error  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
_NEU = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
real = pytest.mark.skipif(not (_NEU / PC.REL / PC.FITXER).is_file(),
                          reason="no hi ha neudet amb disseny/finestres/representatius (branca claude/task-6jn58g)")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")

NOMS = ["B3", "cleanA", "C1 caixa", "PORTA_0", "c_d3c G01", "c_d3c G02"]
GRUP_G4 = "Geant4, font al centre"
GRUP_XARXA = "XARXA, font externa a 70 cm"

_STUB = (
    "const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
    "const fmtNum = x => { if(x === null || x === undefined || Number.isNaN(x)) return '—'; if(x === 0) return '0';"
    " const a = Math.abs(x); return (a < 1e-3 || a >= 1e4) ? x.toExponential(2) : String(Number(x.toPrecision(4))); };"
    "const e3K = x => String(x);"
    "const Q = () => null, QA = () => [];"
    "const api = () => { throw new Error('la vista del perfil no demana res al pintar'); };\n"
)
_PREP = (
    "const R = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));"
    "PF.llista = R.llista; PF.dd = R.dd; PF.pr = R.pr;"
    "const strip = h => h.replace(/<[^>]+>/g, ' ').replace(/\\s+/g, ' ');"
    # el mateix que fa `pfIniDet` (fora del tros pur): partició per defecte de W = 3, N = 10⁶
    "function ini(nom, vista){ const d = PF.dd[nom]; PF.det = nom; PF.vista = vista; PF.W = 3; PF.mode = 'millor';"
    " PF.talls = pfTallsDefecte(d, 3, PF.delta); PF.bloq = []; PF.iN = pfIndexN(d, 1e6); PF.comp = [nom]; }\n"
)


def _tros(a: str, b: str) -> str:
    return INDEX[INDEX.index(a):INDEX.index(b)].split("\n", 1)[1]


@pytest.fixture(scope="module")
def tot():
    llista = PC.llista()
    return {"llista": llista, "dd": {n: PC.detector(n) for n in NOMS}, "pr": {n: PC.prova(n) for n in NOMS}}


def _js(expr: str, tot, tmp_path: Path):
    """Executa el tros pur `PERFIL-UI` (i el `PASSOS-UI`, del qual en reutilitza les figures) amb `R` = payload."""
    js = (_STUB + _tros("// PASSOS-UI-BEGIN", "// PASSOS-UI-END") + _tros("// PERFIL-UI-BEGIN", "// PERFIL-UI-END")
          + _PREP + "console.log(JSON.stringify(" + expr + "));")
    fit, pgs = tmp_path / "pf.json", tmp_path / "pf.js"
    fit.write_text(json.dumps(tot), encoding="utf-8")
    pgs.write_text(js, encoding="utf-8")
    p = subprocess.run(["node", str(pgs), str(fit)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-2000:]
    return json.loads(p.stdout)


def _vista(nom: str, vista: str, pre: str = "") -> str:
    return f"(() => {{ ini({nom!r}, {vista!r}); {pre} return pfDetall(PF.dd[{nom!r}]); }})()"


def _text(nom: str, vista: str, tot, tmp_path, pre: str = "") -> str:
    return _js(f"strip({_vista(nom, vista, pre)})", tot, tmp_path)


# ── el test bessó, amb el fitxer real ────────────────────────────────────────────────────────────────
@real
def test_sis_detectors_en_dos_grups_en_l_ordre_del_fitxer(tot):
    ll = tot["llista"]
    assert [d["nom"] for d in ll["detectors"]] == NOMS
    assert [(g["motor"], g["detectors"]) for g in ll["grups"]] == [
        (GRUP_G4, NOMS[:4]), (GRUP_XARXA, NOMS[4:])]
    assert ll["schema"] == PC.SCHEMA and not ll["avisos"]
    for d in ll["detectors"]:   # el grup d'un detector és el seu `motor`: res no es barreja
        assert d["motor"] in (GRUP_G4, GRUP_XARXA)


@real
def test_el_perfil_llegit_es_el_del_fitxer_sense_tocar_res(tot):
    raw = json.loads((_NEU / PC.REL / PC.FITXER).read_text(encoding="utf-8"))
    for nom in NOMS:
        d, r = tot["dd"][nom], raw["detectors"][nom]
        assert list(r["taula"]) == [t["clau"] for t in d["taula"]]
        for t in d["taula"]:
            rt = r["taula"][t["clau"]]
            for e, re_ in zip(t["perfil"], rt["perfil"]):
                if re_ is None:
                    assert e["estat"] == "no aplicable" and e["motiu"]
                else:
                    assert e["estat"] == "valor" and all(e[k] == v for k, v in re_.items())
            for k, v in (rt["regla"] or {}).items():
                if v is not None:
                    assert all(t["regla"][k][kk] == vv for kk, vv in v.items())
        for c in d["comunes"]:
            rc = r["comunes"][c["clau"]]
            assert [e["sigma_pp"] for e in c["escenaris"]] == [e["sigma_pp"] for e in rc["escenaris"].values()]
            assert c["limit"] == rc["limit"]


@real
def test_graella_de_17_n_la_mateixa_per_a_tots_fins_i_tot_per_a_la_xarxa(tot):
    g = tot["dd"]["B3"]["graella_N"]
    assert len(g) == 17 and g[0] == 1000 and g[9] == pytest.approx(1e6) and g[-1] == 1e12
    for nom in NOMS:
        assert tot["dd"][nom]["graella_N"] == g and None not in g
    # DIVERGÈNCIA fixada: el `perfil[]` de la xarxa porta `null` (sense `N`) a les quatre primeres N: no hi ha cap
    # partició vàlida. La N d'aquestes posicions és la de la graella del document, i l'entrada és `no aplicable`.
    for nom in NOMS[4:]:
        for t in tot["dd"][nom]["taula"]:
            assert [e["estat"] for e in t["perfil"][:4]] == ["no aplicable"] * 4
            assert [e["N"] for e in t["perfil"][:4]] == g[:4]


@real
@pytest.mark.parametrize("nom,W,n_estrella,u_infinit", [
    ("B3", 2, 4.64e5, 0.70), ("B3", 3, 2.15e6, 0.86), ("cleanA", 2, 4.64e5, 0.875), ("C1 caixa", 2, 1e5, 0.39),
    ("C1 caixa", 3, 1e6, 0.91), ("PORTA_0", 2, 1e5, None), ("c_d3c G01", 2, 1e7, None), ("c_d3c G01", 3, 2.15e7, None),
    ("c_d3c G02", 2, 2.15e6, None), ("c_d3c G02", 3, 4.64e7, None)])
def test_n_necessaria_de_cada_detector_amb_delta_005(tot, nom, W, n_estrella, u_infinit):
    t = next(t for t in tot["dd"][nom]["taula"] if t["W"] == W and abs(t["delta0"] - 0.05) < 1e-9)
    e = t["regla"]["N_estrella"]
    assert e["estat"] == "valor" and e["N"] == pytest.approx(n_estrella, rel=0.01) and e["u"] <= 1.0
    if u_infinit is not None:
        assert t["regla"]["infinit"]["u"] == pytest.approx(u_infinit, abs=0.01)


@real
def test_inassolible_no_es_una_cel_la_buida_i_la_u_a_n_infinit_hi_es(tot):
    for nom, u in (("cleanA", 1.058), ("PORTA_0", 1.31)):
        t = next(t for t in tot["dd"][nom]["taula"] if t["W"] == 3 and abs(t["delta0"] - 0.05) < 1e-9)
        assert t["regla"]["N_estrella"]["estat"] == "inassolible" and t["regla"]["N_estrella"]["motiu"]
        assert t["regla"]["infinit"]["estat"] == "valor" and t["regla"]["infinit"]["u"] == pytest.approx(u, abs=0.01)


@real
def test_w4_es_diagnostic_i_no_aplicable_per_a_tots_amb_motiu(tot):
    for nom in NOMS:
        for t in tot["dd"][nom]["taula"]:
            if t["W"] == 4:
                assert {k: v["estat"] for k, v in t["regla"].items()} == {
                    "N_estrella": "no aplicable", "infinit": "no aplicable", "comuna": "no aplicable"}
                assert all(v["motiu"] for v in t["regla"].values())


@real
def test_cap_estat_buit_i_tot_el_que_no_es_valor_porta_motiu(tot):
    for nom in NOMS:
        for t in tot["dd"][nom]["taula"]:
            for e in list(t["regla"].values()) + t["perfil"]:
                assert e["estat"] in PC.ESTATS
                assert e["estat"] == "valor" or e["motiu"]
    # la comuna de G02 amb W = 3 és `null` al fitxer: surt com a `pendent` amb el seu motiu
    t = next(t for t in tot["dd"]["c_d3c G02"]["taula"] if t["W"] == 3 and abs(t["delta0"] - 0.05) < 1e-9)
    assert t["regla"]["comuna"]["estat"] == "pendent" and t["regla"]["comuna"]["motiu"]


@real
def test_els_jocs_de_talls_comuns_son_quatre_per_detector_amb_sis_escenaris(tot):
    for nom in NOMS:
        cs = tot["dd"][nom]["comunes"]
        assert [c["clau"] for c in cs] == ["2|1,5", "2|3,5", "3|1·3,5", "4|1·2·3,5"]
        assert [c["talls"] for c in cs] == [[1.5], [3.5], [1.0, 3.5], [1.0, 2.0, 3.5]]
        for c in cs:
            assert c["W"] == len(c["talls"]) + 1 and len(c["escenaris"]) == 6
            assert any(e["R_coneguda"] for e in c["escenaris"]) and any(e["infinit"] for e in c["escenaris"])
            assert all(len(e["sigma_pp"]) == c["W"] for e in c["escenaris"])


@real
def test_la_geometria_nomes_hi_es_si_una_campanya_amb_passos_la_porta(tot):
    for nom in NOMS:
        assert (tot["dd"][nom].get("geometria") is not None) == (nom == "C1 caixa"), nom
    g = tot["dd"]["C1 caixa"]["geometria"]
    assert g["campanya"] == "fin_caixa_01" and g["ordre"] == 2 and g["vista"]["tipus"] == "geometria"
    assert len(g["vista"]["tubs"]) == 18 and len(g["vista"]["lacl3"]) == 4   # els 18 tubs i els 4 LaCl₃ del pas 2


@real
def test_meta_de_procedencia_i_dades_pendents_amb_nom(tot):
    ll = tot["llista"]
    assert "citable" in ll and "avisos_meta" in ll
    assert len(ll["dades"]) == len(PC.DADES) and all(len(x) == 3 for x in ll["dades"])
    assert sum(1 for x in ll["dades"] if x[1] == "pendent de neudet") == 5   # el que arribarà amb neudet_perfil_finestres_v1


# ── les dades de prova ───────────────────────────────────────────────────────────────────────────────
@real
def test_la_prova_es_marca_prova_i_es_determinista(tot):
    for nom in NOMS:
        p = tot["pr"][nom]
        assert p["prova"] is True and p["motiu"]
        assert p == PC.prova(nom)   # determinista: la mateixa maqueta cada vegada
        assert len(p["particions"]["2"]) == 15 and len(p["particions"]["3"]) == 105
        assert set(p["particions"]["2"][0]["u"]) == {"0.05", "0.01"}
        assert len(p["particions"]["2"][0]["sigma"]) == 17


@real
def test_la_prova_no_ensenya_cap_dada_que_neudet_no_hagi_publicat_com_a_real(tot):
    # la prova viu al seu propi payload: el lector real no en porta cap camp (p_k, recuperat, tolerància per finestra)
    for nom in NOMS:
        assert "prova" not in tot["dd"][nom]
        s = json.dumps({k: v for k, v in tot["dd"][nom].items() if k != "dades"})   # `dades` només els anomena
        for k in ("recuperat", '"tol"', "suma_diferencia", "familia_limitant"):
            assert k not in s


def test_prova_sense_graella_peta_amb_motiu():
    with pytest.raises(ValueError, match="graella de N"):
        PP.prova({"nom": "x", "graella_N": [None, 1.0], "comunes": [], "canals": 3})


# ── la pàgina, amb node, sobre el payload real ──────────────────────────────────────────────────────
@node
def test_pagina_temps_es_n_entre_taxa_i_res_mes(tot, tmp_path):
    r = _js("[pfTemps(1e5, 1000), pfTemps(1e6, 1000), pfTemps(2.15e6, 1000), pfTemps(1e12, 1000), pfTemps(1e6, 0),"
            " pfTemps(2.592e8, 1000), pfTemps(50, 1)]", tot, tmp_path)
    assert r == ["1 min 40 s", "16 min 40 s", "35 min 50 s", "sense límit", "indica la taxa (n/s)", "3,0 dies", "50 s"]


@node
def test_pagina_n_es_llegible_i_l_infinit_es_un_signe(tot, tmp_path):
    assert _js("[pfN(4.64e5), pfN(1e5), pfN(2.15e7), pfN(1e12), pfN(null)]", tot, tmp_path) == [
        "4,64·10⁵", "10⁵", "2,15·10⁷", "∞", "—"]


@real
@node
def test_pagina_galeria_dos_grups_sense_rànquing_comu(tot, tmp_path):
    h = _js("pfGaleria()", tot, tmp_path)
    t = _js("strip(pfGaleria())", tot, tmp_path)
    assert h.count("data-pf-obre=") == 6 and t.index(GRUP_G4) < t.index(GRUP_XARXA)
    pos = [t.index(n + " ") for n in NOMS[:4]]
    assert pos == sorted(pos) and t.index(GRUP_XARXA) < t.index("c_d3c G01") < t.index("c_d3c G02")
    for n in NOMS[:4]:
        assert t.index(GRUP_G4) < t.index(n) < t.index(GRUP_XARXA)
    assert "no hi ha cap rànquing comú" in t and "millor detector" not in t.lower() and "guanyador" not in t.lower()
    assert "inassolible" in t and "no aplicable" in t and "pendent" in t   # estats amb nom, mai buits
    assert "no detectats ni primaris de simulació" in t and "1σ ≠ interval del 95 %" in t


@real
@node
def test_pagina_galeria_la_n_necessaria_porta_el_temps_a_la_taxa_triada(tot, tmp_path):
    t = _js("(() => { PF.taxa = 1000; return strip(pfGaleria()); })()", tot, tmp_path)
    assert "4,64·10⁵ · 7 min 44 s" in t and "10⁵ · 1 min 40 s" in t and "2,15·10⁷ · 5 h 59 min" in t
    t2 = _js("(() => { PF.taxa = 1e6; return strip(pfGaleria()); })()", tot, tmp_path)
    assert "10⁵ · 0 s" in t2 and "7 min 44 s" not in t2


@real
@node
def test_pagina_n_millor_particio_es_tot_neudet(tot, tmp_path):
    h = _js(_vista("C1 caixa", "n"), tot, tmp_path)
    assert "<svg" in h and "publicat per neudet" in h and "dades de prova" not in _js(
        "strip(" + _vista("C1 caixa", "n") + ")", tot, tmp_path).split("Què es dibuixa")[1].split("Dades")[0]
    t = _js("strip(" + _vista("C1 caixa", "n") + ")", tot, tmp_path)
    assert "neutrons emesos per la font" in t and "Millor partició a cada N" in t and "Partició fixa" in t
    assert "no aplicable" in t   # W = 4 i les N sense partició: amb motiu, no buides


@real
@node
def test_pagina_n_particio_fixa_es_prova_marcada_a_la_mateixa_figura(tot, tmp_path):
    h = _js(_vista("B3", "n", "PF.mode = 'fixa'; PF.talls = [1.5, 3.0];"), tot, tmp_path)   # B3: sense visor de tubs
    assert "<svg" in h and "dades de prova" in h.lower()
    assert h.count("<svg") == 1   # la prova no és a una altra figura: és a la mateixa
    # i amb una partició publicada (la N* de neudet) hi tornen les marques reals
    h2 = _js(_vista("B3", "n", "PF.mode = 'fixa';"), tot, tmp_path)
    assert "publicat per neudet" in h2


@real
@node
def test_pagina_sigma_real_te_prioritat_quan_la_particio_es_publicada(tot, tmp_path):
    r = _js("(() => { const d = PF.dd['C1 caixa']; ini('C1 caixa', 'n');"
            " return [pfSigma(d, 2, [1.5], pfIndexN(d, 1e5), 0.05), pfSigma(d, 3, [1.5, 3.0], pfIndexN(d, 1e6), 0.05),"
            " pfSigma(d, 3, [1.0, 3.5], pfIndexN(d, 1e6), 0.05)]; })()", tot, tmp_path)
    comuna, prova, perfil = r
    assert comuna["ori"] == "real" and comuna["sig"] == [10.37, 10.37]   # joc comú «2|1,5» a N = 10⁵, R incerta
    assert prova["ori"] == "prova" and len(prova["sig"]) == 3
    assert perfil["ori"] == "real" and perfil["uPitjor"] == pytest.approx(0.951, abs=0.001)


@real
@node
def test_pagina_n_u_i_sigma_no_es_barregen(tot, tmp_path):
    h = _js(_vista("C1 caixa", "espectre"), tot, tmp_path)
    t = _js(f"strip({_vista('C1 caixa', 'espectre')})", tot, tmp_path)
    assert "σ (punts) 1σ" in t and "tolerància 1σ" in t and "u = σ / tolerància" in t
    # sense p_k per finestra de neudet, la u d'una finestra amb σ real NO es calcula: l'estat diu per què
    assert "σ real i tolerància de prova no es divideixen" in h
    assert "pitjor u publicada per neudet" in t


@real
@node
def test_pagina_correlacions_per_a_un_joc_comu_i_no_calculat_per_a_la_resta(tot, tmp_path):
    h = _js(_vista("C1 caixa", "corr"), tot, tmp_path)
    assert h.count("<table") >= 3 and "pf-corr" in h and "pf-lim" in h
    t = _js(f"strip({_vista('C1 caixa', 'corr')})", tot, tmp_path)
    for x in ("σ (1σ, punts)", "Correlacions entre finestres", "Límit (semi-ample", "El límit no és σ"):
        assert x in t
    assert "no validat" in t   # l'interval conjunt del 95 %: estat, no xifra
    # una partició que no és cap dels quatre jocs comuns: «No calculat», sense inventar res
    t2 = _js(f"strip({_vista('C1 caixa', 'corr', 'PF.talls = [1.5, 3.0];')})", tot, tmp_path)
    assert "No calculat" in t2 and "Correlacions entre finestres" not in t2


@real
@node
def test_pagina_comparador_nomes_dins_del_mateix_grup(tot, tmp_path):
    h = _js(_vista("C1 caixa", "comp"), tot, tmp_path)
    noms = [x.split('"')[0] for x in h.split('data-pf-comp="')[1:]]
    assert noms == NOMS[:4] and not any(n.startswith("c_d3c") for n in noms)
    t = _js("strip(" + _vista("c_d3c G01", "comp") + ")", tot, tmp_path)
    assert "Tria almenys dos detectors" in t
    h2 = _js(_vista("c_d3c G01", "comp", "PF.comp = ['c_d3c G01', 'c_d3c G02'];"), tot, tmp_path)
    assert "G01" in h2 and "G02" in h2 and "límit «mescles»" in h2
    t3 = _js("strip(" + _vista("C1 caixa", "comp", "PF.comp = ['C1 caixa', 'B3'];") + ")", tot, tmp_path)
    assert "σ finestra 1" in t3 and "límit «mescles» (punts)" in t3 and "no es resumeixen" in t3
    t4 = _js("strip(" + _vista("C1 caixa", "comp", "PF.comp = ['C1 caixa', 'B3']; PF.cmode = 'millor';") + ")", tot, tmp_path)
    assert "N* (la menor N)" in t4 and "a N infinit" in t4 and "partició comuna" in t4


@real
@node
def test_pagina_estats_de_la_xarxa_amb_motiu_a_la_vista_de_n(tot, tmp_path):
    t = _js(f"strip({_vista('c_d3c G02', 'n')})", tot, tmp_path)
    assert "no aplicable" in t   # N < 10⁴: cap partició vàlida
    t2 = _js(f"strip({_vista('c_d3c G02', 'comp', 'PF.comp = [\"c_d3c G02\", \"c_d3c G01\"]; PF.cmode = \"millor\";')})", tot, tmp_path)
    assert "pendent" in t2   # la comuna de G02 amb W = 3 no és al fitxer


@real
@node
def test_pagina_cap_a_campanya_es_un_reservat_sense_accio(tot, tmp_path):
    h = _js(_vista("C1 caixa", "camp"), tot, tmp_path)
    assert "Cap a campanya" in h and "<button data-pf-camp" not in h and "pendent" in h


@real
@node
def test_pagina_cap_vista_peta_per_a_cap_detector_ni_cap_vista(tot, tmp_path):
    expr = ("(() => { const out = []; for(const n of Object.keys(PF.dd)) for(const v of PF_VISTES.map(x => x[0]))"
            " for(const W of [2, 3, 4]){ ini(n, v); PF.W = W; PF.talls = pfTallsDefecte(PF.dd[n], W, PF.delta);"
            " for(const mode of ['millor', 'fixa']){ PF.mode = mode; out.push(pfDetall(PF.dd[n]).length); } } return out; })()")
    r = _js(expr, tot, tmp_path)
    assert len(r) == 6 * 5 * 3 * 2 and all(x > 500 for x in r)


# ── l'API i els errors del lector (amb un neudet de mentida) ────────────────────────────────────────
def _faux(tmp_path, monkeypatch, doc=None, text=None):
    neu = tmp_path / "neu"
    d = neu / PC.REL
    d.mkdir(parents=True)
    (neu / "src" / "neudet" / "disseny").mkdir(parents=True)
    if text is not None:
        (d / PC.FITXER).write_text(text, encoding="utf-8")
    elif doc is not None:
        (d / PC.FITXER).write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    return neu


def _doc_min(**kw):
    t = {"perfil": [None, {"N": 1000.0, "u": 0.9, "talls": [2.0], "punts": [1.0, 1.0]}], "regla": None}
    d = {"motor": "Geant4, x", "disposicio": {"r8 z0": 2}, "canals": 3, "rang_canals": [0, 8], "taula": {"δ₀ 0.05|2": t},
         "comunes": {}}
    d.update(kw)
    return {"schema": PC.SCHEMA, "nivell_tolerancia": "1 sigma", "detectors": {"D": d}}


def test_sense_fitxer_peta_amb_on_mirar(tmp_path, monkeypatch):
    _faux(tmp_path, monkeypatch)
    with pytest.raises(Esp3Error, match="representatius"):
        PC.llista()


def test_json_invalid_peta_amb_on_mirar(tmp_path, monkeypatch):
    _faux(tmp_path, monkeypatch, text="{no és json")
    with pytest.raises(Esp3Error, match="no és JSON vàlid"):
        PC.llista()


def test_detector_desconegut_llista_els_que_hi_ha(tmp_path, monkeypatch):
    _faux(tmp_path, monkeypatch, doc=_doc_min())
    with pytest.raises(Esp3Error) as e:
        PC.detector("X")
    assert "'D'" in str(e.value) and "NEUDET_ROOT" in str(e.value)


def test_detector_sense_camps_peta_amb_el_nom(tmp_path, monkeypatch):
    d = _doc_min()
    del d["detectors"]["D"]["comunes"]
    _faux(tmp_path, monkeypatch, doc=d)
    with pytest.raises(Esp3Error, match="comunes"):
        PC.llista()


def test_regla_null_es_no_aplicable_i_perfil_null_es_estat_amb_motiu(tmp_path, monkeypatch):
    _faux(tmp_path, monkeypatch, doc=_doc_min())
    t = PC.detector("D")["taula"][0]
    assert {v["estat"] for v in t["regla"].values()} == {"no aplicable"}
    assert t["perfil"][0]["estat"] == "no aplicable" and t["perfil"][0]["motiu"]
    assert t["perfil"][0]["N"] is None   # cap detector la porta: la N no s'inventa
    assert t["perfil"][1]["estat"] == "valor"


def test_schema_desconegut_avisa_amb_el_nom(tmp_path, monkeypatch):
    d = _doc_min()
    d["schema"] = "neudet_finestres_perfil_v9"
    _faux(tmp_path, monkeypatch, doc=d)
    assert any("neudet_finestres_perfil_v9" in a for a in PC.llista()["avisos"])


def test_graella_que_es_contradiu_entre_detectors_peta(tmp_path, monkeypatch):
    d = _doc_min()
    e = json.loads(json.dumps(d["detectors"]["D"]))
    e["taula"]["δ₀ 0.05|2"]["perfil"][1]["N"] = 2000.0
    d["detectors"]["E"] = e
    _faux(tmp_path, monkeypatch, doc=d)
    with pytest.raises(Esp3Error, match="posició 1"):
        PC.llista()


@real
def test_rutes_de_l_api():
    assert [d["nom"] for d in api.perfil_llista()["detectors"]] == NOMS
    assert api.perfil("B3")["nom"] == "B3" and api.perfil_prova("B3")["prova"] is True
    srv = (ROOT / "src" / "simui" / "server.py").read_text(encoding="utf-8")
    for r in ("/api/perfil/llista", "/api/perfil/prova", "/api/perfil"):
        assert r in srv
