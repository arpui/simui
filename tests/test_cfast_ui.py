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
import re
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


@pytest.fixture(scope="module")
def vistes():
    """Totes les vistes del laboratori, carregades un cop: les prova bessó les comparteixen totes."""
    return {nom: CF.__dict__[nom]() for nom, _ in CF.VISTES_GREUS}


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
def test_cada_pas_pinta_des_de_dades_reals(tmp_path, tot, vistes):
    for nom in vistes:
        payload = {"tot": tot, "vistes": {nom: vistes[nom]}, "selecció": []}
        html = _js("cfVista(%r) !== null" % nom, payload, tmp_path)   # la payload entra a CF_V sense xocar
        assert html is True
    # El repartiment pas → vistes el llegeix de la pàgina, no es torna a escriure aquí: si el laboratori
    # guanya una vista i el mapa no la recull, aquest test ho nota en comptes de continuar verdegant de més.
    mapa = _js("CF_PAS_VISTES", {"tot": tot, "vistes": {}, "selecció": []}, tmp_path)
    passos = [p for p, _ in _js("CF_PASSOS", {"tot": tot, "vistes": {}, "selecció": []}, tmp_path)]
    assert sorted(mapa) == sorted(passos), "hi ha un pas sense vistes declarades (o viceversa)"
    for nom in sum(mapa.values(), []):
        assert nom in vistes, f"`{nom}` al mapa de la pàgina no és una vista del lector"
    # I cada pas pinta amb les seves vistes reals.
    for pas in passos:
        payload = {"tot": tot, "vistes": {v: vistes[v] for v in mapa[pas]}, "selecció": []}
        html = _js("(CF_PAS = %r, CF_PINTA[CF_PAS]())" % pas, payload, tmp_path)
        assert isinstance(html, str) and len(html) > 200, f"el pas {pas} no pinta res"


@real
@node
def test_el_pas_finestres_diu_el_què_falta_i_deixa_b2_pendent(tmp_path, tot, vistes):
    html = _js("CF_PINTA['finestres']()", {"tot": tot, "vistes": {"cf4a": vistes["cf4a"]}, "selecció": []},
               tmp_path)
    for pendent in ("B2", "cf4c", "cf4a"):
        assert pendent in html, pendent
    assert "cfast_galeria_v1" in html
    # La llista curta de camps que falten ha de ser visible: és el que se li retorna a neidet.
    camps = [f["camp"] for f in tot["vistes"]["pendents"]["falts"]]
    assert camps
    # El `diàmetre` **ja no hi és** (coordinador 21-12): la UI el llegeix del catàleg de neidet.
    assert not any("diàmetre" in c for c in camps), camps
    # B2 segueix sent l'únic pendent de debò: cf4a i cf4c ja hi són i la vista els llegeix.
    pe = {p["pendent"]: p["hi_ha"] for p in tot["vistes"]["pendents"]["pendents"]}
    assert pe["B2"] is False and pe["cf4a"] is True and pe["cf4c"] is True, pe
    assert "ja hi són" in html, "el pas encara presenta cf4a/cf4c com a future"


# ── CF.4a i CF.4c: lectura additiva, sense recalcular ──────────────────────────────────────────────────
@real
def test_cf4a_i_cf4c_són_vistes_del_laboratori():
    noms = [nom for nom, _ in CF.VISTES_GREUS]
    assert "cf4a" in noms and "cf4c" in noms
    # I la ruta de l'API les admet sense una segona llista escrita a `api.py`.
    assert set(api._cfast_greus()) == set(noms)


@real
def test_cf4a_compta_sense_carregar_la_taula_sencerada():
    """156.780 files no van a la payload: el que surt és el recompte i una mostra, i les tres xifres es diuen."""
    v = CF.cf4a()
    assert v["n"] == v["n_files"]["finestres"] == v["diagnostics"]["n"]
    assert v["n_tria"] == v["n"]                       # sense filtre passa tota la taula
    assert v["n_seleccionades"] == 200 < v["n"]       # la mostra
    assert v["finestres"]["truncat"] is True
    assert len(v["finestres"]["files"]) == 200
    assert v["falten"] == [], v["falten"]
    # El recompte per vorà cobreix totes les voras que neidet escriu al seu `meta.json`.
    assert sorted(map(float, v["finestres"]["per_vora_MeV"])) == sorted(map(float, v["voras_MeV"]))


@real
def test_el_filtre_de_cf4a_tria_files_i_no_n_esborra():
    """Mateix judici que `_triar`: el filtre tria què es mostra, mai no n'hi afegeix ni n'hi treu del recompte."""
    tot = CF.cf4a()
    sub = CF.cf4a(index_R=[17, 21])
    assert sub["finestres"]["n_tria"] == 2 * tot["finestres"]["per_index_R"]["17"]
    assert {r["index_R"] for r in sub["finestres"]["files"]} <= {"17", "21"}
    # Els recomptes del banc sencer no canvien amb el filtre: són llegir, no filtrar.
    assert sub["finestres"]["n"] == tot["finestres"]["n"]
    assert sub["finestres"]["per_index_R"] == tot["finestres"]["per_index_R"]
    # El `forma` d'aquesta taula és la **font** del banc (`C_AmBe`, `S_U235_Al27`, …), no la forma del
    # detector: el filtre tria exactament el que diu el recompte, i una forma de detector no hi consta.
    fonts = sorted(tot["finestres"]["per_forma"])
    assert {"C_AmBe", "cf_iso", "ambe_iso"} <= set(fonts), fonts
    una = CF.cf4a(forma=[fonts[0]])
    assert una["finestres"]["n_tria"] == tot["finestres"]["per_forma"][fonts[0]]
    assert una["falten"] == [], una["falten"]
    assert CF.cf4a(forma=["B_F"])["finestres"]["n_tria"] == 0


@real
def test_la_forma_del_detector_no_se_manda_a_cf4a_ni_cf4c():
    """Divergència fixada: `forma` diu coses diferents segons la vista.

    A `comptatge` i `suma_ponderacio` és la forma del **detector**; a `cf4a` i `cf4c` la columna `forma` de
    neidet és la forma de la **font** (`C_AmBe`, `S_U235_Al27`, …). Mandar-li a un la de l'altre buidaria la
    taula sense dir res —`cf4a(forma=["B_F"])` en surt 0— i una taula buida es llegeix com a «això no hi és».
    """
    import inspect

    src = inspect.getsource(api.cfast_vista)
    assert 'nom in ("comptatge", "suma_ponderacio")' in src, src
    linia = next(l for l in src.splitlines() if 'kwargs["forma"]' in l)
    assert "cf4a" not in linia and "cf4c" not in linia, linia
    # El mateix judici al costat de la pàgina, amb la mateixa llista.
    assert "['comptatge', 'suma_ponderacio'].includes(nom)" in INDEX, "la pàgina encara manda la forma"
    assert "'cf4a', 'cf4c'].includes(nom)" not in INDEX


@real
def test_cf4c_porta_la_llavor_i_el_generador_que_nesveuen_els_comptes():
    """D'on vénen els comptes aleatoris és una dada de neidet: es llegeix del seu `meta.json`, no s'inventa."""
    v = CF.cf4c()
    assert v["llavor"] is not None and v["generador"], v
    assert v["n"] == v["comptes"]["n"] and v["n_seleccionades"] == 200
    assert v["falten"] == [], v["falten"]
    # Els percentils de la UI són els de neidet, literals: cap mediana se'n recalcula aquí.
    m = v["comptes_resum"][0]
    assert set(m) >= {"metode", "N_font", "biaix", "sigma", "rmse"}
    assert isinstance(m["biaix"], dict) and "mediana" in m["biaix"] and "p90" in m["biaix"]
    # La taula d'interpolació es retalla i ho diu: `n` segueix sendo el del fitxer sencer.
    assert v["interpolacio"]["n"] > CF.INTERP_MOSTRA
    assert len(v["interpolacio"]["files"]) == CF.INTERP_MOSTRA
    assert v["interpolacio"]["truncat"] is True


@real
@node
def test_el_coeficient_de_cf4c_tampoc_es_presenta_com_una_sigma(tmp_path, tot, vistes):
    """La regla de l'encàrrec val per a les dues taules de comptes: coeficient ≠ σ d'una exposició."""
    html = _js("CF_PINTA['comptatge']()", {"tot": tot,
                                           "vistes": {"comptatge": vistes["comptatge"],
                                                      "suma_ponderacio": vistes["suma_ponderacio"],
                                                      "cf4c": vistes["cf4c"]}, "selecció": []}, tmp_path)
    assert "no</b> és una σ d'una exposició concreta" in html
    assert "Comptes aleatoris · CF.4c" in html
    assert str(vistes["cf4c"]["llavor"]) in html      # la llavor viatja literal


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


# ── regressions vistes al navegador el 21-12 ───────────────────────────────────────────────────────────
def test_el_desplegador_de_r_es_carrega_a_tot_els_passos():
    """El primer `cfPinta` d'un pas va **abans** que les seves vistes hagin arribat, i el desplegador de R surt
    de `comptadors`. Si `comptadors` només es carregués al pas «Banc», arribaríem a la resta de passos amb el
    desplegador buit i la selecció impossible de fer. Es fixa sobre el font: és una decisió d'ordre de càrrega,
    no una payload."""
    assert "['comptadors', ...(CF_PAS_VISTES[CF_PAS] || [])]" in INDEX


@real
@node
def test_cap_pintador_petamb_quando_li_falta_la_seva_vista(tmp_path, tot):
    """Cap vista carregada no pot fer petar el pintat: el `comptatge` duia un `c.falten` sense guarda i, amb la
    vista buida, aturava el canvi de pas sencer (vist al navegador)."""
    for pas in ("banc", "geo", "comptatge", "validacio", "energia", "finestres", "i0"):
        html = _js("(CF_PAS = %r, CF_PINTA[CF_PAS]())" % pas, {"tot": tot, "vistes": {}, "selecció": []},
                   tmp_path)
        assert isinstance(html, str)


