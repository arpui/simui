"""«Prova amb un espectre»: la UI llegeix `simulacre/<candidat>.json` de neudet i no calcula res."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from simui import campanya_vista as CV
from simui import simulacre as SM

INDEX = (Path(__file__).parents[1] / "src/simui/static/index.html").read_text(encoding="utf-8")
CAMP, CAND = "camp_x", "r1_a"


def _doc(**extra):
    fin = {"real": {"fraccio": 0.6, "neutrons": 6e5}, "nomes_S": {"fraccio": 0.5, "min": 0.2, "max": 0.9, "tipus": "extrems"},
           "recuperat": {"fraccio": 0.55, "mes_menys": 0.05, "neutrons": 5.5e5, "neutrons_mes_menys": 5e4, "tipus_mes_menys": "mig_interval"},
           "tolerancia": 0.1, "real_dins_mes_menys": True, "real_dins_tolerancia": True, "decisio": {"sortida": "prou sota S", "motiu": "m"}}
    return {"schema": SM.ESQUEMA, "campanya": CAMP, "demanda": "A", "ronda": 1, "candidat": CAND, "talls_MeV": [2.7],
            "finestres": [{"E0_MeV": 0.0, "E1_MeV": 2.6999999999999997}],
            "nivells_S": [{"id": "S0", "nom": "res", "descripcio": "d0"}, {"id": "S3", "nom": "blanc", "descripcio": "d3"}],
            "exposicions": [{"id": "1e6_sense", "N": 1e6, "calibrat": False}],
            "espectres": [{"id": "e1", "nom": "Cf <b>", "origen": "cf252", "classe": "fissio", "fraccio_sobre_10MeV": 0.02}],
            "resultats": [{"espectre": "e1", "S": "S0", "font_dins_S": False, "exposicio": "1e6_sense",
                           "comptes": {"total": 1234, "canals_llegits": 3}, "p": 0.5,
                           "decisio": {"sortida": "falta font", "motiu": "perquè sí"}, "finestres": [fin]}], **extra}


@pytest.fixture
def camp(tmp_path, monkeypatch):
    d = tmp_path / CAMP
    (d / "algorisme/A/simulacre").mkdir(parents=True)
    (d / "campanya.yaml").write_text("estat: oberta\n", encoding="utf-8")
    monkeypatch.setattr(CV, "campanyes_root", lambda: tmp_path)
    return d / "algorisme/A/simulacre"


def test_llegeix_el_fitxer_tal_com_es_tambe_des_de_resultats(camp):
    (camp / f"{CAND}.json").write_text(json.dumps(_doc()), encoding="utf-8")
    from simui import api
    assert api.campanya_simulacre(CAMP, CAND)["demandes"][0]["dades"] == _doc()
    r = SM.simulacre(CAMP + "_resultats", CAND)
    assert r["campanya"] == CAMP and r["demandes"][0]["dades"] == _doc() and "falta" in r["demandes"][0]["procedencia"]


def test_pendent_amagat_i_errors(camp):
    assert SM.simulacre(CAMP, CAND) == {"te": False, "campanya": CAMP, "demandes": []}
    (camp / "altre.json").write_text("{}", encoding="utf-8")
    r = SM.simulacre(CAMP, CAND)
    assert r["te"] and not r["demandes"] and r["ordre"].endswith(f"marc_simulacre.py {CAMP} {CAND}")
    (camp / f"{CAND}.json").write_text(json.dumps(_doc(schema="v2")), encoding="utf-8")
    with pytest.raises(CV.CampanyaError, match="v2"):
        SM.simulacre(CAMP, CAND)
    with pytest.raises(CV.CampanyaError):
        SM.simulacre(CAMP, "../x")


def _html(tmp_path, R, sel=None):
    js = INDEX[INDEX.index("// SIMULACRE-UI-BEGIN"):INDEX.index("// SIMULACRE-UI-END")]
    f = tmp_path / "s.js"
    f.write_text("const escD = s => String(s ?? '').replace(/</g, '&lt;'); const fmtNum = x => String(x);\n" + js +
                 f"\nconsole.log(smHtml({json.dumps(R)}, {json.dumps(sel or {})}));", encoding="utf-8")
    return subprocess.run(["node", str(f)], capture_output=True, text=True, check=True).stdout


def _R(doc):
    return {"te": True, "demandes": [{"dades": doc, "fitxer": "f.json", "procedencia": {"neudet": "abc"}}]}


@pytest.mark.skipif(not shutil.which("node"), reason="cal node")
def test_pagina(tmp_path):
    h = _html(tmp_path, _R(_doc()), {"S": "S3"})          # S3 no hi és per a aquesta font: s'agafa la que sí
    for x in ("Decisió: falta font", "perquè sí", "1234", "NO compleix la suposició S0", "no té sentit", "2.0 % és per sobre",
              "60.0 %", "55.0 % ± 5.0 %", "0–2,7 MeV", "Cf &lt;b>", "no diu el <code>motor</code>"):
        assert x in h, x
    assert "undefined" not in h and "NaN" not in h
    assert "600000" in _html(tmp_path, _R(_doc()), {"u": "n"})
    m = {"lector": "Geant4", "comptes": "resposta G4", "neutrons_lector": 5000, "neutrons_comptes": 7000}
    h = _html(tmp_path, _R(_doc(motor=m)))
    assert all(x in h for x in ("Lector: <b>Geant4</b>", "resposta G4", "5000", "7000")) and "no diu el" not in h
    assert _html(tmp_path, {"te": False, "demandes": []}).strip() == ""
    assert "Pendent" in _html(tmp_path, {"te": True, "demandes": [], "ordre": "o"})


@pytest.mark.skipif(not shutil.which("node"), reason="cal node")
def test_bessona_amb_els_fitxers_de_neudet(tmp_path):
    try:
        r = SM.simulacre("fin_caixa_04", "r1_a_directe_a")
    except CV.CampanyaError as e:
        pytest.skip(str(e))
    if not r["demandes"]:
        pytest.skip("el checkout de neudet no porta el simulacre de fin_caixa_04")
    d = r["demandes"][0]["dades"]
    for x in d["resultats"]:
        h = _html(tmp_path, r, {"esp": x["espectre"], "S": x["S"], "exp": x["exposicio"]}) if x is d["resultats"][0] or x is d["resultats"][-1] else ""
        assert "undefined" not in h and "NaN" not in h
        if h:
            assert f"Decisió: {x['decisio']['sortida']}" in h
