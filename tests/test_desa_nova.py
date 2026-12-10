"""test_desa_nova.py — «Desar campanyes» (DESA-NOVA, Albert 30-11: va perdre una còpia de mb10a_02 canviant el nom al formulari).

Què es fixa
-----------
1. **Bessó:** «Desa com a nova…» des d'una campanya ja corrent (la mb10a_02 real de neudet, `estat: en_curs`, amb `confirmacio`)
   no canvia **cap byte** de la seva carpeta; la còpia porta `deriva_de`, estat `proposta`, la data d'avui i **cap** `confirmacio`.
2. «Desa» és la mateixa campanya: l'id del formulari ≠ el de la campanya oberta es refusa sense escriure res (`obert`), i una
   proposta nova (`obert=None`) no sobreescriu una campanya que ja existeix.
3. El resultat diu el camí i l'estat git («no comitada» fins que algú la comita; `None` si neudet no és un repo git).
4. La llista surt de més nova a més vella, amb el camp `modificable` (de `ESTATS_MODIFICABLES`, font única amb el servidor) i `estat_git`.
5. La pàgina: l'id és bloquejat quan la campanya ja existeix, «Desa» porta `id_obert`, «Desa com a nova…» no s'amaga en congelar,
   i la llista té el filtre per estat i l'etiqueta «local, no comitada».
"""
from __future__ import annotations

import copy
import datetime as dt
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simui import api  # noqa: E402
from simui import campanya_check as CC  # noqa: E402
from simui import campanya_desa as CD  # noqa: E402
from simui import campanya_form as CF  # noqa: E402
from simui import campanya_git as CG  # noqa: E402
from simui import campanya_vista as CV  # noqa: E402
from simphy.mcgen import design as D  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")

try:                                                    # el neudet real, ABANS que cap fixture canviï NEUDET_ROOT
    _REAL = D.neudet_root()
except D.DesignError:
    _REAL = None
_MB = None if _REAL is None else _REAL / "disseny" / "campanyes" / "mb10a_02"
_FORM_MB: dict = {}
if _MB is not None and (_MB / "campanya.yaml").is_file():
    try:
        _FORM_MB.update(CF.de_fitxer(_MB / "campanya.yaml", marca=True))
    except Exception:                                   # noqa: BLE001 — sense neudet importable el bessó es salta
        pass


_FORM_C04: dict = {}
try:
    if _REAL is not None and (_REAL / CF.C04_YAML).exists():
        _FORM_C04.update(CF.de_fitxer(_REAL / CF.C04_YAML))
except Exception:                                       # noqa: BLE001
    pass


def _arbre(d: Path) -> dict:
    return {str(p.relative_to(d)): (p.read_bytes() if p.is_file() else None) for p in sorted(d.rglob("*"))}


def _informe(id_: str) -> dict:
    return {"campanya": id_, "fitxa": 1, "draft": True, "etapes": {"S1": {"valids": 3, "invalids": 0, "motius": {}}},
            "elements": [], "atura": False}


@pytest.fixture
def neudet_tmp(tmp_path, monkeypatch):
    root = tmp_path / "neudet"
    (root / "src" / "neudet" / "disseny").mkdir(parents=True)
    (root / "disseny" / "campanyes").mkdir(parents=True)
    monkeypatch.setenv("NEUDET_ROOT", str(root))
    return root


@pytest.fixture
def cert_ok(monkeypatch):
    monkeypatch.setattr(CC, "certifica_proposta", lambda text, id_: _informe(id_))


def _camp(root: Path, id_: str, text: str) -> Path:
    d = root / "disseny" / "campanyes" / id_
    d.mkdir(parents=True)
    (d / "campanya.yaml").write_text(text, encoding="utf-8")
    return d


# ── 1. el bessó ─────────────────────────────────────────────────────────────

@pytest.mark.skipif(not _FORM_MB, reason="neudet no té disseny/campanyes/mb10a_02 (o no es pot llegir)")
def test_desa_com_a_nova_des_de_mb10a_02_no_canvia_cap_byte_de_l_original(tmp_path):
    """El cas d'Albert: mb10a_02 (en_curs, confirmada) → «Desa com a nova…» amb un altre id. L'original, byte a byte igual."""
    root = tmp_path / "campanyes"
    (root / "mb10a_02").mkdir(parents=True)
    for nom in ("campanya.yaml", "comprova.json"):
        shutil.copy(_MB / nom, root / "mb10a_02" / nom)
    abans = _arbre(root / "mb10a_02")
    assert "confirmacio" in yaml.safe_load((root / "mb10a_02" / "campanya.yaml").read_text(encoding="utf-8")), \
        "el cas té sentit només si l'original porta confirmació (mb10a_02 la té)"
    r = CD.desa_com_a_nova(dict(_FORM_MB), "zz_copia", "mb10a_02", root=root)
    assert _arbre(root / "mb10a_02") == abans, "cap byte de mb10a_02 no ha de canviar"
    assert sorted(p.name for p in root.iterdir()) == ["mb10a_02", "zz_copia"]
    y = yaml.safe_load((root / "zz_copia" / "campanya.yaml").read_text(encoding="utf-8"))
    assert y["id"] == "zz_copia" and y["deriva_de"] == "mb10a_02" and y["estat"] == "proposta"
    assert "confirmacio" not in y, "la còpia no hereta la confirmació (el seu hash és el del yaml de l'original)"
    assert str(y["creada"]) == dt.date.today().isoformat()
    assert r["cami"] == "disseny/campanyes/zz_copia/campanya.yaml"


