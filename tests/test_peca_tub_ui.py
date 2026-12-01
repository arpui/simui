"""test_peca_tub_ui.py — PECA-TUB (coordinador amb Albert, 1-12): una PEÇA del catàleg de peces com a `tipus` d'anells i punts.

Contracte (neudet, worktree PECA-TUB; encara no és a main: el format pot canviar fins que es fusioni): catàleg `peces.json` →
`neudet.disseny.cataleg_peces.PECES`; a la tongada `tipus: tPE1`, `gir` (0 | 90 | llista), `espai_parella_cm` (valor o {de,a}) per a una
peça amb parella; mai `parella: true`; només amb `anells` i `punts`; `gir` sense peça és ⛔.
Test bessó: el catàleg del desplegable és el de neudet, les referències `fitxer:línia` són les reals i una tongada vàlida passa sense errors.
Sense `cataleg_peces.py` (ni a NEUDET_ROOT ni al worktree PECA-TUB) els tests amb catàleg es salten; la degradació es prova amb el neudet de main.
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
INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
_MAIN = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
_WT = Path.home() / "projects" / "wt" / "neudet_PECA-TUB"
_PY = os.environ.get("NEUDET_PYTHON", sys.executable)
_CAT = "src/neudet/disseny/cataleg_peces.py"


def _te(root: Path) -> bool:
    return (root / _CAT).is_file()


_AMB = next((r for r in (_MAIN, _WT) if _te(r)), None)
cat = pytest.mark.skipif(_AMB is None, reason="cap neudet amb cataleg_peces.py (ni main ni el worktree PECA-TUB)")
sense_cat = pytest.mark.skipif(_te(_MAIN) or not (_MAIN / "src" / "neudet").is_dir(), reason="main ja té el catàleg de peces o no hi ha neudet")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")


def _py(codi: str, root: Path):
    """Executa `codi` (ha d'imprimir JSON) amb el neudet de `root`: simui es llegeix amb NEUDET_ROOT en importar-se."""
    env = {**os.environ, "NEUDET_ROOT": str(root), "PYTHONPATH": f"{ROOT / 'src'}:{root / 'src'}"}
    p = subprocess.run([_PY, "-c", codi], capture_output=True, text=True, env=env)
    assert p.returncode == 0, p.stderr[-800:]
    return json.loads(p.stdout.strip().splitlines()[-1])


_ERRORS = r'''
import json
from simui import campanya_form as F
def T(**k):
    t = {"nom": "a", "tipus": k.pop("tipus", "tPE1"), "posicions": {"font": k.pop("font", "anells"), "anells": [dict(r=5, n=4, **k)]}}
    return F._errors_tongades([t], "x")
out = {"ok": T(), "ok90": T(gir=90, espai_parella_cm=[0, 2.56]), "ok_llista": T(gir=[0, 90], espai_parella_cm={"de": 0, "a": 5}),
       "gir45": T(gir=45), "parella": T(parella=True, buit_parella_cm=1), "z": T(z=1), "espai_neg": T(espai_parella_cm=-1),
       "tub_gir": F._errors_tongades([{"nom": "a", "tipus": "lnd_252399", "gir": 90, "posicions": {"font": "anells", "anells": [dict(r=5, n=4)]}}], "x"),
       "elem_gir_tub": T(tipus="lnd_252399", gir=90),
       "malla": F._errors_tongades([{"nom": "a", "tipus": "tPE2", "posicions": {"font": "malla", "forma": "quadrada", "x": [0], "y": [0]}}], "x"),
       "punt": F._errors_tongades([{"nom": "a", "tipus": "tPE2", "posicions": {"font": "punts", "punts": [dict(x=0, y=0, gir=90)]}}], "x")}
print(json.dumps(out))
'''


@cat
def test_besso_el_cataleg_del_desplegable_es_el_de_neudet():
    r = _py("""
import json
from simui import campanya_form as F
from neudet.disseny.cataleg_peces import PECES
s = F.schema()["peca_tub"]
print(json.dumps({"s": s, "p": {k: v.tipus_tub for k, v in PECES.items()}, "pa": {k: bool(v.parella) for k, v in PECES.items()}}))
""", _AMB)
    s = r["s"]
    assert s["disponible"] is True and [x["nom"] for x in s["llista"]] == list(r["p"]) and s["girs"] == [0, 90]
    assert {x["nom"]: x["tipus_tub"] for x in s["llista"]} == r["p"] and {x["nom"]: x["parella"] for x in s["llista"]} == r["pa"]
    assert s["fitxer"] == "cataleg_peces.py" and s["ruta"].endswith("peces.json")


@cat
def test_una_tongada_valida_no_porta_errors_i_cada_error_diu_on_buscar_ho():
    r = _py(_ERRORS, _AMB)
    assert r["ok"] == [] and r["ok90"] == [] and r["ok_llista"] == []
    assert any("x.0.posicions.anells.0.gir" in e and "generadors.py" in e for e in r["gir45"])
    assert any("parella" in e and "generadors.py" in e for e in r["parella"])
    assert any(".z" in e for e in r["z"]) and any("espai_parella_cm" in e for e in r["espai_neg"])
    assert any("gir" in e and "peça" in e for e in r["tub_gir"]) and any("anells" in e and "punts" in e for e in r["malla"])
    assert r["punt"] == []
    assert r["elem_gir_tub"] == []          # coordinador 1-12: el gir sense peça d'un anell/punt és avís de la UI (cPecaCamps), no error; a la tongada sí (tub_gir)


@cat
def test_les_referencies_a_neudet_son_les_reals():
    r = _py("""
import json
from simui import campanya_form as F
G = F.GENERADORS_PY
lin = [F._troba(G, F.PECA_GIR_PISTA, F.PECA_GIR_TOKEN), F._troba(G, F.PECA_GIR_SENSE_PISTA, "però cap tipus és una peça"),
       F._troba(G, F.PECA_FONT_PISTA, "les peces només es col·loquen amb `anells` i `punts`"), F._troba(G, F.PECA_ESPAI_PISTA, "def _espais_peces"),
       F._troba(G, F.PECA_PARELLA_PISTA, "`parella: true` amb una peça")]
print(json.dumps({"lin": lin, "dev": [F.PECA_GIR_PISTA, F.PECA_GIR_SENSE_PISTA, F.PECA_FONT_PISTA, F.PECA_ESPAI_PISTA, F.PECA_PARELLA_PISTA]}))
""", _AMB)
    assert all(isinstance(n, int) and n > 0 for n in r["lin"])
    assert all(abs(a - b) < 400 for a, b in zip(r["lin"], r["dev"]))             # si neudet mou el codi, _troba el segueix; un salt gran és un altre codi


@sense_cat
def test_sense_cataleg_la_ui_ho_diu_i_no_inventa_cap_peca():
    r = _py("""
import json
from simui import campanya_form as F
s = F.schema()["peca_tub"]
print(json.dumps({"s": s, "e": F._errors_tongades([{"nom": "a", "tipus": "tPE1", "posicions": {"font": "anells", "anells": [dict(r=5, n=4, gir=90)]}}], "x")}))
""", _MAIN)
    assert r["s"]["disponible"] is False and r["s"]["llista"] == [] and "cataleg_peces" in r["s"]["motiu"]
    assert r["e"]                                                                   # tPE1 no és ni tub ni peça: error, mai acceptat en silenci


def test_el_formulari_cablejat():
    for marca in ("cPecaCat()", "cPecaTxt", "cPecaCamps(qp, q)", "cPecaCamps(ap, a)", 'data-t="jval"', "espai_parella_cm", "'gir']",
                  "cPecesDe(ap, a).length ? '' : cParellaHtml", "parPeca ? ''"):
        assert marca in INDEX, marca
    api = (ROOT / "src" / "simui" / "campanya_form.py").read_text(encoding="utf-8")
    assert '"peca_tub": _schema_peca_tub()' in api and "_errors_peca_tub(t, rt)" in api


def _js(expr: str, cp: dict, extra: str = ""):
    opts = INDEX[INDEX.index("// PECATUB-OPTS-BEGIN"):INDEX.index("// PECATUB-OPTS-END")]
    camps = INDEX[INDEX.index("// PECATUB-CAMPS-BEGIN"):INDEX.index("// PECATUB-CAMPS-END")]
    js = ("const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
          "const cMarca = t => t.estat, cMidesTxt = () => '', cLab = (t, h) => `<label>${t}${h}</label>`;"
          "const cLlig = v => v !== null && typeof v === 'object' && !Array.isArray(v) && v.valors !== undefined;"
          "const cAtrVals = v => cLlig(v) ? [].concat(v.valors) : (Array.isArray(v) ? v : (v === undefined ? [] : [v]));"
          "const cInvList = inv => Array.isArray(inv) ? inv : [];"
          "const cGetS = (o, path) => path.split('.').reduce((x, k) => (x == null ? undefined : x[k]), o);"
          "const pcDeText = v => v === undefined ? '' : Array.isArray(v) ? v.join(', ') : typeof v === 'object' ? `${v.de}..${v.a}` : String(v);"
          "const CP = " + json.dumps(cp) + ";" + opts + camps + extra + "console.log(JSON.stringify(" + expr + "));")
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-800:]
    return json.loads(p.stdout)


