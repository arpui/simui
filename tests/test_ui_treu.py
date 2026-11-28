"""test_ui_treu.py — UI-TREU: botons visibles per esborrar anells, punts, recursos, tongades i elements de llista."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")


def _bloc(inici: str, fi: str) -> str:
    return INDEX.split(inici, 1)[1].split(fi, 1)[0]


def test_botons_treu_visibles_i_alineats_a_lesquerra():
    css_anell = next(l for l in INDEX.splitlines() if l.startswith(".anell-h{"))
    assert "justify-content:space-between" not in css_anell
    assert "justify-content:flex-start" in css_anell
    assert "button.ghost.del{" in INDEX

    for act in ("anell-", "pt-", "rec-", "tg-"):
        m = re.findall(rf'<button[^>]*data-act="{act}"[^>]*>', INDEX)
        assert m, f"falta botó {act}"
        assert all('class="ghost del"' in tag for tag in m), f"{act} encara usa class='x' apagat: {m}"
        assert all('class="x"' not in tag for tag in m)


def test_anells_punts_i_assignacio_tenen_treu_i_treu_el_darrer():
    anells = _bloc("function cAnellsHtml(", "const cInvList")
    punts = _bloc("function cPuntsHtml(", "function cMallaHtml")
    assig = _bloc("function cAssigHtml(", "function cInvQuadra")

    assert "− treu el darrer anell" in anells
    assert "− treu el darrer punt" in punts
    assert 'data-act="anell-"' in assig and 'data-act="pt-"' in assig
    assert "anells.length < 2 ? 'disabled" in anells
    assert "punts.length < 2 ? 'disabled" in punts
    assert "anells.length < 2 ? 'disabled" in assig
    assert "punts.length < 2 ? 'disabled" in assig


@pytest.mark.skipif(shutil.which("node") is None, reason="cal node")
def test_cAccio_guarda_minim_1_anell_i_punt_i_neteja_cd_buit():
    # Extraiem els helpers purs de `index.html` per provar `cAccio` sense reimplementar-lo.
    cget_s = next(l for l in INDEX.splitlines() if l.startswith("const cGetS"))
    cset = "function cSet(" + _bloc("function cSet(", "// Text del formulari")
    cllig = next(l for l in INDEX.splitlines() if l.startswith("const cLlig ="))
    catr = next(l for l in INDEX.splitlines() if l.startswith("const cAtrVals ="))
    cesrang = next(l for l in INDEX.splitlines() if l.startswith("const cEsRang ="))
    ctongs = next(l for l in INDEX.splitlines() if l.startswith("const cTongs ="))
    ctub0 = next(l for l in INDEX.splitlines() if l.startswith("const cTub0 ="))
    cinv = "const cInvList" + _bloc("const cInvList", "const cNumS")
    csync = "function cSyncInv(" + _bloc("function cSyncInv(", "// Una tongada nova")
    carr = "function cArr(" + _bloc("function cArr(", "// Un ventall")
    cnorm = "function cNormLligams(" + _bloc("function cNormLligams(", "function cAccio(")
    caccio = "function cAccio(" + _bloc("function cAccio(", "// §25: un escenari")

    js = "\n".join([
        "const Q = () => null, cErr = () => {}, cPintaForm = () => {}, cYaml = () => {}, cEsComposicio = () => false;",
        "const CP = {",
        "  schema: {tipus_tub: [{nom: 'lnd_252399'}]},",
        "  etapa: 'S1',",
        "  f: {",
        "    domini: {energies_MeV: [1.0]},",
        "    etapes: {S1: {tongades: [{",
        "      inventari: [{nom: 'A', tipus: 'lnd_252399', quantitat: 8, cd: {fraction: [0.5]}}],",
        "      posicions: {font: 'anells', anells: [{r: 6}, {r: 12}, {r: 18}], punts: [{x: 0, y: 0, z: 0}, {x: 5, y: 0, z: 0}]}",
        "    }]}}",
        "  }",
        "};",
        cget_s, cset, cllig, catr, cesrang, ctongs, ctub0, cinv, csync, carr, cnorm, caccio,
        "cAccio('anell-', {p: 'etapes.S1.tongades.0.posicions.anells', i: '2'});",
        "const n2 = CP.f.etapes.S1.tongades[0].posicions.anells.length;",
        "cAccio('anell-', {p: 'etapes.S1.tongades.0.posicions.anells', i: '1'});",
        "const n1 = CP.f.etapes.S1.tongades[0].posicions.anells.length;",
        "cAccio('anell-', {p: 'etapes.S1.tongades.0.posicions.anells', i: '0'});",
        "const n1_guard = CP.f.etapes.S1.tongades[0].posicions.anells.length;",
        "cAccio('pt-', {p: 'etapes.S1.tongades.0.posicions.punts', i: '1'});",
        "const p1 = CP.f.etapes.S1.tongades[0].posicions.punts.length;",
        "cAccio('pt-', {p: 'etapes.S1.tongades.0.posicions.punts', i: '0'});",
        "const p1_guard = CP.f.etapes.S1.tongades[0].posicions.punts.length;",
        "cAccio('nl-', {p: 'etapes.S1.tongades.0.inventari.0.cd.fraction', i: '0'});",
        "const cdAfter = CP.f.etapes.S1.tongades[0].inventari[0].cd;",
        "console.log(JSON.stringify({n2, n1, n1_guard, p1, p1_guard, cdAfter}));",
    ])
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True)
    out = json.loads(r.stdout)
    assert out == {
        "n2": 2,
        "n1": 1,
        "n1_guard": 1,
        "p1": 1,
        "p1_guard": 1,
        "cdAfter": {},
    }
