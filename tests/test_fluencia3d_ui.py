"""FLUENCIA-3D (§37 del contracte de neudet `simphy_ui.md`, v1.45): la UI pinta la fluència 3D del
candidat sense calcular res.

Els tests bessó miren dues coses que es poden trencar en silenci:
1. que els **límits** que mostra la UI són els del §37g de neudet, llegits cada petició (cap còpia);
2. que el **navegador** fa el tall i la quantització: el JS de la pàgina porta les mateixes regles que
   `visualitza.py` de neudet (llindar σ_rel, plànols, comparació), i l'endpoint només porta bytes.

L'endpoint es prova amb el servidor de veritat (`simui.server`) i, quan simphy main encara no té el
lector `fluencia()` del §37e, amb un lector de prova: el que no hi és es mostra tal com el diu simphy.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from simui import campanya_fluencia as X
from simui import campanya_vista as CV
from simui import server as S
from simphy.mcgen import design as DES
from simphy.mcgen import results_tub as RES

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
VISUALITZA_REL = "disseny/estudis/fluencia_3d/visualitza.py"
CAMP, HASH = "c04_draft", "0123456789ab"


# ── els límits del §37g: els diu neudet, i la UI els mostra tal com són ──

def _bullets_contracte() -> list[str]:
    """Els punts de la secció §37g del contracte, llegits independentment del mòdul."""
    p = Path(DES.neudet_root()) / X.LIMITS_REL
    if not p.is_file():
        pytest.skip(f"neudet no té {X.LIMITS_REL}")
    out, dins = [], False
    for linia in p.read_text(encoding="utf-8").splitlines():
        if linia.startswith("###"):
            dins = linia.startswith(X.SECCIÓ_LIMITS)
            continue
        if linia.startswith("## "):
            dins = False
        if dins and linia.startswith("- "):
            out.append(linia[2:].strip())
    return out


def test_els_limits_són_els_del_seccio_37g_de_neudet_tal_com_els_escriu():
    b = _bullets_contracte()
    if not b:
        pytest.skip(f"neudet no té punts sota {X.SECCIÓ_LIMITS}")
    assert X.limits() == b


def test_la_seccio_dels_limits_existeix_a_neidet_i_la_ui_lamenta_la_clau_limits():
    """Mirall de clau: el servidor diu `límits` (amb accent) i el JS llegeix la mateixa clau."""
    p = Path(DES.neudet_root()) / X.LIMITS_REL
    if not p.is_file():
        pytest.skip(f"neudet no té {X.LIMITS_REL}")
    assert X.SECCIÓ_LIMITS in p.read_text(encoding="utf-8")
    assert "'límits'" in INDEX, "el JS no llegeix la clau `límits` del veredicte del §37e"
    assert "m.limits" not in INDEX, "el JS ha de llegir `límits`, no `limits`"


# ── la lògica del navegador: les mateixes regles que visualitza.py de neudet ──

def test_el_llindar_sigma_rel_del_js_es_el_de_visualitza_de_neudet():
    v = Path(DES.neudet_root()) / VISUALITZA_REL
    if not v.is_file():
        pytest.skip(f"neudet no té {VISUALITZA_REL}")
    m = re.search(r"LINDAR_SIGMA_REL\s*=\s*([0-9.]+)", v.read_text(encoding="utf-8"))
    if not m:
        pytest.skip(f"{VISUALITZA_REL}: no hi ha LINDAR_SIGMA_REL")
    j = re.search(r"FLU_LINDAR\s*=\s*([0-9.]+)", INDEX)
    assert j, "el JS de la fluència no declara FLU_LINDAR: el tall de vòxels no és el de visualitza.py"
    assert float(j.group(1)) == float(m.group(1)), (
        f"el llindar σ_rel divergeix: visualitza.py {m.group(1)} vs index.html {j.group(1)}")


def test_el_js_talla_els_tres_plànols_i_compara_el_b_minus_a_i_el_log_ratio():
    """§37a: plànols i comparació. Si el JS se'n desvia, es pinta una cosa diferent de la de neudet."""
    assert "FLU_EIXOS = {xy: ['x', 'y', 'z'], xz: ['x', 'z', 'y'], yz: ['y', 'z', 'x']}" in INDEX, \
        "el JS no té els tres plànols amb el seu eix de tall (xy, xz, yz)"
    for p in ("xy", "xz"):
        assert f"planol === '{p}'" in INDEX, f"el JS no talla el plànol {p}"
    assert "else { ix = k; iy = a; iz = b; }" in INDEX, "el JS no talla el plànol yz (l'altre)"
    assert "fluComparacio" in INDEX and "'log₁₀(B/A)'" in INDEX and "'B−A (lineal)'" in INDEX


def test_el_color_dels_contorns_de_fluencia_surte_de_neudet_i_no_d_una_taula_a_ma():
    """La mateixa regla que test_caixa_10a_ui i test_dibuix_ui: cap material de neudet s'escriu aquí."""
    assert "FLU_MAT" not in INDEX, "la fluència ha de pintar els contorns amb cColMat (ordre viu de neudet)"
    assert "cColMat(reg.material, S)" in INDEX


def test_el_js_no_cuida_el_npz_sin_cap_llibreria_externa():
    """La decisió d'Albert (9-12): el tall i la quantització són al navegador, sense dependència nova."""
    assert "FLUENCIA3D-BEGIN" in INDEX and "FLUENCIA3D-END" in INDEX
    assert "DecompressionStream" in INDEX, "el navegador no sap descomprimir el npz"
    assert "fluSvg" in INDEX


