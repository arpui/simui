"""§26 (MB10A): reflectors i barres del bloc — la UI i neudet es llegeixen vius.

Com és un test bessó: el que diu la UI de `reflectors` i `barres` es confronta amb el codi real de neudet
(`neudet/disseny/caixa_10a.py`: claus, materials, cares, davants) i amb la línia de `fitxa.py` que valida
`domini.bloc.reflectors` i `domini.bloc.barres`. Si neudet es mou, el test se n'assabenta; la divergència queda
escriptura, no corregida.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from simui import campanya_form as CF
from simphy.mcgen import design as DES

INDEX = (Path(__file__).resolve().parents[1] / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")


def _neudet():
    try:
        DES.neudet_root()
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")


def _r(**extra):
    r = {"material": "PE", "densitat_gcm3": 0.94, "gruix_cm": 0.5, "llarg_cm": 30,
         "descobert_davant_cm": 0, "davant": "-z", "cares": ["+x", "-x"], "font": "paper"}
    r.update(extra)
    return r


def _b(**extra):
    b = {"material": "Steel", "densitat_gcm3": 7.85, "radi_cm": 1.5, "alzada_cm": 40,
         "posicions_cm": [[0, 0], [10, 10]], "font": "Fig. 6"}
    b.update(extra)
    return b


# ── neudet valida reflectors i barres ────────────────────────────────────────

def test_neudet_valida_reflectors_i_barres_a_les_linies_que_diu_i_els_claus_i_materials_venen_del_seu_codi():
    _neudet()
    import importlib
    c = importlib.import_module("neudet.disseny.caixa_10a")
    info = CF.caixa_10a_info()
    for key in ("reflectors", "barres"):
        e = info[key]
        assert e["validat"] is True, e
        fitxer, linia = e["on"].split(":")
        assert fitxer == CF.FITXA_PY
        text = (DES.neudet_root() / "src" / "neudet" / "disseny" / fitxer).read_text(encoding="utf-8").splitlines()
        assert ("domini.bloc.reflectors" if key == "reflectors" else "domini.bloc.barres") in text[int(linia) - 1], (e["on"], text[int(linia) - 1])
    sidecar = info["reflectors"]["sidecar"]
    assert set(sidecar["claus_reflectors"]) == set(c.CLAUS_REFLECTORS)
    assert set(sidecar["claus_barres"]) == set(c.CLAUS_BARRES)
    assert sidecar["cares"] == list(c.CARES)
    assert sidecar["davants"] == list(c.DAVANTS)
    assert sidecar["materials_reflectors"] == list(c.MATERIAL_REFLECTORS)
    assert sidecar["materials_barres"] == list(c.materials_barres())
    assert sidecar["material_barres_defecte"] == c.MATERIAL_BARRES_DEFECTE


def test_materials_de_la_ui_surten_de_neudet_i_no_són_escrits_a_index_html():
    _neudet()
    import importlib
    c = importlib.import_module("neudet.disseny.cossos")
    m = importlib.import_module("neudet.disseny.motor")
    S = CF.schema()["cossos"]
    assert set(c.materials_cossos()).issubset(set(S["materials"]))
    assert set(S["mat_xarxa"]["materials"]) == set(m.MAT_XARXA)
    # UNIF-XARXA: les seccions separades reflectors/barres de caixa_10a han estat retirades en favor de domini.cossos
    assert 'data-act="refl+"' not in INDEX and 'data-act="barr+"' not in INDEX
    assert 'data-bloc-retirats' in INDEX and 'bloc-ret-del' in INDEX
    assert 'data-act="cos-tpl"' in INDEX and 'data-act="cos-up"' in INDEX and 'data-act="cos-dn"' in INDEX
    assert 'Steel' not in INDEX and 'SST_PC' not in INDEX


def test_el_schema_porta_les_claus_retirades_i_plantilles():
    _neudet()
    s = CF.schema()
    assert "caixa_10a" in s
    S = s["caixa_10a"]
    for k in ("claus_reflectors", "claus_barres", "cares", "davants",
              "materials_reflectors", "materials_barres", "material_barres_defecte"):
        assert k in S and S[k] is not None, k
    assert S["fitxer"] == "disseny/caixa_10a.py"
    C = s["cossos"]
    assert C["claus_bloc_retirades"] == ["reflectors", "barres", "forat_quadrat", "forat_quadrat_cm"]
    tpl_ids = {t["id"] for t in C["plantilles"]}
    assert {"forat_aire", "barra_sst", "bloc_pe", "reflector_pe"}.issubset(tpl_ids)


# ── claus retirades rebotades com a neudet ───────────────────────────────────

def test_claus_retirades_a_domini_bloc_reboten_com_a_neudet():
    _neudet()
    import importlib
    cand = importlib.import_module("neudet.disseny.candidat")
    for k, val in [("reflectors", _r()), ("barres", _b()),
                   ("forat_quadrat", 7), ("forat_quadrat_cm", 7)]:
        errs = CF._errors_bloc({"material": "PE", "mides_cm": [30, 30, 80], k: val})
        assert any(f"domini.bloc.{k}: clau retirada (UNIF-XARXA)" in e for e in errs), (k, errs)
        with pytest.raises(ValueError, match=k):
            cand.bloc_del_yaml({"material": "PE", "mides_cm": [30, 30, 80], k: val})


def test_absent_no_inventa_cap_fila():
    _neudet()
    assert CF._errors_cossos(None) == []
    assert CF._errors_cossos([]) == []
    info = CF.cosos_info()
    assert info["defecte_files"] == 0
    assert info["eixos"] == ["x", "y", "z"]


# ── el formulari no escriu res implícit ────────────────────────────────────────

def test_c_edita_no_pot_escriure_claus_retirades():
    _neudet()
    bloc_claus = CF._EDITABLE["domini"]["bloc"]
    for k in CF.CLAUS_BLOC_RETIRADES:
        assert k not in bloc_claus, k
    assert "cossos" in CF._EDITABLE["domini"]


def test_yaml_sense_claus_retirades_no_escriu_reflectors_ni_barres():
    _neudet()
    f = CF.defaults()
    y = CF.to_yaml(f)
    assert "reflectors:" not in y and "barres:" not in y


def test_claus_retirades_donen_FormError_a_to_yaml():
    _neudet()
    f = CF.defaults()
    f["domini"]["bloc"] = {"material": "PE", "mides_cm": [30, 30, 80],
                            "reflectors": _r(), "barres": _b()}
    with pytest.raises(CF.FormError) as exc:
        CF.to_yaml(f)
    msg = str(exc.value)
    assert "domini.bloc.reflectors: clau retirada" in msg and "domini.bloc.barres: clau retirada" in msg
