"""test_laboratori_ui.py — LABORATORI F1 · recorregut vertical (demanda → avaluació → diagnòstic mínim).

El pla és `docs/laboratori_espectrometria.md` (vistes d'Albert, 18-12). Font: `main` de neudet —
les demandes YAML de `disseny/experiments/esp3/exemple/` ( lector `esp3_ui.demanda`) i l'avaluació
`esp3_v2` sintètica (l'Avaluació i la Validació ja les fixa `test_esp3_ui_vistes.py`).

Què es fixa
-----------
- `demandes_llista()` llistа les `demanda_*.yaml` reals; `demanda(id)` llegix el YAML de neidet tal com és
  (dades + text cru) i valida estructuralment: un id trampós (`../`), una demanda que no hi ha o un YAML
  sense claus estructurals peten dient on buscar (MAI INVENTIS); la validació completa és de neidet.
- **Test bessó:** el tros pur de la pàgina (`ESP3-UI-BEGIN/END`) s'executa amb node sobre les dades reals:
  `e3Demanda` renderitza la demanda_c (N, precisió, famílies, cues) i `e3Diagnostic` renderitza la finestra
  limitant amb els números tal com els escriu neidet (G_min, Z2_ef, Z2_demanda, control hipòtesi b) i enllaça
  les definicions del propi JSON; una finestra que no hi és ho diu, mai s'inventa.
- L'endpoint `/api/esp3/demanda` existeix al servidor i el full en fa servir (`e3DemandaCarrega`).
Sense neidet amb l'exemple, els tests amb dades reals es salten.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import esp3_ui as E3  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
_ESP3 = Path(os.environ.get("NEUDET_ESP3_ROOT", Path.home() / "projects" / "neudet"))
_EXEMPLE = _ESP3 / E3.EXEMPLE_REL
real = pytest.mark.skipif(not _EXEMPLE.is_file(), reason="no hi ha neidet amb l'exemple esp3")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _faux_neudet(tmp_path: Path, fitxers: dict | None = None) -> Path:
    """Un arbre mínim de neidet amb les demandes que calgui (les claus: nom del fitxer, contingut)."""
    neu = tmp_path / "neidet"
    (neu / "src" / "neudet" / "disseny").mkdir(parents=True)
    dest = neu / E3.DEMANDES_REL
    dest.mkdir(parents=True, exist_ok=True)
    for nom, contingut in (fitxers or {}).items():
        (dest / nom).write_text(contingut, encoding="utf-8")
    return neu


# ── lector Python ──────────────────────────────────────────────────────────────────────────────


@real
def test_la_llista_de_demandes_es_la_de_neidet(monkeypatch):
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


def _js(expr: str, r: dict, tmp_path: Path = Path("/tmp")):
    a, b = INDEX.index("// ESP3-UI-BEGIN"), INDEX.index("// ESP3-UI-END")
    js = ("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
          "const fmtNum = x => { if(x === null || x === undefined || Number.isNaN(x)) return '—'; if(x === 0) return '0';"
          " const a = Math.abs(x); return (a < 1e-3 || a >= 1e4) ? x.toExponential(2) : String(Number(x.toPrecision(4))); };"
          "const kMd = t => '<pre>' + String(t) + '</pre>';"
          "const QA = () => [];"
          + INDEX[a:b].split("\n", 1)[1]
          + "const R = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));"
          "console.log(JSON.stringify(" + expr + "));")
    fit = tmp_path / "laboratori.json"
    fit.write_text(json.dumps(r), encoding="utf-8")
    p = subprocess.run(["node", "-e", js, str(fit)], capture_output=True, text=True)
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
    assert "src/neidet/esp3/demanda.py" in html                            # qui valida, no la UI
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
    assert f"{f['G_min']:.4g}" in html                                     # el G de la finestra, literal de neidet
    assert f"{f['Z2_ef']:.4g}" in html and f"{f['Z2_demanda']:.4g}" in html
    assert "G_dir vs G_rec" in html and "el veredicte és G_rec" in html
    assert f["limitant"]["cas"] in html                                    # el cas que limita, tal com ho escriu neidet
    assert "Per què limita" in html
    chb = [c for c in a["control_hipotesi_b"]["finestres"] if str(c["finestra"]) == str(i)]
    if chb:
        assert f"{chb[0]['G_rang']:.4g}" in html                           # el control hipòtesi b d'aquesta finestra
    defs = v["avaluacio"]["definicions"]
    assert any(k in html for k in defs)                                    # enllaça definicions del propi JSON
    # la finestra que no hi és: ho diu, mai s'inventa
    assert "No hi ha la finestra" in _js("e3Diagnostic(R, 99)", v)


# ── cablejat ───────────────────────────────────────────────────────────────────────────────────


def test_l_endpoint_de_demanda_existeix_i_el_full_el_fa_serve():
    servidor = (ROOT / "src" / "simui" / "server.py").read_text(encoding="utf-8")
    assert '"/api/esp3/demanda"' in servidor and '"/api/esp3/demandes"' in servidor
    assert "e3DemandaCarrega" in INDEX and 'id="e-sel-demanda"' in INDEX
    a, b = INDEX.index("// ESP3-UI-BEGIN"), INDEX.index("// ESP3-UI-END")
    bloc = INDEX[a:b]
    for fn in ("e3Demanda", "e3Diagnostic", "e3EixYaml", "e3Cues"):
        assert f"function {fn}" in bloc