"""test_dieaway_ui.py — DIEAWAY (coordinador, 1-12): el bloc «Temps de detecció» a la fitxa del candidat.

Contracte de neudet `docs/site/contractes/simphy_ui.md` §33 (v1.37): clau additiva `dieaway` als
`etapes/<E>/motors/<motor>_g4/resultats_tub.json` (a primer nivell, els paràmetres; per candidat, una llista per mètrica alineada amb
`energies_MeV`, `null` = no concloent).

Què es fixa
-----------
- Sense la clau (o sense cap `_g4`, o un altre hash): `entrades` buit, sense error, i la pàgina no pinta res.
- Amb la clau: les dades de neudet tal com són (res no es calcula ni es copia).
- Una llista que no s'alinea amb `energies_MeV`: error en paraules, amb on buscar-ho (mai s'estira ni es retalla).
- `null` (no concloent) es veu «—», mai un 0.
- **Test bessó:** per a mb10a_02 S2 `tpe8P_0064_cd0-0` (`e44e51cb4216`), cada valor del `resultats_tub.json` de neudet surt a la
  pàgina (a 4 xifres significatives), a la fila de la seva energia; i les mètriques que la UI pinta són al text del contracte §33b.
- L'endpoint `/api/campanya/dieaway` existeix i el full l'usa.
Sense neudet (o sense aquest exemple), els tests amb dades reals es salten.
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

from simui import campanya_dieaway as DIE  # noqa: E402
from simui import campanya_vista as CV  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
CAMP, ETAPA, MOTOR, NOM, HASH = "mb10a_02", "S2", "B1_g4", "tpe8P_0064_cd0-0", "e44e51cb4216"
_NEU = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
_DIR = _NEU / "disseny" / "campanyes" / CAMP
_RT = _DIR / "etapes" / ETAPA / "motors" / MOTOR / "resultats_tub.json"
_CONTRACTE = _NEU / "docs" / "site" / "contractes" / "simphy_ui.md"


def _porta_dieaway() -> bool:
    try:
        return _RT.is_file() and "dieaway" in (json.loads(_RT.read_text(encoding="utf-8"))["candidats"].get(HASH) or {})
    except (OSError, ValueError):
        return False


real = pytest.mark.skipif(not _porta_dieaway(), reason="neudet no té mb10a_02 S2 B1_g4 amb dieaway (§33)")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _copia(tmp: Path, mut=None) -> Path:
    """Una campanya mínima: el manifest de neudet i el `resultats_tub.json` del G4, amb `mut(doc)` aplicat si cal."""
    d = tmp / CAMP
    (d / "etapes" / ETAPA / "motors" / MOTOR).mkdir(parents=True)
    shutil.copy(_DIR / "campanya_ui.json", d / "campanya_ui.json")
    doc = json.loads(_RT.read_text(encoding="utf-8"))
    if mut:
        mut(doc)
    (d / "etapes" / ETAPA / "motors" / MOTOR / "resultats_tub.json").write_text(json.dumps(doc), encoding="utf-8")
    return d


@real
def test_amb_la_clau_dona_les_dades_tal_com_son(tmp_path):
    doc = json.loads(_RT.read_text(encoding="utf-8"))
    r = DIE.de_candidat(_copia(tmp_path), HASH)
    assert len(r["entrades"]) == 1
    x = r["entrades"][0]
    assert (x["etapa"], x["motor"]) == (ETAPA, MOTOR)
    assert x["fitxer"] == f"etapes/{ETAPA}/motors/{MOTOR}/resultats_tub.json"
    assert x["energies_MeV"] == doc["energies_MeV"]
    assert x["global"] == doc["dieaway"] and x["dades"] == doc["candidats"][HASH]["dieaway"]      # tal com són


@real
def test_sense_la_clau_no_hi_ha_apartat_ni_error(tmp_path):
    d = _copia(tmp_path, lambda doc: [c.pop("dieaway", None) for c in doc["candidats"].values()] and doc.pop("dieaway", None))
    assert DIE.de_candidat(d, HASH)["entrades"] == []


@real
def test_un_altre_hash_i_una_campanya_sense_g4_no_hi_surten(tmp_path):
    assert DIE.de_candidat(_copia(tmp_path), "000000000000")["entrades"] == []
    buida = tmp_path / "buida" / CAMP
    buida.mkdir(parents=True)
    shutil.copy(_DIR / "campanya_ui.json", buida / "campanya_ui.json")
    assert DIE.de_candidat(buida, HASH)["entrades"] == []


@real
def test_una_llista_que_no_s_alinea_amb_les_energies_diu_on_buscar_ho(tmp_path):
    def mut(doc):
        doc["candidats"][HASH]["dieaway"]["tau_us"] = doc["candidats"][HASH]["dieaway"]["tau_us"][:-1]
    with pytest.raises(CV.CampanyaError) as e:
        DIE.de_candidat(_copia(tmp_path, mut), HASH)
    assert "tau_us" in str(e.value) and "energies_MeV" in str(e.value) and "§33b" in str(e.value) and ETAPA in str(e.value)


def test_falta_el_hash():
    with pytest.raises(CV.CampanyaError):
        DIE.de_candidat(Path("/no/hi/es"), "")


def test_l_endpoint_i_el_full_l_usen():
    assert '"/api/campanya/dieaway"' in (ROOT / "src" / "simui" / "server.py").read_text(encoding="utf-8")
    assert "def campanya_dieaway" in (ROOT / "src" / "simui" / "api.py").read_text(encoding="utf-8")
    assert "/api/campanya/dieaway?id=" in INDEX and 'id="d-dieaway"' in INDEX
    assert "dDieaway(c);" in INDEX and "'#d-dieaway'" in INDEX


@pytest.mark.skipif(not _CONTRACTE.is_file(), reason="neudet no és present")
def test_les_metriques_que_la_ui_coneix_son_al_contracte_33b():
    text = _CONTRACTE.read_text(encoding="utf-8")
    sec = text[text.index("### 33b"):text.index("### 33c")]
    perduts = [k for k in DIE.METRIQUES if f"`{k}`" not in sec]
    assert not perduts, f"mètriques que el contracte §33b ja no cita (neudet ha canviat el contracte): {perduts}"
    for k in re.findall(r"dieaway\.(\w+)", INDEX):                                        # (cap referència a una clau fora del contracte)
        assert k in DIE.METRIQUES, k


def _js(expr: str, r: dict):
    a, b = INDEX.index("// DIEAWAY-BEGIN"), INDEX.index("// DIEAWAY-END")
    js = ("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
          "const kEnc = encodeURIComponent;"
          + INDEX[INDEX.index("function cpTaula"):INDEX.index("// La llista de posicions de `geo`")]
          + INDEX[a:b] + "const R = " + json.dumps(r) + "; console.log(JSON.stringify(" + expr + "));")
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-800:]
    return json.loads(p.stdout)


def _files(html: str):
    return [[re.sub(r"<[^>]+>", "", c) for c in re.findall(r"<td>(.*?)</td>", tr)] for tr in re.findall(r"<tr>(.*?)</tr>", html)
            if "<td>" in tr]


@real
@node
def test_besso_la_pagina_porta_cada_valor_de_neudet_a_la_fila_de_la_seva_energia(tmp_path):
    doc = json.loads(_RT.read_text(encoding="utf-8"))
    di = doc["candidats"][HASH]["dieaway"]
    r = DIE.de_candidat(_copia(tmp_path), HASH)
    html = _js("dieHtml(R)", r)
    files = _files(html)
    assert len(files) == len(doc["energies_MeV"]) == 24
    cap = re.findall(r"<th>(.*?)</th>", html)
    ordre = {"τ (µs)": "tau_us", "σ τ": "tau_sig_us", "t₅₀ (µs)": "t50_us", "σ t₅₀": "t50_sig_us", "t₉₀ (µs)": "t90_us",
             "σ t₉₀": "t90_sig_us", "frac. dins W": "frac_W", "σ frac.": "frac_W_sig", "ε dins W": "eps_W"}
    assert set(ordre) <= set(cap[1:])                                       # τ, t₅₀, t₉₀, fracció dins de W i les σ hi són
    for i, f in enumerate(files):
        assert float(f[0]) == pytest.approx(doc["energies_MeV"][i], rel=1e-3)
        assert int(f[cap.index("n detectats")]) == di["n_det"][i]
        for etiq, clau in ordre.items():
            v = di[clau][i]
            cel = f[cap.index(etiq)]
            if v is None:
                assert cel == "—", (i, clau)
            else:
                assert float(cel) == pytest.approx(v, rel=6e-4), (i, clau, cel, v)
    g = doc["dieaway"]
    assert f"W = {g['W_us']:g} µs" in html and f"{g['tram_tau_us'][0]:g}–{g['tram_tau_us'][1]:g} µs" in html
    assert 'data-dieaway-def="tau"' in html and g["tau"][:30] in html.replace("&#39;", "'")      # les definicions són de neudet


@real
@node
def test_un_no_concloent_es_veu_com_a_guio_mai_com_a_zero(tmp_path):
    def mut(doc):
        di = doc["candidats"][HASH]["dieaway"]
        for k in ("tau_us", "tau_sig_us", "t50_us"):
            di[k][3] = None
    r = DIE.de_candidat(_copia(tmp_path, mut), HASH)
    html = _js("dieHtml(R)", r)
    cap = re.findall(r"<th>(.*?)</th>", html)
    f = _files(html)[3]
    assert [f[cap.index(c)] for c in ("τ (µs)", "σ τ", "t₅₀ (µs)")] == ["—", "—", "—"]
    assert "no concloent" in html


@node
def test_sense_entrades_la_pagina_no_pinta_res():
    assert _js("dieHtml(R)", {"id": "x", "hash": "h", "entrades": []}) == ""


@node
def test_sense_les_sigmes_nomes_surten_les_columnes_que_neudet_porta():
    r = {"id": "x", "hash": "h", "entrades": [{"etapa": "S", "motor": "B1_g4", "fitxer": "f", "energies_MeV": [1.0, 2.0],
                                               "global": {"W_us": 100.0, "tram_tau_us": [200, 1000]},
                                               "dades": {"n_det": [5, 6], "tau_us": [150.5, None]}}]}
    html = _js("dieHtml(R)", r)
    assert re.findall(r"<th>(.*?)</th>", html) == ["E (MeV)", "n detectats", "τ (µs)"]
    assert _files(html) == [["1", "5", "150.5"], ["2", "6", "—"]]


@node
def test_eps_dins_w_porta_el_llindar_de_la_seva_entrada():
    """Coordinador 1-12 (traçabilitat): «ε dins W» diu el llindar; sense ε dins W no hi ha res a etiquetar."""
    def r(llindar, amb_eps=True):
        dades = {"n_det": [5], "tau_us": [150.5]}
        if amb_eps:
            dades["eps_W"] = [0.12]
        return {"id": "x", "hash": "h", "entrades": [{"etapa": "S", "motor": "B1_g4", "fitxer": "f", "energies_MeV": [1.0],
                                                      "global": {"W_us": 100.0, "tram_tau_us": [200, 1000]}, "dades": dades, "llindar": llindar}]}
    assert "ε dins W · llindar 150 keV" in _js("dieHtml(R)", r({"llindar_keV": 150.0, "etiqueta": "llindar 150 keV", "font": "neudet"}))
    assert "ε dins W · llindar no declarat" in _js("dieHtml(R)", r({"llindar_keV": None, "etiqueta": "llindar no declarat", "font": "no declarat"}))
    assert "data-llindar" not in _js("dieHtml(R)", r({"llindar_keV": 150.0, "etiqueta": "llindar 150 keV"}, amb_eps=False))
