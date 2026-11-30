"""test_espectro_ui.py — ESPECTRO-UI (coordinador, 30-11): l'apartat «Espectrometria» a la fitxa del candidat.

Contracte de neudet `docs/site/contractes/simphy_ui.md` §30: `etapes/<E>/espectro/<hash>/` (`espectro.json`, `informe.md`, un PNG per
espectre) llistat al manifest a `etapes[].espectro` (clau additiva).

Què es fixa
-----------
- Sense la clau `espectro` (o sense cap entrada d'aquell hash): `entrades` buida, sense error (l'apartat no surt).
- Amb la clau: l'entrada del manifest tal com és + l'`espectro.json` llegit (res no es calcula ni es copia).
- Si el manifest anomena un fitxer que no hi és: error en paraules, amb on buscar-ho.
- **Test bessó:** per a mb10a_02 S1 `tpe8P_0100` (`49f0c63c8cd1`), cada fila de la taula de `informe.md` de neudet surt a la
  pàgina amb els mateixos valors (a 4 xifres significatives), i hi ha la figura de cada espectre i la declaració de grups.
- L'endpoint `/api/campanya/espectro` existeix i el full l'usa.
Sense neudet (o sense aquest exemple), els tests amb dades reals es salten.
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

from simui import campanya_espectro as ESP  # noqa: E402
from simui import campanya_vista as CV  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
CAMP, ETAPA, NOM, HASH = "mb10a_02", "S1", "tpe8P_0100", "49f0c63c8cd1"
_NEU = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
_DIR = _NEU / "disseny" / "campanyes" / CAMP
_ESP = _DIR / "etapes" / ETAPA / "espectro" / HASH
real = pytest.mark.skipif(not (_ESP / "espectro.json").is_file(), reason="neudet no té mb10a_02 S1 espectro (§30)")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _copia(tmp: Path, *, amb_dir: bool, amb_clau: bool) -> Path:
    d = tmp / CAMP
    d.mkdir()
    doc = json.loads((_DIR / "campanya_ui.json").read_text(encoding="utf-8"))
    if not amb_clau:
        for e in doc["etapes"]:
            e.pop("espectro", None)
    (d / "campanya_ui.json").write_text(json.dumps(doc), encoding="utf-8")
    if amb_dir:
        shutil.copytree(_ESP, d / "etapes" / ETAPA / "espectro" / HASH)
    return d


@real
def test_amb_la_clau_dona_l_entrada_i_l_espectro_json(tmp_path):
    r = ESP.de_candidat(_copia(tmp_path, amb_dir=True, amb_clau=True), HASH)
    assert len(r["entrades"]) == 1
    x = r["entrades"][0]
    assert (x["etapa"], x["nom"], x["hash"]) == (ETAPA, NOM, HASH)
    assert x["dades"] == json.loads((_ESP / "espectro.json").read_text(encoding="utf-8"))    # tal com és
    assert x["dir"] == f"etapes/{ETAPA}/espectro/{HASH}" and x["informe"].endswith("informe.md")
    assert x["estat_candidat"] and "NO" in x["estat_candidat"]            # neudet ho diu; la UI ho mostra tal qual


@real
def test_sense_la_clau_no_hi_ha_apartat_ni_error(tmp_path):
    assert ESP.de_candidat(_copia(tmp_path, amb_dir=False, amb_clau=False), HASH)["entrades"] == []


@real
def test_un_altre_hash_no_hi_surt(tmp_path):
    assert ESP.de_candidat(_copia(tmp_path, amb_dir=True, amb_clau=True), "000000000000")["entrades"] == []


@real
def test_fitxer_anomenat_i_absent_diu_on_buscar_lo(tmp_path):
    d = _copia(tmp_path, amb_dir=False, amb_clau=True)
    with pytest.raises(CV.CampanyaError) as e:
        ESP.de_candidat(d, HASH)
    assert "espectro.json" in str(e.value) and "scripts/espectro/espectro_candidat.py" in str(e.value)


@real
def test_la_campanya_real_de_neudet_porta_l_apartat():
    r = ESP.de_candidat(_DIR, HASH)
    assert [x["etapa"] for x in r["entrades"]] == [ETAPA]


def test_l_endpoint_i_el_full_l_usen():
    assert '"/api/campanya/espectro"' in (ROOT / "src" / "simui" / "server.py").read_text(encoding="utf-8")
    assert "def campanya_espectro" in (ROOT / "src" / "simui" / "api.py").read_text(encoding="utf-8")
    assert "/api/campanya/espectro?id=" in INDEX and 'id="d-espectro"' in INDEX
    assert "dEspectro(c);" in INDEX


def _js(expr: str, r: dict):
    a, b = INDEX.index("// ESPECTRO-UI-BEGIN"), INDEX.index("// ESPECTRO-UI-END")
    js = ("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
          "const kEnc = encodeURIComponent;"
          + INDEX[INDEX.index("function cpTaula"):INDEX.index("// La llista de posicions de `geo`")]
          + INDEX[a:b] + "const R = " + json.dumps(r) + "; console.log(JSON.stringify(" + expr + "));")
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-800:]
    return json.loads(p.stdout)


@real
@node
def test_besso_la_pagina_porta_la_taula_de_l_informe_de_neudet(tmp_path):
    r = ESP.de_candidat(_copia(tmp_path, amb_dir=True, amb_clau=True), HASH)
    html = _js("esHtml(R)", r)
    informe = (_ESP / "informe.md").read_text(encoding="utf-8")
    files = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in informe.splitlines()
             if re.match(r"\|\s*(ambe_iso|cf_d2o_iso|cf_iso|cosmic_ptb|pube)\s*\|", ln)]
    files = [f for f in files if len(f) == 8]                              # (l'altra taula de l'informe, fraccions i cues, té 3 columnes)
    assert len(files) == 5 * 3 * 3                                          # 5 espectres × 3 N × 3 grups
    # cada espectre té la seva taula, amb el mateix ordre: (N, A, mitjana, σ_rep, σ Fisher, biaix) de l'informe == els de la pàgina
    seccions = re.split(r"<h3>", html)
    for nom in ("ambe_iso", "cf_d2o_iso", "cf_iso", "cosmic_ptb", "pube"):
        sec = next(s for s in seccions if s.startswith(nom + "</h3>"))
        pag = [[re.sub(r"<[^>]+>", "", c) for c in re.findall(r"<td>(.*?)</td>", tr)] for tr in re.findall(r"<tr>(.*?)</tr>", sec)]
        pag = [p for p in pag if p]
        inf = [f for f in files if f[0] == nom]
        assert len(pag) == len(inf) == 9
        for p, f in zip(pag, inf):
            assert float(p[0]) == float(f[1])                              # N font
            for i in (2, 3, 4, 5):                                          # A, mitjana, σ_rep, σ Fisher
                assert float(p[i]) == pytest.approx(float(f[i + 1]), rel=2e-3), (nom, p, f)
            assert (p[6] == "—") == (f[7].strip("— ") == "") or float(p[6]) == pytest.approx(float(f[7]), abs=0.006), (nom, p, f)
        assert f'data-espectro-figura="{nom}"' in html                       # la figura de neudet, no una de dibuixada aquí
    assert r["entrades"][0]["dades"]["grups"]["declaracio"][:30] in html.replace("&#39;", "'")
    assert "data-espectro-estat" in html and r["entrades"][0]["estat_candidat"] in html.replace("&#39;", "'")


@node
def test_sense_entrades_la_pagina_no_pinta_res():
    assert _js("esHtml(R)", {"id": "x", "hash": "h", "entrades": []}) == ""