_PECES = {"disponible": True, "fitxer": "cataleg_peces.py", "girs": [0, 90], "motiu": "", "llista": [
    {"nom": "tPE1", "tipus_tub": "lnd_252399", "parella": True, "espai_cm": [0.0, 2.56], "empremta_cm": [10, 7], "llarg_cm": 70},
    {"nom": "tPE2", "tipus_tub": "lnd_252285", "parella": False, "espai_cm": None, "empremta_cm": [10, 7], "llarg_cm": 70}]}


def _cp(**el):
    t = {"inventari": [{"tipus": "tPE1", "quantitat": 2}], "posicions": {"font": "anells", "anells": [dict(r=5, n=4, **el)]}}
    return {"schema": {"tipus_tub": [{"nom": "lnd_252399", "estat": "validat"}], "peca_tub": _PECES}, "f": {"etapes": {"S": {"tongades": [t]}}}}


@node
def test_el_desplegable_porta_tubs_i_peces_junts_i_diu_el_motiu_si_no_hi_ha_catàleg():
    h = _js("cTubOpts('tPE1')", _cp())
    assert h.index("lnd_252399") < h.index("tPE1") and 'value="tPE1" selected' in h and "peça amb parella" in h and "tPE2" in h
    cp = _cp(); cp["schema"]["peca_tub"] = {"disponible": False, "llista": [], "motiu": "cal el worktree PECA-TUB"}
    h = _js("cTubOpts('tPE1')", cp)
    assert "no és al catàleg" in h and "cal el worktree PECA-TUB" in h