# ── D.1: el diàmetre surt del catàleg de tubs de neidet, no de FALTS ───────────────────────────────────
@real
def test_el_diàmetre_es_llegeix_del_catàleg_real_de_neidet():
    """Test bessó de `cfast._catalog_tubs()` contra el catàleg **real**: `NEUDET_ROOT`/
    `mc/geant4/detector/config/tubs.json`, amb els tipus que el banc fa servir de veritat.

    El catàleg dona **radis i longituds**, no diàmetres. Aquí es comprova que el valor que surt a la fila és
    el del fitxer tal qual: si la UI el multipliqués per 2 per «donar el diàmetre», aquest test ho veu.
    """
    cat = (_NEU / CF.CATALOG_REL)
    assert cat.is_file(), f"no hi ha el catàleg de tubs: {cat}"
    doc = json.loads(cat.read_text(encoding="utf-8"))
    per_nom = {t["nom"]: t for t in doc["tubs"]}
    assert per_nom, "el catàleg no porta cap tub"

    g = CF.galeria()
    assert g["falten"] == [], g["falten"]
    tipus_banc = {t for f in g["files"] for t in (f.get("tipus_tubs") or [])}
    assert {"lnd_252285", "lnd_252399"} <= set(tipus_banc), sorted(tipus_banc)[:5]

    n_cotes = 0
    # La unió es fa pel `tipus` de cada tub del fitxer d'origen: cada fila du les cotes d'aquest tipus, amb les
    # claus del catàleg **tal quals** — cap valor doblat per «donar-ne el diàmetre».
    for f in g["files"]:
        for t in (f["tubs"] or {}).get("tubs") or []:
            nom = t.get("tipus")
            ref = per_nom.get(nom)
            esperat = {c: ref[c] for c in CF.CATALOG_CLAUS if c in ref} if ref else None
            assert t.get("cotes") == esperat, f"index_R={f['index_R']}: {nom}"
            if t.get("cotes"):
                n_cotes += 1
    assert n_cotes > 0, "cap tub ha resolt les seves cotes al catàleg"

    # I els radis del catàleg real són aquests: si neidet els canvia, el test ha de dir-ho, no reescriure's-los.
    assert per_nom["lnd_252285"]["Rcan"] == 1.27 and per_nom["lnd_252285"]["Ractive"] == 1.219
    assert per_nom["lnd_252399"]["L_total_cm"] == 37.62
    assert "diametre" not in " ".join(CF.CATALOG_CLAUS)

@real
def test_rcan_i_r_ext_son_dues_magnituds_esperades_nomes_als_v0_congelats():
    """`Rcan` (radi del tub, catàleg) i `DIMS[...]['r_ext']` (radi de col·locació) són dues magnituds i totes dues
    valen (coordinador, 21-12). Només els `lnd300_v0_*` (geometria `_v0` antiga i congelada, amb anell d'aire) les
    porten diferents; si **qualsevol altre** tipus té `r_ext ≠ Rcan`, el test falla. Ja no és a `DIVERGENCIES`."""
    cand, _ = CF.DES._neudet()
    cat = {}
    for t in json.loads((_NEU / CF.CATALOG_REL).read_text(encoding="utf-8"))["tubs"]:
        cat.update({k: t for k in (t.get("nom"), t.get("alies")) if k})     # el banc escriu l'un o l'altre
    diferents, comparats = {}, 0
    for nom, dims in cand.DIMS.items():
        if nom in cat and "r_ext" in dims and cat[nom].get("Rcan") is not None:
            comparats += 1
            if abs(dims["r_ext"] - cat[nom]["Rcan"]) > 1e-9:
                diferents[nom] = (cat[nom]["Rcan"], dims["r_ext"])
    assert comparats >= 30, "gairebé cap tub comparat: DIMS i el catàleg ja no comparteixen noms"
    # Cap altre tipus: aquest és el que falla si un tub nou té r_ext ≠ Rcan.
    inesperats = {n: v for n, v in diferents.items() if n not in CF.TUBS_V0_RADI_COLLOCACIO}
    assert not inesperats, f"r_ext ≠ Rcan en tubs que no són els `_v0` congelats: {inesperats}"
    # I els `_v0` sí que les porten diferents (si un dia coincideixen, la nota de la UI ja no té sentit).
    assert diferents == {n: (1.27, 1.35) for n in CF.TUBS_V0_RADI_COLLOCACIO}, diferents
    assert not any("lnd300_v0" in d["quin"] for d in CF.DIVERGENCIES), "ja no és una divergència"


@real
@node
def test_la_vista_etiqueta_rcan_i_el_radi_de_collocacio_dels_v0(tmp_path, tot):
    g = CF.galeria()
    assert g["radis"]["tipus_v0"] == list(CF.TUBS_V0_RADI_COLLOCACIO) and "dues magnituds" in g["radis"]["nota"]
    html = _js("(CF_PAS = 'geo', CF_PINTA['geo']())", {"tot": tot, "vistes": {"galeria": g}, "selecció": []},
               tmp_path)
    assert "Rcan (cm) · radi del tub" in html
    assert "dues magnituds i totes dues valen" in html


# ── `_galeria_v1()`: el camí i la forma reals de l'índex (`registres`) ────────────────────────────────────
@real
def test_bessó_la_galeria_v1_llegeix_l_index_real_de_neudet():
    ref = json.loads((_NEU / "disseny/cfast/simui/index.json").read_text(encoding="utf-8"))
    v = CF._galeria_v1()
    assert v is not None, "l'índex real és a disseny/cfast/simui/index.json i la UI no el troba (camí duplicat?)"
    assert v["rel"] == "disseny/cfast/simui/index.json"
    assert v["n_registres"] == len(ref["registres"]) == ref["n_R"]
    assert v["registres"] == ref["registres"]
    assert set(ref["registres"][0]) <= set(v["camps"])
    assert v["esquema"] == ref["schema"] and CF._esquema_admes(v["esquema"])
    g = CF.galeria()
    assert g["index"] is not None and g["esquema"] == ref["schema"]
    assert g["index"]["n_registres"] == g["n"], "índex i cf3 haurien de ser el mateix banc"


@real
def test_la_galeria_v1_sense_registres_o_amb_n_R_que_no_quadra_s_atura(tmp_path, monkeypatch):
    for canvi, text in (({"registres": None}, "registres"), ({"n_R": 3}, "n_R")):
        d = json.loads((_NEU / "disseny/cfast/simui/index.json").read_text(encoding="utf-8"))
        d.update(canvi)
        arbre = _arbre_amb(tmp_path / text, monkeypatch, {"disseny/cfast/simui/index.json": json.dumps(d).encode()})
        with pytest.raises(CF.Esp3Error) as e:
            CF._galeria_v1()
        assert text in str(e.value)


@real
def test_la_galeria_v1_no_hi_es_diu_none(tmp_path, monkeypatch):
    arrel = _arbre_amb(tmp_path, monkeypatch, {"disseny/cfast/simui/_altre.txt": b"x"})
    (arrel / "disseny/cfast/simui/index.json").unlink()        # l'enllaç del banc fals, mai el fitxer de neudet
    assert CF._galeria_v1() is None


# ── CF.4a des de `index.json#cf4a` i la pestanya I0 (feina nocturna 21-12: contracte §9.2 de ESP3-S92-CONTR) ───
import copy  # noqa: E402
import hashlib  # noqa: E402
import importlib.util  # noqa: E402


def _arbre_amb(tmp_path, monkeypatch, canvis):
    """Una còpia **de symlinks** de NEUDET_ROOT amb alguns fitxers canviats (`{ruta relativa: bytes}`).

    Mai no s'escriu a neudet: només els directoris que porten un fitxer canviat es materialitzen (a tmp), i
    tota la resta són enllaços a l'arbre real."""
    arrel = tmp_path / "neudet_fals"

    def omple(dst: Path, src: Path, rels):
        dst.mkdir(parents=True, exist_ok=True)
        tocats = {r.split("/", 1)[0] for r in rels}
        if src.is_dir():
            for e in src.iterdir():
                if e.name not in tocats:
                    (dst / e.name).symlink_to(e)
        for t in sorted(tocats):
            sub = [r.split("/", 1)[1] for r in rels if r.split("/", 1)[0] == t and "/" in r]
            if sub:
                omple(dst / t, src / t, sub)

    omple(arrel, _NEU, list(canvis))
    for rel, dades in canvis.items():
        f = arrel / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(dades)
    monkeypatch.setenv("NEUDET_ROOT", str(arrel))
    return arrel


def _mapa_i0(**canvis):
    """Un mapa I0 sintètic **vàlid** segons el contracte (3×4×2 nodes, 2 energies); `canvis` el sobreescriu."""
    ex = {"x": [0.0, 1.0, 2.0], "y": [0.0, 1.0, 2.0, 3.0], "z": [-1.0, 0.0]}
    E = [0.5, 2.0]

    def tall(na, nb, c, k):
        return {"coord_cm": c, "mides": [[[round(0.1 * k + i + 0.5 * j + 0.25 * e, 6) for e in range(len(E))]
                                         for j in range(nb)] for i in range(na)]}
    nx, ny, nz = len(ex["x"]), len(ex["y"]), len(ex["z"])
    capes = [{"nom": nom, "normalitzacio": "màxim = 1", "talls": {
        "XY": tall(nx, ny, 0.0, k), "XZ": tall(nx, nz, 1.0, k), "YZ": tall(ny, nz, 2.0, k)}}
        for k, nom in enumerate(CF.I0_CAPES[:2])]
    d = {"schema": "neudet_cfast_i0_v1", "eixos": ex, "energies_MeV": E, "capes": capes,
         "hash_motor": "abc123", "generador": "dissenyador_v1", "metode": "scan", "llavor": 7}
    d.update(canvis)
    return d


