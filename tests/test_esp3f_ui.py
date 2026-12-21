"""Contracte ESP-3F separat del recorregut esp3_v2."""
import json
import shutil
import subprocess
from urllib.request import urlopen
import threading

import pytest

from simui import esp3_ui as ui
from simui.server import make_server, PAGE


@pytest.fixture
def exemple():
    if not (ui.DES.neudet_root() / ui.FUNCIONALS_REL).exists():
        pytest.skip("cal l'exemple esp3f_demo_v1 de neudet")
    return ui.funcionals()


def test_http(exemple):
    try:
        server = make_server(port=0)
    except PermissionError:
        pytest.skip("el sandbox no permet obrir un port de loopback")
    with server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with urlopen(f"http://127.0.0.1:{server.server_port}/api/esp3/funcionals", timeout=5) as r:
                assert json.load(r) == exemple
        finally:
            server.shutdown()
            worker.join(timeout=3)


def test_errors(tmp_path, monkeypatch, exemple):
    monkeypatch.setattr(ui.DES, 'neudet_root', lambda: tmp_path)
    path = tmp_path / ui.FUNCIONALS_REL
    with pytest.raises(ui.Esp3Error, match="Falta"):
        ui.funcionals()
    path.parent.mkdir(parents=True)
    for canvi in ('versio', 'matriu', 'estat', 'null'):
        doc = json.loads(json.dumps(exemple))
        c = doc["candidats"][0]
        if canvi == 'versio':
            doc["schema_versio"] = 'esp3_v2'
        elif canvi == 'matriu':
            c["R"][0].pop()
        elif canvi == 'estat':
            c["punts"][0]["estat"] = 'ignorat'
        else:
            c["punts"][0]["V_res"] = None
        path.write_text(json.dumps(doc))
        with pytest.raises(ui.Esp3Error):
            ui.funcionals()


def _faux():
    """Plantilla mínima vàlida, independent de neudet: cobreix els camins d'error sense l'artefacte real."""
    return {
        "schema_versio": "esp3f_demo_v1", "sintetic": True, "citable": False,
        "nom": "demo", "meta": {"git": {"neudet": {"commit": "abc"}}},
        "demanda": {"q": "total", "font": "uniforme", "I": 1.0, "beta": [0.01]},
        "controls": [{"id": "NIAT", "nom": "n", "estat": "passa"}],
        "candidats": [{"id": "c0", "nom": "c0", "energies_MeV": [1.0, 2.0], "grups": ["g"],
                       "particio": ["ajust", "reserva"], "R": [[1.0, 1.0]],
                       "punts": [
                           {"classe": "E0", "mode": "M", "beta": 0.0, "estat": "ok",
                            "u": [1.0], "resposta": [1.0, 1.0], "pareto": True,
                            "B_aj": 0.1, "V_aj": 0.2, "B_res": 0.1, "V_res": 0.2,
                            "B_R_det": 0.1, "sigma_R": 0.0},
                           {"classe": "E0", "mode": "P", "beta": 0.01, "estat": "inviable",
                            "motiu": "el biaix mínim supera beta"}]}]
    }


def test_errors_sense_neudet(tmp_path, monkeypatch):
    monkeypatch.setattr(ui.DES, 'neudet_root', lambda: tmp_path)
    path = tmp_path / ui.FUNCIONALS_REL
    with pytest.raises(ui.Esp3Error, match="Falta"):
        ui.funcionals()
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(_faux()))
    assert ui.funcionals()["candidats"][0]["punts"][1]["estat"] == "inviable"
    for canvi in ('versio', 'matriu', 'estat', 'control_duplicat', 'control_sense_nom', 'I_nul'):
        doc = _faux()
        if canvi == 'versio':
            doc["schema_versio"] = 'esp3_v2'
        elif canvi == 'matriu':
            doc["candidats"][0]["R"][0].pop()
        elif canvi == 'estat':
            doc["candidats"][0]["punts"][0]["estat"] = 'ignorat'
        elif canvi == 'control_duplicat':
            doc["controls"].append(dict(doc["controls"][0]))
        elif canvi == 'control_sense_nom':
            doc["controls"][0].pop("nom")
        else:
            doc["demanda"]["I"] = None
        path.write_text(json.dumps(doc))
        with pytest.raises(ui.Esp3Error):
            ui.funcionals()


@pytest.mark.skipif(not shutil.which('node'), reason='cal Node')
def test_render(exemple):
    js = "//" + PAGE.split('// ESP3-UI-BEGIN')[1].split('// ESP3-UI-END')[0]
    js = "const fmtNum=String,escD=s=>String(s).replaceAll('<','&lt;');\n" + js + """
const v=JSON.parse(require('fs').readFileSync(0,'utf8'));
if(v.estudis && !e3FunEstudis(v.estudis).includes("cleanA")) throw Error("Falten estudis");
v.candidats[0].nom='<script>perill</script>';
v.candidats.forEach((c,i)=>c.punts.forEach((p,j)=>{
 const s=e3Funcionals(v,i,j);
 if(s.includes('<script>')||!s.includes('S13')||!s.includes('<svg')||
    !s.includes(p.estat==='ok'?'Pesos calibrats':p.motiu)) throw Error('render incorrecte');
}));
"""
    # El programa va a un fitxer temporal: el tros pur de la pàgina és massa gran per a l'argv d'un `node -e`.
    import tempfile
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
        f.write(js)
        pgs = f.name
    subprocess.run(['node', pgs], input=json.dumps(exemple), text=True, check=True)


def test_estudis(exemple):
    if 'estudis' not in exemple:
        pytest.skip("calen els resultats exploratoris de neudet")
    d = exemple['estudis']
    assert len(d['g4']) == 24
    assert len(d['espai']) == 12
    assert len(d['passos']) == 2
    assert all(len(x['pesos']) == 26 for x in d['g4'] if x['nom']=='cleanA')
