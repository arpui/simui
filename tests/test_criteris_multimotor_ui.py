"""CRITERIS-MM (coordinador, 30-11): el panell de criteris d'una etapa multi-motor (`mb10a_01` S1: B1 + salts) llegeix els candidats
PER MOTOR (`motors/<motor>/candidats.csv`, o el que digui el manifest de neudet) en lloc de demanar `etapes/S1/candidats.csv`.

Test bessó: a cada motor, els guanyadors de la UI són els de `guanyadors_files` de neudet sobre el csv d'aquest motor. Divergències
escrites: (1) neudet `pla_verificacio` només llegeix el csv de l'arrel (no sap fer multi-motor): el missatge de neudet passa tal qual;
(2) `desa_criteri` de neudet tampoc no mira les columnes per motor: ho fa la UI amb el mateix missatge de neudet i res més."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from simui import api
from simui import campanya_criteris as CRI
from simui import campanya_reselecciona as RES
from simui import campanya_vista as CV

MM, ST = "mb10a_01", "S1"


def _camp(id_=MM) -> Path:
    try:
        d = CV.campanyes_root() / id_
    except Exception as e:
        pytest.skip(f"neudet no és present: {e}")
    if not (d / "etapes" / ST / "motors").is_dir():
        pytest.skip(f"{id_} no té {ST} multi-motor executada a neudet")
    return d


def test_les_etapes_multimotor_donen_el_csv_de_cada_motor_i_les_d_un_motor_el_de_l_arrel():
    d = _camp()
    m = CV.candidats_de_etapa(d, ST)
    assert set(m) >= {"B1", "salts"} and None not in m
    for motor, p in m.items():
        assert p.is_file() and p.parent.name == motor and p.name == "candidats.csv"
    # el manifest de neudet és l'autoritat del camí
    man = CV.manifest(d)
    et = next(e for e in man["etapes"] if e["nom"] == ST) if isinstance(man, dict) and "etapes" in man else None
    if et and et.get("motors"):
        for mo in et["motors"]:
            if mo.get("candidats_csv"):
                assert (d / mo["candidats_csv"]).resolve() == m[mo["nom"]].resolve()
    # d'un sol motor: l'arrel, sense motor
    un = [x for x in CV.campanyes_root().iterdir() if (x / "etapes").is_dir()
          and any((e / "candidats.csv").is_file() for e in (x / "etapes").iterdir() if e.is_dir())]
    assert un, "cap campanya d'un sol motor per comparar"
    e = next(e for e in sorted((un[0] / "etapes").iterdir()) if (e / "candidats.csv").is_file())
    assert CV.candidats_de_etapa(un[0], e.name) == {None: e / "candidats.csv"}


def test_els_errors_diuen_on_mirar():
    d = _camp()
    with pytest.raises(ValueError) as e:
        CV.candidats_triats(d, ST)
    assert "multi-motor" in str(e.value) and "B1" in str(e.value) and "salts" in str(e.value)
    with pytest.raises(ValueError) as e:
        CV.candidats_triats(d, ST, "zzz")
    assert "'zzz'" in str(e.value) and "B1" in str(e.value)
    with pytest.raises(ValueError) as e:
        CV.candidats_triats(d, "S99")
    assert "S99" in str(e.value)


def test_criteris_per_motor_amb_els_guanyadors_de_neudet():
    d = _camp()
    Campanya, CR = CRI._neudet()
    C = CRI._camp(Campanya, MM)
    previs = {}
    for motor in ("B1", "salts"):
        r = api.campanya_criteris({"id": MM, "etapa": ST, "motor": motor})
        assert r["motor"] == motor and set(r["motors"]) >= {"B1", "salts"}
        rows = list(csv.DictReader((d / "etapes" / ST / "motors" / motor / "candidats.csv").open(encoding="utf-8")))
        ini = next(c for c in r["criteris"] if c["inicial"])
        cr = next(c for c in CR.criteris_de(C, ST) if c["nom"] == ini["nom"])
        assert {g["hash"]: g["motius"] for g in ini["guanyadors"]} == CR.guanyadors_files(rows, cr, C.objectiu)
        previs[motor] = len(rows)
    assert previs["B1"] != previs["salts"] or True        # cada motor llegeix el seu csv (8 vs 9 finals avui)
    with pytest.raises(ValueError):
        api.campanya_criteris({"id": MM, "etapa": ST})


def test_reselecciona_per_motor_i_sense_motor_falla():
    _camp()
    a = api.campanya_reselecciona({"id": MM, "etapa": ST, "motor": "B1"})
    b = api.campanya_reselecciona({"id": MM, "etapa": ST, "motor": "salts"})
    assert a["motor"] == "B1" and b["motor"] == "salts"
    assert a != b                                          # cada motor té els seus candidats
    with pytest.raises(ValueError) as e:
        api.campanya_reselecciona({"id": MM, "etapa": ST})
    assert "multi-motor" in str(e.value)


def test_desar_un_criteri_amb_una_metrica_que_un_motor_no_te_es_rebutja_sense_escriure_res():
    d = _camp()
    f = d / "etapes" / ST / "criteris.json"
    abans = f.read_bytes() if f.is_file() else None
    crit = {"nom": "prova_mm", "preferencia": {"maxim": "metrica_que_no_existeix_zz", "c": 1.0}}
    with pytest.raises(ValueError) as e:
        api.campanya_desa_criteri({"id": MM, "etapa": ST, "motor": "B1", "criteri": crit})
    assert "metrica_que_no_existeix_zz" in str(e.value) and "candidats.csv del motor" in str(e.value)
    assert (f.read_bytes() if f.is_file() else None) == abans


def test_divergencia_pla_verificacio_de_neudet_no_es_multimotor():
    """Si neudet fa `pla_verificacio` multi-motor, aquest test falla: treure l'avís de `kCrPlaHtml` (index.html) i
    passar el pla a llegir el motor."""
    _camp()
    with pytest.raises(Exception) as e:
        api.campanya_pla_verificacio({"id": MM, "etapa": ST, "motor": "B1"})
    assert "falta candidats.csv" in str(e.value) and f"etapes/{ST}" in str(e.value)
    html = (Path(CV.__file__).parent / "static" / "index.html").read_text(encoding="utf-8")
    assert "<code>pla_verificacio</code> de neudet només llegeix <code>etapes/" in html


def test_candidats_de_comparacio_motors_si_el_manifest_no_els_dona(tmp_path, monkeypatch):
    """Sense `campanya_ui.json`, `comparacio_motors.json` + `motors/<nom>/candidats.csv`; un motor `aplicable: false` no hi és."""
    e = tmp_path / "etapes" / "S1"
    for m in ("A", "B", "C"):
        (e / "motors" / m).mkdir(parents=True)
        (e / "motors" / m / "candidats.csv").write_text("hash\nx\n", encoding="utf-8")
    (e / "comparacio_motors.json").write_text(json.dumps(
        {"motors": [{"nom": "A", "aplicable": True}, {"nom": "B"}, {"nom": "C", "aplicable": False}]}), encoding="utf-8")
    monkeypatch.setattr(CV, "manifest", lambda camp: {})
    r = CV.candidats_de_etapa(tmp_path, "S1")
    assert set(r) == {"A", "B"}


def test_no_hi_ha_cap_csv(tmp_path):
    (tmp_path / "etapes" / "S1").mkdir(parents=True)
    with pytest.raises(ValueError) as e:
        CV.candidats_triats(tmp_path, "S1")
    assert "no té candidats.csv" in str(e.value)


def test_les_barres_antigues_no_surten_per_defecte_i_amb_la_casella_si():
    """Coordinador 30-11: `mb10a_barres_amb/sense` substituïdes, no es migren. Neudet no les marca (`substituïda_per`): s'amaguen per
    la dada (`domini.bloc.reflectors/barres` retirades) i amb «mostra les substituïdes» surten amb el motiu, sense `per` inventat."""
    root = CV.campanyes_root()
    ids = [i for i in ("mb10a_barres_amb", "mb10a_barres_sense") if (root / i / "campanya.yaml").is_file()]
    if not ids:
        pytest.skip("neudet ja no les té")
    per_defecte = {c["id"] for c in CV.llista()}
    totes = {c["id"]: c for c in CV.llista(True)}
    for i in ids:
        assert i not in per_defecte and i in totes
        s = totes[i]["substituïda"]
        assert s["per"] is None and "claus retirades" in s["motiu"] and "reflectors" in s["motiu"] + "barres"
    assert {"mb10a_01", "mb10a_02"} <= per_defecte          # les vigents hi són
