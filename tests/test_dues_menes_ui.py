"""test_dues_menes_ui.py — v7, fase S0 (coordinador, per encàrrec d'Albert, 28-12): les dues menes de campanya.

Les set proves de regressió del §5 de `docs/site/handoff/2026-12-28_simui_v7.md` (neudet). Cap canvi de codi: fixen el que
SimUI fa avui perquè la v7 (`demandes`, `variables`) i les fases següents no ho trenquin. Han de passar amb neudet v6 i v7.

Divergència escrita (prova 6): el document demana que una campanya v7 sense resultats «digui pendent». Avui la paraula
«pendent» només surt a les fitxes pas a pas (`passos/`). Sense fitxes (`fin_caixa_04` avui), l'altra pantalla diu de cada
etapa «encara no ha corregut» (`index.html`, `kEtapa`) i no ensenya les demandes (és la fase S2).
"""
from __future__ import annotations

import copy
import json
import re
import shutil
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import api  # noqa: E402
from simui import campanya_check as CC  # noqa: E402
from simui import campanya_criteris as CRI  # noqa: E402
from simui import campanya_desa as CD  # noqa: E402
from simui import campanya_form as CF  # noqa: E402
from simui import campanya_reselecciona as R  # noqa: E402
from simui import campanya_vista as CV  # noqa: E402
from simui import passos_campanya as PC  # noqa: E402
from simphy.mcgen import design as D  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")

try:
    _REAL = D.neudet_root()
except D.DesignError:
    _REAL = None
_CAMPS = None if _REAL is None else _REAL / "disseny" / "campanyes"
pytestmark = pytest.mark.skipif(_CAMPS is None, reason="no hi ha neudet (NEUDET_ROOT)")

#: els blocs que només porta una campanya del marc (v6: els cinc primers; v7: també els dos darrers).
BLOCS_MARC = ("detector", "q", "fonts_S", "lector", "decisio", "demandes", "variables")
#: prova 1: les MBG que avui no es poden tornar a escriure (els falta `domini.mon.transport`). No ha de créixer.
NO_REESCRIUEN = {"mbg_P01_B05", "mbg_P01_B10", "mbg_P01_B20"}


def _cal(id_: str) -> Path:
    d = _CAMPS / id_
    if not (d / "campanya.yaml").is_file():
        pytest.skip(f"neudet no té disseny/campanyes/{id_}")
    return d


def _arbre(d: Path) -> dict:
    return {str(p.relative_to(d)): (p.read_bytes() if p.is_file() else None) for p in sorted(d.rglob("*"))}


def _informe(id_: str) -> dict:
    return {"campanya": id_, "fitxa": 1, "draft": True, "etapes": {"S1": {"valids": 3, "invalids": 0, "motius": {}}},
            "elements": [], "atura": False}


@pytest.fixture
def cert_ok(monkeypatch):
    monkeypatch.setattr(CC, "certifica_proposta", lambda text, id_: _informe(id_))


def _v7(carpeta: Path, id_: str, estat: str) -> Path:
    """Una campanya v7 de prova: el yaml i el PLA de `fin_caixa_03` amb `demandes`, sense cap resultat. Val també amb
    neudet v6. Sense PLA.md, `campanya_vista` no llista les etapes per córrer."""
    text = (_cal("fin_caixa_03") / "campanya.yaml").read_text(encoding="utf-8")
    text, n_id = re.subn(r"(?m)^id:.*$", f"id: {id_}", text)
    text, n_estat = re.subn(r"(?m)^estat:.*$", f"estat: {estat}", text)
    assert (n_id, n_estat) == (1, 1)
    d = carpeta / id_
    d.mkdir(parents=True)
    (d / "campanya.yaml").write_text(text + "\ndemandes:\n- {nom: A, que: prova}\n", encoding="utf-8")
    shutil.copy(_cal("fin_caixa_03") / "PLA.md", d / "PLA.md")
    return d


# ── 1. totes les MBG obren com a comptador ───────────────────────────────────

def test_1_totes_les_mbg_obren_amb_marc_fals():
    ids = sorted(p.parent.name for p in _CAMPS.glob("mbg_*/campanya.yaml"))
    if not ids:
        pytest.skip("neudet no té campanyes mbg_*")
    marc, fallen = [], {}
    for i in ids:
        r = api.campanya_carrega(i)
        if r["marc"] is not False:
            marc.append(i)
        try:
            CF.to_yaml(r["form"])
        except CF.FormError as exc:
            fallen[i] = str(exc)
    assert marc == []
    assert set(fallen) == NO_REESCRIUEN & set(ids), fallen
    assert all("domini.mon.transport" in m for m in fallen.values()), fallen


# ── 2. «+ Nova» no porta res del marc ────────────────────────────────────────

