"""test_portes_ui.py — PORTES-NEUDET (coordinador 29-11): el que el `comprova.json` de neudet porta a més de `a_punt`.

Què es fixa
-----------
- **La UI no calcula res**: `_certificacio` passa `fum`, `coherencia_motors`, `diferencies_declarades`, `motors` i els
  `avisos_*` tal com vénen; absent ⇒ no hi són (mai un `{}` ni un «feta» inventats).
- **El mirall node** (marcadors `PORTES-DEF-BEGIN/END`) sobre els `comprova.json` REALS de mb10a_01 i mb10a_02:
  la prova de fum diu el que diu neudet («no feta»), la diferència declarada surt amb la seva decisió, i una
  diferència NO declarada es pinta en vermell (neudet atura).
- **A punt/falta** de mb10a_01/_02 es pinten com els escriu neudet (`kAPunt`), amb la frase de fum a `falta`.
Sense neudet (o sense aquestes claus a la seva campanya), els tests de dades reals es salten.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import campanya_form as CF  # noqa: E402
from simui import campanya_vista as V  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
NODE = pytest.mark.skipif(shutil.which("node") is None, reason="cal node per executar les funcions pures de la UI")


def _esc(t):      # el mateix que escD de la UI
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _real(camp):
    try:
        f = V.neudet_root() / "disseny" / "campanyes" / camp / "comprova.json"
    except (V.CampanyaError, CF.DES.DesignError) as e:
        pytest.skip(f"neudet no és present: {e}")
    if not f.is_file():
        pytest.skip(f"{camp}/comprova.json no és a neudet")
    doc = json.loads(f.read_text(encoding="utf-8"))
    if "coherencia_motors" not in doc:
        pytest.skip("aquest neudet encara no escriu coherencia_motors (E12CERT2 sense fusionar)")
    return f.parent, doc


def _js(expr, cert):
    escD = next(l for l in INDEX.splitlines() if l.startswith("const escD"))
    js = (INDEX.split("// PORTES-DEF-BEGIN")[1].split("\n", 1)[1].split("// PORTES-DEF-END")[0] + "\n" + escD +
          "\nconst C = " + json.dumps(cert) + ";\nconsole.log(JSON.stringify(" + expr + "));")
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)


def test_certificacio_passa_les_claus_noves_tal_com_venen(tmp_path):
    doc = {"atura": False, "fum": {"estat": "no feta", "text": "x", "data": None}, "motors": [{"motor": "m", "text": "t"}],
           "coherencia_motors": {"no_declarades": []}, "diferencies_declarades": ["d"], "avisos_forat": ["f"],
           "avisos_en_paraules": ["a"]}
    (tmp_path / "comprova.json").write_text(json.dumps(doc), encoding="utf-8")
    c = V._certificacio(tmp_path, "comprova.json")
    for k in ("fum", "motors", "coherencia_motors", "diferencies_declarades"):
        assert c[k] == doc[k]
    assert c["avisos_tema"] == {"avisos_forat": ["f"]}            # avisos_en_paraules ja té el seu lloc


def test_certificacio_sense_les_claus_no_s_inventa_res(tmp_path):
    (tmp_path / "comprova.json").write_text(json.dumps({"atura": False}), encoding="utf-8")
    c = V._certificacio(tmp_path, "comprova.json")
    assert not any(k in c for k in ("fum", "motors", "coherencia_motors", "diferencies_declarades"))
    assert c["avisos_tema"] == {}


def test_la_pantalla_crida_kPortes_a_la_campanya_i_al_panell_de_certificacio():
    assert "out.push(kPortes(v.certificacio));" in INDEX
    assert "return h + kPortes(c);" in INDEX


@NODE
@pytest.mark.parametrize("camp", ["mb10a_01", "mb10a_02"])
def test_kPortes_sobre_el_comprova_real(camp):
    d, doc = _real(camp)
    cert = V._certificacio(d, "comprova.json")
    h = _js("kPortes(C)", cert)
    # la prova de fum, tal com la diu neudet (30-11: feta i OK a mb10a_01/02; mai «feta» si neudet diu «no feta»)
    fum = doc["fum"]
    assert f'data-fum="{fum["estat"]}"' in h and fum["estat"] != "feta" and _esc(fum["text"]) in h
    assert ("panel ok\" data-fum" in h) == (fum["estat"] == "OK")
    # UNIF-XARXA: coherència per llista de cossos + cota quantitativa de l'aire + avisos literals
    assert doc["coherencia_motors"]["no_declarades"] == [] and "data-no-declarades" not in h
    assert "data-coherencia-cossos" in h
    for motor, llista in doc["coherencia_motors"]["vistes"].items():
        assert motor in h and _esc(f"({len(llista)} cossos)") in h
    assert "data-cota-aire" in h and _esc(doc["cota_aire"]["en_paraules"]) in h
    # avisos per motor i per tema, literals
    for m in doc.get("motors") or []:      # un sol motor (mb10a_02): neudet no escriu `motors`
        assert _esc(m["text"]) in h
    assert "data-avisos-tema" in h


@NODE
def test_kPortes_pinta_en_vermell_una_diferencia_no_declarada_i_calla_sense_bloc():
    cert = {"disponible": True, "coherencia_motors": {"no_declarades": [
        {"motor": "salts", "aspecte": "cos_0", "motor_veu": "absent", "referencia_veu": "PE"}],
        "vistes": {"geant4": [{"nom": "forat_quadrat", "material": "Air"}]}},
        "cota_aire": {"en_paraules": "aire lliure a la xarxa: P_xoc <= 0.04 %/cm"}}
    h = _js("kPortes(C)", cert)
    assert "data-no-declarades" in h and "salts · cos_0: absent (referència: PE)" in h
    assert "data-cota-aire" in h and "aire lliure a la xarxa" in h
    assert _js("[kPortes({disponible: true}), kPortes({disponible: false}), kPortes(null)]", {}) == ["", "", ""]


@NODE
@pytest.mark.parametrize("camp", ["mb10a_01", "mb10a_02"])
def test_a_punt_i_falta_de_mb10a_es_pinten_com_els_escriu_neudet(camp):
    d, doc = _real(camp)
    escD = next(l for l in INDEX.splitlines() if l.startswith("const escD"))
    js = (INDEX.split("// A-PUNT-DEF-BEGIN")[1].split("\n", 1)[1].split("// A-PUNT-DEF-END")[0] + "\n" + escD +
          "\nconst C = " + json.dumps(V._certificacio(d, "comprova.json")) + ";\nconsole.log(JSON.stringify(kAPunt(C)));")
    h = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    a = doc["a_punt"]
    assert ('data-a-punt="si"' in h) is (a["a_punt"] is True)
    for t in a["falta"]:
        assert _esc(t) in h
    for t in a["avisos"]:
        assert _esc(t.split(" (")[0]) in h


def test_la_proposta_tambe_mostra_a_punt_i_portes():
    """mb10a_01/_02 són «proposta»: s'obren al formulari, no a la vista; el bloc de neudet hi ha de ser igualment."""
    assert "cCarrega(r.form, kAPunt(r.certificacio) + kPortes(r.certificacio)" in INDEX


