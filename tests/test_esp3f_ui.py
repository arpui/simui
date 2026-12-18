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
    subprocess.run(['node', '-e', js], input=json.dumps(exemple), text=True, check=True)


def test_estudis(exemple):
    if 'estudis' not in exemple:
        pytest.skip("calen els resultats exploratoris de neudet")
    d = exemple['estudis']
    assert len(d['g4']) == 24
    assert len(d['espai']) == 12
    assert len(d['passos']) == 2
    assert all(len(x['pesos']) == 26 for x in d['g4'] if x['nom']=='cleanA')
