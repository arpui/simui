"""test_esp3_ui_vistes.py — ESP-3 · les quatre vistes sobre l'esquema `esp3_v1` (PROVISIONAL).

Font: la branca `agent/ESP3` de neudet (commit 0025acb1; worktree de sola lectura
`~/projects/wt/neudet_ESP3_ui`, amb `NEUDET_ROOT` apuntant-hi). Esquema definit a `src/neudet/esp3/export.py`;
exemple sintètic a `disseny/experiments/esp3/exemple/`; porta A a `resultats/porta_A/`.

Què es fixa
-----------
- `carrega_avaluacio()` llegix l'exemple real i valida l'estructura (l'exemple compleix l'esquema).
- Si `schema_versio` no és «esp3_v1» (o falta el fitxer, o falten claus), peta amb un missatge clar que diu
  on buscar (MAI INVENTIS); mai no reinterpretà un esquema altres versió.
- Citabilitat: `sintetic:true` o `meta` bruta/portant avis → avís ben visible; `null` → «no disponible» (mai 0).
- **Test bessó:** el tros pur de la pàgina (`ESP3-UI-BEGIN/END`) s'executa amb node sobre l'exemple sintètic
  real i cada vista hi renderitza: l'Avaluació porta els G de les finestres tal com els escriu neudet, la
  Comparació diu «Pendent» i la Validació la taula de la porta A (els 10 controls) amb la porta B «Pendent».
- L'endpoint `/api/esp3` existeix i el full l'usa (`e3Inicia`, `data-tab="esp3"`).
Sense el worktree de la branca ESP-3, els tests amb dades reals es salten.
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
_ESP3 = Path(os.environ.get("NEUDET_ESP3_ROOT", Path.home() / "projects" / "wt" / "neudet_ESP3_ui"))
_EXEMPLE = _ESP3 / E3.EXEMPLE_REL
real = pytest.mark.skipif(not _EXEMPLE.is_file(), reason="no hi ha el worktree de la branca ESP-3 (neudet_ESP3_ui)")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _faux_neudet(tmp_path: Path, payload=None, amb_fitxer: bool = True) -> Path:
    """Un arbre mínim de neudet (el que demana `DES.neudet_root()`) amb l'exemple `esp3_v1` que calgui."""
    neu = tmp_path / "neudet"
    (neu / "src" / "neudet" / "disseny").mkdir(parents=True)
    if amb_fitxer:
        dest = neu / E3.EXEMPLE_REL
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(payload if payload is not None else
                                   json.loads(_EXEMPLE.read_text(encoding="utf-8"))), encoding="utf-8")
    return neu


def test_l_exemple_sintetic_compleix_l_esquema(monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_ESP3))
    p = E3.carrega_avaluacio()
    assert p["schema_versio"] == "esp3_v1" and p["provisional"] is True and p["sintetic"] is True
    a = p["avaluacio"]
    assert a["estat"] and a["finestres"] and "cobertura_que_falta" in a
    for f in a["finestres"]:                       # la condició de `export.valida_esquema`, verificada aquí mateix
        assert (f["G_min"] is not None) == ("limitant" in f) or f.get("motiu") is not None


def test_si_el_schema_no_es_esp3_v1_peta_dient_on_buscar(tmp_path, monkeypatch):
    p = json.loads(_EXEMPLE.read_text(encoding="utf-8")) if _EXEMPLE.is_file() else {"schema_versio": "esp3_v0"}
    p["schema_versio"] = "esp3_v0"
    monkeypatch.setenv("NEUDET_ROOT", str(_faux_neudet(tmp_path, p)))
    with pytest.raises(E3.Esp3Error) as e:
        E3.carrega_avaluacio()
    miss = str(e.value)
    assert "esp3_v0" in miss and "esp3_v1" in miss and "PROVISIONAL" in miss
    assert "export.py" in miss and E3.EXP_REL.rstrip("/") in miss


def test_sense_fitxer_peta_dient_on_buscar(tmp_path, monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_faux_neudet(tmp_path, amb_fitxer=False)))
    with pytest.raises(E3.Esp3Error) as e:
        E3.carrega_avaluacio()
    miss = str(e.value)
    assert E3.EXEMPLE_REL in miss and "branca ESP-3" in miss and "neudet_ESP3_ui" in miss


