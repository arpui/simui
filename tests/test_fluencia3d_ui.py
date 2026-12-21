"""FLUENCIA-3D (§37 del contracte de neudet `simphy_ui.md`, v1.44–v1.48): la UI pinta la fluència 3D del
candidat sense calcular res.

Els tests bessó miren dues coses que es poden trencar en silenci:
1. que els **límits** que mostra la UI són els del §37g de neudet, llegits cada petició (cap còpia);
2. que el **navegador** fa el tall i la quantització: el JS de la pàgina porta les mateixes regles que
   `visualitza.py` de neudet (llindar σ_rel, plànols, comparació), i l'endpoint només porta bytes.

L'endpoint es prova amb el servidor de veritat (`simui.server`) i el **lector real** de simphy
(`results_tub.fluencia`, fusionat el 10-12), amb una malla de prova sota `$SIMPHY_RESULTATS`: cap
prova s'escriu a `data/resultats` de simphy, i el que no hi és es mostra tal com el diu simphy.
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


def test_la_seccio_dels_limits_existeix_a_neudet_i_la_ui_lamenta_la_clau_limits():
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
def malla(tmp_path, monkeypatch):
    """La campanya de neudet (còpia temporària) i `$SIMPHY_RESULTATS` de prova: cap prova s'escriu a
    neudet ni a `data/resultats` de simphy. L'`.npz` són bytes qualssevol: aquí el servidor només
    porta bytes; el parseig el comprova el navegador (bloc FLUENCIA3D d'aquest mateix fitxer)."""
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
    res = tmp_path / "resultats"
    monkeypatch.setenv("SIMPHY_RESULTATS", str(res))
    return res / "malla" / CAMP / HASH / "openmc"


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


def _escriu(d, npz=True, meta=True, estat=None):
    d.mkdir(parents=True, exist_ok=True)
    if npz:
        (d / "fluencia_3d.npz").write_bytes(b"PK\x05\x06" + bytes(18))
    if meta:
        (d / "fluencia_3d.meta.json").write_text(json.dumps({"git": {}, "warnings": []}), encoding="utf-8")
    if estat is not None:
        (d / RES.ESTAT_MALLA).write_text(json.dumps(estat, ensure_ascii=False), encoding="utf-8")


def test_sense_calcul_l_endpoint_dona_404_i_diu_on_ha_buscat(malla):
    """MAI INVENTIS: el motiu és el de simphy, amb el camí on ha mirat (`malla/<c>/<h>/<motor>/`)."""
    malla.mkdir(parents=True)
    srv, url = _servidor()
    try:
        st, cos = _get(f"{url}/api/campanya/fluencia_3d?id={CAMP}&hash={HASH}")
        assert st == 404
        j = json.loads(cos)
        assert j["dades"] is False and "fluencia_3d.npz" in j["error"]
        assert f"malla/{CAMP}/{HASH}" in j["error"]          # els dos motors, en ordre
    finally:
        srv.shutdown()


def test_amb_npz_l_endpoint_porta_el_veredicte_i_els_bytes(malla):
    """El veredicte (§37e/f) com a JSON, i `dades=1` els bytes tal qual són: cap càlcul al servidor."""
    _escriu(malla)
    srv, url = _servidor()
    try:
        st, cos = _get(f"{url}/api/campanya/fluencia_3d?id={CAMP}&hash={HASH}")
        assert st == 200
        j = json.loads(cos)
        assert j["dades"] is True and j["motor"] == "openmc"
        assert j["mida"] == (malla / "fluencia_3d.npz").stat().st_size
        # §37f v1.48 (neudet d8b71e43, ordre del coordinador 10-12): la netedat la jutja QUI ESCRIU
        # l'artefacte, i la malla la escriu el backend OpenMC de simphy, així que la jutja `avalua`
        # (simphy 5bd61fb, `results_tub.REGLA_MALLA`). Abans del v1.48 era `neudet.provenance.is_clean`.
        # La UI no en té cap còpia: compara amb la constant de simphy perquè el passadís sigui literal.
        assert j["regla"] == RES.REGLA_MALLA and j["regla"].endswith("avalua")
        assert isinstance(j["citable"], bool) and isinstance(j["motius"], list)
        st2, cos2 = _get(f"{url}/api/campanya/fluencia_3d?id={CAMP}&hash={HASH}&dades=1")
        assert st2 == 200 and cos2 == (malla / "fluencia_3d.npz").read_bytes()
    finally:
        srv.shutdown()


def test_un_motor_fora_de_els_dos_dona_400_amb_el_motiu_de_simphy(malla):
    """`MOTORS_MALLA` de simphy és la llista que diu, tal com és: la UI no en té una còpia."""
    srv, url = _servidor()
    try:
        st, cos = _get(f"{url}/api/campanya/fluencia_3d?id={CAMP}&hash={HASH}&motor=mcnp")
        assert st == 400
        e = json.loads(cos)["error"]
        assert "mcnp" in e and ", ".join(RES.MOTORS_MALLA) in e
    finally:
        srv.shutdown()


def test_un_hash_de_males_format_dona_400(malla):
    srv, url = _servidor()
    try:
        st, cos = _get(f"{url}/api/campanya/fluencia_3d?id={CAMP}&hash=zz")
        assert st == 400
        assert "12 hex" in json.loads(cos)["error"]
    finally:
        srv.shutdown()


def test_els_limits_del_veredicte_són_els_punts_del_37g_de_neudet(malla):
    """El veredicte porta `límits`: els punts reals del §37g, llegits cada petició (cap còpia)."""
    b = _bullets_contracte()
    if not b:
        pytest.skip(f"neudet no té punts sota {X.SECCIÓ_LIMITS}")
    _escriu(malla)
    srv, url = _servidor()
    try:
        st, cos = _get(f"{url}/api/campanya/fluencia_3d?id={CAMP}&hash={HASH}")
        assert st == 200 and json.loads(cos)["límits"] == b
    finally:
        srv.shutdown()


# ── el marcador «segon pla» del §37e: la UI ensenya l'estat que escriu simphy, no-en té cap còpia ──

#: Els estats que escriu el backend de malla de simphy (§37e), llegits del seu propi codi: la llista
#: és d'aquí per comprovar que la UI **no** en té una còpia, mai a l'inrevés.
def _estats_del_backend() -> set[str]:
    p = Path(RES.__file__).resolve().parents[2] / "scripts" / "mcgen" / "fluencia3d.py"
    if not p.is_file():
        pytest.skip(f"simphy no té {p}")
    txt = p.read_text(encoding="utf-8")
    escrits = set(re.findall(r'estat_escriu\(\s*[^,]+,\s*"([^"]*)"', txt))
    de_retorn = set(re.findall(r'return "(fallit[^"]*|ok)"', txt))
    if not escrits:
        pytest.skip(f"{p}: cap `estat_escriu` amb un estat literal")
    return escrits | de_retorn


def test_el_marcador_passa_per_l_endpoint_tal_com_l_escriu_simphy(malla):
    """«En cua» sense `.npz`: el 404 porta el marcador sencer, amb el motiu de simphy tal qual."""
    _escriu(malla, npz=False, meta=False,
            estat={"estat": "en cua", "motiu": "esperant places de CPU (g4slots 16, «N o res»)",
                   "actualitzat": "2026-12-10T14:40:33", "energies": [1.0]})
    srv, url = _servidor()
    try:
        st, cos = _get(f"{url}/api/campanya/fluencia_3d?id={CAMP}&hash={HASH}")
        assert st == 404
        j = json.loads(cos)
        assert j["dades"] is False
        assert j["estat"]["estat"] == "en cua"
        assert j["estat"]["motiu"] == "esperant places de CPU (g4slots 16, «N o res»)"
        assert j["estat"]["energies"] == [1.0]
        assert j["estat"]["actualitzat"] == "2026-12-10T14:40:33"
    finally:
        srv.shutdown()


def test_l_estat_es_consulta_també_quan_hi_ha_npz(malla):
    """`fluencia()` només posa `estat` a l'entrada buida; un «en curs» damunt d'un `.npz` antic és el
    cas que cal veure, i per això simui consulta `estat_malla` a part."""
    _escriu(malla, estat={"estat": "en curs", "motiu": "E=1 MeV en curs", "energies": [1.0]})
    srv, url = _servidor()
    try:
        st, cos = _get(f"{url}/api/campanya/fluencia_3d?id={CAMP}&hash={HASH}")
        assert st == 200
        j = json.loads(cos)
        assert j["dades"] is True and j["estat"]["estat"] == "en curs"
        assert j["estat"]["motor"] == "openmc"            # el posa `estat_malla`, no la UI
    finally:
        srv.shutdown()


def test_sense_marcador_l_estat_és_none_i_no_s_inventa_res(malla):
    _escriu(malla, npz=False, meta=False)
    srv, url = _servidor()
    try:
        st, cos = _get(f"{url}/api/campanya/fluencia_3d?id={CAMP}&hash={HASH}")
        assert st == 404 and json.loads(cos)["estat"] is None
    finally:
        srv.shutdown()


def test_sense_estat_malla_de_simphy_s_diu_on_buscar_lo(malla, monkeypatch):
    """MAI INVENTIS, per a un simphy sense el marcador: el motiu diu el fitxer i la funció."""
    monkeypatch.delattr(RES, "estat_malla", raising=False)
    with pytest.raises(CV.CampanyaError) as e:
        X.entrada(CAMP, HASH)
    assert "results_tub.py" in str(e.value) and "estat_malla" in str(e.value)


def test_la_ui_ensenya_l_estat_que_hi_ha_i_no_hi_té_cap_llista_d_estats_propia():
    """Els estats (§37e) els escriu simphy: si la seua llista aparegués a `index.html`, la UI els
    traduiria o en filtraria cap, i es desincronitzaria del backend de malla."""
    assert "fluMarcat" in INDEX and "m.estat" in INDEX
    estats = _estats_del_backend()
    assert "en cua" in estats and "fallit: memòria" in estats, f"no he llegit els estats de simphy: {estats}"
    for e in estats:
        assert e not in INDEX, f"index.html té una còpia de l'estat «{e}»: la UI no ha d'inventar-ne cap"


def test_sense_el_lector_de_simphy_s_diu_on_buscar_lo(malla, monkeypatch):
    """MAI INVENTIS, per a un simphy antic: el motiu diu el fitxer i que el lector és a main."""
    monkeypatch.delattr(RES, "fluencia", raising=False)
    with pytest.raises(CV.CampanyaError) as e:
        X.entrada(CAMP, HASH)
    assert "results_tub.py" in str(e.value) and "fluencia" in str(e.value)


@pytest.mark.skipif(shutil.which("node") is None, reason="cal node")
def test_el_bloc_js_de_la_fluencia_parseja_sencer(tmp_path):
    """El 10-12 la pàgina sencera va deixar de parsejar per una regex amb `/` enganyós: cap funció existia."""
    m = re.search(r"// FLUENCIA3D-BEGIN\n(.*?)// FLUENCIA3D-END", INDEX, flags=re.S)
    assert m, "no hi ha el bloc FLUENCIA3D a index.html"
    f = tmp_path / "flu.js"
    f.write_text(m.group(1), encoding="utf-8")
    r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
    assert r.returncode == 0, f"el bloc FLUENCIA3D no és JS vàlid:\n{r.stderr}"