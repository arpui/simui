"""Una campanya amb `demandes` no té mai `comprova.json`: la pàgina no en diu «Certificació no disponible»."""
from __future__ import annotations

from pathlib import Path

import pytest

from simui import campanya_vista as CV

INDEX = (Path(__file__).resolve().parents[1] / "src/simui/static/index.html").read_text(encoding="utf-8")


def _campanya(tmp_path, extra: str) -> Path:
    d = tmp_path / "camp"
    d.mkdir()
    (d / "campanya.yaml").write_text("fitxa: 1\nid: camp\nestat: en_curs\n" + extra, encoding="utf-8")
    return d


def test_amb_demandes_i_sense_comprova_no_hi_ha_certificacio(tmp_path):
    pytest.importorskip("neudet")
    assert CV.vista(_campanya(tmp_path, "demandes:\n  A: {que: x}\n"))["certificacio"] is None


def test_sense_demandes_es_continua_dient_que_falta(tmp_path):
    pytest.importorskip("neudet")
    c = CV.vista(_campanya(tmp_path, ""))["certificacio"]
    assert c["disponible"] is False and c["motiu"] == "no hi ha comprova.json a la campanya"


def test_la_pagina_no_pinta_res_de_certificacio_quan_es_null():
    for crida in ("out.push(kAPunt(v.certificacio));", "out.push(kPortes(v.certificacio));",
                  "out.push('<h2>Certificació</h2>' + kCert(v));"):
        assert "if(v.certificacio !== null) " + crida in INDEX
    assert "(v.certificacio !== null ? `<h3>Certificació de neudet</h3>${kCert(v)}` : '')" in INDEX
