"""test_ui_campanyes.py — les rutes de la pestanya Campanyes, amb un servidor real.

Què es fixa
-----------
- `/api/campanyes`, `/api/campanya/vista` i `/api/campanya/carrega` responen per a c04_draft, amb el provisional.
- `/api/campanya/fitxer` serveix el PDF com a `application/pdf`, el `.md` i les figures; i rebutja amb 403
  els traversals, els camins absoluts, els reports que el manifest no llista i els ids que no són campanyes.
- La pàgina té la pestanya «Neudet», amb la llista de campanyes i la vista, i els identificadors que el JS usa.
Sense neudet, els tests amb dades reals es salten.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simphy.mcgen import design as D  # noqa: E402
from simui import server  # noqa: E402


@pytest.fixture(scope="module")
def url():
    try:
        D.neudet_root()
    except D.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    srv = server.make_server("127.0.0.1", 0)              # port efímer
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def _get(base: str, path: str):
    try:
        with urllib.request.urlopen(base + path, timeout=60) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", ""), e.read()


def _fitxer(base: str, id_: str, rel: str):
    q = urllib.parse.urlencode({"id": id_, "rel": rel})
    return _get(base, "/api/campanya/fitxer?" + q)


def test_la_pagina_te_la_pestanya_i_els_identificadors(url):
    code, _, body = _get(url, "/")
    html = body.decode()
    assert code == 200
    assert 'data-tab="neudet"' in html and 'id="pg-neudet"' in html
    # la llista de campanyes (agrupades, «altres» plegades) i la vista de la campanya seleccionada
    assert 'id="n-camps"' in html and 'id="k-out"' in html
    assert 'data-k="solt"' in html and 'Obre un disseny' in html
    assert html.index('data-tab="sim"') < html.index('data-tab="neudet"')


def test_llista_inclou_c04_com_a_provisional(url):
    code, _, body = _get(url, "/api/campanyes")
    d = json.loads(body)
    assert code == 200
    c04 = next(c for c in d["campanyes"] if c["id"] == "c04_draft")
    assert c04["estat_manifest"] == "draft" and c04["estat_yaml"] == "jutjada"   # dos estats, no un
    assert c04["grup"] == "principal"                                              # flux nou (fitxa: 1), manifest provisional
    assert c04["manifest"] is True and c04["provisional"] is False          # neudet 711addf: ja hi és


def test_vista_de_c04_ve_del_manifest_i_te_el_cens_de_no_declarades(url):
    """v1.27 (§13c): `etapes[]` és el que declara el yaml (`S1`, sense execució) i les dues etapes que han
    corregut són a `etapes_no_declarades`. El que es servia abans —`S1_draft` dins d'`etapes`— era justament
    el que la nova clau volia deixar de dir (vegeu tests/test_etiq_no_decl.py)."""
    code, _, body = _get(url, "/api/campanya/vista?id=c04_draft")
    v = json.loads(body)
    assert code == 200
    assert v["provisional"] is False                                     # campanya_ui.json de neudet
    assert [e["nom"] for e in v["etapes"]] == ["S1"] and v["etapes"][0]["executada"] is False
    assert [e["nom"] for e in v["etapes_no_declarades"]] == ["S1_draft", "S1_draft_g4"]
    assert v["pareto"]["eixos"][0] == {"metrica": "eps_mitja", "sentit": "max"}
    assert v["judici"]


def test_carrega_torna_el_yaml_com_a_formulari(url):
    code, _, body = _get(url, "/api/campanya/carrega?id=c04_draft")
    d = json.loads(body)
    assert code == 200
    assert d["form"]["id"] == "c04_draft"
    assert "S1" in d["form"]["etapes"]


def test_el_pdf_es_serveix_com_a_pdf(url):
    code, ctype, body = _fitxer(url, "c04_draft", "docs/site/report/2026-10-26_c04_draft.pdf")
    assert code == 200
    assert ctype == "application/pdf"
    assert body.startswith(b"%PDF")


def test_el_md_i_les_figures_es_serveixen(url):
    code, ctype, body = _fitxer(url, "c04_draft", "docs/site/report/2026-10-26_c04_draft.md")
    assert code == 200 and ctype.startswith("text/plain") and body
    code, ctype, body = _fitxer(url, "c04_draft", "etapes/S1_draft/figures/pareto.png")
    assert code == 200 and ctype == "image/png" and body.startswith(b"\x89PNG")


@pytest.mark.parametrize("rel", [
    "../../../../../etc/passwd",
    "etapes/../../../../../../etc/passwd",
    "/etc/passwd",
    "..%2F..%2Fetc%2Fpasswd",                              # ja decodificat, sempre traversal
    "docs/site/report/2026-10-25_cataleg_tubs.pdf",         # report que el manifest no llista
    "campanya.py",                                          # tipus no servible
    "C:\\Windows\\win.ini",
    "",
])
def test_traversal_i_camins_fora_donen_403(url, rel):
    code, _, body = _fitxer(url, "c04_draft", rel)
    assert code == 403, body


def test_id_que_no_es_una_campanya_dona_403(url):
    assert _fitxer(url, "../../simphy", "x.pdf")[0] == 403
    assert _fitxer(url, "no_existeix", "x.pdf")[0] == 403


def test_vista_amb_id_no_valid_es_400(url):
    code, _, body = _get(url, "/api/campanya/vista?id=..%2Fx")
    assert code == 400
    assert "id de campanya" in json.loads(body)["error"]


# ── la pilota d'estat del llistat (Albert 10-12: compacta, sense la paraula «estat») ──

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")


def _estats_de_neudet() -> set[str]:
    """Els estats de què neudet en diu el nom, llegits dels seus propis documents: la taula del flux de
    campanya i la porta de `comprova_campanya.py`. La llista és d'aquí per comprovar que la pilota en té
    color i abreviació per a tots — mai a l'inrevés: la UI no en inventa cap."""
    flux = D.neudet_root() / "docs" / "site" / "runbooks" / "_flux_campanya.md"
    porta = D.neudet_root() / "scripts" / "disseny" / "comprova_campanya.py"
    if not flux.is_file() or not porta.is_file():
        pytest.skip(f"neudet sense {flux.name} o {porta.name}")
    t = flux.read_text(encoding="utf-8")
    estats = set(re.findall(r"^\|\s*\d+\s*\|\s*`([a-z_]+)`\s*\|", t, re.M))
    for tuple_estats in re.findall(r'\.get\("estat"\)\s*in\s*\(([^)]*)\)', porta.read_text(encoding="utf-8")):
        estats |= set(re.findall(r'"([a-z_]+)"', tuple_estats))
    assert {"proposta", "executada", "jutjada"} <= estats, f"no n'he llegit cap: {estats}"
    return estats


