"""test_espai_text.py — ESPAI (Albert, 30-11): a la UI, l'espai entre els tubs de la parella (o entre tubs) no és «buit»: hi pot haver aire,
He3 o buit, i «buit» sol confon. Els textos visibles diuen «espai».

Es fixa que cap text de cara a l'usuari no digui «buit» per a aquest espai. Queden fora, perquè no volen dir això: la CLAU de neudet
(`buit_parella_cm`, que no és nostra), el medi entre la font i el bloc (`entre: buit`, que sí és buit), «anell buit» (n = 0), la cel·la
buida (aire) de la malla C1 i els comentaris del codi.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
FORM = (ROOT / "src" / "simui" / "campanya_form.py").read_text(encoding="utf-8")


def _sense_comentaris_js(t: str) -> str:
    return "\n".join(re.sub(r"\s//.*$", "", ln) for ln in t.splitlines() if not ln.lstrip().startswith("//"))


def test_la_pagina_diu_espai_i_no_buit_per_a_l_espai_entre_tubs():
    js = _sense_comentaris_js(INDEX)
    for mal in (r"buit entre", r"Buit de parella", r"buit de parella", r"parella · buit", r"`buit \$\{"):
        assert not re.search(mal, js), mal
    assert "espai entre tubs de la parella (cm)" in js
    assert "parella · espai ${p.buit} cm" in js


def test_els_missatges_de_python_diuen_espai():
    for ln in FORM.splitlines():
        if ln.lstrip().startswith("#"):
            continue
        t = re.sub(r"buit_parella_cm", "", ln)                      # la clau de neudet
        assert not re.search(r"buit (entre|de la parella|de parella)", t), ln