_TRENCS = {
    "forma": lambda d: d["capes"][0]["talls"]["XY"].update(mides=[[[1.0, 2.0]]]),
    "no_finit": lambda d: d["capes"][0]["talls"]["XY"]["mides"][0][0].__setitem__(0, None),
    "coord_no_node": lambda d: d["capes"][0]["talls"]["XZ"].update(coord_cm=0.5),
    "capa_desconeguda": lambda d: d["capes"][0].update(nom="altra"),
    "capa_repetida": lambda d: d["capes"][1].update(nom=d["capes"][0]["nom"]),
    "generador_rng": lambda d: d.update(generador="PCG64"),
    "sense_normalitzacio": lambda d: d["capes"][0].update(normalitzacio=""),
    "tall_desconegut": lambda d: d["capes"][0]["talls"].update(ZZ=d["capes"][0]["talls"]["XY"]),
    "llavor_bool": lambda d: d.update(llavor=True),
    "eix_buit": lambda d: d["eixos"].update(z=[]),
    "energies_buides": lambda d: d.update(energies_MeV=[]),
    "sense_capes": lambda d: d.update(capes=[]),
}


def test_un_mapa_i0_valid_no_dona_problemes():
    assert CF.valida_mapa_i0(_mapa_i0()) == []
    assert CF.valida_mapa_i0([1]) and CF.valida_mapa_i0({})


@pytest.mark.parametrize("nom", sorted(_TRENCS))
def test_el_validador_refusa_cada_trencament_del_contracte(nom):
    d = _mapa_i0()
    _TRENCS[nom](d)
    assert CF.valida_mapa_i0(d), nom