def test_desa_com_a_nova_des_d_una_campanya_executada_no_la_toca(neudet_tmp, cert_ok):
    """«També des d'una campanya executada»: una `jutjada` no es pot desar, però sí copiar. L'original queda igual."""
    orig = _camp(neudet_tmp, "c04_draft", "id: c04_draft\nestat: jutjada\ncreada: 2026-10-01\n")
    abans = _arbre(orig)
    form = {"id": "c04_draft", "estat": "jutjada", "creada": "2026-10-01", "confirmacio": {"per": "Albert"}}
    f = CF.de_fitxer  # noqa: F841 — el formulari mínim basta: la certificació és la fixada
    try:
        CD.desa_com_a_nova(form, "c04b_draft", "c04_draft")
    except CD.DesaError as exc:                         # un formulari mínim pot no ser vàlid per a `to_yaml`: el que importa és que no s'ha tocat
        assert "no es desa" in str(exc)
    assert _arbre(orig) == abans
    with pytest.raises(CD.DesaError, match="no es modifica mai una campanya existent"):
        CD.desa_proposta({"id": "c04_draft", "estat": "proposta"})
    assert _arbre(orig) == abans


# ── 2. «Desa» és la mateixa campanya ────────────────────────────────────────

def test_desa_refusa_un_id_diferent_del_de_la_campanya_oberta(neudet_tmp, cert_ok):
    """Canviar el nom al formulari i prémer «Desa» era el forat: ara no escriu res i diu què fer."""
    a = _camp(neudet_tmp, "a_prop", "id: a_prop\nestat: proposta\n")
    b = _camp(neudet_tmp, "b_prop", "id: b_prop\nestat: proposta\n")
    abans = (_arbre(a), _arbre(b))
    with pytest.raises(CD.DesaError, match="Desa com a nova"):
        CD.desa_proposta({"id": "b_prop", "estat": "proposta"}, obert="a_prop")
    assert (_arbre(a), _arbre(b)) == abans


def test_una_proposta_nova_no_sobreescriu_una_campanya_existent(neudet_tmp, cert_ok):
    a = _camp(neudet_tmp, "a_prop", "id: a_prop\nestat: proposta\n")
    abans = _arbre(a)
    with pytest.raises(CD.DesaError, match="ja existeix i aquesta proposta és nova"):
        CD.desa_proposta({"id": "a_prop", "estat": "proposta"}, obert=None)
    assert _arbre(a) == abans


def test_la_ruta_passa_l_id_obert(neudet_tmp, cert_ok, monkeypatch):
    """`/api/campanya/desa` porta `id_obert`; sense la clau (un client vell) el comportament és l'antic."""
    vist = {}
    monkeypatch.setattr(CD, "desa_proposta", lambda form, root=None, obert=CD._SENSE_OBERT: vist.update(obert=obert) or {})
    api.campanya_desa({"form": {"id": "x"}, "id_obert": "a_prop"})
    assert vist["obert"] == "a_prop"
    api.campanya_desa({"form": {"id": "x"}, "id_obert": None})
    assert vist["obert"] is None
    api.campanya_desa({"form": {"id": "x"}})
    assert vist["obert"] is CD._SENSE_OBERT


# ── 3. el camí i l'estat git ────────────────────────────────────────────────

def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)


@pytest.mark.skipif(shutil.which("git") is None, reason="cal git")
def test_estat_git_no_comitada_fins_que_algu_la_comita(neudet_tmp):
    _git(neudet_tmp, "init", "-q")
    _camp(neudet_tmp, "ja_comitada", "id: ja_comitada\nestat: proposta\n")
    _git(neudet_tmp, "add", "-A")
    _git(neudet_tmp, "commit", "-qm", "base")
    _camp(neudet_tmp, "nova_local", "id: nova_local\nestat: proposta\n")
    root = neudet_tmp / "disseny" / "campanyes"
    assert CG.estats(root) == {"nova_local": "no comitada"}
    assert CG.estat_de("nova_local", root) == "no comitada" and CG.estat_de("ja_comitada", root) == "comitada"
    (root / "ja_comitada" / "campanya.yaml").write_text("id: ja_comitada\nestat: proposta\nx: 1\n", encoding="utf-8")   # modificada
    assert CG.estat_de("ja_comitada", root) == "no comitada"
    _git(neudet_tmp, "add", "-A")
    _git(neudet_tmp, "commit", "-qm", "tot")
    assert CG.estats(root) == {}


