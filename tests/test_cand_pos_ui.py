"""test_cand_pos_ui.py — CAND-POS (Albert, 2026-11-30): a la pàgina d'un candidat,
(1) llista plegable de les posicions numèriques del que es veu, (2) ε(E) i Pareto de l'etapa amb els altres en gris
i el candidat destacat en un gruix i color propis.

Què es fixa
-----------
- `germans_de_etapa` només llegeix el `candidats.csv` (res no es recalcula); sense csv, None; columnes que falten → avís.
- `geometria_de_candidat` porta `params` (els del candidat de neudet) perquè la llista els pugui mostrar.
- `/api/results` porta `germans` a les entrades OK (la UI no calcula res).
- JS pur (node): `cpPlana`, `cpPosicions`, `cpEpsGraf`, `kPareto(…, destac)`, `cpGrafics`.
Sense neudet, els tests amb dades reals es salten.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import campanya_vista as CV  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _js(expr: str, dades: dict):
    a = INDEX.index("// CAND-POS-BEGIN"), INDEX.index("// CAND-POS-END")
    kp = INDEX.index("function kPareto")
    kp = INDEX[kp:INDEX.index("// ── CAND-POS", kp)]
    js = ("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
          + INDEX[INDEX.index("function fmtNum"):INDEX.index("// ── Neudet: els tres nivells")] + kp + INDEX[a[0]:a[1]] +
          "const D = " + json.dumps(dades) + "; console.log(JSON.stringify(" + expr + "));")
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout)


# ── servidor: germans_de_etapa ────────────────────────────────────────────────────────

def _csv(tmp_path, cols, rows):
    (tmp_path / "candidats.csv").write_text(",".join(cols) + "\n" + "\n".join(",".join(r) for r in rows) + "\n", encoding="utf-8")
    return tmp_path


def test_germans_sense_csv_es_none(tmp_path):
    assert CV.germans_de_etapa(tmp_path, [1.0, 2.0]) is None


def test_germans_llegeix_el_csv_tal_com_es(tmp_path):
    d = _csv(tmp_path, ["nom", "hash", "pareto_rang", "robusta", "eps_av_5", "F_5", "eps_1MeV", "eps_2MeV", "sig_1MeV", "sig_2MeV", "eps0_1MeV", "params"],
             [["a", "h1", "0", "1", "0.3", "2.5", "0.1", "0.2", "0.01", "0.02", "0.5", '"{}"'],
              ["b", "h2", "", "0", "0.1", "", "0.05", "", "", "", "0.4", '"{}"']])
    g = CV.germans_de_etapa(d, [1.0, 2.0])
    assert g["energies_MeV"] == [1.0, 2.0] and g["avisos"] == []
    a, b = g["candidats"]
    assert (a["hash"], a["pareto_rang"], a["robusta"], a["eps"], a["sig"]) == ("h1", 0, True, [0.1, 0.2], [0.01, 0.02])
    assert a["metr"] == {"eps_av_5": 0.3, "F_5": 2.5}               # res per energia ni params/nom/hash a les mètriques
    assert (b["pareto_rang"], b["robusta"], b["eps"], b["metr"]) == (None, False, [0.05, None], {"eps_av_5": 0.1})


def test_germans_avisa_de_les_energies_que_no_hi_son(tmp_path):
    d = _csv(tmp_path, ["nom", "hash", "eps_1MeV"], [["a", "h", "0.1"]])
    g = CV.germans_de_etapa(d, [1.0, 2.0])
    assert g["candidats"][0]["eps"] == [0.1, None] and "eps_2MeV" in g["avisos"][0]


def _mb10a_01_motor(motor="B1"):
    try:
        from simphy.mcgen import design as DES
        p = DES.neudet_root() / "disseny" / "campanyes" / "mb10a_01" / "etapes" / "S1" / "motors" / motor
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"neudet no és present: {e}")
    if not (p / "candidats.csv").is_file() or not (p / "resultats_tub.json").is_file():
        pytest.skip(f"{p}: neudet ha mogut la campanya")
    return p


def test_germans_de_mb10a_01_son_els_del_csv_real():
    p = _mb10a_01_motor()
    en = json.loads((p / "resultats_tub.json").read_text())["energies_MeV"]
    g = CV.germans_de_etapa(p, en)
    import csv
    rows = list(csv.DictReader(open(p / "candidats.csv", encoding="utf-8")))
    assert [c["hash"] for c in g["candidats"]] == [r["hash"] for r in rows]
    assert {"eps_av_5", "F_5"} <= set(g["candidats"][0]["metr"])
    assert len(g["candidats"][0]["eps"]) == len(en) and g["avisos"] == []
    r0 = rows[0]
    assert g["candidats"][0]["eps"][-1] == pytest.approx(float(r0[f"eps_{en[-1]:g}MeV"]))


def test_api_results_porta_germans_a_les_entrades_ok():
    src = (ROOT / "src" / "simui" / "api.py").read_text(encoding="utf-8")
    assert 'x["germans"] = CV.germans_de_etapa(x["path"], x["energies_MeV"])' in src


def test_la_geometria_porta_els_params_del_candidat():
    src = (ROOT / "src" / "simui" / "campanya_geometria.py").read_text(encoding="utf-8")
    assert '"params": _params_json(cand)' in src
    from simui import campanya_geometria as GEO

    class C:
        params = {"a": (1, 2), "b": {"c": 3.5}}
    assert GEO._params_json(C()) == {"a": [1, 2], "b": {"c": 3.5}}


# ── UI: posicions ───────────────────────────────────────────────────────────────────────

GEO = {"params": {"gap": 1.5, "a0": {"r": 4.0, "n": 2}, "tpe": [{"centre": [1, 2], "rot": 90}], "llista": [1, 2, 3], "res": None},
       "bloc": {"forma": "cilindre", "material": "PE", "radi_cm": 15, "alzada_cm": 40, "forat": {"forma": "quadrat", "costat_cm": 5}},
       "tubs": [{"x": 0, "y": 10.2, "z": 18.5, "tipus": "He3", "eix": "z", "sentit": 1}, {"x": 0, "y": 10.2, "z": -18.5, "tipus": "He3"}],
       "cossos": [{"nom": "cos<1>", "material": "Cd", "forma": "caixa", "x": 1, "y": 2, "w": 3}],
       "reflectors": [], "barres": [], "tpe": [{"centre": [1, 2], "rot": 90, "w": 7, "h": 10}]}


@node
def test_cpPlana_aplana_sense_object_object():
    r = _js("cpPlana(D.p)", {"p": GEO["params"]})
    d = dict((k, v) for k, v in r)
    assert d == {"gap": "1.5", "a0.r": "4", "a0.n": "2", "tpe[1].centre": "(1, 2)", "tpe[1].rot": "90", "llista": "(1, 2, 3)", "res": "—"}
    assert not any("[object" in v for v in d.values())


@node
def test_cpPosicions_llista_tot_el_que_es_dibuixa_i_es_plegable():
    h = _js("cpPosicions(D.g)", {"g": GEO})
    assert h.startswith("<details") and "data-posicions" in h and "<summary>Posicions numèriques" in h and " open" not in h.split(">")[0]
    for t in ("Paràmetres del candidat", "a0.r", ">Bloc<", "quadrat, costat 5 cm", ">Tubs<", ">10.2<", ">-18.5<", ">He3<",
              ">Cossos<", "cos&lt;1&gt;", "x = 1", ">tPE (petjada en planta)<", ">7<", ">10<", "2 tubs", "1 cossos", "1 tPE"):
        assert t in h, t
    assert "[object" not in h and "undefined" not in h and "NaN" not in h


@node
def test_cpPosicions_sense_geometria_no_pinta_res():
    assert _js("cpPosicions(null)", {}) == ""


# ── UI: gràfics ─────────────────────────────────────────────────────────────────────────

def _g(n=4):
    E = [0.1, 1.0, 5.0]
    cs = [{"hash": f"h{i}", "nom": f"c{i}", "pareto_rang": 0 if i == 0 else 1, "robusta": False,
           "eps": [0.1 * (i + 1), 0.2 * (i + 1), 0.3 * (i + 1)], "sig": [0.01, 0.02, 0.03],
           "metr": {"eps_av_5": 0.1 * (i + 1), "F_5": 2.0 - 0.1 * i}} for i in range(n)]
    return {"energies_MeV": E, "candidats": cs, "avisos": []}


@node
def test_cpEpsGraf_destaca_el_candidat_i_la_resta_son_grisos():
    h = _js("cpEpsGraf(D.g, 'h2')", {"g": _g()})
    assert h.count('data-destacat="h2"') == 1 and "var(--dest)" in h and "stroke-width:3.5" in h
    assert h.count('data-cp="frontera"') == 1 and h.count('data-cp="resta"') == 2          # h0 és la frontera; h1 i h3 la resta
    assert "NaN" not in h and "undefined" not in h


@node
def test_cpEpsGraf_te_titols_d_eixos_graella_i_marca_les_energies_calculades():
    h = _js("cpEpsGraf(D.g, 'h2')", {"g": _g()})
    assert "Energia E (MeV)" in h and "escala logarítmica" in h and "Eficiència total ε(E)" in h        # títols dels dos eixos
    assert 'data-grid="major"' in h and 'data-grid="menor"' in h and "var(--grid)" in h                  # graella visible
    assert h.count("data-energia-calculada=") == 3                                                      # una marca a l'eix per energia calculada
    assert h.count("<circle data-pc") == 3 * 4                                                          # un punt per energia i candidat (4 candidats × 3 E)
    assert "data-cp-llegenda" in h and "energies realment calculades (0.1, 1, 5 MeV)" in h and "només els uneixen" in h


@node
def test_cpEpsGraf_diu_si_el_candidat_no_hi_es():
    h = _js("cpEpsGraf(D.g, 'nope')", {"g": _g()})
    assert "data-destacat" not in h and "no és al" in h


@node
def test_cpEpsGraf_sense_valors_ho_diu():
    g = _g(2)
    for c in g["candidats"]:
        c["eps"] = [None, None, None]
    assert "Cap candidat" in _js("cpEpsGraf(D.g, 'h0')", {"g": g})


EIX = [{"metrica": "eps_av_5", "sentit": "max"}, {"metrica": "F_5", "sentit": "min"}]


@node
def test_kPareto_destac_pinta_el_candidat_a_part_i_sense_destac_no_canvia():
    e = {"nom": "S1", "candidats": [{"hash": c["hash"], "nom": c["nom"], "pareto_rang": c["pareto_rang"], **c["metr"]} for c in _g()["candidats"]]}
    h = _js("kPareto(D.e, D.eix, 'h2')", {"e": e, "eix": EIX})
    assert h.count('data-destacat="h2"') == 1 and "var(--dest)" in h and "el candidat d'aquesta pàgina" in h
    n = _js("kPareto(D.e, D.eix)", {"e": e, "eix": EIX})
    assert "data-destacat" not in n and "var(--dest)" not in n and "Anell taronja: verificat a Geant4" in n


@node
def test_cpGrafics_junta_els_dos_i_explica_el_que_falta():
    x = {"retol": "S1", "etapa": "S1", "germans": _g()}
    h = _js("cpGrafics(D.x, 'h1', D.eix, 'mb10a_01')", {"x": x, "eix": EIX})
    assert "data-cp-grafics" in h and "data-cp-eps" in h and h.count('data-destacat="h1"') == 2
    sense_eix = _js("cpGrafics(D.x, 'h1', null, 'mb10a_01')", {"x": x})
    assert "no declara els eixos del Pareto" in sense_eix and "data-cp-eps" in sense_eix
    mal = _js("cpGrafics(D.x, 'h1', D.eix, 'c')", {"x": x, "eix": [{"metrica": "zzz", "sentit": "max"}, EIX[1]]})
    assert "no té la columna" in mal and "<code>zzz</code>" in mal
    assert _js("cpGrafics(D.x, 'h1', D.eix, 'c')", {"x": {"germans": None}, "eix": EIX}) == ""


def test_el_markup_de_la_pagina_i_de_la_targeta():
    assert '<div id="d-pos"></div>' in INDEX and "Q('#d-pos').innerHTML = cpC1Llesques(geo) + cpPosicions(geo)" in INDEX
    assert "${ok ? rGrafics(e) : ''}" in INDEX and "KC.v && KC.v.id === de && KC.v.pareto" in INDEX
    assert "--dest:#d9480f" in INDEX


def test_rComp_llegeix_la_comparativa_de_l_api_abans_d_usar_c_files():
    """Regressió (UI-MULTIMOTOR l'havia esborrada): `rComp` usa `c.files`, i `c` ha de ser `RS.comp`; si no, `rPinta` peta
    i tota la secció «Resultats per tub» queda en un «c is not defined»."""
    i = INDEX.index("function rComp(caps){")
    cos = INDEX[i:INDEX.index("\nfunction ", i + 10)]
    assert "const c = RS.comp;" in cos and cos.index("const c = RS.comp;") < cos.index("c.files")


@node
def test_cpPosicions_arrodoneix_el_soroll_de_coma_flotant_nomes_per_mostrar():
    g = {"params": {}, "bloc": {"forma": "cub", "material": "PE", "mides_cm": [50, 35.00000000001, 70]},
         "tubs": [{"x": 3.67e-16, "y": 6, "z": 20.220000000000002, "tipus": "t"}], "cossos": [], "tpe": []}
    h = _js("cpPosicions(D.g)", {"g": g})
    assert ">0<" in h and ">20.22<" in h and "e-16" not in h and "(50, 35, 70)" in h
