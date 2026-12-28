"""v7 · S2: `algorisme/index.json` i la capçalera de `capacitat.json`, a la pantalla de la campanya."""
from __future__ import annotations

import json
from pathlib import Path

import re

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


def test_cada_xifra_porta_la_seva_evidencia():
    """Contracte: l'evidència és de cada xifra; el veredicte és de neudet (`null` inclòs)."""
    d = _cal("fin_caixa_04", "algorisme/index.json")
    for dem in AV.algorisme(d)["demandes"]:
        assert "evidencia" in dem["capcalera"]["avis"] and dem["geometries"]
        for g in dem["geometries"]:
            assert {p["evidencia"] for p in g["perfil"]} == {"previst"}
            assert all(p["evidencia"] == "previst" for p in g["particions"].values())
            assert all(q["evidencia"] == "llegit" and "veredicte" in q for q in g["llegits"])
            assert set(g["identitat"]) == set(AV.IDENTITAT) and "suficient" in g["cobertura"]
            assert g["bloc"]["mides_cm"]


def test_les_fitxes_nomes_de_punts_no_diuen_simulat():
    assert "const nomesPunts = !(s.x || []).length" in INDEX
    assert "(s.punts || []).length && !nomesPunts" in INDEX


def test_les_funcions_noves_no_trepitgen_cap_altra():
    """Una segona `function x` al mateix script substitueix la primera sense cap error."""
    noms = re.findall(r"^(?:async )?function (kAlg\w+|kDemanda|kGeometriaFig|kComparador)\(", INDEX, re.M)
    assert "kAlgTaula" in noms
    for n in noms:
        assert len(re.findall(rf"\bfunction {n}\b", INDEX)) == 1, n


def test_comparador_fin_caixa_04_A_i_B_es_descriptiu():
    _cal("fin_caixa_04", "algorisme/index.json")
    r = api.algorisme_compara("fin_caixa_04:A,fin_caixa_04:B")
    assert r["mode"] == "descriptiva"
    a = next(x for x in AV.algorisme(CV.campanyes_root() / "fin_caixa_04")["demandes"] if x["nom"] == "A")
    assert len(r["files"]) == len(a["geometries"])                   # el mateix candidat, una sola fila
    assert [f["noms"][0] for f in r["files"]] == [g["nom"] for g in a["geometries"]]      # sense reordenar
    assert sum(bool(f["celes"][0]["passa"]) for f in r["files"]) == sum(bool(g["passa"]) for g in a["geometries"])
    assert "api.algorisme_demandes" in (Path(AV.__file__).parent / "server.py").read_text(encoding="utf-8")


def _bloc(dem, det, *geos):
    return {"campanya": "z", "nom": dem, "id": dem, "que": "?", "capcalera": {"detector_id": det, "N_treball": 1.0},
            "geometries": [{"nom": n, "identitat": {k: h for k in AV.IDENTITAT}, "perfil": []} for n, h in geos]}


def test_comparador_modes():
    assert AV.compara([_bloc("x", "d1", ("a", "1")), _bloc("x", "d2", ("b", "2"))])["mode"] == "prestacions"
    r = AV.compara([_bloc("x", "d1", ("a", "1")), _bloc("y", "d1", ("b", "1"))])
    assert r["mode"] == "descriptiva" and r["files"][0]["noms"] == ["a", "b"]
    with pytest.raises(ValueError, match="no es poden comparar"):
        AV.compara([_bloc("x", "d1", ("a", "1")), _bloc("y", "d2", ("a", "1"))])
    with pytest.raises(ValueError, match="dues demandes"):
        AV.compara([_bloc("x", "d1")])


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


def test_l_estat_d_una_etapa_de_demanda_surt_de_l_index():
    _cal("fin_caixa_04", "algorisme/index.json")
    v = api.campanya_vista("fin_caixa_04")
    estats = {d["nom"]: d["estat"] for d in v["algorisme"]["demandes"]}
    assert {e["demanda"]["nom"] for e in v["etapes"]} == set(estats)
    assert all(e["demanda"]["estat"] == estats[e["demanda"]["nom"]] for e in v["etapes"])
    assert "e.demanda ? kEstatDemanda(e.demanda)" in INDEX


def test_una_etapa_sense_demanda_queda_com_era_i_una_demanda_que_falta_s_avisa():
    alg = {"demandes": [{"nom": "A", "estat": "pendent"}]}
    etapes = [{"nom": "a"}, {"nom": "b"}, {"nom": "c"}]
    AV.estat_etapes(etapes, {"a": {"demanda": "A"}, "b": {"demanda": "Z"}, "c": {"transport": "cap"}}, alg)
    assert etapes[0]["demanda"] == {"nom": "A", "estat": "pendent"} and etapes[2] == {"nom": "c"}
    assert etapes[1]["demanda"]["estat"] is None and "demanda Z" in alg["avisos"][0]