def test_2_una_mbg_nova_no_porta_blocs_del_marc():
    form = copy.deepcopy(api.campanya_defaults())
    form.pop("_conversio", None)
    form.update(id="mbg_prova_nova", estat="proposta", creada="2026-12-28")
    cfg = yaml.safe_load(CF.to_yaml(form))
    assert [k for k in BLOCS_MARC if k in form or k in cfg] == []
    assert CC.te_marc(form) is False
    nova = INDEX[INDEX.index("function nzNova"):]
    nova = nova[:nova.index("\n}")]
    assert [k for k in BLOCS_MARC if re.search(rf"\.{k}\b", nova)] == []


# ── 3. copiar una MBG no toca l'original ─────────────────────────────────────

def test_3_copiar_i_desar_una_mbg_deixa_l_original_identic(tmp_path, cert_ok):
    orig = _cal("mbg_P04_ampla")
    root = tmp_path / "campanyes"
    copia = root / orig.name
    copia.mkdir(parents=True)
    for nom in ("campanya.yaml", "comprova.json"):
        if (orig / nom).is_file():
            shutil.copy(orig / nom, copia / nom)
    abans, abans_real = _arbre(copia), (orig / "campanya.yaml").read_bytes()
    form = CF.de_fitxer(copia / "campanya.yaml", marca=True)
    CD.desa_com_a_nova(form, "zz_copia", orig.name, root=root)
    assert _arbre(copia) == abans
    assert (orig / "campanya.yaml").read_bytes() == abans_real
    nou = yaml.safe_load((root / "zz_copia" / "campanya.yaml").read_text(encoding="utf-8"))
    assert [k for k in BLOCS_MARC if k in nou] == []


# ── 4. una campanya del marc no es desa ──────────────────────────────────────

@pytest.mark.parametrize("versio", ["v6", "v7"])
def test_4_desar_una_campanya_del_marc_es_rebutja(tmp_path, cert_ok, versio):
    root = tmp_path / "campanyes"
    if versio == "v6":
        orig = _cal("fin_caixa_03")
        text, n = re.subn(r"(?m)^estat:.*$", "estat: proposta", (orig / "campanya.yaml").read_text(encoding="utf-8"))
        assert n == 1                                   # modificable: així el que atura és la mena, no l'estat
        d = root / "fin_caixa_03"
        d.mkdir(parents=True)
        (d / "campanya.yaml").write_text(text, encoding="utf-8")
    elif (_CAMPS / "fin_caixa_04" / "campanya.yaml").is_file():
        text, n = re.subn(r"(?m)^estat:.*$", "estat: proposta",
                          (_CAMPS / "fin_caixa_04" / "campanya.yaml").read_text(encoding="utf-8"))
        assert n == 1
        d = root / "fin_caixa_04"
        d.mkdir(parents=True)
        (d / "campanya.yaml").write_text(text, encoding="utf-8")
    else:
        d = _v7(root, "zz_v7", "proposta")
    form = CF.de_fitxer(d / "campanya.yaml", marca=True)
    sense = {k: v for k, v in form.items() if k not in BLOCS_MARC}
    abans = _arbre(root)
    for f in (form, sense):
        with pytest.raises(CD.DesaError) as exc:
            CD.desa_proposta(f, root=root, obert=d.name)
        assert str(exc.value) == CD.NO_ES_DESA_MARC
        assert _arbre(root) == abans


# ── 5. fin_caixa_03: passos, vistes i visor ──────────────────────────────────

def test_5_fin_caixa_03_els_13_passos_les_16_vistes_i_el_visor():
    _cal("fin_caixa_03")
    p = PC.passos("fin_caixa_03")
    assert len(p["passos"]) == 13
    assert p["avisos"] == [] and p["avisos_meta"] == []
    vistes = {s["id"]: s["fitxa"]["vistes"] for s in p["passos"]}
    assert {s["id"]: s["avisos"] for s in p["passos"] if s["avisos"]} == {}
    assert [(i, v["avis"]) for i, vs in vistes.items() for v in vs if v.get("avis")] == []
    algorisme = [v["tipus"] for v in vistes["11_marc"]]
    assert len(algorisme) == 16
    assert (algorisme.count("taula"), algorisme.count("geometria")) == (12, 4)
    urls = [v.get("url") for vs in vistes.values() for v in vs if v["tipus"] == "visor"]
    assert urls == ["/lab/campanya/fin_caixa_03/visor"]
    codi, cos, tipus, _ = PC.visor("fin_caixa_03")
    assert codi == 200 and tipus.startswith("text/html") and cos


# ── 6. una v7 sense resultats s'obre i ho diu ────────────────────────────────

def _sense_resultats(id_: str) -> None:
    assert api.campanya_carrega(id_)["marc"] is True
    etapes = api.campanya_vista(id_)["etapes"]
    assert etapes and all(e["executada"] is False for e in etapes)
    assert "encara no ha corregut" in INDEX[INDEX.index("function kEtapa"):][:600]     # el que es llegeix avui