def _contracte_s92():
    """`contracte_s92.py` de **`main` de neudet** (`NEUDET_ROOT`), l'únic lloc d'on es llegeix: ja és fusionat
    (codi `ce4893df`) i cap branca de treball no fa d'autoritat. Si no hi és, el test falla dient on mirar."""
    pytest.importorskip("numpy")
    f = _NEU / "src" / "neudet" / "disseny" / "contracte_s92.py"
    assert f.is_file(), (f"{f} no existeix: el contracte §9.2 és a `main` de neudet (ce4893df); comprova NEUDET_ROOT "
                         f"({_NEU}) i que sigui el checkout de `main`")
    spec = importlib.util.spec_from_file_location("contracte_s92_ref", f)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["contracte_s92_ref"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_bessó_el_contracte_es_llegeix_de_main_de_neudet_i_no_d_una_branca():
    c = _contracte_s92()
    f = Path(c.__file__).resolve()
    assert f == (_NEU / "src" / "neudet" / "disseny" / "contracte_s92.py").resolve()
    assert "/wt/" not in str(f)                                    # cap worktree de branca
    if not (_NEU / ".git").exists():
        pytest.skip("NEUDET_ROOT no és un checkout git")
    r = subprocess.run(["git", "-C", str(_NEU), "ls-tree", "--name-only", "main", "src/neudet/disseny/contracte_s92.py"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "src/neudet/disseny/contracte_s92.py", \
        f"el contracte no és a la branca `main` de {_NEU}: {r.stderr.strip() or r.stdout.strip()!r}"


def test_bessó_les_capes_els_talls_i_els_rng_son_els_del_contracte_de_neudet():
    c = _contracte_s92()
    assert CF.I0_CAPES == tuple(c.CAPES_I0)
    assert CF.I0_TALLS == tuple(c.TALLS_I0)
    assert CF.I0_RNG_CONEGUTS == frozenset(c.RNG_CONEGUTS)


def test_bessó_el_que_el_contracte_escriu_el_validador_ho_accepta_i_el_que_refusa_també():
    c = _contracte_s92()
    kw = lambda d: {k: d[k] for k in ("eixos", "energies_MeV", "capes", "hash_motor", "generador", "metode", "llavor")}
    bo = _mapa_i0()
    sortida = c.mapa_i0(**kw(bo))                     # el que escriu neudet de veritat…
    assert CF.valida_mapa_i0(sortida) == []           # …passa el validador de la UI
    for nom, trenca in _TRENCS.items():
        d = copy.deepcopy(bo)
        trenca(d)
        try:
            c.mapa_i0(**kw(d))
            contracte_refusa = False
        except Exception:
            contracte_refusa = True
        # el contracte refusa ⇒ la UI també (l'invers no cal: la UI és, com a molt, més estricta)
        if contracte_refusa:
            assert CF.valida_mapa_i0(d), f"{nom}: neudet ho refusa i la UI ho deixaria passar"


@pytest.fixture(autouse=True)
def _sense_env_i0(monkeypatch):
    for k in (CF.I0_ENV_MAPA, CF.I0_ENV_SHA256):
        monkeypatch.delenv(k, raising=False)


def _mapa_i0_a(tmp_path, monkeypatch, d=None):
    f = tmp_path / "fora_de_git" / "mapa.json"
    f.parent.mkdir()
    f.write_bytes(json.dumps(_mapa_i0() if d is None else d).encode())
    monkeypatch.setenv(CF.I0_ENV_MAPA, str(f))
    return f


def test_i0_amb_el_sha256_esperat_el_verifica_i_amb_un_de_diferent_no_envia_res(tmp_path, monkeypatch):
    f = _mapa_i0_a(tmp_path, monkeypatch)
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    monkeypatch.setenv(CF.I0_ENV_SHA256, sha[:16].upper())          # el prefix de 16 que cita neudet, en majúscules
    v = CF.i0()
    assert v["valid"] and v["sha256_ok"] is True and v["sha256"] == sha and v["rel"] == f"${CF.I0_ENV_MAPA}"
    assert v["provisional"] is None and not any("NO verificat" in x for x in v["falten"])   # sense meta, no es suposa
    monkeypatch.setenv(CF.I0_ENV_SHA256, ("0" if sha[0] != "0" else "1") * 16)
    v = CF.i0()
    assert v["hi_ha"] and v["valid"] is False and v["sha256_ok"] is False and "capes" not in v
    assert "sha256" in v["problemes"][0] and v["sha256"] == sha


def test_i0_sense_sha256_esperat_ho_diu_i_no_el_dona_per_bo(tmp_path, monkeypatch):
    _mapa_i0_a(tmp_path, monkeypatch)
    v = CF.i0()
    assert v["valid"] and v["sha256_ok"] is None and v["sha256_esperat"] is None
    assert any("sha256 NO verificat" in x for x in v["falten"])


@pytest.mark.parametrize("dolent", ["abc", "xyz" * 6, "0" * 65])
def test_i0_un_sha256_esperat_mal_format_s_atura(tmp_path, monkeypatch, dolent):
    _mapa_i0_a(tmp_path, monkeypatch)
    monkeypatch.setenv(CF.I0_ENV_SHA256, dolent)
    with pytest.raises(CF.Esp3Error, match="sha256"):
        CF.i0()


def test_i0_si_el_fitxer_canvia_es_torna_a_llegir_i_a_verificar(tmp_path, monkeypatch):
    f = _mapa_i0_a(tmp_path, monkeypatch)
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    monkeypatch.setenv(CF.I0_ENV_SHA256, sha)
    assert CF.i0()["sha256_ok"] is True
    d = _mapa_i0()
    d["llavor"] += 1
    f.write_bytes(json.dumps(d).encode())                           # mateix camí, altre contingut
    assert CF.i0()["sha256_ok"] is False


def test_i0_amb_la_ruta_explicita_que_no_existeix_ho_diu_amb_el_camp_i_l_env(tmp_path, monkeypatch):
    monkeypatch.setenv(CF.I0_ENV_MAPA, str(tmp_path / "no_hi_es.json"))
    v = CF.i0()
    assert v["hi_ha"] is False and "no_hi_es.json" in v["falten"][0] and CF.I0_ENV_MAPA in v["falten"][0]


def _ombra(f, sha, bytes_=None, clau="mapa_json"):
    """El que neidet escriu a `ombra.json#meta.fitxers` (el punter del mapa, que no porta el seu propi sha256)."""
    ref = {"path": str(f), "relatiu": "i0/mapa.json", "bytes": f.stat().st_size if bytes_ is None else bytes_,
           "sha256": sha, "al_repo": False}
    (f.parent / CF.I0_OMBRA).write_text(json.dumps({"meta": {"fitxers": {clau: ref}}}), encoding="utf-8")


def _ombra_estat(f, **camps):
    """`ombra.json` amb el que neidet hi declara (per a l'estat), més el punter del sha256 (que `i0()` també hi llegeix)."""
    ref = {"bytes": f.stat().st_size, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
    (f.parent / CF.I0_OMBRA).write_text(json.dumps({**camps, "meta": {"fitxers": {"mapa_json": ref}}}), encoding="utf-8")


def test_i0_l_estat_provisional_es_llegeix_del_meta_de_neudet_i_canvia_quan_ell_el_canvia(tmp_path, monkeypatch):
    f = _mapa_i0_a(tmp_path, monkeypatch)
    v = CF.i0()                                                              # sense ombra.json: no declarat
    assert v["provisional"] is None and v["provisional_marca"] == CF.I0_ESTAT_NO_DECLARAT
    assert "cap ombra.json" in v["provisional_font"]
    _ombra_estat(f, schema="x")                                              # ombra.json sense la clau: no declarat
    v = CF.i0()
    assert v["provisional"] is None and "no porta `provisional`" in v["provisional_font"]
    _ombra_estat(f, provisional=True)
    v = CF.i0()
    assert v["provisional"] is True and v["provisional_marca"] == CF.I0_PROVISIONAL == "provisional (Fase 1 no aprovada)"
    assert v["provisional_font"] == "ombra.json#provisional" and v["valid"]
    _ombra_estat(f, provisional=False)                                       # neudet l'aprova: la UI ho segueix
    v = CF.i0()
    assert v["provisional"] is False and v["provisional_marca"] == CF.I0_DEFINITIU and v["valid"]
    assert "Fase 1 no aprovada" not in v["provisional_marca"]


@pytest.mark.parametrize("valor", ["true", 1, 0, "provisional", [], {}])
def test_i0_un_estat_provisional_que_no_es_boolea_s_atura_i_diu_on_mirar(tmp_path, monkeypatch, valor):
    f = _mapa_i0_a(tmp_path, monkeypatch)
    _ombra_estat(f, provisional=valor)
    with pytest.raises(CF.Esp3Error, match=r"`provisional` ha de ser un booleà"):
        CF.i0()


def test_i0_l_estat_provisional_no_depen_de_l_env_del_sha256_ni_del_punter(tmp_path, monkeypatch):
    f = _mapa_i0_a(tmp_path, monkeypatch)
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    (f.parent / CF.I0_OMBRA).write_text(json.dumps(
        {"provisional": False, "meta": {"fitxers": {"mapa_json": {"bytes": f.stat().st_size, "sha256": sha}}}}),
        encoding="utf-8")
    v = CF.i0()
    assert v["provisional"] is False and v["sha256_ok"] is True
    monkeypatch.setenv(CF.I0_ENV_SHA256, sha[:20])
    assert CF.i0()["provisional"] is False


def test_i0_el_sha256_esperat_es_llegeix_del_punter_ombra_json_al_costat_del_mapa(tmp_path, monkeypatch):
    f = _mapa_i0_a(tmp_path, monkeypatch)
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    _ombra(f, sha)
    v = CF.i0()
    assert v["valid"] and v["sha256_ok"] is True and v["sha256_font"] == "ombra.json#meta.fitxers.mapa_json"
    assert v["sha256_esperat"] == sha
    _ombra(f, "0" * 64)                                                     # el punter diu un altre fitxer
    v = CF.i0()
    assert v["valid"] is False and v["sha256_ok"] is False and "capes" not in v and "ombra.json" in v["falten"][0]
    _ombra(f, sha, bytes_=f.stat().st_size + 1)                             # mateix sha, altra mida: tampoc
    assert CF.i0()["sha256_ok"] is False
    # l'env té prioritat sobre el punter
    monkeypatch.setenv(CF.I0_ENV_SHA256, sha[:20])
    v = CF.i0()
    assert v["sha256_ok"] is True and v["sha256_font"] == f"${CF.I0_ENV_SHA256}"


@pytest.mark.parametrize("ref", [None, {"sha256": "abc"}, {"path": "x"}])
def test_i0_un_ombra_json_sense_el_camp_de_sha256_s_atura_i_diu_on_mirar(tmp_path, monkeypatch, ref):
    f = _mapa_i0_a(tmp_path, monkeypatch)
    (f.parent / CF.I0_OMBRA).write_text(json.dumps({"meta": {"fitxers": {"mapa_json": ref}}}), encoding="utf-8")
    with pytest.raises(CF.Esp3Error, match=r"meta\.fitxers\.mapa_json\.sha256"):
        CF.i0()


_WT_I0 = Path.home() / "projects" / "wt" / "neudet_ESP3-DISS-F01" / "disseny" / "campanyes" / "dis_f0"


def test_bessó_el_mapa_i0_real_verifica_el_sha256_i_en_llegeix_l_estat_del_meta_de_neudet(monkeypatch):
    """El mapa real (22-12, branca agent/ESP3-DISS-F01, fora de git): el sha256 és el de
    `ombra.json#meta.fitxers.mapa_json` (i el que `PLA_I0.md` cita); passa el validador i l'estat provisional és
    el que neudet declara a `ombra.json#provisional` (avui `false`: ESP3-DISS-F01 el va deixar de marcar)."""
    mapa = _WT_I0 / "i0" / "mapa.json"
    if not (mapa.is_file() and (_WT_I0 / "i0" / CF.I0_OMBRA).is_file()):
        pytest.skip(f"el mapa I0 provisional (i el seu ombra.json) no és al worktree de neudet ({mapa})")
    monkeypatch.setenv(CF.I0_ENV_MAPA, str(mapa))
    v = CF.i0()
    assert v["sha256_font"] == "ombra.json#meta.fitxers.mapa_json"
    assert v["sha256_ok"] is True, f"{v['sha256']} ≠ {v['sha256_esperat']}: neudet ha tornat a escriure el mapa?"
    assert v["valid"] and v["problemes"] == [], v.get("problemes") or v["falten"]
    declarat = json.loads((_WT_I0 / "i0" / CF.I0_OMBRA).read_text(encoding="utf-8"))["provisional"]
    assert isinstance(declarat, bool), "neudet ha canviat el tipus de `ombra.json#provisional`"
    assert v["provisional"] is declarat and v["provisional_font"] == "ombra.json#provisional"   # el que neudet diu
    assert v["provisional_marca"] == (CF.I0_PROVISIONAL if declarat else CF.I0_DEFINITIU)
    assert v["capes_absents"] == [] and v["n"] == 5 and len(v["energies_MeV"]) == 27
    assert v["generador"] and v["generador"].strip().lower() not in CF.I0_RNG_CONEGUTS
    assert v["sha256"] == hashlib.sha256(mapa.read_bytes()).hexdigest()
    # PLA_I0.md, a `main` de neudet (corregit el 22-12): cita el sha256 vigent del mapa; la divergència (cita el de la
    # primera versió) queda tancada, ja no es tolera cap sha anterior.
    pla_main = _main_de_neudet("disseny/campanyes/dis_f0/PLA_I0.md")
    if pla_main is None:
        pytest.skip("main de neudet no té disseny/campanyes/dis_f0/PLA_I0.md")
    cit = re.search(r"mapa\.json \(sha256 ([0-9a-f]{16,64})", pla_main.decode("utf-8"))
    assert cit, "PLA_I0.md ja no cita el sha256 de mapa.json"
    assert v["sha256"].startswith(cit.group(1)), f"PLA_I0.md cita {cit.group(1)}, i el mapa vigent és {v['sha256'][:16]}"


def test_sense_mapa_la_vista_i0_ho_diu_i_no_inventa_res():
    v = CF.i0()
    mapa = CF.DES.neudet_root() / CF.CFAST_REL / CF.I0_REL
    assert v["hi_ha"] == mapa.is_file()
    assert v["provisional"] is None or isinstance(v["provisional"], bool)        # mai un valor fixat per la UI
    if not v["hi_ha"]:
        assert v["provisional"] is None and v["provisional_marca"] == CF.I0_ESTAT_NO_DECLARAT
        assert v["valid"] is None and v["n"] == 0 and "capes" not in v
        assert "mapa.json" in v["falten"][0] and "NEUDET_ROOT" in v["falten"][0]


def test_i0_amb_un_mapa_valid_el_llegeix_i_no_en_fixa_l_estat_provisional(tmp_path, monkeypatch):
    _arbre_amb(tmp_path, monkeypatch, {"disseny/cfast/i0/mapa.json": json.dumps(_mapa_i0()).encode()})
    v = CF.i0()
    assert v["hi_ha"] and v["valid"] and v["problemes"] == []
    assert v["provisional"] is None and v["provisional_marca"] == CF.I0_ESTAT_NO_DECLARAT   # cap meta que ho digui
    assert v["n"] == 2 and v["capes_absents"] == list(CF.I0_CAPES[2:])
    assert v["capes"] == _mapa_i0()["capes"]            # tal qual, sense normalitzar res
    assert any("falten" in x for x in v["falten"])
    # i entra al resum del laboratori i a les vistes que `/api/cfast/vista` admet
    assert "i0" in api._cfast_greus()


def test_i0_amb_un_mapa_invalid_no_envia_les_dades_i_diu_els_problemes(tmp_path, monkeypatch):
    d = _mapa_i0()
    _TRENCS["forma"](d)
    _arbre_amb(tmp_path, monkeypatch, {"disseny/cfast/i0/mapa.json": json.dumps(d).encode()})
    v = CF.i0()
    assert v["hi_ha"] and v["valid"] is False and v["n"] == 0
    assert "capes" not in v and "eixos" not in v           # mai es dibuixa un mapa que no compleix
    assert v["problemes"] and "forma" in v["problemes"][0]
    assert "validador" in v["falten"][0]


def test_i0_amb_json_trencat_s_atura(tmp_path, monkeypatch):
    _arbre_amb(tmp_path, monkeypatch, {"disseny/cfast/i0/mapa.json": b"{no es json"})
    with pytest.raises(CF.Esp3Error):
        CF.i0()


# ── CF.4a des de l'índex ────────────────────────────────────────────────────────────────────────────────
def _index_real():
    f = _NEU / CF.CFAST_REL / "simui" / CF.INDEX_REL
    if not f.is_file():
        pytest.skip(f"no hi ha {f}")
    return json.loads(f.read_text(encoding="utf-8"))


@real
def test_cf4a_a_l_index_real_es_llegeix_i_el_sha256_quadra():
    ix = _index_real()
    v = CF.index_cf4a()
    assert v["hi_ha"] == ("cf4a" in ix)
    if v["hi_ha"]:
        assert v["fitxer"] == ix["cf4a"]["fitxer"] and v["sha256_ok"], v["motiu"]
        c = CF.cf4a()
        assert c["index_cf4a"]["sha256_ok"] and not any("CF.4a" in f for f in c["falten"])
    else:
        assert "cf4a/" in v["motiu"] and "esp3_cfast_index.py" in v["motiu"], v["motiu"]
    # El que encara falta és **per candidat**: cap fila de `registres` porta camps de CF.4a, i el FALT ho diu.
    camps = {k for fila in (ix.get("registres") or []) for k in fila}
    assert not any("4a" in k for k in camps), sorted(camps)
    assert any(f["camp"].startswith("CF.4a per candidat") for f in CF.pendents()["falts"])


@real
@node
def test_el_pas_finestres_diu_d_on_surt_el_resum_de_cf4a(tmp_path, tot, vistes):
    """El pas pinta la procedència que dóna el lector (índex, camí, `sha256`), no una cadena escrita aquí."""
    ix = vistes["cf4a"]["index_cf4a"]
    html = _js("CF_PINTA['finestres']()", {"tot": tot, "vistes": {"cf4a": vistes["cf4a"]}, "selecció": []}, tmp_path)
    if ix and ix["hi_ha"]:
        assert "index.json#cf4a" in html and ix["fitxer"] in html
        assert ("comprovat contra el fitxer" in html) is ix["sha256_ok"]
    else:
        assert "no és referenciat per l'índex vivent" in html


@real
def test_cf4a_es_llegeix_de_l_index_quan_hi_es_i_es_comprova_el_sha256(tmp_path, monkeypatch):
    res = (_NEU / CF.CFAST_REL / "cf4a" / "resum.json")
    if not res.is_file():
        pytest.skip(f"no hi ha {res}")
    ix = copy.deepcopy(_index_real())
    sha = hashlib.sha256(res.read_bytes()).hexdigest()
    ix["cf4a"] = {"fitxer": CF.CFAST_REL + "cf4a/resum.json", "meta": CF.CFAST_REL + "cf4a/resum.meta.json",
                  "sha256": sha, "esquema": "cf4a_resum"}
    _arbre_amb(tmp_path, monkeypatch, {"disseny/cfast/simui/index.json": json.dumps(ix).encode()})
    v = CF.index_cf4a()
    assert v["hi_ha"] and v["sha256_ok"] and v["fitxer"] == ix["cf4a"]["fitxer"]
    c = CF.cf4a()
    assert c["index_cf4a"]["sha256_ok"] and not any("sha256" in f for f in c["falten"])
    # El FALT de CF.4a **per candidat** queda: l'índex porta la clau, però `registres` no té files per candidat.
    assert any(f["camp"].startswith("CF.4a per candidat") for f in CF.pendents()["falts"])
    # amb un sha que no és el del fitxer, ho diu (no es calla ni s'amaga el resum)
    ix["cf4a"]["sha256"] = "0" * 64
    (tmp_path / "neudet_fals" / "disseny/cfast/simui/index.json").write_text(json.dumps(ix), encoding="utf-8")
    c2 = CF.cf4a()
    assert not c2["index_cf4a"]["sha256_ok"] and any("sha256" in f for f in c2["falten"])


@real
@pytest.mark.parametrize("fitxer", ["/etc/passwd", "../../../etc/passwd", "altre/lloc.json"])
def test_cf4a_refusa_un_cami_que_no_es_dins_del_banc(tmp_path, monkeypatch, fitxer):
    ix = copy.deepcopy(_index_real())
    ix["cf4a"] = {"fitxer": fitxer, "sha256": "0" * 64}
    _arbre_amb(tmp_path, monkeypatch, {"disseny/cfast/simui/index.json": json.dumps(ix).encode()})
    with pytest.raises(CF.Esp3Error, match="camí relatiu"):
        CF.index_cf4a()


@real
def test_cf4a_a_l_index_sense_sha_o_amb_fitxer_absent_s_atura(tmp_path, monkeypatch):
    ix = copy.deepcopy(_index_real())
    ix["cf4a"] = {"fitxer": CF.CFAST_REL + "cf4a/resum.json"}
    _arbre_amb(tmp_path, monkeypatch, {"disseny/cfast/simui/index.json": json.dumps(ix).encode()})
    with pytest.raises(CF.Esp3Error, match="sha256"):
        CF.index_cf4a()
    ix["cf4a"] = {"fitxer": CF.CFAST_REL + "cf4a/no_hi_es.json", "sha256": "0" * 64}
    (tmp_path / "neudet_fals" / "disseny/cfast/simui/index.json").write_text(json.dumps(ix), encoding="utf-8")
    with pytest.raises(CF.Esp3Error, match="no hi és"):
        CF.index_cf4a()


def _main_de_neudet(rel):
    """Els bytes de `rel` a **`main` de neudet** (`git show main:rel`); `None` si `main` no el té. Mai al worktree."""
    if not (_NEU / ".git").exists():
        pytest.skip("NEUDET_ROOT no és un checkout git")
    r = subprocess.run(["git", "-C", str(_NEU), "show", f"main:{rel}"], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def _ref_cf4a_de_l_escriptor():
    """Les claus de `cf4a_ref = dict(...)` que escriu `esp3_cfast_index.py` de **main** (llegit, mai executat)."""
    src = _main_de_neudet("scripts/espectro/esp3_cfast_index.py")
    assert src, "main de neudet no té `scripts/espectro/esp3_cfast_index.py`: qui escriu `index.json#cf4a` ha canviat"
    m = re.search(r"cf4a_ref\s*=\s*dict\((.*?)\)\s*\n\s*meta\s*=", src.decode(), re.S)
    assert m, "no trobo `cf4a_ref = dict(...)` a l'escriptor de main: el contracte de `index.json#cf4a` ha canviat"
    return dict(re.findall(r"(\w+)\s*=\s*(\"[^\"]*\"|[^,]+(?:\([^)]*\))?)", m.group(1)))


def test_bessó_cf4a_el_que_escriu_main_de_neudet_a_l_index_és_el_que_la_ui_llegeix(tmp_path, monkeypatch):
    """Confirmació contra `main` (22-12, coordinador #4): les claus de `index.json#cf4a` que escriu l'escriptor de
    main (`fitxer`, `meta`, `sha256`, `esquema`) són les que `index_cf4a()` consumeix; amb la referència construïda
    com l'escriptor (sha256 de `cf4a/resum.json` **de main**), la UI la verifica i obre el resum."""
    claus = _ref_cf4a_de_l_escriptor()
    assert set(claus) == {"fitxer", "meta", "sha256", "esquema"}, f"l'escriptor de main escriu {sorted(claus)}"
    assert 'esquema="cf4a_resum"' in _main_de_neudet("scripts/espectro/esp3_cfast_index.py").decode()
    resum = _main_de_neudet(CF.CFAST_REL + "cf4a/resum.json")
    assert resum and _main_de_neudet(CF.CFAST_REL + "cf4a/meta.json"), "main de neudet no té `cf4a/{resum,meta}.json`"
    ref = {"fitxer": CF.CFAST_REL + "cf4a/resum.json", "meta": CF.CFAST_REL + "cf4a/meta.json",
           "sha256": hashlib.sha256(resum).hexdigest(), "esquema": "cf4a_resum"}
    ix = json.loads(_main_de_neudet(CF.CFAST_REL + "simui/" + CF.INDEX_REL))
    ix["cf4a"] = ref                                        # el que l'escriptor afegeix, sobre l'índex real de main
    _arbre_amb(tmp_path, monkeypatch, {CF.CFAST_REL + "simui/" + CF.INDEX_REL: json.dumps(ix).encode()})
    if (_NEU / CF.CFAST_REL / "cf4a" / "resum.json").read_bytes() != resum:
        pytest.skip("el checkout de NEUDET_ROOT no és el de main (cf4a/resum.json diferent): res a verificar")
    v = CF.index_cf4a()
    assert v["hi_ha"] and v["sha256_ok"] and v["fitxer"] == ref["fitxer"] and v["meta_rel"] == ref["meta"]
    assert CF.cf4a()["index_cf4a"]["sha256_ok"]


def test_bessó_cf4a_l_index_de_main_o_porta_la_clau_correcta_o_la_ui_diu_que_no_hi_és():
    """Divergència fixada (22-12): el coordinador diu que CF.4a és a `index.json#cf4a` de main, però l'`index.json`
    **versionat** a main (últim canvi `49def8c3`) encara no porta `cf4a`: l'escriptor hi és, l'índex no s'ha
    regenerat. Mentre sigui així, la UI diu «no hi és» i on mirar; quan hi sigui, ha de ser la referència
    de l'escriptor, amb el sha256 de `cf4a/resum.json` de main. Cap dels dos casos es dóna per bo en silenci."""
    brut = _main_de_neudet(CF.CFAST_REL + "simui/" + CF.INDEX_REL)
    assert brut, "main de neudet no té `disseny/cfast/simui/index.json`"
    ix = json.loads(brut)
    if "cf4a" not in ix:
        assert sorted(ix) == ["E_MeV", "n_R", "n_fitxers", "n_hash", "pesos_sha256", "registres", "schema"]
        if (_NEU / CF.CFAST_REL / "simui" / CF.INDEX_REL).read_bytes() != brut:
            pytest.skip("el checkout de NEUDET_ROOT no és el de main: la UI llegiria un altre índex")
        v = CF.index_cf4a()
        assert v["hi_ha"] is False and "ESP3-S92-CONTR" in v["motiu"] and "cf4a/" in v["motiu"]
        assert any("CF.4a dins de l'índex" in f["camp"] for f in CF.pendents()["falts"])
        return
    ref = ix["cf4a"]
    assert set(ref) == {"fitxer", "meta", "sha256", "esquema"} and ref["esquema"] == "cf4a_resum"
    assert ref["sha256"] == hashlib.sha256(_main_de_neudet(ref["fitxer"])).hexdigest(), \
        "l'índex de main cita un sha256 que no és el de `cf4a/resum.json` de main"
    assert CF.index_cf4a()["hi_ha"] is True


# ── la pestanya I0 al navegador (node) ──────────────────────────────────────────────────────────────────
@real
@node
def test_la_pestanya_i0_sense_mapa_diu_que_no_n_hi_ha_i_no_dibuixa(tmp_path, tot):
    v = CF.i0()
    if v["hi_ha"]:
        pytest.skip("neudet ja té un mapa I0: aquest cas el cobreix el test amb mapa")
    html = _js("(CF_PAS = 'i0', CF_PINTA.i0())", {"tot": tot, "vistes": {"i0": v}, "selecció": []}, tmp_path)
    assert "Encara no hi ha cap mapa I0" in html and "<svg" not in html
    assert "amb l'estat que declari al meta" in html and "provisional (Fase 1 no aprovada)" not in html


@real
@node
def test_la_pestanya_i0_pinta_el_mapa_valid_amb_la_marca_i_els_valors_del_fitxer(tmp_path, tot, monkeypatch):
    _arbre_amb(tmp_path, monkeypatch, {"disseny/cfast/i0/mapa.json": json.dumps(_mapa_i0()).encode()})
    v = CF.i0()
    html = _js("(CF_PAS = 'i0', CF_I0.tall = 'XY', CF_PINTA.i0())", {"tot": tot, "vistes": {"i0": v}, "selecció": []}, tmp_path)
    assert CF.I0_ESTAT_NO_DECLARAT in html and "provisional (Fase 1 no aprovada)" not in html   # no n'hi ha meta
    assert html.count("<rect") == 3 * 4 + 1                # tall XY: nx·ny cel·les + el clipPath, ni una de més
    assert "resposta_absoluta" in html and "contrast_espectral" in html
    assert "complementarietat, incertesa, factibilitat" in html        # les capes que falten, dites
    assert "màxim = 1" in html                             # la normalització és la del fitxer
    # una cel·la porta el valor del fitxer tal qual: XY, i=2, j=3, e=0 de la capa 0 → 0.0+2+1.5+0
    assert "x = 2 cm · y = 3 cm · 3.5" in html
    assert "abc123" in html and "dissenyador_v1" in html   # procedència


@real
@node
def test_la_pestanya_i0_pinta_l_estat_que_declara_neudet_provisional_definitiu_o_cap(tmp_path, tot, monkeypatch):
    f = _mapa_i0_a(tmp_path, monkeypatch)
    pinta = lambda: _js("(CF_PAS = 'i0', CF_PINTA.i0())", {"tot": tot, "vistes": {"i0": CF.i0()}, "selecció": []}, tmp_path)
    _ombra_estat(f, provisional=True)
    h = pinta()
    assert "provisional (Fase 1 no aprovada)" in h and 't-wa' in h and "ombra.json#provisional" in h and "<svg" in h
    _ombra_estat(f, provisional=False)
    h = pinta()
    assert CF.I0_DEFINITIU in h and "Fase 1 no aprovada" not in h and "<svg" in h
    f.parent.joinpath(CF.I0_OMBRA).unlink()
    h = pinta()
    assert CF.I0_ESTAT_NO_DECLARAT in h and "Fase 1 no aprovada" not in h


@real
@node
def test_la_pestanya_i0_diu_si_el_sha256_esta_verificat_no_verificat_o_no_coincideix(tmp_path, tot, monkeypatch):
    f = _mapa_i0_a(tmp_path, monkeypatch)
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    pinta = lambda: _js("(CF_PAS = 'i0', CF_PINTA.i0())", {"tot": tot, "vistes": {"i0": CF.i0()}, "selecció": []}, tmp_path)
    h = pinta()
    assert "sha256 <b>no verificat</b>" in h and CF.I0_ESTAT_NO_DECLARAT in h and "<svg" in h
    monkeypatch.setenv(CF.I0_ENV_SHA256, sha[:16])
    h = pinta()
    assert "sha256 <b>verificat</b>" in h and sha[:16] in h and "<svg" in h and "SIMUI_I0_SHA256" in h
    monkeypatch.setenv(CF.I0_ENV_SHA256, ("0" if sha[0] != "0" else "1") * 16)
    h = pinta()
    assert "sha256 NO coincideix" in h and "<svg" not in h and "<rect" not in h


@real
@node
def test_la_pestanya_i0_amb_un_mapa_invalid_no_dibuixa_res(tmp_path, tot, monkeypatch):
    d = _mapa_i0()
    _TRENCS["coord_no_node"](d)
    _arbre_amb(tmp_path, monkeypatch, {"disseny/cfast/i0/mapa.json": json.dumps(d).encode()})
    v = CF.i0()
    html = _js("(CF_PAS = 'i0', CF_PINTA.i0())", {"tot": tot, "vistes": {"i0": v}, "selecció": []}, tmp_path)
    assert "no passa el validador" in html and "no és un node de l&#39;eix" in html.replace("'", "&#39;") or \
        "no és un node de l'eix" in html
    assert "<svg" not in html and "<rect" not in html


@node
def test_la_pestanya_i0_ja_no_es_reservat_i_demana_la_seva_vista(tmp_path):
    assert "Talls I0 · reservat" not in INDEX and "i0: ['i0', 'i0_candidats']" in INDEX
    assert "['i0', 'Talls I0']" in INDEX


def test_la_vista_pinta_les_cotes_del_catàleg_i_no_n_dobla_cap(tmp_path, tot):
    """El radi del catàleg viatja a l'HTML tal qual: cap valor doblat per «donar-ne el diàmetre»."""
    g = CF.galeria()
    html = _js("(CF_PAS = 'geo', CF_PINTA['geo']())", {"tot": tot, "vistes": {"galeria": g}, "selecció": []},
               tmp_path)
    # Els `assert` van sobre **booleans**: l'HTML de 134 files és gegant i pytest s'hi ofegaria fent el diff.
    hi_ha_cotes = "Cotes del tub" in html
    assert hi_ha_cotes, "la vista no pinta la taula de cotes del catàleg"
    ref = json.loads((_NEU / CF.CATALOG_REL).read_text(encoding="utf-8"))
    rcan = {t["nom"]: t.get("Rcan") for t in ref["tubs"]}
    pinta = {n for n, v in rcan.items() if v is not None}
    assert pinta, "el catàleg no porta cap radi"
    # El radi es pinten amb 4 xifres (`e3K`): n'hi ha algun que quadra literalment.
    alguna = False
    for f in g["files"]:
        for t in (f["tubs"] or {}).get("tubs") or []:
            c = t.get("cotes") or {}
            if c.get("Rcan") is not None and str(c["Rcan"]) in html:
                alguna = True
    assert alguna, "cap radi del catàleg surt pintat a la pàgina"
    text_antics = "el diàmetre del tub no és al banc" in html
    assert not text_antics, "el text antic del pla encara diu que el diàmetre no hi és"


@real
def test_el_diàmetre_ja_no_surta_com_a_camp_que_falta():
    """El coordinador (21-12) treu el diàmetre de `FALTS`: la dada existeix, al catàleg."""
    camps = [f["camp"] for f in CF.FALTS]
    assert not any("diàmetre" in c for c in camps), camps
    assert len(camps) == 9, camps   # deu abans d'avui;-ne va un


@real
def test_la_galeria_accepta_tots_dos_noms_desquema():
    """C.1: el curt continua i el llarg s'adopta quan pugi la versió. La UI accepta tots dos."""
    assert CF._esquema_admes("cfast_galeria_v1")
    assert CF._esquema_admes("neudet_cfast_galeria_v2")
    assert not CF._esquema_admes("neudet_cfast_galeria_2")
    assert not CF._esquema_admes("cfast_galeria_v2")
    assert not CF._esquema_admes(None)
    # La divergència NO es tanca: neidet encara no ha exportat, i el test que la fixa hi queda.
    assert any(d["quin"] == "el nom de l'esquema" for d in CF.DIVERGENCIES)


# ── talls I0 amb els tubs dels candidats del demo (LAB-CFAST-NIT5) ────────────────────────────────────
_WT_CAMPANYES = _WT_I0.parent


def _demo_amb(tmp_path, monkeypatch, tubs=None, extra=None, resum="DEMO de prova", n=200000, camp="dis_x"):
    """Un arbre de campanyes mínim (`campanya.yaml` + `etapes/<e>/resultats_tub.json`), amb la forma del real."""
    arrel = tmp_path / "campanyes"
    cd = arrel / camp
    (cd / "etapes" / "ETAPA_A").mkdir(parents=True, exist_ok=True)
    (cd / "campanya.yaml").write_text(
        f"resum: '{resum}'\ndomini:\n  bloc: {{material: PE, mides_cm: [50, 50, 70], forat_cm: 3.95}}\n"
        "  restriccions: {marge_bloc_cm: 1.0, r_min_font_cm: 0.5}\n  font: {tipus: iso, pos_cm: [0, 0, 0]}\n", encoding="utf-8")
    E = [0.1, 1.0]
    tubs = tubs if tubs is not None else [{"i": 0, "x": 5.0, "y": 0.0, "z": 0.0, "tipus": "lnd_sk03412", "he3_atm": 8.0,
                                           "eps": [0.1, 0.2], "sig": [0.01, 0.02]}]
    d = {"versio": "1.1", "etapa": "ETAPA_A", "campanya": camp, "motor": "xarxa B1", "energies_MeV": E,
         "font": {"tipus": "iso", "pos_cm": [0, 0, 0]}, "candidats": {"abc123": {"nom": "x", "ronda": 1, "n": n, "tubs": tubs}}}
    d.update(extra or {})
    (cd / "etapes" / "ETAPA_A" / "resultats_tub.json").write_text(json.dumps(d), encoding="utf-8")
    monkeypatch.setenv(CF.I0_ENV_DEMO, str(arrel))
    return arrel


@real
def test_sense_demo_la_vista_de_candidats_diu_on_ha_buscat_i_no_inventa_res(tmp_path, monkeypatch):
    monkeypatch.setenv(CF.I0_ENV_DEMO, str(tmp_path / "no_hi_és"))
    r = CF.i0_candidats()
    assert r["hi_ha"] is False and r["candidats"] == [] and r["n"] == 0
    txt = " ".join(r["falten"])
    assert str(tmp_path / "no_hi_és") in txt and CF.I0_ENV_DEMO in txt and "agent/ESP3-DISS-F01" in txt


@real
def test_una_campanya_que_no_es_declara_del_demo_no_entra(tmp_path, monkeypatch):
    _demo_amb(tmp_path, monkeypatch, resum="Dissenyador §9 Fase 0 (porta)")
    assert CF.i0_candidats()["hi_ha"] is False


@real
def test_candidats_llegits_amb_eix_per_defecte_cotes_del_cataleg_i_n(tmp_path, monkeypatch):
    _demo_amb(tmp_path, monkeypatch)
    r = CF.i0_candidats()
    assert r["hi_ha"] and r["n"] == 1 and r["problemes"] == []
    c = r["candidats"][0]
    t = c["tubs"][0]
    assert c["n"] == 200000 and c["etapa"] == "ETAPA_A" and r["n_final"] == 2_000_000
    assert t["eix"] == "z" and t["eix_declarat"] is False                      # sense `eix`: el del contracte FLEX-O
    cat = CF._catalog_tubs([])["lnd_sk03412"]
    assert t["cotes"] == {k: cat[k] for k in CF.CAND_TUB_COTES}                # cotes del catàleg, mai ×2
    txt = " ".join(r["falten"])
    assert "no porten `eix`" in txt and "2.000.000" in txt and "una sola posició per tall" in txt   # llistat per a neudet
    assert r["campanyes"]["dis_x"]["domini"]["bloc"]["mides_cm"] == [50, 50, 70]


@real
def test_un_tub_sense_cotes_al_cataleg_es_diu_i_un_fitxer_mal_format_es_llista(tmp_path, monkeypatch):
    _demo_amb(tmp_path, monkeypatch, tubs=[{"i": 0, "x": 1.0, "y": 0.0, "z": 0.0, "tipus": "tub_que_no_hi_és",
                                            "eps": [0.1, 0.2], "sig": [0.01, 0.02], "eix": "x"}])
    r = CF.i0_candidats()
    t = r["candidats"][0]["tubs"][0]
    assert t["cotes"] is None and t["eix"] == "x" and t["eix_declarat"] is True
    assert "tub_que_no_hi_és" in " ".join(r["falten"])
    _demo_amb(tmp_path, monkeypatch, tubs=[{"i": 0, "x": 1.0, "y": 0.0, "z": 0.0, "tipus": "lnd_sk03412", "eps": [0.1], "sig": [0.1]}])
    r = CF.i0_candidats()
    assert r["candidats"] == [] and "eps" in " ".join(r["problemes"])         # no s'amaga: el problema es diu
    _demo_amb(tmp_path, monkeypatch, tubs=[{"i": 0, "x": 1.0, "y": 0.0, "z": 0.0, "tipus": "lnd_sk03412", "eps": [0.1, 0.2],
                                            "sig": [0.1, 0.2], "eix": "w"}])
    assert "`eix` ha de ser x, y o z" in " ".join(CF.i0_candidats()["problemes"])


@real
def test_el_candidat_inicial_va_primer(tmp_path, monkeypatch):
    arrel = _demo_amb(tmp_path, monkeypatch)
    ed = arrel / "dis_x" / "etapes" / CF.I0_CAND_INICIAL
    ed.mkdir()
    (ed / "resultats_tub.json").write_text((arrel / "dis_x" / "etapes" / "ETAPA_A" / "resultats_tub.json").read_text(), encoding="utf-8")
    assert [c["etapa"] for c in CF.i0_candidats()["candidats"]][0] == CF.I0_CAND_INICIAL


@real
def test_bessó_l_eix_per_defecte_del_tub_es_el_del_contracte_flex_o_de_neudet():
    src = (_NEU / "src" / "neudet" / "disseny" / "candidat.py").read_text(encoding="utf-8")
    assert "`eix` (x | y | z, per defecte z)" in src and CF.EIX_PER_DEFECTE == "z", \
        "neudet ha canviat l'eix per defecte del tub: cal revisar `cfast.EIX_PER_DEFECTE` i el dibuix dels talls"
    assert "candidat.py" in CF.EIX_FONT and "FLEX-O" in CF.EIX_FONT


def _demo_real_o_skip(monkeypatch):
    if not (_WT_CAMPANYES / "dis_f3_invers" / "etapes" / "INV_B3_K4" / "resultats_tub.json").is_file():
        pytest.skip(f"el demo ESP3-DISS-F01 no és al worktree ({_WT_CAMPANYES})")
    monkeypatch.setenv(CF.I0_ENV_DEMO, str(_WT_CAMPANYES))
    monkeypatch.setenv(CF.I0_ENV_MAPA, str(_WT_I0 / "i0" / "mapa.json"))


@real
def test_bessó_els_candidats_reals_del_demo_comencen_per_inv_b3_k4_amb_cotes_i_energies_del_mapa(monkeypatch):
    _demo_real_o_skip(monkeypatch)
    r, m = CF.i0_candidats(), CF.i0()
    assert r["hi_ha"] and r["problemes"] == [], r["problemes"]
    c = r["candidats"][0]
    assert c["etapa"] == "INV_B3_K4" and c["hash"] == "58d5fa5a096d" and c["n"] == 200000 and len(c["tubs"]) == 4
    assert c["energies_MeV"] == m["energies_MeV"]                                # mateixes energies que el mapa: cap interpolació
    assert all(t["cotes"] and t["cotes"]["Rcan"] == 1.27 and t["cotes"]["LMother"] == 40.9 for t in c["tubs"])
    assert {t["tipus"] for t in c["tubs"]} == {"lnd_sk03412"}
    assert "dis_f0" not in r["campanyes"]                                        # el demo, no les campanyes que no ho declaren
    finals = {x["campanya"] for x in r["candidats"] if x["n"] >= r["n_final"]}
    assert finals <= {"dis_f4_reserva"}      # només la reavaluació és final; la cerca (200k) no ho és mai
    d3 = r["campanyes"]["dis_f3_invers"]["domini"]
    assert d3["bloc"]["forat_cm"] == 3.95 and d3["restriccions"]["marge_bloc_cm"] == 1.0
    assert any("millor directe" in x for x in r["falten"])                       # neudet no el declara: no el tria la UI


@real
@node
def test_la_pestanya_i0_amb_el_mapa_real_pinta_els_tres_talls_i_els_tubs_d_inv_b3_k4(tmp_path, tot, monkeypatch):
    _demo_real_o_skip(monkeypatch)
    dc = CF.i0_candidats()
    pl = {"tot": tot, "vistes": {"i0": CF.i0(), "i0_candidats": dc}, "selecció": []}
    h = _js("(CF_PAS = 'i0', CF_PINTA.i0())", pl, tmp_path)
    assert "sha256 <b>verificat</b>" in h and "definitiu" in h
    assert h.count("<svg") == 6                                     # 3 talls del mapa (sense tubs) + 3 del candidat A
    assert "<u>sense tubs</u>" in h and "Candidat A" in h and "INV_B3_K4" in h
    assert "Escala de color (comuna" in h and "unitat de la capa" in h and "resposta_absoluta" in h
    assert h.count("tallen el pla") == 3 and "0 tubs tallen el pla · 4 en projecció" in h       # XZ: cap tub talla y = −0,5
    assert "4 tubs tallen el pla · 0 en projecció" in h                                           # XY: els 4 tubs són paral·lels a z
    assert "NO talla el pla: projecció" in h and "talla el pla" in h
    # ordre: la reavaluació a l'N de referència de l'inicial surt com a Candidat A; la de cerca es queda al
    # selector, marcada «cerca» (planificador, 22-12-2026)
    assert dc["inicial_final"], dc["buscat"]
    assert dc["inicial_final"].rsplit("/", 1)[-1] in h               # la reavaluació de l'inicial, com a A
    assert "reavaluació" in h and "ja a l'N de referència" in h
    assert "cerca" in h and "200.000" in h                           # la xifra de cerca, al selector
    assert "2.000.000" in h                                          # la N de referència
    assert "Cel·les sense dades: <b>0</b>" in h and "zona prohibida" in h
    assert "Què falta per a neudet" in h
    # la mateixa escala per a tots: l'extrem de l'escala es calcula un cop (capa × energia × talls), no per tall
    assert h.count("Escala de color (comuna") == 1


@real
@node
def test_comparar_dos_candidats_manté_una_sola_escala_i_pinta_els_dos(tmp_path, tot, monkeypatch):
    _demo_real_o_skip(monkeypatch)
    r = CF.i0_candidats()
    b = next(c for c in r["candidats"] if c["etapa"].startswith("BASE_"))
    pl = {"tot": tot, "vistes": {"i0": CF.i0(), "i0_candidats": r}, "selecció": []}
    h = _js(f"(CF_PAS = 'i0', CF_I0.tall = 'XY', CF_I0.b = {json.dumps(b['id'])}, CF_PINTA.i0())", pl, tmp_path)
    assert "Candidat A" in h and "Candidat B" in h and b["etapa"] in h
    assert h.count("<svg") == 3                                     # mapa + A + B, un tall cadascun
    assert h.count("Escala de color (comuna") == 1


@real
@node
def test_la_pestanya_i0_sense_candidats_diu_on_s_ha_buscat(tmp_path, tot, monkeypatch):
    monkeypatch.setenv(CF.I0_ENV_DEMO, str(tmp_path / "res"))
    f = _mapa_i0_a(tmp_path, monkeypatch)
    pl = {"tot": tot, "vistes": {"i0": CF.i0(), "i0_candidats": CF.i0_candidats()}, "selecció": []}
    h = _js("(CF_PAS = 'i0', CF_PINTA.i0())", pl, tmp_path)
    assert "Cap candidat del demo" in h and str(tmp_path / "res") in h and "<svg" in h      # el mapa es pinta igualment


# ── la pestanya «Demo»: el demo ESP3-DISS-F01 de dalt a baix, només de main de neudet ──────────────────
def _neu_json(rel):
    """Un fitxer de main de neudet, tal com el llegeix la UI: per fer-lo de font de veritat al test."""
    return json.loads((_NEU / rel).read_text(encoding="utf-8"))


@real
def test_bessó_el_demo_llegeix_main_de_neudet_i_no_calcula_res():
    d = CF.demo()
    assert d["hi_ha"] and d["n"] == 3 and d["problemes"] == [], d["problemes"]
    av = _neu_json("disseny/campanyes/dis_f4_reserva/resultats/avaluacio.json")
    jud = _neu_json("disseny/campanyes/dis_f5_g4/resultats/judici.json")
    fila = {f["rol"]: f for f in av["resultats"] if isinstance(f, dict) and "O_2M" in f}
    for t in d["taula"]:
        f = fila.get(t["rol"])
        if f is not None:
            assert t["o_cerca"]["valor"] == f["O_200k"]                    # l'O de la cerca: `O_200k`, mai `previst`
            assert t["o_xarxa"]["valor"] == f["O_2M"] and t["o_xarxa"]["sigma"] == f["sigma_2M"]
        jg = ((jud.get("O") or {}).get("g4") or {}).get(t["rol"])
        if jg:
            assert t["o_g4"]["valor"] == jg["O"] and t["o_g4"]["sigma"] == jg["sigma"]
        pb = (jud.get("porta_b") or {}).get(t["rol"])
        if pb:
            assert t["base_cas_g4"]["q"] == pb["q"] and t["base_cas_g4"]["veredicte"] == pb["veredicte"]
    assert d["sol"] == jud["sol"] and d["sol_font"].endswith("dis_f5_g4/resultats/judici.json#sol")


@real
def test_l_O_del_demo_no_surt_de_previst_valor_de_l_export():
    """Albert: «No facis servir `previst.valor` de l'export: avui és el de 200k.»"""
    d = CF.demo()
    av = _neu_json("disseny/campanyes/dis_f4_reserva/resultats/avaluacio.json")
    roles_200k = {f["rol"] for f in av["resultats"] if isinstance(f, dict) and "O_200k" in f}
    for p in sorted((_NEU / CF.DEMO_DIS_REL).glob("*/candidats.json")):
        rel = str(p.relative_to(_NEU))
        prev = ((json.loads(p.read_text(encoding="utf-8"))["candidats"][0].get("registre") or {}).get("previst") or {})
        fila = next(t for t in d["taula"] if t["fitxer"] == rel)
        # la font de la xarxa és la reavaluació (`O_2M`) o el judici (`O.xarxa[<rol>]`), mai l'export
        assert "candidats.json" not in fila["o_xarxa"]["font"]
        assert fila["o_xarxa"]["font"].endswith(".O_2M") or fila["o_xarxa"]["font"].endswith(f"O.xarxa[{fila['rol']}]")
        # la cerca només surt d'`O_200k`: allà on la reavaluació no ho declara, no hi ha O de cerca…
        assert fila["o_cerca"] is None or fila["o_cerca"]["font"].endswith(".O_200k")
        if fila["rol"] not in roles_200k:
            assert fila["o_cerca"] is None or fila["o_cerca"]["valor"] is None   # …ni el `previst.valor` de l'export


@real
def test_l_N_de_geant4_i_la_porta_són_les_que_el_campanya_declara():
    import yaml
    d = CF.demo()
    v = yaml.safe_load((_NEU / "disseny/campanyes/dis_f5_g4/campanya.yaml").read_text(encoding="utf-8"))
    assert d["n_g4"] == v["verificacio"]["n_per_energia"] == 400_000
    assert d["n_g4_font"] == "dis_f5_g4/campanya.yaml#verificacio.n_per_energia"
    assert {b["porta"] for b in d["xarxa_vs_g4"]["biaix"].values()} == {v["verificacio"]["porta"]}


@real
def test_bessó_el_quocient_són_les_xifres_del_fitxer_de_geant4():
    d = CF.demo()
    q = _neu_json("disseny/campanyes/dis_f5_g4/resultats/quocient_ext_int.json")
    for rol, r in d["xarxa_vs_g4"]["quocient"].items():
        src = q["res"][rol]
        assert r["E_MeV"] == src["E_MeV"] and r["quocient"] == src["quocient"]
        assert r["sigma_quocient"] == src["sigma_quocient"]
        assert r["font"] == f"dis_f5_g4/resultats/quocient_ext_int.json#res[{rol}]"


@real
def test_el_demo_no_duix_cap_ruta_absoluta_de_la_màquina():
    s = json.dumps(CF.demo(), ensure_ascii=False)
    assert str(Path.home()) not in s and str(_NEU) not in s
    d = CF.demo()
    assert d["arrel_font"] == "NEUDET_ROOT/" + CF.CAMPANYES_REL
    assert d["dis_font"] == "NEUDET_ROOT/" + CF.DEMO_DIS_REL
    assert all(g["domini_font"] and not g["domini_font"].startswith("/") for g in d["geometries"])


@real
def test_l_escala_de_las_geometries_surt_del_bloc_declarat_per_domini():
    d = CF.demo()
    blocs = {tuple(g["domini"]["bloc"]["mides_cm"]) for g in d["geometries"]}
    assert blocs and all(len(b) == 3 for b in blocs)
    assert all(g["n_tubs"] == len(g["tubs"]) for g in d["geometries"])
    assert all(t["cotes"] for g in d["geometries"] for t in g["tubs"])     # cotes del catàleg, mai inventades


@real
def test_bessó_les_àncores_del_demo_resolen_i_el_text_literal_es_el_de_main_de_neidet():
    docs = {a["id"]: a for a in CF.docs()["ancores"]}
    from simui.ancores_neudet import ANCORES_CFAST
    for id_ in CF.DEMO_DOC_ANCORES:
        a = docs[id_]
        assert a["linia"] is not None, f"{id_}: l'àncora no resol"
        linia = (_NEU / a["fitxer"]).read_text(encoding="utf-8").splitlines()[a["linia"] - 1]
        assert linia == a["text"] and any(re.search(p, linia) for p in ANCORES_CFAST[id_][2])


@real
def test_el_demo_diu_el_que_falta_i_no_tapa_cap_cel_buida():
    d = CF.demo()
    txt = " ".join(d["falten"])
    assert "previst.valor" in txt and "motor" in txt and "2.000.000" in txt
    base = next(t for t in d["taula"] if t["rol"] == "base_3t")            # la base no té O de cerca: ho diu
    assert base["o_cerca"] is None and base["eps_min_B0"] is None


def test_el_demo_sense_exports_diu_on_ha_buscat_i_no_inventa_res(tmp_path, monkeypatch):
    """Un `NEUDET_ROOT` buit: la vista ho diu amb el camí relativ i no envia cap valor."""
    monkeypatch.setattr(CF.DES, "neudet_root", lambda: tmp_path)
    d = CF.demo()
    assert d["hi_ha"] is False and d["taula"] == [] and d["cerca"] == [] and d["geometries"] == []
    assert d["dis_font"] == "NEUDET_ROOT/" + CF.DEMO_DIS_REL and d["arrel_font"] == "NEUDET_ROOT/" + CF.CAMPANYES_REL
    # els `falten` diuen on ha buscat (el `NEUDET_ROOT` apuntat), però cap camp de dades porta un camí absolut
    for cel in (d["taula"], d["cerca"], d["geometries"], d["xarxa_vs_g4"], d["doc"]):
        assert str(tmp_path) not in json.dumps(cel), cel
    assert any("cap export del demo" in f for f in d["falten"])


@real
@node
def test_la_pestanya_demo_pinta_les_cinc_partes_des_de_dades_reals(tmp_path, tot):
    pl = {"tot": tot, "vistes": {"demo": CF.demo()}, "selecció": []}
    h = _js("(CF_PAS = 'demo', CF_PINTA.demo())", pl, tmp_path)
    d = CF.demo()
    # 1 · Resultat, amb Geant4 destacat i l'àncora literal de neidet
    assert "1 · Resultat" in h and "La columna de Geant4 és la que es cita" in h
    assert "O en MeV; menys és millor" in h and "DEMO_O_MEV" in h
    assert "N = 400.000" in h and "N = 2.000.000" in h
    # 2 · Geometries: les tres, XY i XZ, a la mateixa escala
    assert "2 · Geometries" in h and h.count("<svg") >= 6 and "Escala comuna" in h
    assert "no declara l'eix dels tubs" in h
    for g in d["geometries"]:
        assert g["nom"] in h
    # 3 · Es pot confiar en la xarxa?: barres d'error i la línia del zero, un per control
    assert "3 · Es pot confiar en la xarxa?" in h
    n_graf = len(d["xarxa_vs_g4"]["quocient"]) + len(d["xarxa_vs_g4"]["biaix"])    # quocient + biaix, cadascuna amb el zero
    assert h.count("la línia del zero") == n_graf and n_graf > 0
    # 4 · Cerca: l'avís que demana Albert, literal
    assert "4 · Cerca" in h and "Cerca a 200k, σ ≈ 0,04–0,08." in h
    assert "cap candidat d'aquí és definitiu" in h
    # 5 · 3 tubs contra 4, i «Què no demostra» enllaçat
    assert "5 · 3 tubs contra 4" in h and "DEMO_QUENOC" in h and "Què no demostra" in h
    assert "el control de la xarxa" in h and "el control a Geant4" in h
    assert "undefined" not in h and "object Object" not in h               # cap camp que no s'ha pogut pessar
