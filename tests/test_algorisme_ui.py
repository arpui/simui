"""v7 · S2: `algorisme/index.json` i la capçalera de `capacitat.json`, a la pantalla de la campanya."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from simui import algorisme_vista as AV
from simui import api
from simui import campanya_vista as CV

INDEX = (Path(AV.__file__).parent / "static" / "index.html").read_text(encoding="utf-8")


def _cal(id_: str, rel: str) -> Path:
    d = CV.campanyes_root() / id_
    if not (d / rel).exists():
        pytest.skip(f"neudet no té disseny/campanyes/{id_}/{rel}")
    return d


def test_fin_caixa_04_ensenya_A_i_B_separades():
    _cal("fin_caixa_04", "algorisme/index.json")
    a = api.campanya_vista("fin_caixa_04")["algorisme"]
    assert [d["nom"] for d in a["demandes"]] == ["A", "B"] and not a["avisos"]
    assert a["demandes"][0]["id"] != a["demandes"][1]["id"]
    for d in a["demandes"]:
        assert not d["avisos"]
        assert d["capcalera"]["demanda"]["id"] == d["id"]                  # índex i fitxer diuen la mateixa
        assert d["capcalera"]["detector_id"] == a["detector_id"]
        assert {"neutrons", "factor", "dades"} <= set(d["capcalera"]["avis"])
    assert "kAlgorisme(v)" in INDEX


def test_fin_caixa_03_es_veu_com_avui():
    _cal("fin_caixa_03", "campanya.yaml")
    assert "algorisme" not in api.campanya_vista("fin_caixa_03")


def test_lector_obert_cap_resultat_de_geometria():
    d = _cal("fin_caixa_04", "algorisme/index.json")
    for x in AV.algorisme(d)["demandes"]:
        assert set(x["capcalera"]) == set(AV.CAPCALERA)


def test_index_i_capacitat_que_fallen_es_diuen(tmp_path):
    alg = tmp_path / "algorisme"
    alg.mkdir()
    assert AV.algorisme(tmp_path) is None
    (alg / "index.json").write_text("{", encoding="utf-8")
    assert "no es pot llegir" in AV.algorisme(tmp_path)["avisos"][0]
    dem = [{"nom": "A", "estat": "feta", "capacitat": "A/capacitat.json"},
           {"nom": "B", "estat": "pendent", "capacitat": "B/capacitat.json"},
           {"nom": "C", "estat": "feta", "capacitat": "../../fora.json"}]
    (alg / "index.json").write_text(json.dumps({"schema": AV.SCHEMA_INDEX, "demandes": dem}), encoding="utf-8")
    a, b, c = AV.algorisme(tmp_path)["demandes"]
    assert "no hi ha" in a["avisos"][0]
    assert b["avisos"] == [] and b["capcalera"] is None
    assert "fora d'algorisme" in c["avisos"][0]
