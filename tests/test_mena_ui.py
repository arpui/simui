"""test_mena_ui.py — v7, fase S1: la mena de la campanya (`marc.mena`), l'etiqueta de la llista i les tres portes de «+ Nova».

Amb un neudet sense `marc.mena`, SimUI ha de fer el d'abans: aquests tests passen amb els dos (els que necessiten la mena es salten)."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import api  # noqa: E402
from simui import campanya_check as CC  # noqa: E402
from simui import campanya_desa as CD  # noqa: E402
from simui import campanya_form as CF  # noqa: E402
from simui import campanya_vista as CV  # noqa: E402
from tests.test_dues_menes_ui import BLOCS_MARC, INDEX, _cal, cert_ok, pytestmark  # noqa: E402,F401


@pytest.fixture
def amb_mena():
    if not CC.amb_menes():
        pytest.skip("aquest neudet no té marc.mena")


def test_sense_mena_al_neudet_tot_es_com_abans(monkeypatch):
    marc = CC._marc()
    monkeypatch.setattr(CC, "_marc", lambda: marc and SimpleNamespace(te_marc=lambda cfg: False))
    assert CC.amb_menes() is False and CC.mena({"demandes": []}) is None
    assert "mena" not in api.campanya_defaults()
    r = api.campanyes()
    assert r["menes"] is False
    assert {(c["mena"], c["mena_error"]) for c in r["campanyes"]} == {(None, None)}
    portes = INDEX[INDEX.index("async function nzPortes"):]
    assert "if(!KC.menes) return nzNova();" in portes[:portes.index("\n}")]


def test_nova_de_disseny_declara_la_mena_i_cap_bloc_d_espectrometria(amb_mena):
    form = api.campanya_defaults()
    form.pop("_conversio", None)
    form.update(id="mbg_prova_nova", estat="proposta", creada="2026-12-28")
    cfg = yaml.safe_load(CF.to_yaml(form))
    assert cfg["mena"] == {"id": "disseny", "versio": 1}
    assert [k for k in BLOCS_MARC if k in cfg] == []
    assert CC.mena(cfg) == {"id": "disseny", "versio": 1, "declarada": True}


def test_la_llista_diu_la_mena(amb_mena):
    per_id = {c["id"]: c for c in api.campanyes(True)["campanyes"]}
    assert [i for i, c in per_id.items() if c["mena_error"]] == []
    for i, c in per_id.items():
        if i.startswith("mbg_"):
            assert c["mena"] == "disseny", i
        if i in ("fin_caixa_03", "fin_caixa_04"):
            assert c["mena"] == "espectrometria", i


def test_una_mena_contradictoria_surt_a_la_fila_i_la_llista_no_cau(amb_mena, tmp_path, monkeypatch):
    d = tmp_path / "zz_dolenta"
    d.mkdir()
    (d / "campanya.yaml").write_text("id: zz_dolenta\nmena: {id: disseny, versio: 1}\ndemandes: []\n", encoding="utf-8")
    monkeypatch.setattr(CV, "campanyes_root", lambda: tmp_path)
    (c,) = CV.llista()
    assert c["mena"] is None and "disseny" in c["mena_error"] and "demandes" in c["mena_error"]


def test_partir_d_una_altra(amb_mena, tmp_path, cert_ok, monkeypatch):
    orig = _cal("mbg_P04_ampla")
    abans = (orig / "campanya.yaml").read_bytes()
    r = api.campanya_tanteig({"de": orig.name, "partida": True})
    f = r["form"]
    assert (f["id"], f["estat"], f["deriva_de"]) == ("", "proposta", orig.name)
    assert f["mena"] == {"id": "disseny", "versio": 1}
    assert "confirmacio" not in f
    f["id"] = "zz_partida"
    CD.desa_proposta(f, root=tmp_path, obert=None)
    nou = yaml.safe_load((tmp_path / "zz_partida" / "campanya.yaml").read_text(encoding="utf-8"))
    assert (nou["mena"], nou["deriva_de"]) == ({"id": "disseny", "versio": 1}, orig.name)
    assert (orig / "campanya.yaml").read_bytes() == abans


def test_partir_d_una_del_marc_es_rebutja():
    _cal("fin_caixa_03")
    with pytest.raises(CD.DesaError, match="marc"):
        api.campanya_tanteig({"de": "fin_caixa_03", "partida": True})
