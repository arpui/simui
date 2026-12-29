"""test_resultats_campanya_ui.py — «quan obro una campanya hi ha de ser tot» (encàrrec SIMUI-RESULTATS de neudet).

Què es fixa
-----------
- **El botó:** «Resultats» d'una campanya amb `<id>_resultats` obre la taula de totes les geometries; la llista no la repeteix.
  Sense pas a pas, obrir la campanya ja hi porta (si no, la taula quedaria inabastable). Sense `<id>_resultats`, tot com abans.
- **Les columnes de text** (`tria_*`, `talls_*`) viatgen tal com les escriu neudet; la resta de columnes, número o res.
- **L'ordre per defecte** d'una taula amb `error_*` és l'error, no el rang Pareto.
"""
from __future__ import annotations

import csv
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import campanya_vista as CV  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
_NEU = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
_RES = _NEU / "disseny" / "campanyes" / "fin_caixa_04_resultats"
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _tros(inici: str, final: str) -> str:
    a = INDEX.index(inici)
    return INDEX[a:INDEX.index(final, a)]


def _node(js: str, tmp_path: Path):
    f = tmp_path / "r.js"
    f.write_text(js, encoding="utf-8")
    p = subprocess.run(["node", str(f)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-2000:]
    return json.loads(p.stdout)


def _obre(tmp_path: Path, ids, amb_passos, crida: str):
    """`nzCampanya` de la pàgina amb la llista `ids`: què acaba obrint."""
    js = (
        f"const KC = {{seq: 0, lista: {json.dumps([{'id': i} for i in ids])}}};"
        "const NZ = {}, NP = {}; let NZ_SEQ = 0; const obert = [];"
        f"const npTe = async id => {json.dumps(amb_passos)}.includes(id);"
        "const nzPassos = id => obert.push('passos:' + id), kCarrega = id => obert.push('taula:' + id), nzVeu = () => {};"
        + _tros("const nzBase = ", "function npBarra()")
        + _tros("async function nzCampanya(", "// «+ Nova»")
        + f"(async () => {{ await {crida}; console.log(JSON.stringify([obert, NP.amb])); }})();"
    )
    return _node(js, tmp_path)


@node
def test_resultats_obre_la_taula_de_geometries(tmp_path):
    ids = ["fin", "fin_resultats", "mbg"]
    assert _obre(tmp_path, ids, ["fin"], "nzCampanya('fin')") == [["passos:fin"], "fin"]
    assert _obre(tmp_path, ids, ["fin"], "nzCampanya('fin', true)") == [["taula:fin_resultats"], "fin"]
    assert _obre(tmp_path, ids, [], "nzCampanya('fin')") == [["taula:fin_resultats"], None]
    assert _obre(tmp_path, ids, [], "nzCampanya('mbg', true)") == [["taula:mbg"], None]
    assert _obre(tmp_path, ["fin"], ["fin"], "nzCampanya('fin', true)") == [["taula:fin"], "fin"]


@node
def test_la_barra_diu_resultats_i_es_queda_a_la_taula(tmp_path):
    js = (
        "const KC = {lista: [{id: 'fin', estat_yaml: 'jutjada'}, {id: 'fin_resultats'}]}, NP = {amb: 'fin'};"
        "const NZ = {sel: {k: 'camp', id: 'fin_resultats'}}, els = {};"
        "const Q = s => els[s] = els[s] || {}, QA = () => [];"
        + _tros("const nzBase = ", "function npPinta()")
        + "npBarra(); console.log(JSON.stringify([els['#n-vista'].hidden, els['#n-vista [data-nv=\"def\"]'].textContent]));"
    )
    assert _node(js, tmp_path) == [False, "Resultats"]


@node
def test_una_taula_amb_error_surt_ordenada_per_error(tmp_path):
    js = ("const KC = {ordre: {}, v: {metriques: ['eps_mitja', 'error_3f']}};" + _tros("function kOrdre(", "function kTaula(")
          + "console.log(JSON.stringify([kOrdre({nom: 'a', columnes: ['error_3f']}), kOrdre({nom: 'b', columnes: ['eps_mitja']})]));")
    assert _node(js, tmp_path) == [{"k": "error_3f", "asc": True}, {"k": "pareto_rang", "asc": True}]


def test_les_columnes_de_tria_i_talls_viatgen_com_a_text():
    files, _ = CV._candidats("g", [{"nom": "a", "hash": "h", "tria_A": "no es distingeix de la millor",
                                    "talls_A_2f": "1,75", "talls_A_3f": "1 i 2,75", "error_A_3f": "0.945",
                                    "nota": "text"}], None)
    c = files[0]
    assert (c["tria_A"], c["talls_A_2f"], c["talls_A_3f"]) == ("no es distingeix de la millor", "1,75", "1 i 2,75")
    assert c["error_A_3f"] == 0.945 and c["nota"] is None


@pytest.mark.skipif(not _RES.is_dir(), reason="neudet encara no té fin_caixa_04_resultats")
def test_fin_caixa_04_resultats_porta_el_text_de_neudet():
    etapa = next(e for e in CV.vista(_RES)["etapes"] if e["nom"] == "geometries")
    with (_RES / "etapes" / "geometries" / "candidats.csv").open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    text = [k for k in rows[0] if k.startswith(("tria_", "talls_"))]
    assert text
    per_hash = {c["hash"]: c for c in etapa["candidats"]}
    assert [[per_hash[r["hash"]][k] for k in text] for r in rows] == [[r[k] for k in text] for r in rows]
