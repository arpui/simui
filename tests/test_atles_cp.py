"""test_atles_cp.py — Laboratori · Lab CP (CP.0 a QSL.7).

L'error que va veure Albert (26-12): «Falta el document de CP.0. Comprova la versió de neudet a NEUDET_ROOT», sense dir
quin fitxer, d'on llegia la consola ni on era el document. Era en una altra branca de neudet.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from simui import api, atles_cp as cp

INDEX = (Path(cp.__file__).parent / "static/index.html").read_text(encoding="utf-8")
_NEU = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
real = pytest.mark.skipif(not (_NEU / cp.DIR_REL / "atles.html").is_file(), reason="aquest neudet no té el Lab CP")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _git(root, *a):
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)


@pytest.fixture
def neu(tmp_path, monkeypatch):
    """Un neudet amb el Lab CP només a la branca `amb-cp`, i la consola a `main`."""
    root = tmp_path / "neudet"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    (root / "README.md").write_text("x")
    _git(root, "add", "."), _git(root, "commit", "-qm", "a"), _git(root, "checkout", "-qb", "amb-cp")
    (root / cp.DIR_REL).mkdir(parents=True)
    for f in cp.PAGES.values():
        (root / cp.DIR_REL / f).write_text(f'<a href="ATLES.md">{f}</a>')
    _git(root, "add", "."), _git(root, "commit", "-qm", "cp"), _git(root, "checkout", "-q", "main")
    monkeypatch.setattr(cp.design, "neudet_root", lambda: root)
    return root


def _js(expr, payload, tmp_path):
    a, b = INDEX.index("// LABCP-UI-BEGIN"), INDEX.index("// LABCP-UI-END")
    k0 = INDEX.index("function kMd("); k1 = INDEX.index("\n}\n", k0) + 3
    f = tmp_path / "t.js"
    f.write_text("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
                 "const kFit = x => x, infFit = (c, x) => x;" + INDEX[k0:k1] + INDEX[a:b] +
                 f"\nconst R = {json.dumps(payload)};console.log(JSON.stringify({expr}));", encoding="utf-8")
    p = subprocess.run(["node", str(f)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-2000:]
    return json.loads(p.stdout)


def test_si_el_document_es_en_una_altra_branca_es_diu_quina_i_com_veure_l(neu):
    codi, cos, _, _ = cp.pagina("atles")
    t = cos.decode()
    assert codi == 404
    assert cp.DIR_REL + "/atles.html" in t and str(neu) in t and "«main»" in t and "amb-cp" in t
    assert "worktree add --detach" in t and "NEUDET_ROOT=" in t
    f = api.labcp()["falta"]
    assert len(f["falten"]) == len(cp.PAGES) and f["branques"] == ["amb-cp"]


def test_les_ordres_que_es_donen_funcionen(neu):
    subprocess.run(api.labcp()["falta"]["ordres"][0], shell=True, check=True, capture_output=True)
    assert (neu.parent / "neudet_lab" / cp.DIR_REL / "atles.html").is_file()


def test_sense_cap_branca_que_el_tingui_no_se_n_inventa_cap(neu):
    _git(neu, "branch", "-D", "amb-cp")
    f = api.labcp()["falta"]
    assert f["branques"] == [] and f["ordres"][0].endswith("fetch origin")
    assert "Cap branca" in cp.pagina("atles")[1].decode()


def test_amb_la_branca_bona_tot_es_serveix_i_res_mes(neu):
    _git(neu, "checkout", "-q", "amb-cp")
    assert api.labcp()["falta"] is None
    for clau, fitxer in cp.PAGES.items():
        codi, cos, mime, caps = cp.pagina(clau)
        assert codi == 200 and fitxer.encode() in cos
        assert mime.startswith("text/html") == fitxer.endswith(".html")
        assert "sandbox allow-scripts" in caps["Content-Security-Policy"]
    (neu / cp.DIR_REL / "ATLES.md").unlink()
    (neu / cp.DIR_REL / "ATLES.md").symlink_to(neu / "README.md")
    for clau in ("informe", "../atles", "atles.html", ""):
        assert cp.pagina(clau)[0] == 404


def test_cada_document_surt_un_sol_cop_al_menu_i_cada_tema_obre_un_visor():
    claus = [k for _, ts in cp.GRUPS for _, docs in ts for k, _, _ in docs]
    assert len(claus) == len(set(claus)) == len(cp.PAGES)
    for _, ts in cp.GRUPS:
        for titol, docs in ts:
            assert docs[0][1] == "Visor" or not any(f.endswith(".html") for _, _, f in docs), titol
            assert len({n for _, n, _ in docs}) == len(docs), titol      # cap parell de botons amb el mateix nom
    assert 'sandbox="allow-scripts"' in INDEX.split('id="e-atles"')[1].split(">")[0]


@real
def test_bessó_tots_els_visors_i_informes_reals_hi_son():
    assert api.labcp()["falta"] is None
    fets = {f for f in cp.PAGES.values()}
    html = {p.name for p in (_NEU / cp.DIR_REL).glob("*.html") if not p.name.endswith((".template.html", "_base.html"))}
    assert fets & html == {f for f in fets if f.endswith(".html")}
    gas = {p.name for p in (_NEU / cp.DIR_REL).glob("*GAS*.md")}
    assert gas <= fets, f"informes de gas sense entrada al menú: {sorted(gas - fets)}"
    qsl = {p.name for p in (_NEU / cp.DIR_REL).glob("*") if re.fullmatch(r"(qsl\d*\.html|QSL\d*\.md)", p.name)}
    assert qsl <= fets, f"documents QSL nous sense entrada al menú: {sorted(qsl - fets)}"


@node
def test_els_informes_surten_amb_format_i_els_enllacos_porten_al_document(neu, tmp_path):
    _git(neu, "checkout", "-q", "amb-cp")
    md = "# T\n\n1. un\n2. **dos**\n\n| a | b |\n|---|---|\n| [Visor](qsl5.html) | [Fora](../x.md) |\n\n~~vell~~"
    h = _js("kMd(R.md, null, null, cpEnllac(R.m))", {"md": md, "m": api.labcp()}, tmp_path)
    assert '<ol start="1"><li>un</li><li><b>dos</b></li></ol>' in h and "<table" in h and "<s>vell</s>" in h
    assert 'data-cp="qsl5"' in h and 'title="../x.md"' in h and "**" not in h and "|" not in h


@node
def test_l_avis_de_la_pagina_porta_la_branca_i_les_ordres(neu, tmp_path):
    h = _js("nbFalta(R.falta)", api.labcp(), tmp_path)
    assert "amb-cp" in h and "worktree add" in h and f"Falten {len(cp.PAGES)} fitxers" in h


def test_els_enllacos_del_dossier_els_rep_la_pagina(neu):
    _git(neu, "checkout", "-q", "amb-cp")
    cos = cp.pagina("dossier-q-cp")[1].decode()
    assert 'href="informe"' in cos and "postMessage({labcp:h}" in cos
    assert "e.source === Q('#e-atles').contentWindow" in INDEX


def test_descarregues_q(neu):
    for clau, nom in cp.DOWNLOADS.items():
        assert cp.pagina(clau)[0] == 404
    _git(neu, "checkout", "-q", "amb-cp")
    for clau, nom in cp.DOWNLOADS.items():
        f = neu / cp.DIR_REL / nom
        f.write_bytes(b"original")
        codi, cos, mime, caps = cp.pagina(clau)
        assert (codi, cos) == (200, b"original") and mime.startswith("application/pdf") == (clau == "pdf-q")
        assert caps["Content-Disposition"] == f'attachment; filename="{nom}"'
        f.unlink()
        f.symlink_to(neu / "README.md")
        assert cp.pagina(clau)[0] == 404


def test_arxiu_q():
    """La pàgina `/lab/q` només enllaça documents que existeixen, i conserva els avisos de la seva teoria."""
    assert 'href="/lab/q"' in INDEX and 'href="/?cp=gas-familia-cp#esp3"' in INDEX
    page = (Path(cp.__file__).parent / "static/q.html").read_text(encoding="utf-8")
    assert 'sandbox="allow-scripts"' in page and "depèn de S" in page and "lectors lineals" in page
    grups = page.split("const groups = {")[1].split("};")[0]
    rutes = set(re.findall(r"'([a-z0-9]+(?:-[a-z0-9]+)+)'", grups)) | set(re.findall(r'href="#([^"]+)"', page))
    assert {"dossier-q-cp", "finestres-lliures-cp", "gas-familia-cp", "cerca-gas-cp", "demandes-gas-cp",
            "informe-gas-lliure", "informe-gas-robust", "perfil-cp", "canvi-cp", "replica-b1-cp"} <= rutes
    assert rutes <= cp.PAGES.keys()
    assert set(re.findall(r'href="/lab/cp0/([^"]+)"', page)) == cp.DOWNLOADS.keys()


def test_les_claus_d_abans_no_es_perden():
    """Les adreces `/lab/cp0/<clau>` ja circulen per informes i missatges."""
    for clau in ("atles", "cp8", "qsl7", "gas-familia-cp", "cerca-gas-cp", "informe-gas-familia", "protocol-gas-familia"):
        assert clau in cp.PAGES
