"""test_gamma_dibuix_ui.py — fitxa del candidat (15-12): els cossos del detector gamma es dibuixen i els tubs s'identifiquen.

Què es fixa
-----------
- **Els cossos gamma entren per la porta de neudet**: `geometria_de_candidat` afegeix `detectors_gamma.cossos_gamma(cand)`
  (neudet `src/neudet/disseny/detectors_gamma.py:275`) només quan el candidat té `params["detectors_gamma"]`, i al final
  (mateix ordre que el motor, `src/neudet/disseny/motor.py:580`: «els cossos gamma, al final (manen)»). Les referències
  `fitxer:línia` són les reals de neudet.
- **El candidat real** `mbg_D02_camins_nous` `11e38cdc0a1c` (neudet) surt amb els 4 detectors: cristalls `LaCl3Ce`,
  fototubs `PMT_H11934` i canals d'aire, i els cossos gamma són exactament els de `cossos_gamma` (cap còpia aquí).
- **Sense `detectors_gamma` als params, res canvia**: els cossos són exactament `cossos_efectius` (byte a byte).
- **L'inventari de tubs** (mirall node, marcadors `FITXA-TUB-BEGIN/END`): `escInvTubs` recompta els tipus dels tubs del
  candidat i agafa les mides del catàleg de neudet (`tipus_tub` del schema: `lnd_252285` 60 cm / 8 atm,
  `lnd_252399` 30 cm / 3 atm); el tooltip de la planta du el tipus i les mides (`cMidesTub`, mai un número inventat).

Sense neudet, els tests amb dades reals es salten.
"""
from __future__ import annotations

import copy
import importlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import campanya_form as CF  # noqa: E402
from simui import campanya_geometria as GEO  # noqa: E402
from simphy.mcgen import design as DES  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")

MOTOR_LINIA = 580          # neudet motor.py: els cossos gamma, al final (manen)
GAMMA_DEFS_LINIA = 275     # neudet detectors_gamma.py: `def cossos_gamma(cand)`
CAMPANYA = "mbg_D02_camins_nous"
HASH = "11e38cdc0a1c"


def _neudet_o_skip() -> Path:
    try:
        root = DES.neudet_root()
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    return Path(root)


def _linia(arrel: str, n: int) -> str:
    p = next((_neudet_o_skip() / "src").rglob(arrel), None)
    if p is None:
        pytest.skip(f"neudet no té {arrel}")
    return p.read_text().splitlines()[n - 1]


def _candidat_o_skip():
    _neudet_o_skip()
    campanya = importlib.import_module("neudet.disseny.campanya")
    C = campanya.Campanya(_neudet_o_skip() / "disseny" / "campanyes" / CAMPANYA)
    valids, _ = C.candidats("S1")
    c = next((cc for cc, _ in valids if cc.hash().startswith(HASH[:10])), None)
    if c is None:
        pytest.skip(f"{CAMPANYA} no té el candidat {HASH} (neudet ha canviat els candidats)")
    return c, C


def test_les_referencies_de_neudet_son_les_reals():
    assert "els cossos gamma, al final (manen)" in _linia("motor.py", MOTOR_LINIA)
    assert _linia("detectors_gamma.py", GAMMA_DEFS_LINIA).strip() == "def cossos_gamma(cand: Candidat) -> List[CosGamma]:"


def test_la_geometria_del_candidat_inclou_els_cossos_gamma_i_al_final():
    c, C = _candidat_o_skip()
    cm = importlib.import_module("neudet.disseny.cossos")
    gamma_mod = importlib.import_module("neudet.disseny.detectors_gamma")
    g = GEO.geometria_de_candidat(c, C.tpe)
    eff = [cm.a_dict(x) for x in cm.cossos_efectius(c)]
    gamma = [cm.a_dict(x) for x in gamma_mod.cossos_gamma(c)]
    assert g["cossos"] == eff + gamma                       # els mateixos cossos, gamma al final (com el motor)
    mats = {}
    for x in gamma:
        mats[x["material"]] = mats.get(x["material"], 0) + 1
    assert mats.get("LaCl3Ce") == 4 and mats.get("PMT_H11934") == 4
    assert any(x["nom"].endswith("_canal") and x["material"] == "Air" for x in gamma)


def test_sense_detectors_gamma_als_params_els_cossos_son_els_d_effectius():
    c, C = _candidat_o_skip()
    cm = importlib.import_module("neudet.disseny.cossos")
    c2 = copy.deepcopy(c)
    del c2.params["detectors_gamma"]
    g = GEO.geometria_de_candidat(c2, C.tpe)
    assert g["cossos"] == [cm.a_dict(x) for x in cm.cossos_efectius(c)]
    assert not any(x["nom"].startswith("g0_") for x in g["cossos"])


@pytest.mark.skipif(shutil.which("node") is None, reason="cal node per executar les funcions de la UI")
def test_inventari_de_tubs_recompta_i_llegeix_el_catalogo_de_neudet():
    """El mirall node de `escInvTubs` (marcadors FITXA-TUB), amb els tipus reals del candidat i les mides reals del schema."""
    c, _ = _candidat_o_skip()
    g = GEO.geometria_de_candidat(c, None)
    tubs = [{"tipus": t["tipus"]} for t in g["tubs"]]
    tipus_tub = CF.schema()["tipus_tub"]                     # les mides reals (tubs.json de neudet), pas al node
    escD = next(l for l in INDEX.splitlines() if l.startswith("const escD ="))   # la real, no una còpia
    tros = INDEX.split("// FITXA-TUB-BEGIN")[1].split("\n", 1)[1].split("// FITXA-TUB-END")[0]
    programa = f"""
{escD}
const CP = {{schema: {{tipus_tub: {__import__("json").dumps(tipus_tub, ensure_ascii=False)}}}}};
const cMidesTub = nom => {{ const t = (CP.schema.tipus_tub || []).find(x => x.nom === nom || x.alies === nom); return t && t.mides ? t.mides : null; }};
{tros}
console.log(escInvTubs({{geometria: {{tubs: {__import__("json").dumps(tubs)}}}}}, cMidesTub));
"""
    r = subprocess.run(["node", "-e", programa], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    out = r.stdout
    assert "data-esc-inventari" in out and "Inventari de tubs:" in out
    n285 = sum(1 for t in tubs if t["tipus"] == "lnd_252285")
    n399 = sum(1 for t in tubs if t["tipus"] == "lnd_252399")
    assert f"{n285} × <code>lnd_252285</code> (60 cm, 8 atm)" in out
    assert f"{n399} × <code>lnd_252399</code> (30 cm, 3 atm)" in out


def test_la_planta_posa_el_tipus_i_el_pressio_al_tooltip_del_tub():
    assert "const mm = cMidesTub(p.tipus);" in INDEX
    assert "<title>Tub ${p.num ?? ''} · ${escD(p.tipus)}" in INDEX
    assert "sense mides al catàleg" in INDEX