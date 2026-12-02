"""Divergència fixada (coordinador, 2-12; Albert veu B01): `peces_dibuix` de neudet (escenari_cossos.py, branca «anells») posa cada peça
a `phi + 360·i/n` (rotació) i ignora `simetria: x|y|xy`, però els tubs es generen amb els miralls (`generadors._simetria_anell`).
A B01 (a0 i a1 amb `simetria: xy`) dues peces (tPE1_1 i tPE1_3) cauen on no hi ha cap tub, i tPE1_5 i tPE1_7 hi cauen per casualitat.
La UI només dibuixa el que neudet diu (no calcula): el cas es resol a neudet. Quan ho arreglin, aquest test deixarà de ser xfail
(strict) i caldrà treure la marca."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from simui import campanya_check as CC
from simphy.mcgen import design as DES


def _escenari():
    try:
        root = DES.neudet_root()
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    p = Path(root) / "disseny" / "campanyes" / "mb10a_B01" / "campanya.yaml"
    if not p.is_file():
        pytest.skip(f"{p} no existeix")
    return CC.escenari(p.read_text(encoding="utf-8"))


def _sense_tub(r):
    tubs = r["geometria"]["tubs"]
    out = []
    for q in r["peces_dibuix"]:
        cx, cy, _ = q["centre"]
        w, h, _ = q["mides"]
        if not any(abs(t["x"] - cx) <= w / 2 + 0.01 and abs(t["y"] - cy) <= h / 2 + 0.01 for t in tubs):
            out.append(q["nom"])
    return out


@pytest.mark.xfail(strict=True, reason="neudet escenari_cossos.peces_dibuix: rota (360·i/n) en lloc d'aplicar `simetria` (miralls)")
def test_cada_peca_dibuixada_conte_algun_tub_b01():
    assert _sense_tub(_escenari()) == []


def test_la_divergencia_es_les_dues_peces_de_l_anell_0():
    """El que es veu avui: tPE1_1 i tPE1_3 (anell 0) no contenen cap tub; les 6 restants sí (tPE1_5/7 per casualitat de mida)."""
    assert _sense_tub(_escenari()) == ["tPE1_1", "tPE1_3"]