def test_6_una_v7_sense_resultats_s_obre(tmp_path, monkeypatch):
    root = tmp_path / "campanyes"
    _v7(root, "zz_v7", "en_curs")
    monkeypatch.setattr(CV, "campanyes_root", lambda: root)
    _sense_resultats("zz_v7")


def test_6_fin_caixa_04_s_obre():
    d = _cal("fin_caixa_04")
    if (d / "passos" / "index.json").is_file():
        # l'estat de cada pas és el que diu neudet (amb els resultats definitius, a8df0907, ja no en queda cap de
        # pendent; el «pendent» el fixa la prova sintètica de sota)
        index = json.loads((d / "passos" / "index.json").read_text(encoding="utf-8"))
        assert [s["estat_text"] for s in PC.passos("fin_caixa_04")["passos"]] == \
            [PC.ESTAT_TEXT[p["estat"]] for p in sorted(index["passos"], key=lambda p: p["ordre"])]
    else:
        _sense_resultats("fin_caixa_04")


def test_6_amb_fitxes_pendents_diu_pendent(tmp_path, monkeypatch):
    passos = tmp_path / "zz_v7" / "passos"
    passos.mkdir(parents=True)
    pas = {"id": "01", "ordre": 1, "titol": "Demanda A", "estat": "pendent", "pregunta": "?", "fitxer": "01.json"}
    (passos / "index.json").write_text(json.dumps({"schema": PC.SCHEMA_INDEX, "campanya": "zz_v7", "passos": [pas]}))
    (passos / "01.json").write_text(json.dumps({"schema": PC.SCHEMA_PAS, "estat": "pendent"}))
    monkeypatch.setattr(PC, "_arrel", lambda: tmp_path)
    p = PC.passos("zz_v7")
    assert [s["estat_text"] for s in p["passos"]] == ["pendent"]
    assert "Encara no s\\'ha fet." in INDEX


# ── 7. Pareto, reselecció i pla de Geant4 d'una MBG executada ────────────────

def test_7_mbg_p04_ampla_pareto_reseleccio_i_pla_de_geant4():
    _cal("mbg_P04_ampla")
    v = api.campanya_vista("mbg_P04_ampla")
    assert [(e["metrica"], e["sentit"]) for e in v["pareto"]["eixos"]] == [("eps_av_5", "max"), ("F_5", "min")]
    assert v["metriques"] == ["eps_av_5", "F_5", "eps5_eps1"]

    r = R.reselecciona("mbg_P04_ampla", "S1_g4")
    assert (r["n_finals"], r["n_valids"], r["n_fora_restriccions"], r["n_cribratge"]) == (1, 1, 0, 0)
    assert r["guanyadors"] == []
    (punt,) = r["punts"]
    assert (punt["nom"], punt["hash"], punt["rang"], punt["robusta"]) == ("2x9p5P4g90_2x7P4_4x17", "c60e479b413d", 0, True)
    assert punt["eps_av_5"] == pytest.approx(0.0968911, rel=1e-6)
    assert punt["F_5"] == pytest.approx(1.21649, rel=1e-5)

    pla = CRI.pla("mbg_P04_ampla", "S1_g4")
    par = pla["parametres"]
    assert (par["n"], par["hits"], par["aleatoris"], par["llavor"]) == (400000, "detect", 30, 0)
    assert [c["hash"] for c in pla["nous"]] == ["c60e479b413d"] and pla["verificats_ja"] == []
    assert (pla["cost"]["candidats"], pla["cost"]["cel_les"]) == (1, 24)


def test_7_mbg_d01_diagonals_quatre_punts_al_pareto():
    _cal("mbg_D01_diagonals")
    r = R.reselecciona("mbg_D01_diagonals", "S1_g4")
    assert (r["n_finals"], r["n_valids"], r["n_fora_restriccions"], r["n_cribratge"]) == (4, 4, 0, 0)
    assert [(p["hash"], p["rang"], p["robusta"]) for p in r["punts"]] == [
        ("7f966850bfe7", 0, False), ("f7a0488b05eb", 0, True), ("7d7ddc5880d7", 0, False), ("26597e8ea265", 0, True)]
    assert [p["eps_av_5"] for p in r["punts"]] == pytest.approx([0.106565, 0.125761, 0.136433, 0.141437], rel=1e-5)
    assert [p["F_5"] for p in r["punts"]] == pytest.approx([1.0389, 1.04255, 1.07332, 1.08851], rel=1e-5)

    pla = CRI.pla("mbg_D01_diagonals", "S1_g4")
    assert sorted(c["hash"] for c in pla["nous"]) == ["26597e8ea265", "7d7ddc5880d7", "7f966850bfe7", "f7a0488b05eb"]
    assert pla["verificats_ja"] == [] and (pla["cost"]["candidats"], pla["cost"]["cel_les"]) == (4, 96)