@node
def test_gir_i_espai_parella_nomes_amb_peca():
    p = "etapes.S.tongades.0.posicions.anells.0"
    h = _js(f"cPecaCamps('{p}', CP.f.etapes.S.tongades[0].posicions.anells[0])", _cp(gir=[0, 90]))
    assert 'data-p="' + p + '.gir"' in h and 'value="0, 90"' in h and "espai_parella_cm" in h and "0, 2.56" in h
    cp = _cp(); cp["f"]["etapes"]["S"]["tongades"][0]["inventari"][0]["tipus"] = "tPE2"                  # peça sense parella: sense espai_parella_cm
    h = _js(f"cPecaCamps('{p}', CP.f.etapes.S.tongades[0].posicions.anells[0])", cp)
    assert ".gir" in h and "espai_parella_cm" not in h
    cp["f"]["etapes"]["S"]["tongades"][0]["inventari"][0]["tipus"] = "lnd_252399"                       # un tub: res (i un gir que hi sobra, avís)
    a = "CP.f.etapes.S.tongades[0].posicions.anells[0]"
    assert _js(f"cPecaCamps('{p}', {a})", cp) == ""
    cp["f"]["etapes"]["S"]["tongades"][0]["posicions"]["anells"][0]["gir"] = 90
    assert "gir sense cap peça" in _js(f"cPecaCamps('{p}', {a})", cp)
