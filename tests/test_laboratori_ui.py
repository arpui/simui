"""test_laboratori_ui.py — LABORATORI F1 · recorregut vertical (demanda → avaluació → diagnòstic mínim).

El pla és `docs/laboratori_espectrometria.md` (vistes d'Albert, 18-12). Font: `main` de neudet —
les demandes YAML de `disseny/experiments/esp3/exemple/` ( lector `esp3_ui.demanda`) i l'avaluació
`esp3_v2` sintètica (l'Avaluació i la Validació ja les fixa `test_esp3_ui_vistes.py`).

Què es fixa
-----------
- `demandes_llista()` llistа les `demanda_*.yaml` reals; `demanda(id)` llegix el YAML de neudet tal com és
  (dades + text cru) i valida estructuralment: un id trampós (`../`), una demanda que no hi ha o un YAML
  sense claus estructurals peten dient on buscar (MAI INVENTIS); la validació completa és de neudet.
- **Test bessó:** el tros pur de la pàgina (`ESP3-UI-BEGIN/END`) s'executa amb node sobre les dades reals:
  `e3Demanda` renderitza la demanda_c (N, precisió, famílies, cues) i `e3Diagnostic` renderitza la finestra
  limitant amb els números tal com els escriu neudet (G_min, Z2_ef, Z2_demanda, control hipòtesi b) i enllaça
  les definicions del propi JSON; una finestra que no hi és ho diu, mai s'inventa.
- L'endpoint `/api/esp3/demanda` existeix al servidor i el full en fa servir (`e3DemandaCarrega`).
Sense neudet amb l'exemple, els tests amb dades reals es salten.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import esp3_ui as E3  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
_ESP3 = Path(os.environ.get("NEUDET_ESP3_ROOT", Path.home() / "projects" / "neudet"))
_EXEMPLE = _ESP3 / E3.EXEMPLE_REL
real = pytest.mark.skipif(not _EXEMPLE.is_file(), reason="no hi ha neudet amb l'exemple esp3")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _faux_neudet(tmp_path: Path, fitxers: dict | None = None) -> Path:
    """Un arbre mínim de neudet amb les demandes que calgui (les claus: nom del fitxer, contingut)."""
    neu = tmp_path / "neudet"
    (neu / "src" / "neudet" / "disseny").mkdir(parents=True)
    dest = neu / E3.DEMANDES_REL
    dest.mkdir(parents=True, exist_ok=True)
    for nom, contingut in (fitxers or {}).items():
        (dest / nom).write_text(contingut, encoding="utf-8")
    return neu


# ── lector Python ──────────────────────────────────────────────────────────────────────────────


@real
def test_la_llista_de_demandes_es_la_de_neudet(monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_ESP3))
    assert E3.demandes_llista() == ["demanda_a", "demanda_b", "demanda_c", "demanda_d"]


@real
def test_la_demanda_c_es_lleg_tal_com_es(monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_ESP3))
    d = E3.demanda("demanda_c")
    assert d["rel"] == E3.DEMANDES_REL + "demanda_c.yaml" and d["id"] == "demanda_c"
    t = d["dades"]
    # «1.0e6» arribà com a string: el YAML 1.1 de PyYAML només resol l'exposent amb signe explícit.
    assert t["id"] == "demanda_c" and t["N"] == "1.0e6" and t["finestres"][0] == 1.0e-4
    assert t["precisio"] == {"tipus": "relativa", "valor": 0.10} and t["confianca_sigma"] == 2
    assert "fora_de_rang" in t and "forma_dins" in t          # les cues i les famílies, tal com són
    assert t["fora_de_rang"]["superior"]["E_extrem"] == 10.0
    assert "demanda_c" in d["text"] and d["text"].startswith("#")   # el text cru, amb els comentaris


def test_un_id_trampós_peta(tmp_path, monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_faux_neudet(tmp_path)))
    with pytest.raises(E3.Esp3Error) as e:
        E3.demanda("../secreto")
    assert "no vàlid" in str(e.value)


def test_una_demanda_què_no_hi_ha_peta_dient_quins_hi_ha(tmp_path, monkeypatch):
    neu = _faux_neudet(tmp_path, {"demanda_a.yaml": "id: demanda_a\n"})
    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    with pytest.raises(E3.Esp3Error) as e:
        E3.demanda("demanda_z")
    miss = str(e.value)
    assert "demanda_z" in miss and "demanda_a" in miss   # diu quines hi ha de veritat


def test_un_yaml_sense_claus_estructurals_peta_dient_on_validar(tmp_path, monkeypatch):
    neu = _faux_neudet(tmp_path, {"demanda_x.yaml": "id: demanda_x\nN: 1.0e6\n"})
    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    with pytest.raises(E3.Esp3Error) as e:
        E3.demanda("demanda_x")
    miss = str(e.value)
    assert "demanda.py" in miss                              # diu qui valida de veritat
    for clau in ("rang", "finestres", "precisio"):
        assert clau in miss


# ── test bessó (node sobre dades reals) ────────────────────────────────────────────────────────


def _js(expr: str, r: dict, tmp_path: Path | None = None):
    tmp_path = tmp_path or Path(tempfile.mkdtemp())        # un directori per crida: a /tmp, dos tests alhora es trepitjaven el fitxer
    a, b = INDEX.index("// ESP3-UI-BEGIN"), INDEX.index("// ESP3-UI-END")
    js = ("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
          "const fmtNum = x => { if(x === null || x === undefined || Number.isNaN(x)) return '—'; if(x === 0) return '0';"
          " const a = Math.abs(x); return (a < 1e-3 || a >= 1e4) ? x.toExponential(2) : String(Number(x.toPrecision(4))); };"
          "const kMd = t => '<pre>' + String(t) + '</pre>';"
          "const QA = () => [];"
          + INDEX[a:b].split("\n", 1)[1]
          + "const R = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));"
          "console.log(JSON.stringify(" + expr + "));")
    fit = tmp_path / "laboratori.json"
    fit.write_text(json.dumps(r), encoding="utf-8")
    # El programa també: el tros pur de la pàgina (ara amb el banc C-FAST dins) no cab a l'argv d'un `node -e`.
    pgs = tmp_path / "laboratori.js"
    pgs.write_text(js, encoding="utf-8")
    p = subprocess.run(["node", str(pgs), str(fit)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-800:]
    return json.loads(p.stdout)


@real
@node
def test_besso_la_vista_demanda_sobre_la_demanda_c_real():
    monkey_neu = os.environ.get("NEUDET_ROOT")
    os.environ["NEUDET_ROOT"] = str(_ESP3)
    try:
        d = E3.demanda("demanda_c")
    finally:
        if monkey_neu is None:
            os.environ.pop("NEUDET_ROOT", None)
        else:
            os.environ["NEUDET_ROOT"] = monkey_neu
    html = _js("e3Demanda(R)", d)
    assert "demanda_c" in html and "Forma dins del rang" in html
    assert "plana_letargia" in html and "potencia" in html                 # les famílies, tal com són
    assert "1.00e+6" in html                                               # N = 1e6 (fmtNum)
    assert "E_extrem" in html and "fissio" in html                         # les cues declarades
    assert "no s'extrapola res" in html
    assert "src/neudet/esp3/demanda.py" in html                            # qui valida, no la UI
    assert d["text"][:20] in html.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"') or "YAML cru" in html


@real
@node
def test_besso_el_diagnstic_minim_sobre_l_exemple_sintetic_real():
    monkey_neu = os.environ.get("NEUDET_ROOT")
    os.environ["NEUDET_ROOT"] = str(_ESP3)
    try:
        from simui import api
        v = api.esp3()
    finally:
        if monkey_neu is None:
            os.environ.pop("NEUDET_ROOT", None)
        else:
            os.environ["NEUDET_ROOT"] = monkey_neu
    a = v["avaluacio"]["avaluacio"]
    i = a["finestra_limitant"]
    html = _js(f"e3Diagnostic(R, {json.dumps(i)})", v)
    f = a["finestres"][i]
    assert f"{f['G_min']:.4g}" in html                                     # el G de la finestra, literal de neudet
    assert f"{f['Z2_ef']:.4g}" in html and f"{f['Z2_demanda']:.4g}" in html
    assert "G_dir vs G_rec" in html and "el veredicte és G_rec" in html
    assert f["limitant"]["cas"] in html                                    # el cas que limita, tal com ho escriu neudet
    assert "Per què limita" in html
    chb = [c for c in a["control_hipotesi_b"]["finestres"] if str(c["finestra"]) == str(i)]
    if chb:
        assert f"{chb[0]['G_rang']:.4g}" in html                           # el control hipòtesi b d'aquesta finestra
    defs = v["avaluacio"]["definicions"]
    assert any(k in html for k in defs)                                    # enllaça definicions del propi JSON
    # la finestra que no hi és: ho diu, mai s'inventa
    assert "No hi ha la finestra" in _js("e3Diagnostic(R, 99)", v)


# ── LABORATORI F2: Recerca ─────────────────────────────────────────────────────────────────────


@real
def test_el_lector_de_recerca_llegeix_el_estat_real(monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_ESP3))
    r = E3.recerca()
    assert r["dir_rel"] == E3.EXP_REL
    assert len(r["revisio"]["text"]) > 1000 and r["proposta_f2"]["text"]          # els textos, reals
    p = r["portes"]["dades"]
    assert p["versio"] == "portes_F2_v1" and p["estat"].startswith("CONGELADES")  # portes, literals
    assert "rànquing" in p["G8_sense_rànquing"]                                    # el deshabilitament, literal
    for v in E3.RESIDUS_VARIANTS:
        val = r["residus"][v]["validacio"]["dades"]
        prop = val["proporcions"]
        assert prop["estat_proporcions"] == "no_coherent"                          # veredicte literal de neudet
        assert prop["proporcio_incertesa"] == "escenari_extrem"
        for nom, d in val["demandes"].items():
            assert isinstance(d["veredicte_global"], str) and d["veredicte_global"]
            for k in ("G_fiable", "G_fiable_q", "G_fiable_prop"):
                assert isinstance(d["veredictes"][k]["veredicte"], str)
        s = r["residus"][v]["signats"]["dades"]
        for k in ("a", "c", "a2", "c2"):
            assert isinstance(s[k], float) and isinstance(s[k + "_ic95"], list) and len(s[k + "_ic95"]) == 2
        assert "exploratori" in r["residus"][v]["confusio"]["dades"]["estat"]      # l'estat, literal
        assert isinstance(r["residus"][v]["validacio"]["avis"], list)              # provenance per xifra


def test_la_recerca_no_peta_si_falten_fitxers(tmp_path, monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_faux_neudet(tmp_path)))
    r = E3.recerca()                       # els errors viatgen dins `error`, no propagats
    for x in (r["revisio"], r["proposta_f2"], r["portes"], r["residus"]["base"]["validacio"]):
        assert "error" in x and E3.EXP_REL.split("/")[1] in x["error"]
        assert "NEUDET_ROOT" in x["error"] or "neudet" in x["error"]   # diu on buscar


@real
@node
def test_besso_la_recerca_sobre_els_fitxers_reals():
    monkey_neu = os.environ.get("NEUDET_ROOT")
    os.environ["NEUDET_ROOT"] = str(_ESP3)
    try:
        r = E3.recerca()
    finally:
        if monkey_neu is None:
            os.environ.pop("NEUDET_ROOT", None)
        else:
            os.environ["NEUDET_ROOT"] = monkey_neu
    html = _js("e3Recerca(R)", r)
    assert "no_coherent" in html and "escenari_extrem" in html                    # literals, no reinterpretats
    g = r["portes"]["dades"]["G8_sense_rànquing"]
    assert g in html                                                               # el deshabilitament, sencer
    assert "portes_F2_v1" in html and "CONGELADES" in html
    assert "REVISIO.md" in html and "PROPOSTA_F2.md" in html                       # els textos hi són
    s = r["residus"]["base"]["signats"]["dades"]
    # els coeficients surten formats pel propi fmtNum de la pàgina (exponencial per sota de 1e-3)
    fa, fc2 = _js("[fmtNum(R.residus.base.signats.dades.a), fmtNum(R.residus.base.signats.dades.c2)]", r)
    assert fa in html and fc2 in html and isinstance(s["a"], float) and isinstance(s["c2"], float)
    val = r["residus"]["base"]["validacio"]
    for nom, d in val["dades"]["demandes"].items():
        assert nom in html and d["veredicte_global"] in html
    conf = r["residus"]["base"]["confusio"]
    assert conf["dades"]["estat"] in html and conf["dades"]["per_geometria"][0]["cas"] in html
    commit = ((val["dades"].get("meta") or {}).get("git") or {}).get("neudet", {}).get("commit")
    if commit:
        assert commit in html                                                       # provenance per xifra


# ── LABORATORI prova L3/L4: exemple 64550e ─────────────────────────────────────────────────────


@real
def test_el_lector_de_laboratori_llegeix_l_exemple_real(monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_ESP3))
    r = E3.laboratori()
    p = r["dades"]
    assert r["rel"] == E3.LABORATORI_REL and isinstance(r["avis"], list)
    assert p["schema_versio"] == E3.SCHEMA_LAB and p["provisional"] is True   # l'esquema, tal com el declara
    assert p["geometria"] == "64550e" and p["demanda"] == "DC1b"
    assert len(p["canals"]) == 16 and all({"index_tub", "tipus"} <= set(c) for c in p["canals"])
    for nom in E3.LAB_MOTORS:
        m = p["motors"][nom]
        assert len(m["E_MeV"]) == 24 and len(m["R"]) == 16 and all(len(f) == 24 for f in m["R"])
        assert len(m["sigma_MC"]) == 16 and all(len(f) == 24 for f in m["sigma_MC"])
        assert len(m["vores_MeV"]) == 101 and len(m["R_interpolada"]) == 16 and all(len(f) == 100 for f in m["R_interpolada"])
        assert m["passos"] and all(set(E3.LAB_PAS_CLAUS) <= set(pas) for pas in m["passos"])
    # el signe impossible de l'exemple porta nulls (mai no s'esmena ni es converteix en 0)
    impos = [c for m in p["motors"].values() for pas in m["passos"] for c in pas["canvis"] if c["estat"] == "impossible"]
    assert impos and all(c["phi"] is None and c["comptes"] is None and c["Z2_rec"] is None for c in impos)


def test_un_esquema_altre_peta_dient_què_diu_el_fitxer(tmp_path, monkeypatch):
    neu = _faux_neudet(tmp_path)
    dest = neu / E3.LABORATORI_REL
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps({"schema_versio": "esp3_v3", "canals": [], "motors": {}, "meta": {}}), encoding="utf-8")
    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    with pytest.raises(E3.Esp3Error) as e:
        E3.laboratori()
    miss = str(e.value)
    assert "esp3_v3" in miss and E3.SCHEMA_LAB in miss          # diu què hi ha i què llegia, no reinterpreta


def test_un_motor_incomplet_peta_diant_què_falta(tmp_path, monkeypatch):
    neu = _faux_neudet(tmp_path)
    dest = neu / E3.LABORATORI_REL
    dest.parent.mkdir(parents=True, exist_ok=True)
    g4 = {k: [] for k in E3.LAB_MOTOR_CLAUS}                     # G4 complet (buit), perquè B1g sigui qui faltri
    dest.write_text(json.dumps({"schema_versio": E3.SCHEMA_LAB,
                                "canals": [{"index_tub": 0, "tipus": "lnd_252399"}],
                                "motors": {"G4": g4}, "meta": {}}), encoding="utf-8")
    monkeypatch.setenv("NEUDET_ROOT", str(neu))
    with pytest.raises(E3.Esp3Error) as e:
        E3.laboratori()
    assert "B1g" in str(e.value)                                 # diu quin motor falta, on buscar


@real
@node
def test_besso_l_exemple_l3_l4():
    monkey_neu = os.environ.get("NEUDET_ROOT")
    os.environ["NEUDET_ROOT"] = str(_ESP3)
    try:
        r = E3.laboratori()
    finally:
        if monkey_neu is None:
            os.environ.pop("NEUDET_ROOT", None)
        else:
            os.environ["NEUDET_ROOT"] = monkey_neu
    html = _js("e3Lab(R)", r)
    p = r["dades"]
    assert p["schema_versio"] in html and "64550e" in html and "DC1b" in html     # l'esquema, literal
    assert "continua sent el contracte vigent" in html                            # no es rebaixa el contracte
    assert "lnd_252399" in html and "lnd_252285" in html                          # canals, tal com són
    fa, fz = _js("[fmtNum(R.dades.motors.G4.R[0][0]), fmtNum(R.dades.motors.G4.Z2_demanda)]", r)
    assert fa in html and fz in html                                              # la primera R i el Z2_demanda
    for pas in p["motors"]["G4"]["passos"]:
        assert pas["cas"] in html
    assert "intensitat" in html and "impossible" in html                          # nuisance i l'estat literal
    assert "no disponible" in html                                                # els nulls del signe impossible
    assert "perfilat" in html                                                     # Z2_rec: descriptiu, mai mesura
    commit = ((p.get("meta") or {}).get("git") or {}).get("neudet", {}).get("commit")
    if commit:
        assert commit in html                                                     # provenance del meta incrustat


# ── cablejat ───────────────────────────────────────────────────────────────────────────────────


def test_l_endpoint_de_demanda_existeix_i_el_full_el_fa_serve():
    servidor = (ROOT / "src" / "simui" / "server.py").read_text(encoding="utf-8")
    assert '"/api/esp3/demanda"' in servidor and '"/api/esp3/demandes"' in servidor
    assert '"/api/esp3/recerca"' in servidor and '"/api/esp3/laboratori"' in servidor
    assert "e3DemandaCarrega" in INDEX and 'id="e-sel-demanda"' in INDEX
    assert 'data-sub="recerca"' in INDEX and 'id="e-recerca"' in INDEX
    assert 'data-sub="lab"' in INDEX and 'id="e-laboratori"' in INDEX
    a, b = INDEX.index("// ESP3-UI-BEGIN"), INDEX.index("// ESP3-UI-END")
    bloc = INDEX[a:b]
    for fn in ("e3Demanda", "e3Diagnostic", "e3EixYaml", "e3Cues", "e3Recerca", "e3RecCarrega",
               "e3Lab", "e3LabCarrega", "e3LabMotor", "e3LabPas"):
        assert f"function {fn}" in bloc