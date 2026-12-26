"""test_informes_ui.py — INFORMES-UI (coordinador, 2-12): informes per etapa, «Conclusions» a la capçalera i «Informes que en parlen» a la fitxa.

Contracte de neudet `docs/site/contractes/simphy_ui.md` §34 (v1.38): `etapes[].informes` i `conclusions`, claus additives.
- Sense les claus: tot buit, sense error. Amb elles: el que diu el manifest (res no es copia ni es calcula).
- Un fitxer anomenat que no hi és: error que diu on buscar-lo. Un camí fora de la campanya (un document de docs/): text, sense enllaç.
- **Test bessó:** mb10a_03p i mb10a_01 de neudet: cada informe i cada conclusió del manifest surt a la pàgina.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import campanya_informes as INF  # noqa: E402
from simui import campanya_vista as CV  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
_NEU = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
D3, D1 = _NEU / "disseny" / "campanyes" / "mb10a_03p", _NEU / "disseny" / "campanyes" / "mb10a_01"


def _te(d):
    try:
        return "informes" in json.dumps(json.loads((d / "campanya_ui.json").read_text(encoding="utf-8"))["etapes"])
    except OSError:
        return False


real = pytest.mark.skipif(not (_te(D3) and _te(D1)), reason="neudet no té informes (§34) a mb10a_03p i mb10a_01")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _man(d):
    return json.loads((d / "campanya_ui.json").read_text(encoding="utf-8"))


@real
@pytest.mark.parametrize("d", [D3, D1])
def test_cada_informe_i_conclusio_del_manifest_surt(d):
    r, m = INF.de_campanya(d), _man(d)
    esperats = [(e["nom"], x["fitxer"]) for e in m["etapes"] for x in e.get("informes", [])]
    assert esperats and [(e["nom"], x["fitxer"]) for e in r["etapes"] for x in e["informes"]] == esperats
    assert [c["pregunta"] for c in r["conclusions"]] == [c["pregunta"] for c in m["conclusions"]]
    assert all(x["text"].strip() and not x["text"].startswith("---") for e in r["etapes"] for x in e["informes"])


@real
def test_el_filtre_per_hash_i_el_document_dins_la_campanya():
    r1 = INF.de_campanya(D1)
    h = r1["etapes"][0]["informes"][0]["candidats"][0]
    f = INF.de_campanya(D1, h)
    assert f["conclusions"] == [] and all(h in x["candidats"] for e in f["etapes"] for x in e["informes"])
    assert INF.de_campanya(D1, "000000000000")["etapes"] == []
    docs = [x["document"] for e in r1["etapes"] for x in e["informes"] if x.get("document")]
    dins = [d for d in docs if d["rel"].startswith("disseny/campanyes/mb10a_01/")]
    fora = [d for d in docs if d["rel"].startswith("docs/")]
    assert dins and all(d["enllac"] and not d["enllac"].startswith("disseny/") for d in dins)     # dins la campanya: enllaç relatiu
    assert fora and all(d["enllac"] is None for d in fora)                                         # a docs/: text, sense enllaç


@real
def test_sense_les_claus_no_hi_ha_res_ni_error(tmp_path):
    d = tmp_path / "mb10a_01"
    d.mkdir()
    m = _man(D1)
    m.pop("conclusions", None)
    for e in m["etapes"]:
        e.pop("informes", None)
    (d / "campanya_ui.json").write_text(json.dumps(m), encoding="utf-8")
    assert INF.de_campanya(d) == {"id": "mb10a_01", "hash": None, "etapes": [], "conclusions": []}


@real
def test_un_fitxer_que_falta_diu_on_buscar(tmp_path):
    d = tmp_path / "mb10a_03p"
    shutil.copytree(D3, d, ignore=shutil.ignore_patterns("informes"))
    with pytest.raises(CV.CampanyaError) as e:
        INF.de_campanya(d)
    assert "no hi és" in str(e.value) and "manifest_campanya.py" in str(e.value)


def test_l_endpoint_i_el_full_l_usen():
    assert '"/api/campanya/informes"' in (ROOT / "src" / "simui" / "server.py").read_text(encoding="utf-8")
    assert "def campanya_informes" in (ROOT / "src" / "simui" / "api.py").read_text(encoding="utf-8")
    assert "/api/campanya/informes?id=" in INDEX and 'id="d-informes"' in INDEX
    assert "dInformes(c);" in INDEX and "infEtapaHtml(KC.inf" in INDEX and "infConclusionsHtml(" in INDEX


def _js(expr: str, r: dict):
    a, b = INDEX.index("// INFORMES-DEF-BEGIN"), INDEX.index("// INFORMES-DEF-END")
    kmd = INDEX[INDEX.index("function kMd"):]
    kmd = kmd[:kmd.index("\n}\n") + 3]
    js = ("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
          "const kEnc = encodeURIComponent; const kFit = r => '/F?rel=' + encodeURIComponent(r);" + kmd + INDEX[a:b]
          + "const R = " + json.dumps(r) + "; console.log(JSON.stringify(" + expr + "));")
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-800:]
    return json.loads(p.stdout)


@real
@node
def test_besso_la_pagina_porta_conclusions_i_informes_de_neudet():
    r = INF.de_campanya(D3)
    c = _js("infConclusionsHtml(R)", r)
    for x in r["conclusions"]:
        assert f'data-pregunta="{x["pregunta"]}"' in c and x["resposta"][:25] in c
    e = _js("infEtapaHtml(R, 'S1')", r)
    for x in r["etapes"][0]["informes"]:
        assert x["titol"][:20] in e and f'data-informe="{x["fitxer"]}"' in e
    assert _js("infEtapaHtml(R, 'S9')", r) == "" and _js("infConclusionsHtml({})", {}) == "" and _js("infFitxaHtml(R)", {"etapes": []}) == ""


@real
@node
def test_besso_mb10a_01_fitxa_i_document_fora_de_la_campanya():
    r = INF.de_campanya(D1)
    h = r["etapes"][0]["informes"][0]["candidats"][0]
    f = _js("infFitxaHtml(R)", INF.de_campanya(D1, h))
    assert f.count("data-informe=") == 3 and "Informes que en parlen" in f
    fora = {"id": "x", "etapes": [{"nom": "S1", "informes": [{**r["etapes"][0]["informes"][0], "document": {"rel": "docs/x.md", "enllac": None}}]}]}
    assert "fora de la campanya" in _js("infEtapaHtml(R, 'S1')", fora)


@node
def test_kmd_blocs_de_codi_i_enllacos_relatius():
    h = _js("kMd(R.t, R.b)", {"t": "Veure [dades](a/b.csv) i [web](https://x.org/y).\n\n```\n<b>**no**</b>\n```\n", "b": "etapes/S1"})
    assert 'href="/F?rel=etapes%2FS1%2Fa%2Fb.csv"' in h and 'href="https://x' not in h and "https://x.org/y" in h
    assert "<pre><code>&lt;b&gt;**no**&lt;/b&gt;</code></pre>" in h


@node
def test_grafic_informe_usa_la_campanya_del_candidat():
    html = _js("infFitxaHtml(R)", {
        "id": "mbg_P02_font",
        "etapes": [{"informes": [{
            "fitxer": "etapes/S1_g4/informes/corba.md",
            "base": "etapes/S1_g4/informes",
            "text": "![Eficiència](eficiencia_vs_base.png)",
        }]}],
    })
    assert 'src="/api/campanya/fitxer?id=mbg_P02_font&rel=etapes%2FS1_g4%2Finformes%2Feficiencia_vs_base.png"' in html