def test_estat_git_desconegut_si_neudet_no_es_un_repo(neudet_tmp):
    """No s'afirma res d'un lloc que no és git (`/tmp/pytest…` no és dins cap repo)."""
    _camp(neudet_tmp, "x1", "id: x1\nestat: proposta\n")
    if subprocess.run(["git", "-C", str(neudet_tmp), "rev-parse"], capture_output=True).returncode == 0:
        pytest.skip("el directori temporal és dins d'un repo git")
    assert CG.estats(neudet_tmp / "disseny" / "campanyes") is None
    assert CG.estat_de("x1", neudet_tmp / "disseny" / "campanyes") is None


def test_el_resultat_de_desar_diu_el_cami_i_l_estat_git(neudet_tmp, cert_ok):
    if not _FORM_C04:
        pytest.skip("neudet no és present: no es pot llegir el c04")
    f = copy.deepcopy(_FORM_C04)
    f["id"] = "zz_nova"
    r = CD.desa_proposta(f, obert=None)
    assert r["cami"] == "disseny/campanyes/zz_nova/campanya.yaml"
    assert "estat_git" in r and r["estat_git"] in (None, "no comitada", "comitada")


# ── 4. la llista ────────────────────────────────────────────────────────────

def test_la_llista_va_de_mes_nova_a_mes_vella_i_diu_si_es_pot_desar(neudet_tmp):
    _camp(neudet_tmp, "a_vella", "id: a_vella\nestat: jutjada\ncreada: '2026-10-01'\n")
    _camp(neudet_tmp, "b_nova", "id: b_nova\nestat: proposta\ncreada: 2026-11-30\n")
    _camp(neudet_tmp, "c_mitjana", "id: c_mitjana\nestat: en_curs\ncreada: '2026-11-15'\n")
    _camp(neudet_tmp, "d_sense_data", "id: d_sense_data\nestat: proposta\n")
    _camp(neudet_tmp, "e_sense_data", "id: e_sense_data\nestat: proposta\n")
    ll = CV.llista()
    assert [c["id"] for c in ll] == ["b_nova", "c_mitjana", "a_vella", "e_sense_data", "d_sense_data"]
    per = {c["id"]: c for c in ll}
    assert per["b_nova"]["creada"] == "2026-11-30" and per["d_sense_data"]["creada"] is None
    assert [per[i]["modificable"] for i in ("b_nova", "c_mitjana", "a_vella")] == [True, False, False]
    assert all("estat_git" in c for c in ll)


def test_estats_modificables_son_els_que_desa_proposta_accepta():
    """Font única: la UI (camp `modificable`) i el servidor (`_pot_sobreescriure`) llegeixen la mateixa llista."""
    assert CV.ESTATS_MODIFICABLES == ("proposta", "interpretada", "confirmada", "aturada")
    assert "CV.ESTATS_MODIFICABLES" in Path(CD.__file__).read_text(encoding="utf-8")


# ── 5. la pàgina ────────────────────────────────────────────────────────────

def test_la_pagina_bloqueja_l_id_i_porta_l_id_obert():
    assert "CP.idOrig" in INDEX and "bloquejat: és el nom de la carpeta a neudet" in INDEX
    assert "id_obert: CP.idOrig || null" in INDEX
    # l'id només és un camp editable quan la proposta és nova
    assert INDEX.index("${CP.idOrig") < INDEX.index("cIn('id', f.id, 'str')")


def test_la_pagina_no_amaga_desa_com_a_nova_en_congelar():
    cong = INDEX.split("function cCongela(){")[1].split("\n}\n")[0]
    assert "Q('#c-desa').parentNode.hidden = false" in cong, "la barra és sempre visible"
    assert "té resultats (estat:" in cong and "fes-ne una còpia" in cong
    assert "Q('#c-desa-nova').hidden = !hi" in cong and "c || !hi" not in cong, "no s'amaga en congelar"
    # la còpia parteix de l'id d'on s'ha obert, no del que hi ha al formulari
    assert "const de = CP.idOrig" in INDEX.split("async function cDesaNova(){")[1][:200]


def test_la_pagina_diu_on_ha_desat_i_si_es_comitat():
    assert "desat a <code>${escD(r.cami)}</code>" in INDEX and "no comitat" in INDEX


def test_la_llista_te_filtre_per_estat_i_etiqueta_de_git():
    assert 'id="n-estat"' in INDEX and "NZ_ESTAT" in INDEX
    assert ">local</span>" in INDEX and "c.estat_git === 'no comitada'" in INDEX
    assert "local, no comitada" not in INDEX              # la pilota escurçada (Albert 10-12); el títol duu el text complert
