"""Les geometries d'un mateix pas es comparen: una sola escala de color i de costat; llegenda amb coma; ⚠ en línia."""
from __future__ import annotations

import re

from tests.test_passos_campanya_ui import INDEX, _colors, _geo, _js, node


@node
def test_les_geometries_d_un_pas_comparteixen_escala_i_van_de_costat(tmp_path):
    a, b = _geo(list(range(10, 20))), _geo([10, 15, 30])
    h = _js("psVistes(R)", [a, b], tmp_path)
    assert h.startswith('<div class="ps-geos">') and h.count("<figure") == 2
    fig_a, fig_b = h.split("</figure>")[:2]
    color_a = dict(zip([t["radi"] for t in a["tubs"]], _colors(fig_a)))
    color_b = dict(zip([t["radi"] for t in b["tubs"]], _colors(fig_b)))
    assert color_a[10] == color_b[10] and color_a[15] == color_b[15]          # mateix radi, mateix color
    for fig in (fig_a, fig_b):
        assert re.findall(r"tubs a (\d+) cm de la font", fig.split("</svg>")[1]) == ["10", "30"]   # extrems comuns
    una = _js("psVistes(R)", [b], tmp_path)
    assert "ps-geos" not in una and una == _js("psVista(R)", b, tmp_path)       # una de sola, com abans
    assert "psVistes(f.vistes)" in INDEX


@node
def test_la_llegenda_va_amb_coma_decimal(tmp_path):
    llegenda = _js("psGeometria(R)", _geo([10.1, 42.7]), tmp_path).split("</svg>")[1]
    assert "tubs a 10,1 cm de la font" in llegenda and "tubs a 42,7 cm de la font" in llegenda
    assert "10.1" not in llegenda
