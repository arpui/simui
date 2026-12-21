"""test_esp3_campanya_ui.py — LAB-CREF: les campanyes REALS d'ESP-3 al Laboratori (només lectura).

Font: `NEUDET_ROOT/disseny/campanyes/<id>/`. La detecció és genèrica —una carpeta és una campanya si té
`demanda.yaml` + `agrupacions.json`— i cap id concret està codificat al lector. Els esquemes els escriuen:
`cref_agrupacions_v1` a `~/projects/neudet/src/neudet/esp3/cref_grups.py:86`, `resposta_tubs_v1` a
`~/projects/neudet/src/neudet/esp3/resposta.py:24` i `seleccio_v1` a
`~/projects/neudet/src/neudet/esp3/seleccio.py:251`. La campanya pilot real és
`disseny/campanyes/c_ref/` (demanda `c_ref_v1`; selecció a `resultats/seleccio/seleccio.json`).

Què es fixa
-----------
- `campanyes()` llista el que hi ha i no inventa res: una carpeta sense demanda no surt; una campanya
  sense selecció surt igual i ho diu (`te_seleccio: false`).
- `resposta()` només porta les exportacions `R_<nom>_<via>`: els directoris de prova (`resposta_prova/`)
  queden exclosos i es llisten amb el motiu — mai es barregen amb els resultats de producció.
- `comparacio()` porta l'`esp3_v2` sencer de cada candidat sota `doc` (les vistes de l'exemple i les d'una
  campanya són les mateixes funcions) i les peces que falten van a `falten` amb el camí exacte.
- Un id que no hi és peta amb un missatge que diu on buscar (MAI INVENTIS), no un payload a mitges.
- **Test bessó:** el tros pur de la pàgina (`ESP3-UI-BEGIN/END`) s'executa amb node sobre la payload real
  i la Comparació renderitza el veredicte de neudet tal com és —el finalista i el seu estat, `N_req`
  «inassolible» (mai 0 ni el límit numèric), la lectura primària K4 agafant les agrupacions `<geo>-K4`,
  el diagnòstic K3/K2 a part— i diu que el finalista no és un guanyador validat.
- La connexió existeix als dos costats: les rutes al servidors i el selector d'origen a la pàgina.

Sense neudet amb la campanya, els tests amb dades reals es salten.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import esp3_campanya as EC  # noqa: E402
from simui.esp3_ui import Esp3Error  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
_SERVER = (ROOT / "src" / "simui" / "server.py").read_text(encoding="utf-8")
_NEU = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
_CREF = _NEU / EC.CAMP_REL / "c_ref"
real = pytest.mark.skipif(not (_CREF / EC.DEMANDA_FITXER).is_file(),
                          reason="no hi ha neudet amb la campanya c_ref")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _faux_neudet(tmp_path: Path) -> Path:
    """Un arbre mínim de neudet per provar la detecció sense dependre del que hi hagi a la màquina."""
    neu = tmp_path / "neudet"
    (neu / "src" / "neudet" / "disseny").mkdir(parents=True)   # el que exigeix `simphy.mcgen.design.neudet_root`
    (neu / EC.CAMP_REL / "sense_res").mkdir(parents=True)      # no surt: li falta tot
    plena = neu / EC.CAMP_REL / "plena"
    plena.mkdir(parents=True)
    (plena / EC.DEMANDA_FITXER).write_text("id: fauta_v1\n", encoding="utf-8")
    (plena / EC.AGRUPACIONS_FITXER).write_text(json.dumps({"tubs": {}, "agrupacions": {}}), encoding="utf-8")
    return neu


def test_nomes_sortix_què_té_demanda_i_agrupacions(tmp_path, monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_faux_neudet(tmp_path)))
    assert [c["id"] for c in EC.campanyes()["campanyes"]] == ["plena"]


def test_una_campanya_sense_seleccio_surte_i_ho_diu(tmp_path, monkeypatch):
    """Una campanya aturada abans de la selecció §7.1 ha de ser consultable: surt i diu què li falta."""
    monkeypatch.setenv("NEUDET_ROOT", str(_faux_neudet(tmp_path)))
    c = EC.campanyes()["campanyes"][0]
    assert c["te_seleccio"] is False and c["seleccio_rel"] is None
    assert any(EC.SELECCIO_REL in m for m in c["motius"])


def test_un_id_que_no_hi_es_peta_i_diu_on_buscar(monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    with pytest.raises(Esp3Error) as exc:
        EC.comparacio("no_hi_es")
    msg = str(exc.value)
    assert EC.CAMP_REL in msg and "NEUDET_ROOT" in msg      # MAI INVENTIS: on buscar, no un payload buit


@pytest.mark.parametrize("dolent", ["../../etc", "a/b", "..", "", "."])
def test_un_id_fora_de_l_arrel_es_rebutja(monkeypatch, dolent):
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    with pytest.raises(Esp3Error):
        EC.comparacio(dolent)


@real
def test_la_campanya_real_es_llegeix_sencera(monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    c = EC.comparacio("c_ref")
    assert c["falten"] == [], f"la campanya real ha de llegir-se sencera, falta: {c['falten']}"
    assert c["demanda"]["id"] == "c_ref_v1"
    assert c["seleccio"]["schema"] == EC.SELECCIO_ESQUEMA
    assert c["agrupacions"]["schema"] == "cref_agrupacions_v1"
    for cand, rec in c["candidats"].items():
        assert rec["doc"]["schema_versio"] == "esp3_v2", cand   # el document sencer, no només «avaluacio»
        assert rec["ident"] and rec["rel"], cand
    dirs = [r["dir"] for r in c["resposta"]["respostes"]]
    assert dirs and all(d.startswith("R_") for d in dirs)
    assert any(e["dir"] == "resposta_prova" for e in c["resposta"]["excloses"])
    # el N de la demanda és el límit numèric intern de la campanya: no hi ha cap exposició demanada
    assert "N_app" not in c["demanda"]["dades"]


# ── Test bessó de la vista ────────────────────────────────────────────────────────────────────────────────
def _js(expr: str, r: dict, tmp_path: Path):
    """Executa el tros pur de la pàgina amb `E3_CREF` posat a la payload que arriba de l'endpoint."""
    a, b = INDEX.index("// ESP3-UI-BEGIN"), INDEX.index("// ESP3-UI-END")
    js = ("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
          "const fmtNum = x => { if(x === null || x === undefined || Number.isNaN(x)) return '—'; if(x === 0) return '0';"
          " const a = Math.abs(x); return (a < 1e-3 || a >= 1e4) ? x.toExponential(2) : String(Number(x.toPrecision(4))); };"
          "const kMd = t => '<pre>' + String(t) + '</pre>';"
          "const CSS = {escape: s => String(s)};"          # la resta (E3_ND, e3Taula, e3K…) les declara el propi bloc
          + INDEX[a:b].split("\n", 1)[1]
          + "const R = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));"
          "E3_CREF = R;"
          "console.log(JSON.stringify(" + expr + "));")
    fit = tmp_path / "campanya.json"
    fit.write_text(json.dumps(r), encoding="utf-8")
    # El programa també: el tros pur de la pàgina (ara amb el banc C-FAST dins) no cab a l'argv d'un `node -e`.
    pgs = tmp_path / "campanya.js"
    pgs.write_text(js, encoding="utf-8")
    p = subprocess.run(["node", str(pgs), str(fit)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-1200:]
    return json.loads(p.stdout)


@real
@node
def test_besso_la_comparacio_renderitza_el_veredicte_de_neudet(tmp_path, monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    from simui import api
    c = api.esp3_campanya("c_ref")
    fin = c["seleccio"]["finalista"]
    html = _js("e3CrefComparacio()", c, tmp_path)
    # el veredicte viatga literal, com el va escriure neudet
    assert fin["finalista"] in html and fin["estat"] in html
    assert "no és un guanyador validat" in html
    # cap candidat no compleix la demanda: «inassolible» es mostra com a tal i no es converteix en 0
    assert "inassolible" in html
    assert "tots_N_req_infinita" in html and "L'ordre que s'hi aplica és lexicogràfic" in html
    # la lectura primària la diu neudet («K4») i les agrupacions es cerquen com `<geo>-K<K>`: cap «KK4»
    assert "KK" not in html
    # el diagnòstic (K3, K2) va a part i no decideix el finalista
    for k in c["seleccio"]["diagnostic"]:
        assert f"Diagnòstic · {k}" in html
    assert "no decideix el finalista" in html


@real
@node
def test_besso_la_geometria_agafa_les_agrupacions_reals(tmp_path, monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    from simui import api
    c = api.esp3_campanya("c_ref")
    grups = c["agrupacions"]["agrupacions"]
    html = _js("e3CrefGeometria('4')", c, tmp_path)
    for geo, tubs in c["agrupacions"]["tubs"].items():
        assert len(grups[f"{geo}-K4"]["canals"]) >= 1, geo
        assert geo in html
    # els ids de tub porten les coordenades reals: es representen; la UI no reenruteix els canals
    assert re.search(r"x[-+]1[02]\.00_y[-+]1[02]\.00", html), "els ids reals dels tubs hi han d'aparèixer"


@real
@node
def test_besso_la_fitxa_de_resposta_diu_on_són_les_corbes(tmp_path, monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    from simui import api
    c = api.esp3_campanya("c_ref")
    html = _js("e3CrefResposta()", c, tmp_path)
    for r in c["resposta"]["respostes"]:
        assert r["dir"] in html and r["R"]["id_R"] in html
    assert "neudet.esp3.resposta" in html        # qui calcula la R, dit tal qual: la UI no en reconstrueix cap
    # la prova de banc no es cuela amb els resultats de producció: si surt, surt com a exclosa i amb motiu
    exclosa = "resposta_prova" in html
    assert exclosa and "és prova, no producció" in html


@real
def test_la_verificacio_es_llegeix_per_patró_i_exclou_les_proves(monkeypatch):
    """La verificació (G4) es busca per patró de fitxer, no per nom de candidat: les peces que hi són surten
    senceres i els directoris de prova es queden fora amb el motiu (MAI INVENTIS, com `resposta()`)."""
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    c = EC.comparacio("c_ref")
    V = c["verificacio"]
    assert V["falten"] == [], f"la verificació real ha de llegir-se sencera, falta: {V['falten']}"
    assert V["finestres"] and V["eficiencia"] and V["empalmades"] and V["canals"]
    assert len(V["esp3_v2_verif"]) == 1, "només l'esp3_v2 al costat d'un artefacte de verificació"
    for x in V["excloses"]:
        assert "verificació" in x["motiu"], x
    # els diagnòstics de la v1.1 són un reserval: es llisten els camins que hi ha, no se'n dedueix cap valor
    fam = {d["familia"]: d for d in V["diagnostics_v11"]}
    assert set(fam) == {"condicionament", "incertesa", "agrupacions", "perfil_de_capacitat"}
    for d in V["diagnostics_v11"]:
        assert all(not f.endswith(".meta.json") for f in d["fitsxers"]), d


@real
def test_una_campanya_sense_verificacio_diu_on_buscar(tmp_path, monkeypatch):
    neu = _faux_neudet(tmp_path)
    (neu / EC.CAMP_REL / "plena" / "resultats").mkdir()
    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    V = EC.verificacio("plena")
    assert V["finestres"] == [] and V["falten"], "sense artefactes, el motiu ha de dir què es buscava"
    assert EC.FINESTRES_FITXER in V["falten"][0] and "NEUDET_ROOT" in V["falten"][0]


@real
@node
def test_besso_la_verificacio_posa_el_canvi_per_finestra_al_costat(tmp_path, monkeypatch):
    """El resultat científic que demana Albert: el canvi de G_sostre per finestra, l'eficiència total i les
    proporcions per canal al mateix lloc, amb els números de neudet literals (cap recalculat aquí)."""
    monkeypatch.setenv("NEUDET_ROOT", str(_NEU))
    from simui import api
    c = api.esp3_campanya("c_ref")
    html = _js("e3CrefVerificacio()", c, tmp_path)
    doc = c["verificacio"]["finestres"][0]["doc"]
    # el canvi més gran viatga tal com l'ha escrit neudet (i no es converteix en una proporció nova)
    pitjor = min(doc["finestres"], key=lambda f: f["canvi_pct"])
    assert f"{pitjor['canvi_pct']:.4g}" in html, "el canvi de la finestra no ha arribat a la pàgina"
    assert "G<sub>sostre</sub>" in html and "G_verif / G_cerca" in html
    # els limitants de cada banda es mostren literals, amb la fletxa que els separa
    assert "→" in html and all(l in html for f in doc["finestres"]
                               for l in (f["cerca"]["limitant"], f["verificacio"]["limitant"]))
    # el que neudet no calcula es mostra com és: mai no es posa un 0 ni un «ok» al seu lloc
    assert "no_calculat" in html
    # eficiència total i proporcions per canal, al mateix document
    ef = c["verificacio"]["eficiencia"][0]["doc"]
    assert f"{ef['max_abs_z']:.4g}" in html and f"{ef['n_z']}" in html
    prop = c["verificacio"]["empalmades"][0]["doc"]["nodes"]
    node = next(iter(prop.values()))
    assert f"{node['proporcions']['chi2']:.4g}" in html
    assert f"{node['proporcions']['p']:.4g}" in html
    assert f"{node['proporcions']['pi_G4'][0]:.4g}" in html
    # el reserval v1.1 diu que encara no hi ha res, en lloc de deixar un forat silent
    assert "encara no n'hi ha cap" in html


def test_la_connexio_esta_als_dos_costats():
    assert "/api/esp3/campanyes" in _SERVER and "/api/esp3/campanya" in _SERVER
    assert 'id="e-sel-origen"' in INDEX and "e3CrefPinta" in INDEX


def test_l_origen_reutilitza_les_sub_pestanyes_existents():
    """Decisió amb Albert: un selector d'origen a la barra comuna, no una sub-pestanya paral·lela.
    Les sub-pestanyes són les mateixes per als dos orígens i cap etiqueta no queda lligada a l'exemple."""
    subs = re.findall(r'data-sub="([\w-]+)"', INDEX)
    assert len(subs) == len(set(subs)), "sub-pestanyes duplicades"
    assert "lab" in subs and "comparacio" in subs
    botons = dict(re.findall(r'<button data-sub="([\w-]+)">([^<]+)</button>', INDEX))
    assert botons["lab"] == "Resposta", "l'etiqueta de la fitxa de resposta no pot dir «exemple»: depèn de l'origen"
    # el títol de la targeta, en canvi, sí que diu l'origen (el posem les dues branques de `e3CrefPinta`)
    assert "Resposta · campanya ${C.id}" in INDEX and "Resposta · exemple 64550e" in INDEX


def test_el_lector_no_codifica_cap_campanya_concreta():
    """Genèric per a futures campanyes: cap id concret al lector (ni al codi, ni als comentaris)."""
    cos = (ROOT / "src" / "simui" / "esp3_campanya.py").read_text(encoding="utf-8")
    assert "c_ref" not in cos, "esp3_campanya.py codifica una campanya concreta: qualsevol amb demanda+agrupacions ha de valdre"