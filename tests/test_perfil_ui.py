"""test_perfil_ui.py — lector dels `representatius` (Laboratori · «Perfil de capacitat»; contracte `neudet_finestres_perfil_v1`).

Què es fixa
-----------
- **Test bessó:** es llegeix el `representatius.json` real de neudet (`NEUDET_ROOT/disseny/finestres/representatius/`):
  sis detectors en dos grups (un per `motor`, en l'ordre del fitxer, **sense rànquing comú**), la graella de 17 N, les
  N necessàries i els estats (`inassolible`, `no aplicable`, `pendent`) amb el seu motiu: mai una cel·la buida.
- Aquí només hi ha el lector dels representatius (la «millor partició a cada N» i la N*). Els perfils reals de
  `disseny/finestres/perfils/`, la previsió d'A i I, el comparador i la pàgina són a `test_perfil_finestres_ui.py`.
- **Divergències fixades:** el `perfil[]` de la xarxa porta `null` a N < 10⁴ (sense `N`): la graella és la del document;
  `regla` `null` (W = 4, diagnòstic) és `no aplicable`; `N_estrella: null` és `inassolible`.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import api, perfil_capacitat as PC  # noqa: E402
from simui.esp3_ui import Esp3Error  # noqa: E402

_NEU = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
real = pytest.mark.skipif(not (_NEU / PC.REL / PC.FITXER).is_file(),
                          reason="no hi ha neudet amb disseny/finestres/representatius (branca claude/task-6jn58g)")

NOMS = ["B3", "cleanA", "C1 caixa", "PORTA_0", "c_d3c G01", "c_d3c G02"]
GRUP_G4 = "Geant4, font al centre"
GRUP_XARXA = "XARXA, font externa a 70 cm"

@pytest.fixture(scope="module")
def tot():
    return {"llista": PC.llista(), "dd": {n: PC.detector(n) for n in NOMS}}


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
    """El lligam es fa pel títol de la vista: aquí es comprova que el dibuix sigui del mateix detector que el perfil, corona a corona."""
    import re
    rep = json.loads((_NEU / PC.REL / "representatius.json").read_text(encoding="utf-8"))["detectors"]
    for nom in NOMS:
        g = tot["dd"][nom].get("geometria")
        if g is None:
            continue
        vol = []                                             # els radis de les etiquetes, arrodonits al centímetre
        for clau, n in rep[nom]["disposicio"].items():
            vol += [int(re.match(r"r(\d+)", clau).group(1))] * n
        surt = sorted(t["radi"] for t in g["vista"]["tubs"])
        assert len(surt) == len(vol) and all(abs(x - y) <= .55 for x, y in zip(surt, sorted(vol))), \
            f"{nom}: el dibuix de {g['campanya']} és d'un altre detector"
    assert tot["dd"]["c_d3c G01"].get("geometria") is None                     # cap campanya amb passos no el porta
    g = tot["dd"]["C1 caixa"]["geometria"]
    assert g["campanya"] == "fin_caixa_01" and g["ordre"] == 2 and g["vista"]["tipus"] == "geometria"
    assert len(g["vista"]["tubs"]) == 18 and len(g["vista"]["lacl3"]) == 4   # els 18 tubs i els 4 LaCl₃ del pas 2


@real
def test_meta_de_procedencia_i_dades_pendents_amb_nom(tot):
    ll = tot["llista"]
    assert "citable" in ll and "avisos_meta" in ll
    assert len(ll["dades"]) == len(PC.DADES) and all(len(x) == 3 for x in ll["dades"])
    # res no és «pendent de neudet»: els perfils reals ja hi són. El que falta, amb nom i motiu:
    pend = {x[0]: x[1] for x in ll["dades"] if x[1].startswith("pendent")}
    assert len(pend) == 2 and all(x[2] == "—" for x in ll["dades"] if x[1].startswith("pendent"))
    assert any("18 canals d'A i I" in k and "tubs d'una corona" in v for k, v in pend.items())   # K18 d'A i I
    assert any("A i I" in k and v == "pendent de Geant4" for k, v in pend.items())   # les quatre categories d'A i I
    assert not any(x[1] == "pendent de neudet" for x in ll["dades"])
    # el mapa no es presenta com a Geant4
    assert [x[1] for x in ll["dades"] if "Perfils d'A i I" in x[0]] == ["previsió del mapa, no Geant4"]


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
    assert api.perfil("B3")["nom"] == "B3"
    srv = (ROOT / "src" / "simui" / "server.py").read_text(encoding="utf-8")
    for r in ("/api/perfil/llista", "/api/perfil/finestres/llista", "/api/perfil/finestres", "/api/perfil/comparador", "/api/perfil"):
        assert r in srv
    assert "/api/perfil/prova" not in srv and not hasattr(api, "perfil_prova")   # la maqueta de prova ja no hi és
