"""test_carga_ui.py — INDICADOR-CARGA (7-12): en obrir una campanya o etapa, spinner visible a la zona on
sortiran els resultats/figures; si passa de 3 s, el temps transcorregut; si falla, l'error en vermell al
mateix lloc; mai pantalla buida.

Mirall: el bloc pur de `carrega` (marcadors CARGA-DEF-BEGIN/END) s'executa a node amb el `escD` real i un DOM
de pega; els punts de pantalla (wiring de kCarrega/rLoad/rVista i el CSS del spinner) queden fixats amb pins.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node per executar el mirall")


# ── el CSS i el wiring, pins de text ──────────────────────────────────────────

def test_el_css_del_spinner_hi_es_i_l_esquema_de_l_indicador():
    assert ".carrega" in INDEX and ".carrega .spin" in INDEX and "@keyframes spin" in INDEX
    assert "role=\"status\"" in INDEX and "data-carrega" in INDEX          # accessible: la zona avisa, no queda cega
    assert "CARGA_MAX_MS = 3000" in INDEX                                   # el llindar dels 3 s del repte


def test_obrir_una_campanya_i_el_full_de_resultats_són_el_que_diu_el_repte():
    # kCarrega: el spinner a la zona de la campanya (#k-out) i l'error de neudet, tal com és, al mateix lloc
    assert "const car = carrega('#k-out', `S'estan carregant els resultats de ${id}…`);" in INDEX
    assert "catch(e){\n    if(seq === KC.seq) kErr(e.message);" in INDEX
    # rLoad/rVista: el spinner a la zona dels resultats (#r-etapes), amb la triada com a nom visible
    assert "carrega('#r-etapes', `S'estan carregant els resultats de ${c.nom || c.hash}…`)" in INDEX
    assert "carrega('#r-etapes', `S'estan carregant els resultats de ${e ? (e.retol || e.etapa) : (c.nom || c.hash)}…`)" in INDEX
    assert "catch(err){\n    if(seq === RS.vseq) rErr(err.message);" in INDEX


def test_el_bloc_de_carrega_es_pure_i_no_toca_res_de_la_pantalla_fora_de_la_seva():
    bloc = INDEX.split("// CARGA-DEF-BEGIN")[1].split("// CARGA-DEF-END")[0]
    assert "fetch(" not in bloc and "KC." not in bloc and "RS." not in bloc   # ni crides ni estat global


# ── el mirall node de `carrega` ───────────────────────────────────────────────

@node
def test_el_spinner_surte_el_text_i_el_temps_transcorregut_passats_els_3s():
    escD = next(l for l in INDEX.splitlines() if l.startswith("const escD"))          # la real, no una còpia
    bloc = INDEX.split("// CARGA-DEF-BEGIN")[1].split("\n", 1)[1].split("// CARGA-DEF-END")[0]
    js = (
        "const el = {innerHTML: '', querySelector: () => span};\n"
        "const Q = () => el;\n"
        "const span = {hidden: true, textContent: ''};\n"
        f"{escD}\n{bloc}\n"
        "const car = carrega('#x', \"S'estan carregant els resultats de <b>S1</b>…\", 20);\n"
        "await new Promise(r => setTimeout(r, 300));\n"   # el primer tick (250 ms) ja ha passat el llindar (20 ms)
        "const t = span.textContent; car.done();\n"
        "await new Promise(r => setTimeout(r, 500));\n"
        "console.log(JSON.stringify({html: el.innerHTML, hidden: span.hidden, t, t2: span.textContent}));"
    )
    r = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, check=True)
    o = json.loads(r.stdout)
    assert 'role="status"' in o["html"] and 'data-carrega' in o["html"] and 'class="spin"' in o["html"]
    assert "&lt;b&gt;S1&lt;/b&gt;" in o["html"]                       # el text surt escapament, com escD
    assert o["hidden"] is False
    assert re.fullmatch(r"· \d+ s", o["t"])                           # el temps transcorregut, segons sencers
    assert o["t2"] == o["t"]                                          # done() atura el cronòmetre: res més no canvia


@node
def test_abans_del_llindar_el_temps_queda_ocult_i_done_no_deixa_cronometres_penguts():
    escD = next(l for l in INDEX.splitlines() if l.startswith("const escD"))
    bloc = INDEX.split("// CARGA-DEF-BEGIN")[1].split("\n", 1)[1].split("// CARGA-DEF-END")[0]
    js = (
        "const el = {innerHTML: '', querySelector: () => span};\n"
        "const Q = () => el;\n"
        "const span = {hidden: true, textContent: ''};\n"
        f"{escD}\n{bloc}\n"
        "const car = carrega('#x', 'carregant…');\n"
        "car.done();\n"
        "await new Promise(r => setTimeout(r, 300));\n"
        "console.log(JSON.stringify({hidden: span.hidden, t: span.textContent}));"
    )
    r = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, check=True)
    o = json.loads(r.stdout)
    assert o["hidden"] is True and o["t"] == ""