# ── l'endpoint: veredicte com a JSON, bytes amb `dades=1`, i motius tal com els diu simphy ──

@pytest.fixture
def campanya(tmp_path, monkeypatch):
    """Una CÒPIA temporària de la campanya de neudet: cap prova s'escriu a neudet."""
    try:
        arrel = DES.neudet_root()
    except DES.DesignError as e:
        pytest.skip(str(e))
    DES._neudet()
    origen = arrel / "disseny" / "campanyes" / CAMP
    if not (origen / "campanya.yaml").is_file():
        pytest.skip(f"neudet no té {CAMP}")
    dest = tmp_path / "campanyes"
    shutil.copytree(origen, dest / CAMP)
    monkeypatch.setattr(CV, "campanyes_root", lambda: dest)
    return dest / CAMP


def _servidor():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def _get(url):
    from urllib.error import HTTPError
    from urllib.request import urlopen
    try:
        r = urlopen(url)
        return r.status, r.read()
    except HTTPError as e:
        return e.code, e.read()


def test_sense_el_lector_de_simphy_l_endpoint_diu_on_cal_buscar_el(campanya):
    """MAI INVENTIS: simphy main encara no té `fluencia()`; el motiu diu el fitxer i la branca."""
    if callable(getattr(RES, "fluencia", None)):
        pytest.skip("simphy main ja té el lector `fluencia()` del §37e")
    with pytest.raises(CV.CampanyaError) as e:
        X.entrada(CAMP, HASH)
    assert "results_tub.py" in str(e.value) and "fluencia" in str(e.value)


def test_l_endpoint_torna_el_veredicte_i_els_limits(campanya, monkeypatch):
    """Amb un lector de prova, el veredicte porta `dades`, el camí i els límits del §37g."""
    b = _bullets_contracte()
    monkeypatch.setattr(RES, "fluencia",
                        lambda camp, hash_, motor=None: {"motor": "openmc", "status": "ok",
                                                         "citable": False, "motius": ["prova"],
                                                         "regla": "neudet.provenance.is_clean",
                                                         "meta": {}, "npz": None}, raising=False)
    e = X.entrada(CAMP, HASH)
    assert e["dades"] is False and e["motius"] == ["prova"]
    if b:
        assert e["límits"] == b
    srv, url = _servidor()
    try:
        st, cos = _get(f"{url}/api/campanya/fluencia_3d?id={CAMP}&hash={HASH}")
        assert st == 404
        j = json.loads(cos)
        assert j["error"] and j["motius"] == ["prova"]   # el motiu de simphy, tal com és
        assert j["dades"] is False and "citable" in j
    finally:
        srv.shutdown()


def test_l_error_de_entrada_torna_400_amb_el_motiu_de_simphy(campanya, monkeypatch):
    def puja(camp, hash_, motor=None):
        raise CV.CampanyaError("el hash 999 no és a candidats.csv de la campanya")
    monkeypatch.setattr(RES, "fluencia", puja, raising=False)
    srv, url = _servidor()
    try:
        st, cos = _get(f"{url}/api/campanya/fluencia_3d?id={CAMP}&hash={HASH}")
        assert st == 400
        assert "candidats.csv" in json.loads(cos)["error"]
    finally:
        srv.shutdown()


def test_amb_npz_l_endpoint_porta_bytes_i_no_res_més(campanya, monkeypatch, tmp_path):
    """`dades=1` porta els bytes tal qual són: cap tall ni quantització al servidor (§37, decisió 9-12)."""
    npz = tmp_path / "fluencia_3d.npz"
    npz.write_bytes(b"PK\x05\x06" + bytes(18))
    monkeypatch.setattr(RES, "fluencia",
                        lambda camp, hash_, motor=None: {"motor": "openmc", "status": "ok", "citable": True,
                                                         "motius": [], "regla": "neudet.provenance.is_clean",
                                                         "meta": {}, "npz": str(npz)}, raising=False)
    srv, url = _servidor()
    try:
        st, cos = _get(f"{url}/api/campanya/fluencia_3d?id={CAMP}&hash={HASH}&dades=1")
        assert st == 200 and cos.startswith(b"PK")
        st2, cos2 = _get(f"{url}/api/campanya/fluencia_3d?id={CAMP}&hash={HASH}")
        j = json.loads(cos2)
        assert st2 == 200 and j["dades"] is True and j["mida"] == npz.stat().st_size
    finally:
        srv.shutdown()


@pytest.mark.skipif(shutil.which("node") is None, reason="cal node")
def test_el_bloc_js_de_la_fluencia_parseja_sencer(tmp_path):
    """El 10-12 la pàgina sencera va deixar de parsejar per una regex amb `/` enganyós: cap funció existia."""
    m = re.search(r"// FLUENCIA3D-BEGIN\n(.*?)// FLUENCIA3D-END", INDEX, flags=re.S)
    assert m, "no hi ha el bloc FLUENCIA3D a index.html"
    f = tmp_path / "flu.js"
    f.write_text(m.group(1), encoding="utf-8")
    r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
    assert r.returncode == 0, f"el bloc FLUENCIA3D no és JS vàlid:\n{r.stderr}"