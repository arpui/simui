"""Energies per defecte d'una campanya nova (coordinador, 1-12): la font única és neudet, no c04_draft ni una còpia de la UI.

`c04_draft` és una campanya antiga i no es toca. Una campanya nova (`campanya_form.defaults()`, `/api/campanya/defaults`) i el botó
«Les N per defecte» (`energies_domini()['per_defecte']`) surten de `validacions.json` (`domini.energies_MeV.per_defecte`), que ha de
ser `objectius.GRAELLA_PAPER_MEV` (24 E del paper fins a 10 MeV; E24-DEF a neudet). Aquest test comprova la UI contra aquestes dues
fonts de neudet; si es contradiuen entre elles, la divergència queda escrita (és de neudet, no de la UI).
"""
from __future__ import annotations

import pytest

from simphy.mcgen import design as DES

from simui import campanya_form as CF


def _neudet():
    try:
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")


def _graella():
    _neudet()
    from neudet.disseny import objectius
    return [float(x) for x in objectius.GRAELLA_PAPER_MEV]


def _dom():
    _neudet()
    dom = CF.energies_domini()
    if dom is None:
        pytest.skip("neudet no publica domini.energies_MeV.per_defecte a validacions.json")
    return dom


def test_una_campanya_nova_porta_les_energies_per_defecte_de_validacions_json():
    assert [float(x) for x in CF.defaults()["domini"]["energies_MeV"]] == _dom()["per_defecte"]


def test_no_es_llegeixen_de_c04_draft(monkeypatch):
    """Si c04_draft portés unes altres energies, la campanya nova segueix portant les de neudet (validacions.json)."""
    _dom()
    monkeypatch.setattr(CF, "de_fitxer", lambda p: {"domini": {"energies_MeV": [1.0, 2.0]}})
    assert [float(x) for x in CF.defaults()["domini"]["energies_MeV"]] == _dom()["per_defecte"]


def test_les_energies_per_defecte_son_la_graella_del_paper_de_neudet():
    """validacions.json (`per_defecte`) == `objectius.GRAELLA_PAPER_MEV` (24 E fins a 10 MeV): si divergeixen, és de neudet."""
    g = _graella()
    assert len(g) == 24 and g[-1] == 10.0
    assert _dom()["per_defecte"] == g, "validacions.json (per_defecte) i objectius.GRAELLA_PAPER_MEV de neudet no coincideixen"
    assert [float(x) for x in CF.defaults()["domini"]["energies_MeV"]] == g


def test_el_formulari_les_hi_porta_per_a_la_ui():
    """El botó «Les N per defecte» (`schema.energies_domini.per_defecte`) i la campanya nova diuen el mateix."""
    _neudet()
    sch = CF.schema()
    assert sch["energies_domini"]["per_defecte"] == [float(x) for x in CF.defaults()["domini"]["energies_MeV"]]


def test_les_energies_per_defecte_son_dins_del_domini_de_neudet():
    dom = _dom()
    if dom.get("max") is None or dom.get("min") is None:
        pytest.skip("neudet no publica el domini d'energies")
    assert all(dom["min"] <= e <= dom["max"] for e in dom["per_defecte"])


def test_sense_la_clau_a_neudet_defaults_falla_amb_on_buscar_ho(monkeypatch):
    _neudet()
    monkeypatch.setattr(CF, "energies_domini", lambda: None)
    with pytest.raises(DES.DesignError) as e:
        CF.defaults()
    assert "validacions.json" in str(e.value) and "GRAELLA_PAPER_MEV" in str(e.value)
