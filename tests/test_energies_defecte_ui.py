"""Energies per defecte d'una campanya nova (coordinador, 1-12): són les de neudet, no una còpia de la UI.

Una campanya nova surt de `campanya_form.defaults()` (el `c04_draft` de neudet) i el botó «Les N per defecte» surt de
`energies_domini()['per_defecte']` (`validacions.json`, `domini.energies_MeV`). Quan neudet passi a les 24 E fins a 10 MeV, la UI les
segueix sense tocar res; aquest test fixa que les dues fonts no es contradiuen (si ho fan, la divergència és de neudet i es diu).
"""
from __future__ import annotations

import pytest

from simui import campanya_form as CF


def _defaults():
    try:
        return CF.defaults()
    except Exception as e:                                                    # neudet no és present
        pytest.skip(f"neudet no és present: {e}")


def test_una_campanya_nova_porta_les_energies_per_defecte_de_neudet():
    dom = CF.energies_domini()
    if dom is None:
        pytest.skip("neudet no publica domini.energies_MeV.per_defecte a validacions.json")
    assert [float(x) for x in _defaults()["domini"]["energies_MeV"]] == dom["per_defecte"], \
        "c04_draft i validacions.json (domini.energies_MeV.per_defecte) de neudet no coincideixen: és de neudet, no de la UI"


def test_les_energies_per_defecte_son_dins_del_domini_de_neudet():
    dom = CF.energies_domini()
    if dom is None or dom.get("max") is None or dom.get("min") is None:
        pytest.skip("neudet no publica el domini d'energies")
    assert all(dom["min"] <= e <= dom["max"] for e in dom["per_defecte"])