@pytest.mark.skipif(shutil.which("node") is None, reason="cal node per executar les funcions pures de la UI")
def test_la_pilotadetassa_tots_els_estats_de_neudet_i_du_el_text_complit_al_titol():
    """Cada estat que neudet nomena surt amb color i abreviació; qualsevol altre text (que hi ha, i és
    llarg) surt sencer i gris. Cap dels dos porta la paraula «estat» a la vista: la diu el títol."""
    escD = next(l for l in INDEX.splitlines() if l.startswith("const escD"))   # la real, no una còpia
    bloc = "const K_ESTAT" + INDEX.split("const K_ESTAT", 1)[1].split("function kTagEstat", 1)[0]
    dades = """
    console.log(JSON.stringify({noms: Object.keys(K_ESTAT), prop: kTagYaml('proposta'),
      judg: kTagYaml('jutjada'), llarg: kTagYaml('tancada (2026-10-19; frontera)'), buit: kTagYaml(null)}));"""
    js = bloc + "\n" + escD + "\n" + dades
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True)
    got = json.loads(r.stdout)
    noms, prop, judg, llarg, buit = got["noms"], got["prop"], got["judg"], got["llarg"], got["buit"]

    manquen = _estats_de_neudet() - set(noms)
    assert not manquen, f"la pilota no té color ni abreviació per a l'estat de neudet {sorted(manchquen)}"
    for x in (prop, judg, llarg):
        assert "estat:" not in re.sub(r'title="[^"]*"', "", x), x      # la paraula només al títol
    assert 'title="estat: proposta"' in prop and ">prop<" in prop and "t-wa" in prop
    assert 'title="estat: jutjada"' in judg and ">judg<" in judg and "t-ok" in judg
    assert ">tancada (2026-10-19; frontera)<" in llarg and "t-nt" in llarg   # el text tal com és, sense abreviar
    assert "sense estat" in buit
