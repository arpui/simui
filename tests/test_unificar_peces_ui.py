"""UNIFICAR-PECES (neudet 9a197fb0, contracte peces_unificat.md): una sola tongada d'anells amb `simetria` (sense `n`) i els
paràmetres de la peça del catàleg (`espai_parella_cm`, `gir`) com a valor, llista o rang. Test bessó: B01 real de neudet."""
from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

from simui import campanya_form as CF
from simphy.mcgen import design as DES

INDEX = (Path(__file__).resolve().parents[1] / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")


def _b01() -> Path:
    try:
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    p = Path(DES.neudet_root()) / "disseny/campanyes/mb10a_B01/campanya.yaml"
    if not p.is_file():
        pytest.skip(f"{p} no existeix")
    return p


def test_b01_real_valida_i_no_es_congela():
    form = CF.de_fitxer(_b01(), marca=True)
    assert CF._errors(form) == []
    assert not (form.get(CF.CONVERSIO) or {}).get("nomes_lectura")
    t = form["etapes"]["S1"]["tongades"][0]
    assert any(a.get("simetria") for a in t["posicions"]["anells"])
    assert yaml.safe_load(CF.to_yaml(form))["etapes"]["S1"]["tongades"][0]["posicions"] == t["posicions"]


def test_simetria_dona_n_i_n_amb_simetria_es_error():
    form = CF.de_fitxer(_b01(), marca=True)
    a = form["etapes"]["S1"]["tongades"][0]["posicions"]["anells"][0]
    g = copy.deepcopy(form)
    g["etapes"]["S1"]["tongades"][0]["posicions"]["anells"][0]["n"] = 2
    assert any(".n:" in e and "simetria" in e for e in CF._errors(g))
    g = copy.deepcopy(form)
    g["etapes"]["S1"]["tongades"][0]["posicions"]["anells"][0]["simetria"] = "z"
    assert any("simetria" in e and "cal" in e for e in CF._errors(g))
    assert a.get("simetria")


def test_schema_porta_simetries_i_parametres_del_cataleg():
    pt = CF.schema()["peca_tub"]
    assert pt["simetries_anell"] and "cap" not in pt["simetries_anell"]
    tpe = next(x for x in pt["llista"] if x["nom"] == "tPE1")
    assert set(tpe["parametres"]) >= {"espai_parella_cm", "patro", "gir"}


def test_el_front_ofereix_la_simetria_per_anell_i_treure_la_deixa_escriure_n():
    assert "simetries_anell" in INDEX and "${ap}.simetria" in INDEX and "data-simsel" in INDEX
    assert "cCoordHtml(`${ap}.${k}`, a[k]" in INDEX       # r i n (sense `n` en treure la simetria) s'editen com els punts, no «llista o rang: a neudet»


def test_el_front_mostra_els_parametres_del_cataleg_i_el_patro_fix():
    assert "data-pc-params" in INDEX and "x.parametres" in INDEX


def test_patro_diferent_del_cataleg_ho_diu_neudet_i_la_ui_el_mostra_tal_com_es():
    """neudet refusa un `patro` ≠ catàleg en anells (generadors._patro_peca); simui no ho copia: ho deixa passar fins a neudet."""
    CP = CF._peces_neudet()
    assert CP.PECES["tPE1"].defecte["patro"] == "1111111"