@real
def test_un_payload_incomplet_peta_dient_què_falta(tmp_path, monkeypatch):
    p = json.loads(_EXEMPLE.read_text(encoding="utf-8"))
    del p["avaluacio"]
    monkeypatch.setenv("NEUDET_ROOT", str(_faux_neudet(tmp_path, p)))
    with pytest.raises(E3.Esp3Error) as e:
        E3.carrega_avaluacio()
    assert "avaluacio" in str(e.value)


@real
def test_la_citabilitat_compte_el_sintetic_i_la_meta_bruta(monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_ESP3))
    p = E3.carrega_avaluacio()
    meta = E3.meta_de(_ESP3 / E3.EXEMPLE_REL)
    cit, avis = E3.citable(p, meta)
    assert cit is False and any("SINTÈTIC" in a for a in avis)
    cit2, avis2 = E3.citable({"sintetic": False}, None)
    assert cit2 is False and any("meta" in a for a in avis2)
    bruta = {"git": {"neudet": {"commit": "abc", "dirty": True}}}
    cit3, avis3 = E3.citable({"sintetic": False}, bruta)
    assert cit3 is False and any("bruta" in a for a in avis3)


def _js(expr: str, r: dict, tmp_path: Path = Path("/tmp")):
    a, b = INDEX.index("// ESP3-UI-BEGIN"), INDEX.index("// ESP3-UI-END")
    js = ("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
          "const fmtNum = x => { if(x === null || x === undefined || Number.isNaN(x)) return '—'; if(x === 0) return '0';"
          " const a = Math.abs(x); return (a < 1e-3 || a >= 1e4) ? x.toExponential(2) : String(Number(x.toPrecision(4))); };"
          "const kMd = t => '<pre>' + String(t) + '</pre>';"
          + INDEX[a:b].split("\n", 1)[1]
          + "const R = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));"
          "console.log(JSON.stringify(" + expr + "));")
    fit = tmp_path / "esp3_v1.json"                                  # el payload és gran: va per fitxer, no per argv
    fit.write_text(json.dumps(r), encoding="utf-8")
    p = subprocess.run(["node", "-e", js, str(fit)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-800:]
    return json.loads(p.stdout)


@real
@node
@real
@node
def test_besso_les_quatre_vistes_renderitzen_sobre_l_exemple_sintetic():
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
    html = _js("e3Avaluacio(R)", v)
    assert "Grau global" in html and "G per finestra" in html
    assert a["estat"] in html                                    # l'estat tal com el escriu neudet
    for f in a["finestres"]:                                     # cada G_min de cada finestra, a 4 xifres
        assert f["G_min"] is None or f"{f['G_min']:.4g}" in html.replace(",", "")
    assert "no_calculat" in html and "R per canal" in html      # el que no exporta, ho diu; mai s'inventa
    # un null (p. ex. una N necessària inassolible) es mostra «no disponible», mai 0 ni «—» sec
    import copy
    vn = copy.deepcopy(v)
    vn["avaluacio"]["avaluacio"]["finestres"][0]["N_necessaria"] = None
    assert "no disponible" in _js("e3Avaluacio(R)", vn)
    comp = _js("e3Comparacio()", v)
    assert "Pendent" in comp and "G_min, G_10, G_mitjà" in comp
    val = _js("e3Validacio(R)", v)
    controls = v["porta_a"]["dades"]["controls"]
    assert len(controls) == 10
    for c in controls:
        assert c["id"] in val
    assert "SINTÈTIC" in val and "Porta B" in val and "Pendent" in val
    avis = _js("e3Avis(R)", v)
    assert "DADES SINTÈTQUES" in avis and "cap xifra és citable" in avis.lower()


@real
def test_el_text_del_metode_es_llegeix_i_no_es_copia(monkeypatch):
    monkeypatch.setenv("NEUDET_ROOT", str(_ESP3))
    m = E3.metode()
    assert m["rel"] == E3.METODE_REL + E3.METODE_FITXER
    src = " ".join((ROOT / "src" / "simui" / f).read_text(encoding="utf-8")
                   for f in ("esp3_ui.py", "api.py", "server.py"))
    assert "Graella d'avaluació" not in src and "Z²_ef = δ₀²" not in src   # cap paràgraf del mètode copiat


def test_l_endpoint_i_el_full_estan_cabladats():
    srv = (ROOT / "src" / "simui" / "server.py").read_text(encoding="utf-8")
    api_ = (ROOT / "src" / "simui" / "api.py").read_text(encoding="utf-8")
    assert '"/api/esp3"' in srv and "api.esp3" in srv
    assert "def esp3(" in api_
    assert 'data-tab="esp3"' in INDEX and "e3Inicia()" in INDEX and "pg-esp3" in INDEX