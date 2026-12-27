"""«Tasques» i «Motors: límits i discrepàncies» (coordinador amb Albert, 2-12): només lectura, res copiat.

Test bessó: es llegeixen els TAULER i el backlog/discrepancies/limits de neudet reals; el tros de JS es corre amb node.
Una font que falta peta dient on buscar-la (MAI INVENTIS).
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from simui import motors as MOT
from simui import tasques as TQ
from simphy.mcgen import design as DES

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _neudet() -> Path:
    try:
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    return Path(DES.neudet_root())


def test_tasques_llegeix_els_tauler_reals_i_cada_fila_porta_la_linia():
    _neudet()
    try:
        t = TQ.tasques()
    except RuntimeError as e:
        pytest.skip(str(e))
    assert t["repos"] == ["neudet", "simnet", "simphy", "simui"]
    for x in t["actives"]:
        assert x["estat"] in ("▶", "⏳")
    for x in t["bloqueja"]:
        assert x["estat"] == "⛔"
    for x in t["actives"] + t["bloqueja"] + t["espera_albert"]:       # `fitxer:línia` real: la línia conté l'id
        l = Path(t["fonts"][x["repo"]]).read_text(encoding="utf-8").splitlines()[x["linia"] - 1]
        assert x["id"] in l.replace("**", "") or "ALBERT:" in l, x
    b = t["backlog"]
    assert b["files"] and set(b["quis"]) <= set(TQ.QUIS)
    ids = [r["id"] for r in b["files"]]
    assert all(r["repetit"] == (ids.count(r["id"]) > 1) for r in b["files"])   # un id repetit es marca, no s'unifica


def test_cel_les_respecta_codi_i_barra_escapada():
    assert TQ._cel_les("| a | `x|y` | b \\| c |") == ["a", "`x|y`", "b | c"]


def test_font_que_falta_diu_on_buscar_la(tmp_path, monkeypatch):
    monkeypatch.setattr(DES, "neudet_root", lambda: tmp_path)
    with pytest.raises(RuntimeError, match="backlog de millores de neudet"):
        TQ.backlog()
    with pytest.raises(Exception, match="discrepancies.yaml"):
        MOT.discrepancies()
    with pytest.raises(Exception, match="limits_motors.md"):
        MOT.limits()


def test_motors_llegeix_neudet_real():
    _neudet()
    m = MOT.motors()
    L, D = m["limits"], m["discrepancies"]
    assert L["cap"] == MOT.CAP_LIMITS and L["files"]
    assert D["entrades"] and set(e["estat"] for e in D["entrades"]) <= set(MOT.ESTATS)
    ids = [e["id"] for e in D["entrades"]]
    assert len(ids) == len(set(ids))
    for e in D["entrades"]:
        assert e["sense_energia"] or e["energia_MeV"][0] <= e["energia_MeV"][1]


def test_rutes_i_pagines_hi_son():
    srv = (ROOT / "src" / "simui" / "server.py").read_text(encoding="utf-8")
    assert '"/api/tasques"' in srv and '"/api/motors"' in srv and '"/api/motors/doc"' in srv
    for marca in ('data-tab="tasques"', 'data-tab="motors"', 'id="pg-tasques"', 'id="pg-motors"',
                  'id="m-docs"', 'id="m-docs-bar"', "// TASQUES-DEF-BEGIN", "// MOTORS-DEF-BEGIN"):
        assert marca in INDEX, marca


def test_motors_doc_llista_blanca():
    _neudet()
    m = MOT.motors()
    rels = [d["rel"] for d in m["docs"]]
    assert "docs/site/detector/estat_materials_B1.md" in rels
    assert MOT.doc_fitxer("docs/site/detector/estat_materials_B1.md").is_file()
    for dolent in ("", "../secrets", "docs/site/detector/limits_motors.md", "/etc/passwd"):
        with pytest.raises(PermissionError):
            MOT.doc_fitxer(dolent)


def _js(bloc: str, expr: str, dades):
    blk = INDEX[INDEX.index(f"// {bloc}-DEF-BEGIN"):INDEX.index(f"// {bloc}-DEF-END")]
    pre = "const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
    if bloc == "MOTORS":
        blk = INDEX[INDEX.index("// TASQUES-DEF-BEGIN"):INDEX.index("// TASQUES-DEF-END")] + blk
    js = pre + blk + "const D = " + json.dumps(dades) + "; console.log(JSON.stringify(" + expr + "));"
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-600:]
    return json.loads(p.stdout)


@node
def test_filtre_d_energia_i_de_backlog_amb_dades_reals():
    _neudet()
    D = MOT.discrepancies()
    for e in (0.5, 8.0, 10.0, 99.0):
        got = _js("MOTORS", "mtFiltra(D.entrades, {e: %s}).map(x => x.id)" % e, D)
        want = [x["id"] for x in D["entrades"] if not x["sense_energia"] and x["energia_MeV"][0] <= e <= x["energia_MeV"][1]]
        assert got == want, e
    assert len(_js("MOTORS", "mtFiltra(D.entrades, {e: ''})", D)) == len(D["entrades"])   # sense energia: totes
    for est in D["estats"]:
        assert all(x["estat"] == est for x in _js("MOTORS", "mtFiltra(D.entrades, {estat: %s})" % json.dumps(est), D))
    try:
        B = TQ.backlog()
    except RuntimeError as e:
        pytest.skip(str(e))
    for q in B["quis"]:
        got = _js("TASQUES", "tqFiltraBacklog(D.files, %s, '', '')" % json.dumps(q), B)
        assert [r["id"] for r in got] == [r["id"] for r in B["files"] if q in r["quis"]]


@node
def test_markdown_en_linia_escapa_abans_de_formatar():
    assert _js("TASQUES", "tqMd(D)", "<b>x</b> `a<b` **n**") == "&lt;b&gt;x&lt;/b&gt; <code>a&lt;b</code> <b>n</b>"


def test_els_punts_pendents_de_simui_porten_estat_explicit_i_els_oberts_surten():
    """Coordinador 2-12: cada punt de «Pendents que no són files» comença per «⏳ obert» o «✅ resolt <data>»."""
    from simui import tasques as T
    d = T.del_tauler("simui")["espera_albert"]
    punts = [x for x in d if x["origen"] == "decisions" and not x["id"]]
    assert len(punts) >= 15
    assert not [x["que"][:60] for x in punts if x["sense_estat"]]
    assert any(not x["resolt"] for x in punts) and any(x["resolt"] for x in punts)
    assert T.estat_explicit("⏳ obert — cal X") == "obert"
    assert T.estat_explicit("- ✅ resolt 2026-12-02: fet") == "resolt"
    assert T.estat_explicit("Decisió sense estat") is None


def test_motors_diu_de_quan_son_les_dades():
    """Coordinador 27-12: data de l'entrada més recent i commit de cada fitxer, els reals de git (test bessó)."""
    arrel = _neudet()
    m = MOT.motors()
    for dades, rel in ((m["limits"], MOT.LIMITS_REL), (m["discrepancies"], MOT.DISCREP_REL)):
        want = subprocess.run(["git", "-C", str(arrel), "log", "-1", "--format=%h %cs", "--", rel], capture_output=True, text=True).stdout.split()
        assert [dades["versio"]["commit"], dades["versio"]["data"]] == want, rel
    D = m["discrepancies"]
    assert D["darrera_data"] == max(e["data"] for e in D["entrades"])