def test_api_carrega_porta_la_certificacio_tal_com_es(tmp_path, monkeypatch):
    from simui import api
    d = tmp_path / "x"
    d.mkdir()
    (d / "campanya.yaml").write_text("id: x\n", encoding="utf-8")
    doc = {"atura": False, "a_punt": {"a_punt": False, "falta": ["f"], "avisos": [], "recursos_estimats": {}},
           "fum": {"estat": "no feta", "text": "t", "data": None}}
    (d / "comprova.json").write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setattr(api.CV, "dir_de", lambda _id: d)
    monkeypatch.setattr(api.CF, "de_fitxer", lambda *a, **k: {})
    r = api.campanya_carrega("x")
    assert r["certificacio"]["a_punt"] == doc["a_punt"] and r["certificacio"]["fum"] == doc["fum"]


def _taula_neudet():
    """La taula de límits de neudet (`neudet.disseny.limits_motors.taula()`), llegida del seu document; es salta si aquest neudet no la té."""
    try:
        root = V.neudet_root()
    except (V.CampanyaError, CF.DES.DesignError) as e:
        pytest.skip(f"neudet no és present: {e}")
    if not (root / "src" / "neudet" / "disseny" / "limits_motors.py").is_file():
        pytest.skip("aquest neudet encara no té limits_motors.py (1-12)")
    r = subprocess.run([sys.executable, "-c", "import json; from neudet.disseny import limits_motors as L; print(json.dumps(dict(font=L.DOC, files=L.taula())))"],
                       capture_output=True, text=True, env={**__import__('os').environ, "PYTHONPATH": str(root / "src")})
    assert r.returncode == 0, r.stderr[-500:]
    return json.loads(r.stdout)


@NODE
def test_limits_dels_motors_es_mostren_tal_com_els_porta_neudet_sense_calcular_res():
    """LIMITS-MOTORS (coordinador 1-12): una fila per motor de la taula de neudet, tots els camps literals; plegable; un error de neudet es veu, no bloqueja."""
    lt = _taula_neudet()
    h = _js("kPortes(C)", {"disponible": True, "limits_motors_taula": lt})
    assert "data-limits-motors" in h and h.count("data-limit-motor=") == len(lt["files"]) and _esc(lt["font"]) in h
    for f in lt["files"]:
        for k in ("motor", "condicio", "text", "codi", "motiu", "font"):
            assert _esc(f[k]) in h, (f["motor"], k)
        for k in ("fins_a_MeV", "avis_a_partir_de_MeV"):
            assert (f"{f[k]:g}" if f[k] is not None else "—") in h
    assert "<details" in h.split("data-limits-motors")[0].rsplit("<details", 1)[1] + "<details"           # plegable
    err = _js("kPortes(C)", {"disponible": True, "limits_motors_taula": {"font": None, "error": "falten <marques>", "files": []}})
    assert "data-limits-motors-error" in err and "falten &lt;marques&gt;" in err and "data-limits-motors>" not in err
    assert "limits" not in _js("kPortes(C)", {"disponible": True}).lower()                                                   # absent ⇒ no hi és


def test_la_certificacio_passa_la_taula_de_limits_tal_com_ve():
    assert '"limits_motors_taula"' in (ROOT / "src/simui/campanya_check.py").read_text(encoding="utf-8")
    assert '"limits_motors_taula"' in (ROOT / "src/simui/campanya_vista.py").read_text(encoding="utf-8")
