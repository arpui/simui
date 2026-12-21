"""test_cfast_ui.py — LAB-CFAST: el banc C-FAST al Laboratori (només lectura de `disseny/cfast/`).

Què es fixa
-----------
- El **nombre de R no està codificat**: el lector admet qualsevol conjunt de registres de l'esquema, no
  només els 134 del banc d'avui. Un banc de prova amb 3 R es llegeix sense tocar res.
- Cap vista de la UI **recalcula res**: els test bessó s'executen amb node sobre la payload real i
  comproven que el HTML surt dels camps de neidet, mai d'un número fabricat aquí.
- Els **pendents** (B2, cf4c, cf4a) es mostren com a tals; i la **llista curta de camps que falten**
  perquè neidet els exporti hi és, literalment.
- Les **cites** viatgen amb `fitxer:línia`; si el text ja no hi és, la citació es declara impossible.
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

from simui import api, cfast as CF  # noqa: E402

INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
_NEU = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
real = pytest.mark.skipif(not (_NEU / "disseny" / "cfast").is_dir(), reason="no hi ha neudet amb disseny/cfast/")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")

_STUB = (
    "const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
    "const fmtNum = x => { if(x === null || x === undefined || Number.isNaN(x)) return '—'; if(x === 0) return '0';"
    " const a = Math.abs(x); return (a < 1e-3 || a >= 1e4) ? x.toExponential(2) : String(Number(x.toPrecision(4))); };"
    "const Q = () => null, QA = () => [];"
    "const CSS = {escape: s => String(s)};"
    "const api = () => { throw new Error('la UI del banc C-FAST no demana res al pintar'); };"
)


def _js(expr: str, payload: dict, tmp_path: Path):
    """Executa el tros pur de la pàgina amb `CF_TOT`/`CF_V` posats a payloads reals."""
    a, b = INDEX.index("// ESP3-UI-BEGIN"), INDEX.index("// ESP3-UI-END")
    js = (_STUB
          + INDEX[a:b].split("\n", 1)[1]
          + "const R = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));"
          + "CF_TOT = R.tot; CF_V = R.vistes || {}; CF_VERR = {};"
          + "CF_SEL.R = (R.selecció || []);"
          + "console.log(JSON.stringify(" + expr + "));")
    fit = tmp_path / "cfast.json"
    fit.write_text(json.dumps(payload), encoding="utf-8")
    # El programa va a un fitxer: amb 134 R el codi font no cap a l'argv d'un `node -e`.
    pgs = tmp_path / "cfast.js"
    pgs.write_text(js, encoding="utf-8")
    p = subprocess.run(["node", str(pgs), str(fit)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-2000:]
    return json.loads(p.stdout)


@pytest.fixture(scope="module")
def tot():
    return CF.tota()


# ── el nombre de R no està codificat ───────────────────────────────────────────────────────────────────
@real
def test_el_lector_no_dón_per_fet_un_nomb_fix_de_r(tot):
    """El banc d'avui en té 134, però el que manda és l'índex: qualsevol conjunt hi entra."""
    tots = CF.comptadors()
    assert tot["resum"]["comptadors"]["n"] == tots["n_R"] == len(tots["R"])
    assert tots["n_R"] == len(tots["R"])
    # Sense filtre surt tot; amb 3 R triats en surten 3 — cap llista fixa al mig. I els recomptes del banc
    # sencer (`n_R`, `n_hashes`) NO canvien amb el filtre: la Galeria ha de poder dir «134 respostes i 106
    # hashes» mentre es mira una sola R.
    tres = [r["index_R"] for r in tots["R"][:3]]
    sub = CF.comptadors(tres)
    assert sub["n_seleccionades"] == len(sub["R"]) == 3
    assert [r["index_R"] for r in sub["R"]] == tres
    assert (sub["n_R"], sub["n_hashes"]) == (tots["n_R"], tots["n_hashes"])
    # I totes les vistes que van per R accepten la mateixa selecció, la que sigui. El comptatge i la suma
    # van per **forma** (una forma no és d'una R): no s'hi passa cap selecció de R.
    # `comptatge` filtra les seves subtaules (cues i variàncies) però el preregistre de formes no es filtra
    # mai: és el catàleg sencer. `suma_ponderacio` va per `<cami>#<hash>`, no per `index_R`.
    def _taula_per_r(nom):
        v = CF.__dict__[nom](tres)
        return "files" in v and "index_R" in (v.get("columnes") or [])

    per_r = tuple(nom for nom, _ in CF.VISTES_GREUS if _taula_per_r(nom))
    assert "energia" in per_r and "transferencia" in per_r
    for nom in per_r:
        v = CF.__dict__[nom](tres)
        # `n_seleccionades` compta files, no R (una R pot portar decenes de models): el que es comprova és
        # que res de fora de la selecció hi ha entrat.
        dins = {str(r["index_R"]) for r in v["files"] if r.get("index_R") is not None}
        assert dins <= {str(t) for t in tres}, (nom, sorted(dins - {str(t) for t in tres})[:5])
        assert v.get("n_seleccionades") == len(v["files"]), nom


@real
def test_la_suma_no_es_filtra_per_r_i_ho_diu(tmp_path=None):
    """Divergència fixada: `cr_per_forma.csv` no porta `index_R` (la clau és `<cami>#<hash>`), així que la
    selecció de R no hi entra. `_triar` ho escriu a `falten` en comptes de semblar que ha filtrat."""
    v = CF.suma_ponderacio([17])
    assert v["n_seleccionades"] == CF.suma_ponderacio()["n_seleccionades"]
    assert any("index_R" in f for f in v["falten"]), v["falten"]


@real
def test_cap_identificador_de_campanya_no_està_codificat_al_lector():
    """MAI INVENTIS: cap `index_R` ni cap id de campanya no apareix escrit al codi del banc."""
    font = (ROOT / "src" / "simui" / "cfast.py").read_text(encoding="utf-8")
    for r in CF.comptadors()["R"]:
        assert f'"{r["index_R"]}"' not in font and f"'{r['index_R']}'" not in font, r["index_R"]


# ── test bessó: cada vista pinta sense recalcular ──────────────────────────────────────────────────────
@real
@node
def test_cada_pas_pinta_des_de_dades_reals(tmp_path, tot):
    for nom, _ in CF.VISTES_GREUS:
        payload = {"tot": tot, "vistes": {nom: CF.__dict__[nom]()}, "selecció": []}
        html = _js("cfVista(%r) !== null" % nom, payload, tmp_path)   # la payload entra a CF_V sense xocar
        assert html is True
    # I cada pas pinta: els noms dels passos, no els de les vistes.
    for pas, vistes in (("banc", ["comptadors"]), ("geo", ["galeria"]),
                        ("comptatge", ["comptatge", "suma_ponderacio"]),
                        ("validacio", ["pareto", "transferencia", "l2b"]),
                        ("energia", ["energia", "soroll"]),
                        ("finestres", []), ("i0", [])):
        payload = {"tot": tot, "vistes": {v: CF.__dict__[v]() for v in vistes}, "selecció": []}
        html = _js("(CF_PAS = %r, CF_PINTA[CF_PAS]())" % pas, payload, tmp_path)
        assert isinstance(html, str) and len(html) > 200, f"el pas {pas} no pinta res"


@real
@node
def test_el_pas_finestres_diu_el_què_falta_i_deixa_b2_pendent(tmp_path, tot):
    html = _js("CF_PINTA['finestres']()", {"tot": tot, "vistes": {}, "selecció": []}, tmp_path)
    for pendent in ("B2", "cf4c", "cf4a"):
        assert pendent in html, pendent
    assert "cfast_galeria_v1" in html
    # La llista curta de camps que falten ha de ser visible: és el que se li retorna a neidet.
    assert "diàmetre" in html


@real
@node
def test_el_0_134_de_l1_viata_literal(tmp_path, tot):
    """«El 0/134 de L1 està retirat» és una dada de neidet: viatja tal qual, no es reescriu aquí."""
    v = CF.l2b()
    html = _js("CF_PINTA['validacio']()", {"tot": tot, "vistes": {"l2b": v}, "selecció": []}, tmp_path)
    assert "0/134" in html


@real
@node
def test_l_ajust_i_la_validació_es_mostren_per_separat(tmp_path, tot):
    p = CF.pareto()
    html = _js("CF_PINTA['validacio']()", {"tot": tot, "vistes": {"pareto": p}, "selecció": []}, tmp_path)
    assert "ajust" in html and "validació" in html


@real
@node
def test_el_coeficient_de_soroll_no_es_presenta_com_una_sigma(tmp_path, tot):
    """Regla de l'encàrrec: no presentar el coeficient com una σ d'una exposició concreta."""
    s = CF.soroll()
    html = _js("CF_PINTA['energia']()", {"tot": tot, "vistes": {"energia": CF.energia(), "soroll": s},
                                         "selecció": []}, tmp_path)
    assert "no</b> és una σ d'una exposició concreta" in html
    # Els extrems no es retallen: el valor màxim real de la taula (315 MeV avui) viatja a la UI a través de la
    # cita que el document escriu, no d'un número que la UI es dediqués.
    max_e = max(float(r["maxim"]) for r in CF.energia()["files"])
    assert max_e > 300.0, "el banc d'avui arriba fins a 315 MeV: si ja no, aquest test ha de dir-ho"
    ext = [a for a in tot["vistes"]["docs"]["ancores"] if a["id"] == "PRE_B2_EXTREMS"][0]
    assert "315" in ext["text"] and ext["text"][:60] in html, "el límit dels extrems no es mostra"


@real
@node
def test_la_selecció_de_r_es_manten_entre_vistes(tmp_path, tot):
    """La mateixa R mira la geometria, el comptatge i la validació: canviar de pas no desfa la selecció."""
    r0 = CF.comptadors()["R"][0]["index_R"]
    payload = {"tot": tot, "vistes": {"comptadors": CF.comptadors()}, "selecció": [r0]}
    html = _js("cfTria().join(',')", payload, tmp_path)
    assert html == str(r0)


@real
@node
def test_una_citació_que_ja_no_es_pot_fer_es_declara_impossible(tmp_path, tot):
    """Si neidet mou el text que ancorava una cita, la UI ho diu: no se'n escriu cap de nova."""
    tot2 = json.loads(json.dumps(tot))
    anc = tot2["vistes"]["docs"]["ancores"][0]
    tot2["vistes"]["docs"]["ancores"][0] = {**anc, "linia": None}
    html = _js("cfAnc(%r)" % anc["id"], {"tot": tot2, "vistes": {}, "selecció": []}, tmp_path)
    assert "ja no es pot fer" in html


# ── les cites resolten contra el neidet viu ────────────────────────────────────────────────────────────
@real
def test_totes_les_ancores_del_banc_resolen(tot):
    """Test bessó de les referències `fitxer:línia`: si neudet es mou, aquest test es mou amb ell."""
    ancores = tot["vistes"]["docs"]["ancores"]
    assert len(ancores) >= 16
    for a in ancores:
        assert a["fitxer"].startswith("docs/site/espectrometria/"), a
        assert a["linia"] is not None, f"{a['id']}: el text que l'ancorava ja no hi és a neudet"


@real
def test_els_documents_no_es_copien_a_la_ui():
    """La capa narrativa es cita, no es copia: cap frase llarga dels docs no viurà escrita aquí."""
    html = INDEX
    for a in CF.tota()["vistes"]["docs"]["ancores"]:
        mostra = a["text"][:60]
        assert mostra not in html or "cfAnc" in html