def test_versio_sense_git_no_inventa(tmp_path, monkeypatch):
    monkeypatch.setattr(DES, "neudet_root", lambda: tmp_path)
    v = MOT.versio(MOT.DISCREP_REL)
    assert v["commit"] is None and v["data"] is None and v["motiu"]


@node
def test_la_pagina_pinta_de_quan_son_les_dades():
    v = {"commit": "abc1234", "data": "2026-12-16", "modificat": True, "motiu": None}
    s = {"commit": None, "data": None, "modificat": False, "motiu": "no és un repo"}
    q = _js("MOTORS", "mtDeQuan({versio: D.s}, {versio: D.v, darrera_data: '2026-12-15'})", {"v": v, "s": s})
    assert "no és un repo" in q["limits"]
    for tros in ("2026-12-15", "abc1234", "2026-12-16", "amb canvis sense commit"):
        assert tros in q["discrepancies"], tros
    for marca in ('id="m-limits-quan"', 'id="m-disc-quan"'):
        assert marca in INDEX, marca


def test_material_amb_parentesis_niats_no_deixa_trossos():
    assert MOT._tokens_material("Pb, Steel, Cd (canals (n,2n), nout >= 2)") == ["Pb", "Steel", "Cd"]


def test_el_text_plegat_no_comparteix_classe_amb_la_llista_de_campanyes():
    """`.cl` és el botó de la llista de campanyes (flex): amb ella el text de les taules sortia tallat (27-12)."""
    assert 'class="plec" data-cl' in INDEX and 'class="cl" data-cl' not in INDEX and ".plec.obert" in INDEX


def test_el_css_no_porta_comentaris_de_js():
    """Un `//` darrere d'una regla CSS anul·la la regla següent sense cap error (27-12)."""
    css = INDEX[INDEX.index("<style"):INDEX.index("</style>")]
    assert not [l for l in css.splitlines() if "} " in l and "//" in l.split("}")[-1]]
