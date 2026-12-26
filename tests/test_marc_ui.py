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
        assert b["errors"] == [] and b["parts"], b["id"]
        for p in b["parts"]:
            assert p["text"] in (_NEU / p["rel"]).read_text(encoding="utf-8")


@real
def test_bessó_nomes_les_fases_i_el_calibratge_son_adoptats():
    b = _blocs()
    assert {k: v["estat"] for k, v in b.items()} == {
        "fases": "adoptat", "peces": "obert", "esglaons": "proposta", "diagnostic": "proposta",
        "calibrar": "adoptat", "segona": "proposta", "decidir": "proposta"}
    assert "Quan es passa a la segona" in b["fases"]["parts"][0]["text"] and "llis" in b["fases"]["parts"][0]["text"]
    assert "Adoptat fins ara" in b["esglaons"]["capcalera"]            # l'esglaó 1 sí que ho és: ho diu MARC.md, literal
    for paraula in ("N'hi ha prou", "Falta detector", "Falta informació de la font", "No se sap"):
        assert paraula in b["diagnostic"]["parts"][0]["text"]


def test_un_document_que_no_diu_res_no_surt_com_a_adoptat():
    assert MA.estat("text qualsevol", "") == "sense_dir"
    assert MA.estat("text qualsevol", "**Per discutir amb Albert.**") == "proposta"
    assert MA.estat("no adoptat encara", "") == "sense_dir"
    cap = "Adoptat fins ara: el calibratge (pas 8). La resta és proposta."
    assert MA.adoptat_a_la_capcalera("calibrar", cap) and not MA.adoptat_a_la_capcalera("esglaons", cap)
    assert not MA.adoptat_a_la_capcalera("calibrar", "Adoptat fins ara: res. La resta és proposta: (pas 8).")


@pytest.fixture
def neu(tmp_path, monkeypatch):
    monkeypatch.setattr(MA.DES, "neudet_root", lambda: tmp_path)
    f = tmp_path / MA.MARC
    f.parent.mkdir(parents=True)
    f.write_text("# M\n\n**Per discutir.**\n\n## Els esglaons\n\nres\n\n## Un altre\n\nx\n", encoding="utf-8")
    return tmp_path


def test_un_titol_canviat_es_diu_i_no_atura_la_resta(neu):
    b = _blocs()
    assert b["esglaons"]["parts"][0]["text"] == "res" and b["esglaons"]["estat"] == "proposta"
    assert "Què falta, quan no s'hi arriba" in b["diagnostic"]["errors"][0] and b["diagnostic"]["estat"] is None
    assert MA.METODE in api.marc()["falta"]["falten"]


def _costat(neu, **canvis):
    f = neu / MA.COSTAT
    f.parent.mkdir(parents=True, exist_ok=True)
    fila = {"geometria": "C1", "talls": [1.5], "finestra": [0, 1.5], "font": "prova", "veritat": .41, "lectura": .4,
            "mes_menys": .04, "tolerancia": .05, "interval": [.1, .75], **canvis}
    f.write_text(json.dumps({"schema": MA.COSTAT_SCHEMA, "files": [{k: v for k, v in fila.items() if v is not None}]}))
    f.with_name("meta.json").write_text(json.dumps({"git": {"neudet": {"commit": "a", "dirty": False}}}))


@node
def test_l_interval_i_el_mes_menys_surten_junts_i_sense_fitxer_es_diu(neu, tmp_path):
    h = _js("maCostat(R)", api.marc()["costat"], tmp_path)
    assert MA.COSTAT in h and "<table" not in h
    _costat(neu)
    h = _js("maCostat(R)", api.marc()["costat"], tmp_path)
    assert "40 ± 4" in h and "de 10 a 75" in h
    _costat(neu, interval=None)
    assert "no porta interval" in api.marc()["costat"]["error"]


@real
@node
def test_bessó_la_pagina_pinta_el_marc_sense_marques_en_brut(tmp_path):
    h = _js("maTot(R)", api.marc(), tmp_path)
    blocs = h.split("Els documents sencers")[0]
    assert "**" not in blocs and "~~" not in blocs and "|---" not in blocs
    assert blocs.count("proposta, per discutir") == 4 and blocs.count(">adoptat<") == 2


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
