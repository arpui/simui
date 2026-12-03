"""Coordinador 3-12: (1) ids de campanya amb majúscules (mb10a_C03d); (2) la taula de resultats d'una etapa amb `motors/<m>/` declarats pel
manifest de neudet però sense `comparacio_motors.json` ni `dir` (C03d·S1·B1) porta els candidats, i cada fila obre la fitxa; (3) «Veure definició»
(només lectura) separat de «Proposta»."""
from __future__ import annotations

from pathlib import Path

import pytest

from simui import campanya_desa as DESA
from simui import campanya_vista as V
from simphy.mcgen import design as DES

INDEX = (Path(__file__).resolve().parents[1] / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")


def _camp(nom: str) -> Path:
    try:
        root = DES.neudet_root()
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    p = Path(root) / "disseny" / "campanyes" / nom
    if not (p / "campanya.yaml").is_file():
        pytest.skip(f"{p} no existeix")
    return p


@pytest.mark.parametrize("nom", ["mb10a_C03d", "mb10a_B01", "mb10a_C02"])
def test_ids_de_neudet_amb_majuscules_valen(nom):
    DESA.valida_id(nom)
    assert DESA.id_derivat(nom) != nom
    DESA.valida_id(DESA.id_derivat(nom))


@pytest.mark.parametrize("dolent", ["../x", "a/b", "a b", "_a", "a", "x" * 70, "a-b", ""])
def test_ids_dolents_segueixen_rebutjats(dolent):
    with pytest.raises(Exception):
        DESA.valida_id(dolent)


def test_id_antic_en_minuscules_segueix_valent():
    DESA.valida_id("c04_draft")
    assert DESA.id_derivat("c04_draft") == "c04b_draft"


def test_besso_c03d_taula_de_resultats_porta_els_candidats_del_motor_del_manifest():
    d = _camp("mb10a_C03d")
    if not (d / "etapes" / "S1" / "motors" / "B1" / "candidats.csv").is_file():
        pytest.skip("C03d no té etapes/S1/motors/B1")
    v = V.vista(d)
    e = next(x for x in v["etapes"] if x["nom"] == "S1")
    assert e["comparacio"] is None and e["candidats"] == []
    (m,) = e["motors"]
    assert m["nom"] == "S1 · B1" and len(m["candidats"]) == e["n_candidats"] > 0
    assert all(c["hash"] for c in m["candidats"])


def test_el_front_obre_la_variant_sense_comparacio_i_les_files_obren_la_fitxa():
    assert "${e.comparacio ? '' : ' open'}" in INDEX                                  # sense comparació, la taula del motor és oberta
    assert "const tr = e.target.closest('tr.kc, circle.kpt');" in INDEX and "nzObrirPestanya(KC.id, tr.dataset.h)" in INDEX
    assert 'class="kc" data-h=' in INDEX


def test_veure_definicio_es_un_boto_apart_de_proposta_i_nomes_lectura():
    ini = INDEX.index("function kAccions")
    cos = INDEX[ini:INDEX.index("\n}\n", ini)]
    assert 'data-k="tanteja"' in cos and 'data-k="congela"' in cos and "Veure definició" in cos
    i = INDEX.index("async function kCongela")
    assert ", true, null, id);" in INDEX[i:INDEX.index("\n}\n", i)]                  # cCarrega(..., ro=true)
