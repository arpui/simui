"""test_marc_ui.py — Laboratori · «Mètode i marc».

La UI no hi posa cap text: cada bloc és un tros literal d'un document de neudet. Què és adoptat i què és proposta surt
de les paraules del document, i el que Albert no ha adoptat no pot sortir mai com a adoptat.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from simui import api, marc as MA
from test_atles_cp import INDEX, _js, node

_NEU = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
real = pytest.mark.skipif(not (_NEU / MA.MARC).is_file(), reason="aquest neudet no té teoria/MARC.md")


def _blocs():
    return {b["id"]: b for b in api.marc()["blocs"]}


@real
def test_bessó_tots_els_blocs_hi_son_i_son_literals():
    d = api.marc()
    assert d["falta"] is None
    for b in d["blocs"]:
        assert b["error"] is None and b["text"] in (_NEU / b["rel"]).read_text(encoding="utf-8"), b["id"]
        assert "\n## " not in b["text"] and not b["text"].startswith("#"), b["id"]      # no s'enduu el bloc del costat


@real
def test_bessó_adoptat_nomes_amb_la_frase_que_ho_diu():
    b = _blocs()
    assert {k: v["estat"] for k, v in b.items() if v["estat"] != "adoptat"} == {"segona": "proposta", "codi": "fet"} and b["segona"]["estat"] == "proposta"
    for v in b.values():
        assert (v["prova"] is not None) == (v["estat"] == "adoptat")
        assert v["prova"] is None or "Albert" in v["prova"]["text"] or v["id"] == "calibrar"
    for peca in ("Detector", "Q", "S", "L", "Decisió"):
        assert f"**{peca}**" in b["peces"]["text"]
    for surt in ("Prou", "Falta detector", "Falta font", "No se sap"):
        assert f"**{surt}**" in b["decisio"]["text"]
    assert "**provisional**" in b["codi"]["text"]           # la pàgina no pot fer creure que la decisió ja és validada
    for s in ("Res", "Diversos grups", "Llis"):
        assert f"**{s}**" in b["esglaons"]["text"]
    assert "quadra" in b["lector"]["text"].lower() and "l'espectre que millor quadra" in b["lector"]["text"]


@pytest.fixture
def neu(tmp_path, monkeypatch):
    monkeypatch.setattr(MA.DES, "neudet_root", lambda: tmp_path)
    f = tmp_path / MA.TEORIA
    f.parent.mkdir(parents=True)
    f.write_text("# T\n\n### S\n\nres\n\n### L\n\nel lector\n\n## Fi\n\nx\n", encoding="utf-8")
    return tmp_path


def test_un_titol_canviat_es_diu_i_no_atura_la_resta(neu):
    b = _blocs()
    assert b["esglaons"]["text"] == "res" and b["lector"]["text"] == "el lector"
    assert "### Decisió" in b["decisio"]["error"] and b["decisio"]["estat"] is None
    assert MA.METODE in api.marc()["falta"]["falten"]


def test_sense_la_frase_res_no_surt_com_a_adoptat(neu):
    assert _blocs()["esglaons"]["estat"] == "sense_dir"
    f = neu / MA.MARC
    f.parent.mkdir(parents=True)
    t = neu / MA.TEORIA
    f.write_text("Adoptat fins ara: res. La resta és proposta: **el detector es calibra** (pas 8).", encoding="utf-8")
    assert MA.adopcio({MA.MARC: f.read_text(encoding="utf-8")}, next(b for b in MA.BLOCS if b[0] == "calibrar")[5]) is None
    t.write_text(t.read_text(encoding="utf-8").replace("# T\n", "# T\n\nMarc adoptat per Albert.\n", 1), encoding="utf-8")
    assert _blocs()["esglaons"]["estat"] == "adoptat"


def _costat(neu, **canvis):
    f = neu / MA.COSTAT
    f.parent.mkdir(parents=True, exist_ok=True)
    fila = {"geometria": "C1", "talls": [1.5], "finestra": [0, 1.5], "font": "prova", "veritat": .41, "lectura": .4,
            "mes_menys": .04, "tolerancia": .05, "interval": [.1, .75], **canvis}
    f.write_text(json.dumps({"schema": MA.COSTAT_SCHEMA, "condicio": "10⁶", "lectura_amb": "S1 · llis",
                             "interval_amb": "S0 · diversos grups", "casos": [{k: v for k, v in fila.items() if v is not None}]}))
    f.with_name("meta.json").write_text(json.dumps({"git": {"neudet": {"commit": "a", "dirty": False}}}))


@node
def test_l_interval_i_el_mes_menys_surten_junts_i_sense_fitxer_es_diu(neu, tmp_path):
    h = _js("maCostat(R)", api.marc()["costat"], tmp_path)
    assert MA.COSTAT in h and "<table" not in h
    _costat(neu)
    h = _js("maCostat(R)", api.marc()["costat"], tmp_path)
    assert "40 ± 4" in h and "de 10 a 75" in h
    assert "S1 · llis" in h and "S0 · diversos grups" in h and "sense suposar res" not in h      # cada número amb la seva suposició
    _costat(neu, interval=None)
    assert "no porta interval" in api.marc()["costat"]["error"]


@real
@node
def test_bessó_la_pagina_pinta_el_marc_sense_marques_en_brut(tmp_path):
    h = _js("maTot(R)", api.marc(), tmp_path)
    blocs = h.split("Els documents sencers")[0]
    assert "**" not in blocs and "~~" not in blocs and "|---" not in blocs
    assert blocs.count("proposta, per discutir") == 1 and blocs.count(">adoptat<") == len(MA.BLOCS) - 2
    assert '<pre class="ind">' in h                                    # les fórmules de Q, sagnades al document


def test_les_pestanyes_sense_columna_esquerra_no_la_deixen_buida():
    assert "classList.toggle('sense-aside', propia && name !== 'funcionals')" in INDEX
    assert ".pg main.sense-aside > aside{display:none}" in INDEX


def test_cfast_diu_que_esta_llegint():
    assert "llegint el banc C-FAST" in INDEX.split("function e3SubObre(s){")[1].split("\n}\n")[0]


@node
def test_cap_nom_global_declarat_dues_vegades_entre_scripts(tmp_path):
    """Dos `const` iguals en dos `<script>` de la pàgina aturen el segon sencer, i cap test de trossos no ho veu."""
    import re
    import subprocess
    f = tmp_path / "tot.js"
    f.write_text("\n".join(re.findall(r"<script>(.*?)</script>", INDEX, re.S)), encoding="utf-8")
    p = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-600:]


def test_les_taules_llargues_no_surten_tallades():
    """`table.tbl td{nowrap}` guanyava `.tblw td`, i a «Perfil» la carta era més estreta que la seva taula."""
    assert ".kresp .tblw table.tbl td,.ma-bloc .tblw table.tbl td{white-space:normal}" in INDEX
    assert "minmax(min(100%,470px),1fr)" in INDEX.split(".pf-cartes{")[1].split("}")[0]


@pytest.mark.skipif(not (_NEU / MA.COSTAT).is_file(), reason="aquest neudet no té costat.json")
@node
def test_bessó_tots_els_casos_de_costat_surten_a_la_taula(tmp_path):
    c = api.marc()["costat"]
    casos = json.loads((_NEU / MA.COSTAT).read_text(encoding="utf-8"))["casos"]
    assert c["citable"] and c["dades"]["casos"] == casos
    h = _js("maCostat(R)", c, tmp_path)
    assert h.count("<tr><td>") == len(casos) and c["dades"]["interval_amb"] in h
