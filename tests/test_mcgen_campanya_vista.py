"""test_mcgen_campanya_vista.py — la campanya com a conjunt (contracte simphy_ui.md §6, encàrrec CAMP-2).

Què es fixa
-----------
- Sense `campanya_ui.json`, el provisional de c04_draft: l'etapa declarada `S1` (amb `executada: false`,
  v1.27) i el cens `etapes_no_declarades` amb les dues que han corregut de veritat (xarxa B1 i la seva
  `_g4`), 10 i 2 files, `_g4` verifica `S1_draft`, el judici no és buit i el report PDF hi és.
- Amb un manifest real a la carpeta, el manifest guanya (còpia temporal), i un manifest incomplet es
  rebutja dient quin camp falta.
- La vista uneix `candidats.csv` i `resultats_tub.json` pel hash; els eixos de Pareto són els de
  `campanya.yaml`; un Pareto que no quadra amb el csv és un error que diu què.
- `fitxer()` només serveix dins de la campanya o els reports llistats; la resta és `Prohibit`.
Les etapes del cens es miren amb `_cens`; el repartiment el fixa `tests/test_etiq_no_decl.py`.
Sense neudet, els tests amb dades reals es salten.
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

from simui import campanya_vista as V  # noqa: E402
from simphy.mcgen import design as D  # noqa: E402
from simphy.mcgen import results_tub as RES  # noqa: E402

MOTIU = "campanya_ui.json encara no hi és (CAMP-2)"


@pytest.fixture(scope="module")
def c04():
    try:
        D.neudet_root()
    except D.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    try:
        return V.dir_de("c04_draft")
    except V.CampanyaError as e:
        pytest.skip(str(e))


def _copia(c04: Path, tmp_path: Path) -> Path:
    """Una còpia de c04_draft (el nom de la carpeta ha de ser el de la campanya, per als reports)."""
    dst = tmp_path / "c04_draft"
    shutil.copytree(c04, dst)
    return dst


def _provisional(c04: Path) -> dict:
    m = V.manifest_provisional(c04)
    return {k: v for k, v in m.items() if k not in ("provisional", "motiu")}


# ── el provisional, sobre c04 real ──────────────────────────────────────────

def test_provisional_de_c04_declara_S1_i_les_dues_etapes_son_al_cens(c04):
    """v1.27 (§13c): `campanya.yaml` declara `S1` i aquí no ha corregut; `S1_draft` i la seva `_g4` van al
    cens de nivell superior, mai a `etapes` (com fa neudet a `campanya_ui.json`)."""
    m = V.manifest_provisional(c04)
    assert m["provisional"] is True
    assert m["motiu"] == MOTIU
    assert [e["nom"] for e in m["etapes"]] == ["S1"]
    assert m["etapes"][0]["executada"] is False and m["etapes"][0]["candidats"] is None
    assert [e["nom"] for e in m["etapes_no_declarades"]] == ["S1_draft", "S1_draft_g4"]


def test_provisional_motors_i_comptes(c04):
    et = {e["nom"]: e for e in V.manifest_provisional(c04)["etapes_no_declarades"]}
    assert et["S1_draft"]["motor"] == "xarxa B1"
    assert et["S1_draft_g4"]["motor"] == "geant4"
    assert et["S1_draft"]["n_candidats"] == 8
    assert et["S1_draft_g4"]["n_candidats"] == 2
    # el csv de la xarxa té 10 files: les 2 de la cribratge descartades hi són (n_csv), no als 8
    assert et["S1_draft"]["n_csv"] == 10
    assert all(e["anterior"] is None for e in V.manifest_provisional(c04)["etapes_no_declarades"])


def test_provisional_g4_verifica_la_xarxa_del_mateix_nom(c04):
    et = {e["nom"]: e for e in V.manifest_provisional(c04)["etapes_no_declarades"]}
    assert et["S1_draft_g4"]["verifica"] == "S1_draft"
    assert et["S1_draft"]["verifica"] is None


def test_provisional_citable_i_figures(c04):
    et = {e["nom"]: e for e in V.manifest_provisional(c04)["etapes_no_declarades"]}
    assert et["S1_draft"]["citable"] is True
    assert et["S1_draft_g4"]["citable"] is True
    assert "etapes/S1_draft/figures/pareto.png" in et["S1_draft"]["figures"]


def test_provisional_judici_report_i_estat(c04):
    m = V.manifest_provisional(c04)
    assert m["estat"] == "draft"
    assert m["judici"] and "No és un resultat de disseny" in m["judici"]
    assert m["judici"].startswith("Flux provat")          # el títol «## Judici» no hi és
    assert m["definicio"] == {"yaml": "campanya.yaml", "md": "DEFINICIO.md"}
    assert m["certificacio"] == "comprova.json"
    pdfs = [r for r in m["report"] if r.endswith(".pdf")]
    assert pdfs == ["docs/site/report/2026-10-26_c04_draft.pdf"]
    assert (V.neudet_root() / pdfs[0]).is_file()


# ── el manifest real guanya ─────────────────────────────────────────────────

def test_el_manifest_real_guanya_i_conserva_camps_extra(c04, tmp_path):
    dst = _copia(c04, tmp_path)
    real = dict(_provisional(dst), generat_per="neudet-test")
    (dst / "campanya_ui.json").write_text(json.dumps(real, ensure_ascii=False), encoding="utf-8")
    m = V.manifest(dst)
    assert m["provisional"] is False
    assert m["generat_per"] == "neudet-test"
    assert V.vista(dst)["provisional"] is False


def test_manifest_sense_un_camp_obligatori_es_rebutja_dient_quin(c04, tmp_path):
    dst = _copia(c04, tmp_path)
    real = _provisional(dst)
    del real["judici"]
    (dst / "campanya_ui.json").write_text(json.dumps(real), encoding="utf-8")
    with pytest.raises(V.CampanyaError, match="judici"):
        V.manifest(dst)


def test_manifest_amb_una_etapa_sense_nom_es_rebutja(c04, tmp_path):
    dst = _copia(c04, tmp_path)
    real = _provisional(dst)
    real["etapes"][0].pop("nom")
    (dst / "campanya_ui.json").write_text(json.dumps(real), encoding="utf-8")
    with pytest.raises(V.CampanyaError, match="nom"):
        V.manifest(dst)


# ── la vista ────────────────────────────────────────────────────────────────

def _etapa(v: dict, nom: str) -> dict:
    return next(e for e in v["etapes"] if e["nom"] == nom)


def _cand(e: dict, nom: str) -> dict:
    return next(c for c in e["candidats"] if c["nom"] == nom)


def _cens(v: dict, nom: str) -> dict:
    """Una etapa del cens `etapes_no_declarades` (v1.27): les dades són les mateixes, el que canvia és on són."""
    return next(e for e in v["etapes_no_declarades"] if e["nom"] == nom)


def test_vista_uneix_csv_i_json_pel_hash(c04):
    """L'join csv ⋈ json pel hash, amb el manifest de neudet a la carpeta: des de `06de072` l'entrada del cens
    porta `resultats_tub` (és la mateixa `_etapa()` que la de flux), així que l'join es veu pel camí de veritat."""
    v = V.vista(c04)
    s1 = _cens(v, "S1_draft")
    assert len(s1["candidats"]) == 10
    amb = [c for c in s1["candidats"] if c["amb_tubs"]]
    assert len(amb) == 8
    doc = RES.load(c04 / "etapes" / "S1_draft" / "resultats_tub.json")
    for c in amb:
        assert c["tubs_n"] == len(doc["candidats"][c["hash"]]["tubs"])
    descartats = [c for c in s1["candidats"] if not c["amb_tubs"]]
    assert {c["nom"] for c in descartats} == {"8x11", "8x12"}
    assert all(c["ronda"].startswith("cribratge") for c in descartats)


def test_vista_valors_del_csv_i_rang_pareto(c04):
    s1 = _cens(V.vista(c04), "S1_draft")
    c = _cand(s1, "8x6")
    assert c["hash"] == "bcc538a35690"
    assert c["eps_mitja"] == pytest.approx(0.402766)
    assert c["cv"] == pytest.approx(0.110407)
    assert c["pareto_rang"] == 0 and c["robusta"] == 1
    assert c["n"] == 2000000
    assert _cand(s1, "8x10")["pareto_rang"] == 4


def test_vista_marca_els_candidats_verificats_a_geant4(c04):
    """L'enllaç `_g4` → etapa de la xarxa, pel camí del manifest: el seu cens porta `verificada_per` des de
    `06de072` (decret `7585843`) i `_de_6b_entrada` el tradueix igual que a `etapes[]`. Abans no hi era i
    l'enllaç només sortia pel camí provisional — la divergència escrita a `tests/test_etiq_no_decl.py`, ara tancada."""
    v = V.vista(c04)
    s1 = _cens(v, "S1_draft")
    # (1-12, traçabilitat: la ε de G4 porta el llindar de la seva etapa; aquest cens no el declara: «llindar no declarat», mai 0)
    g4 = [{"etapa": "S1_draft_g4", "eps_mitja": 0.463189,
           "llindar": {"llindar_keV": None, "etiqueta": "llindar no declarat", "font": "no declarat"}}]
    assert _cand(s1, "1x3_7x6")["g4"] == g4
    assert _cand(s1, "1x3_7x8")["g4"][0]["etapa"] == "S1_draft_g4"
    assert _cand(s1, "8x6")["g4"] == []
    # els de Geant4 són candidats de la seva etapa, amb les seves dades per tub
    assert all(c["amb_tubs"] for c in _cens(v, "S1_draft_g4")["candidats"])


def test_vista_no_avisa_de_divergencies_entre_csv_i_json(c04):
    assert not [a for a in V.vista(c04)["avisos"] if "no coincideixen" in a]


@pytest.fixture(scope="module")
def c2t():
    """Una campanya amb una etapa declarada **i** executada (`S1`, `S1_g4`): les que tenen csv al flux."""
    try:
        return V.dir_de("c0_2t0611")
    except V.CampanyaError as e:
        pytest.skip(str(e))


def test_pareto_eixos_vénen_de_campanya_yaml(c2t):
    p = V.vista(c2t)["pareto"]
    assert p["eixos"] == [{"metrica": "eps_mitja", "sentit": "max"}, {"metrica": "cv", "sentit": "min"}]
    assert p["motiu"] is None


def test_pareto_amb_sentit_desconegut_es_rebutja(c04, tmp_path):
    dst = _copia(c04, tmp_path)
    y = dst / "campanya.yaml"
    y.write_text(y.read_text().replace("pareto: [[eps_mitja, max], [cv, min]]",
                                       "pareto: [[eps_mitja, cap], [cv, min]]"))
    with pytest.raises(V.CampanyaError, match="cap"):
        V.vista(dst)


def test_pareto_amb_metrica_que_no_es_al_csv_es_rebutja(c2t, tmp_path):
    """Cal una campanya amb csv al flux: la mètrica es comprova contra les columnes d'aquests csv. A
    `c04_draft` ja no n'hi ha cap (les dues etapes són al cens), i allò que es fixa és el motiu."""
    dst = tmp_path / "c0_2t0611"
    shutil.copytree(c2t, dst)
    y = dst / "campanya.yaml"
    y.write_text(y.read_text().replace("- [eps_mitja, max]", "- [eps_inexistent, max]"), encoding="utf-8")
    with pytest.raises(V.CampanyaError, match="eps_inexistent"):
        V.vista(dst)


def test_vista_fa_servir_el_csv_si_json_i_csv_no_coincideixen(c04, tmp_path):
    """El json diu un `pareto_rang` que el csv desmenteix: manen les columnes del csv i ho diu en paraules.
    Es pot provar amb el manifest a la carpeta perquè l'entrada del cens porta `resultats_tub` (`06de072`)."""
    dst = _copia(c04, tmp_path)
    jp = dst / "etapes" / "S1_draft" / "resultats_tub.json"
    doc = json.loads(jp.read_text())
    doc["candidats"]["bcc538a35690"]["pareto_rang"] = 3          # el json diu 3; el csv, 0
    jp.write_text(json.dumps(doc))
    v = V.vista(dst)
    assert _cand(_cens(v, "S1_draft"), "8x6")["pareto_rang"] == 0
    assert any("pareto_rang" in a and "8x6" in a for a in v["avisos"])


def test_judici_de_pla_sense_seccio_es_null(c04, tmp_path):
    dst = _copia(c04, tmp_path)
    (dst / "PLA.md").write_text("# sense judici\n\n## Un altre\ntext\n")
    assert V.manifest_provisional(dst)["judici"] is None


# ── fitxers ─────────────────────────────────────────────────────────────────

def test_fitxer_dins_de_la_campanya_i_report_llistat(c04):
    assert V.fitxer(c04, "etapes/S1_draft/figures/pareto.png").is_file()
    pdf = V.fitxer(c04, "docs/site/report/2026-10-26_c04_draft.pdf")
    assert pdf.is_file() and pdf.suffix == ".pdf"
    assert V.tipus_de(pdf) == "application/pdf"


@pytest.mark.parametrize("rel", [
    "../../../../../etc/passwd",          # traversal
    "etapes/../../../../x.png",           # traversal dins del camí
    "/etc/passwd",                        # absolut
    "docs/site/report/2026-10-25_cataleg_tubs.pdf",   # report que el manifest no llista
    "campanya.py",                        # tipus no servible
    "",                                   # buit
    "etapes\\..\\..\\x.png",              # barra inversa
    "etapes/S1_draft/figures/nope.png",   # dins però inexistent
])
def test_fitxer_rebutja_el_que_no_es_permet(c04, rel):
    with pytest.raises(V.Prohibit):
        V.fitxer(c04, rel)


def test_fitxer_no_segueix_un_enllac_que_surt_de_la_campanya(c04, tmp_path):
    dst = _copia(c04, tmp_path)
    secret = tmp_path / "secret.png"
    secret.write_bytes(b"\x89PNG")
    (dst / "enllac.png").symlink_to(secret)
    with pytest.raises(V.Prohibit):
        V.fitxer(dst, "enllac.png")


def test_el_manifest_real_de_c04_amb_les_claus_del_6b(c04):
    """neudet `06de072`: c04 porta `campanya_ui.json` amb `S1` (`executada: false`) i el cens amb les dues
    variants que han corregut, **amb la mateixa forma que una entrada de flux** (decret `7585843`: la seva
    `_etapa()` també per al cens, `manifest_campanya.py:249,:255`). §6b tradueix les entrades del cens igual que
    les del flux: `candidats_csv` → `candidats`, `verificada_per` → `verifica`, i la carpeta `figures` → els
    fitxers. Abans el cens era minimal i les dues etapes reals es veien sense figures ni enllaç de verificació."""
    if not (c04 / "campanya_ui.json").is_file():
        pytest.skip("c04 sense campanya_ui.json")
    m = V.manifest(c04)
    assert m["provisional"] is False and m["flux"] == "jutjada"
    assert [e["nom"] for e in m["etapes"]] == ["S1"] and m["etapes"][0]["executada"] is False
    et = {e["nom"]: e for e in m["etapes_no_declarades"]}
    assert et["S1_draft"]["candidats"] == "etapes/S1_draft/candidats.csv" and et["S1_draft"]["dir"] == "etapes/S1_draft"
    assert et["S1_draft"]["anterior"] is None and et["S1_draft_g4"]["anterior"] is None
    assert et["S1_draft"]["resultats_tub"] == "etapes/S1_draft/resultats_tub.json"
    assert et["S1_draft"]["meta"] == "etapes/S1_draft/meta.json"
    # §6b tradueix també el cens: la carpeta que ells publiquen → els fitxers, `verificada_per` → `verifica`.
    # (La carpeta crua, al mirall de `tests/test_etiq_no_decl.py`.)
    assert et["S1_draft"]["figures"] == ["etapes/S1_draft/figures/eps_E.png",
                                         "etapes/S1_draft/figures/mapes_frontera.png",
                                         "etapes/S1_draft/figures/pareto.png"]
    assert et["S1_draft_g4"]["verifica"] == "S1_draft"                  # l'ask (a) del decret, satisfeta
    assert m["definicio"] == {"yaml": "campanya.yaml", "md": "DEFINICIO.md"}
    assert [r.rsplit(".", 1)[1] for r in m["report"]] == ["md", "pdf"]
    v = V.vista(c04)
    assert [len(e["candidats"]) for e in v["etapes_no_declarades"]] == [10, 2]
    assert [e["figures"] for e in v["etapes_no_declarades"]] == [
        ["etapes/S1_draft/figures/eps_E.png", "etapes/S1_draft/figures/mapes_frontera.png",
         "etapes/S1_draft/figures/pareto.png"], []]                    # la carpeta traduïda a fitxers (mesurat)
    assert [_cens(v, n)["verifica"] for n in ("S1_draft", "S1_draft_g4")] == [None, "S1_draft"]


# ── RESP-UI: el relat de l'etapa (contracte UI §12) ─────────────────────────

def test_vista_etapa_sense_resposta_ho_diu_amb_none(c04, tmp_path):
    d = _copia(c04, tmp_path)
    (d / "etapes" / "S1_draft" / "resposta.md").unlink(missing_ok=True)
    for e in V.vista(d)["etapes"] + V.vista(d)["etapes_no_declarades"]:
        assert e["resposta"] is None and e["pla"] is None


def test_vista_etapa_amb_resposta_md_porta_el_text_i_la_base(c04, tmp_path):
    d = _copia(c04, tmp_path)
    (d / "etapes" / "S1_draft" / "resposta.md").write_text("# Resposta\n\n![x](resposta/a.png)\n", encoding="utf-8")
    et = {e["nom"]: e for e in V.vista(d)["etapes_no_declarades"]}      # una entrada del cens (v1.27)
    r = et["S1_draft"]["resposta"]
    assert r["md"] == "etapes/S1_draft/resposta.md" and r["base"] == "etapes/S1_draft"
    assert r["text"].startswith("# Resposta")
    assert et["S1_draft_g4"]["resposta"] is None
    assert V.fitxer(d, r["md"]).is_file()


def test_manifest_amb_pla_i_resposta_els_passa_a_la_vista(c04, tmp_path):
    d = _copia(c04, tmp_path)
    m = _provisional(c04)
    (d / "notes.md").write_text("relat", encoding="utf-8")
    m["etapes"][0]["pla"] = "Per què: perquè sí"
    m["etapes"][0]["resposta"] = "notes.md"
    (d / "campanya_ui.json").write_text(json.dumps(m), encoding="utf-8")
    e = V.vista(d)["etapes"][0]
    assert e["pla"] == "Per què: perquè sí" and e["resposta"]["text"] == "relat"


def test_manifest_amb_resposta_que_no_hi_es_diu_quina_etapa(c04, tmp_path):
    d = _copia(c04, tmp_path)
    m = _provisional(c04)
    m["etapes"][0]["resposta"] = "no_hi_es.md"
    (d / "campanya_ui.json").write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(V.CampanyaError, match=m["etapes"][0]["nom"]):
        V.vista(d)


def test_el_csv_de_l_etapa_es_servible(c04):
    assert V.fitxer(c04, "etapes/S1_draft/candidats.csv").is_file()
    assert V.tipus_de(Path("candidats.csv")).startswith("text/csv")


# ── c02_cd_2grups: serialització i la vista (UI-NAV, coordinador 2026-11-27) ──

C02 = "c02_cd_2grups"   # l'única campanya real amb η NaN a la vista (156 NaN al JSON cru)


@pytest.fixture(scope="module")
def c02():
    try:
        return V.dir_de(C02)
    except V.CampanyaError as e:
        pytest.skip(str(e))


def test_vista_c02_cd_2grups_json_valid(c02):
    """Abans de serialitzar, NaN/±Inf → null (recursiu); després `json.dumps(..., allow_nan=False)`.
    El JSON crua de la vista de `c02_cd_2grups` té NaN per fora (candidats amb `-1`/`0` de neudet); ara no se'n escapa cap."""
    from simui.server import _null_nan

    v = V.vista(c02)
    s = json.dumps(_null_nan(v), ensure_ascii=False, allow_nan=False)
    assert "NaN" not in s and "Infinity" not in s
    assert json.loads(s)["id"] == C02


INDEX = (ROOT / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")
PURE_NO_DECL = INDEX.split("// NO-DECL-DEF-BEGIN")[1].split("\n", 1)[1].split("// NO-DECL-DEF-END")[0]
INTENTS = INDEX.split("// INTENTS-DEF-BEGIN")[1].split("\n", 1)[1].split("// INTENTS-DEF-END")[0]
DATES = INDEX.split("// DATES-DEF-BEGIN")[1].split("\n", 1)[1].split("// DATES-DEF-END")[0]
K_MOTORS = "const kMotorsEtiqueta" + INDEX.split("const kMotorsEtiqueta")[1].split("function kComparacio")[0]
K_ETAPA = ("function kEtapa(e, noDecl){" + INDEX.split("function kEtapa(e, noDecl){")[1].split("// El relat de l'etapa")[0])

# Stubs de les funcions de l'etapa que aquí no pinten res (el veritable `kEtapa` crida més coses que la capçalera).
_BUIDES_C02 = (
    "const escD = s => String(s ?? '').replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
    "const KC = {v: JSON.parse(require('fs').readFileSync(0, 'utf8'))}, buits = () => '';"
    "const kPla = buits, kResposta = buits, kTaula = buits, kFormMetr = buits, kFormEtapaHtml = buits,"
    " kReavHtml = buits, kPareto = buits, kGaleria = buits, diagTxt = () => '',"
    " kComparacio = buits, kVerificacio = buits, kVariants = buits, kDoc = buits;"
    + PURE_NO_DECL + INTENTS + DATES + K_MOTORS + K_ETAPA
)


@pytest.mark.skipif(shutil.which("node") is None, reason="cal node per pinta la vista")
def test_vista_c02_cd_2grups_pinta(c02):
    """La pàgina pinta la vista completa d'aquesta campanya: `kEtapesAmbIntents(v.etapes)` + `kSeccioNoDecl(v)`.
    El JS corre amb node (totes les funcions pures es tallen del fitxer); l'única DOM és el `getElementById` final,
    que aquí no es fa (la vista és HTML, no DOM)."""
    v = V.vista(c02)
    from simui.server import _null_nan

    js = _BUIDES_C02 + (
        "console.log(JSON.stringify({etapes: kEtapesAmbIntents(KC.v.etapes),"
        " noDecl: kSeccioNoDecl(KC.v, e => kEtapa(e, true))}));"
    )
    r = subprocess.run(["node", "-e", js],
                       input=json.dumps(_null_nan(v), ensure_ascii=False, allow_nan=False),
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    sortit = json.loads(r.stdout)
    etapes, no_decl = sortit["etapes"], sortit["noDecl"]
    assert "S0" in etapes and "S3" in etapes and "S3_g4" in etapes
    assert "Etapes no declarades al yaml" in no_decl and "S3_ind" in no_decl
    for html in (etapes, no_decl):
        assert "NaN" not in html and "Infinity" not in html and "undefined" not in html
        assert "null" not in html


# ── `_eixos` al cicle llegat: un sol parell no és un format dolent, és una campanya sense pla de Pareto ──────────

def _y_pareto(par):
    return {"objectius": {"pareto": par}}


def test_eixos_llegat_amb_un_sol_parell_valid_no_peta_i_diu_el_motiu():
    """`dis_f1_base`, `dis_f2_directe` i `dis_caixa_gamma` declaren `pareto: [[eps_mitja, max]]` (com el format nou:
    un sol objectiu → `None` i el motiu; la resta de la vista s'obre)."""
    for sentit in ("max", "min"):
        eix, motiu = V._eixos(_y_pareto([["eps_mitja", sentit]]), ["eps_mitja"])
        assert eix is None
        assert motiu == "objectius.pareto té un sol objectiu: no hi ha pla de Pareto"
    # sense columnes (cap candidats.csv encara) també: no hi ha eixos que comprovar
    assert V._eixos(_y_pareto([["eps_mitja", "max"]]), [])[0] is None


@pytest.mark.parametrize("par,cap", [
    ([], "dos parells"),                                  # cap parell
    ([["eps_mitja"]], "dos parells"),                     # parell mal escrit (només la mètrica)
    ([["eps_mitja", "max", "x"]], "dos parells"),         # parell mal escrit (massa llarg)
    (["eps_mitja"], "dos parells"),                       # un sol objectiu sense parell
    ([[3, "max"]], "dos parells"),                        # mètrica que no és text
    ([["eps_mitja", "cap"]], "cap"),                      # sentit que no és max/min, amb un sol parell
    ([["eps_mitja", "cap"], ["cv", "min"]], "cap"),       # i amb dos
    ([["eps_mitja", "max"], ["cv", "min"], ["F_5", "max"]], "dos parells"),   # tres: no és l'ús de la UI
    ("eps_mitja", "dos parells"),                         # ni tan sols una llista
])
def test_eixos_llegat_amb_formats_dolents_continua_petant(par, cap):
    with pytest.raises(V.CampanyaError, match=cap):
        V._eixos(_y_pareto(par), ["eps_mitja", "cv", "F_5"])


def test_eixos_llegat_amb_dos_parells_no_canvia():
    eix, motiu = V._eixos(_y_pareto([["eps_mitja", "max"], ["cv", "min"]]), ["eps_mitja", "cv"])
    assert eix == [{"metrica": "eps_mitja", "sentit": "max"}, {"metrica": "cv", "sentit": "min"}] and motiu is None


def _un_sol_parell(c2t: Path, tmp_path: Path) -> Path:
    dst = tmp_path / "c0_2t0611"
    shutil.copytree(c2t, dst)
    y = dst / "campanya.yaml"
    txt = y.read_text(encoding="utf-8")
    assert "  - [cv, min]\n" in txt
    y.write_text(txt.replace("  - [cv, min]\n", ""), encoding="utf-8")
    return dst


def test_la_vista_s_obre_amb_un_sol_parell_i_porta_etapes_i_candidats_sense_pareto(c2t, tmp_path):
    dst = _un_sol_parell(c2t, tmp_path)
    v = V.vista(dst)
    assert v["pareto"] == {"eixos": None, "motiu": "objectius.pareto té un sol objectiu: no hi ha pla de Pareto"}
    assert v["etapes"] and all(e["nom"] for e in v["etapes"])
    assert sum(len(e["candidats"]) for e in v["etapes"]) > 0
    # el mateix que amb dos parells (la resta de la vista no canvia)
    v2 = V.vista(c2t)
    assert [e["nom"] for e in v["etapes"]] == [e["nom"] for e in v2["etapes"]]
    assert [len(e["candidats"]) for e in v["etapes"]] == [len(e["candidats"]) for e in v2["etapes"]]


def test_la_vista_amb_un_sol_parell_porta_els_candidats_a_motors_B1(c2t, tmp_path):
    """Com `dis_caixa_gamma`: l'etapa no té candidats.csv propi; són a `etapes/<E>/motors/B1/` i el manifest els declara."""
    dst = _un_sol_parell(c2t, tmp_path)
    vd = dst / "etapes" / "S1" / "motors" / "B1"
    vd.mkdir(parents=True)
    shutil.copyfile(dst / "etapes" / "S1" / "candidats.csv", vd / "candidats.csv")
    mf = dst / "campanya_ui.json"
    m = json.loads(mf.read_text(encoding="utf-8"))
    s1 = next(e for e in m["etapes"] if e["nom"] == "S1")
    s1["motors"] = [{"nom": "B1", "motor": "xarxa B1", "candidats_csv": "etapes/S1/motors/B1/candidats.csv"}]
    mf.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    v = V.vista(dst)
    assert v["pareto"]["eixos"] is None and "un sol objectiu" in v["pareto"]["motiu"]
    e = next(x for x in v["etapes"] if x["nom"] == "S1")
    assert [mv["motor"] for mv in e["motors"]] == ["B1"] and len(e["motors"][0]["candidats"]) > 0


def test_la_vista_amb_un_sol_parell_i_sentit_dolent_continua_petant(c2t, tmp_path):
    dst = _un_sol_parell(c2t, tmp_path)
    y = dst / "campanya.yaml"
    y.write_text(y.read_text(encoding="utf-8").replace("- [eps_mitja, max]", "- [eps_mitja, cap]"), encoding="utf-8")
    with pytest.raises(V.CampanyaError, match="cap"):
        V.vista(dst)


@pytest.mark.parametrize("camp", ["dis_f1_base", "dis_f2_directe"])
def test_campanyes_reals_amb_un_sol_parell_s_obren(camp):
    """Prova real contra neudet (main): abans `objectius.pareto ha de ser dos parells`."""
    try:
        d = V.dir_de(camp)
    except V.CampanyaError as e:
        pytest.skip(str(e))
    v = V.vista(d)
    assert v["pareto"]["eixos"] is None and "un sol objectiu" in v["pareto"]["motiu"]
    assert v["etapes"], "la vista porta les etapes declarades"


# ── `_eixos` amb regla de selecció: l'objectiu és una regla (finestres_v1 de fin_caixa_01), no un pla de Pareto ─────

_MOTIU_REGLA = "l'objectiu és la regla de selecció: no hi ha pla de Pareto"


def test_eixos_amb_regla_de_seleccio_i_pareto_buit_no_peta_i_diu_el_motiu():
    y = {"objectius": {"pareto": [], "regla_de_seleccio": {"nom": "finestres_v1", "text": "u"}}}
    for columnes in ([], ["u", "n"]):
        assert V._eixos(y, columnes) == (None, _MOTIU_REGLA)


@pytest.mark.parametrize("obj", [
    {"pareto": []},                                              # llista buida sense regla: continua fallant
    {"pareto": [], "regla_de_seleccio": None},                   # regla declarada però buida
    {"pareto": [], "regla_de_seleccio": {}},
    {"pareto": [["u", "min"], ["cv", "cap"]], "regla_de_seleccio": {"nom": "x"}},   # amb parells, la regla no tapa un format dolent
    {"pareto": ["u"], "regla_de_seleccio": {"nom": "x"}},        # llista no buida mal escrita
])
def test_eixos_pareto_buit_sense_regla_o_amb_format_dolent_continua_petant(obj):
    with pytest.raises(V.CampanyaError):
        V._eixos({"objectius": obj}, ["u", "cv"])


def _estat_del_yaml(d: Path) -> str:
    import yaml
    return str(yaml.safe_load((d / "campanya.yaml").read_text(encoding="utf-8"))["estat"])


def test_campanya_real_fin_caixa_01_s_obre_amb_les_etapes_i_sense_objectiu_d_eficiencia():
    """Prova real contra neudet (claude/task-6jn58g, mínim 1b2d7358): `objectius.pareto: []` + `regla_de_seleccio: finestres_v1`.
    L'estat d'una campanya real canvia sol (proposta → confirmada → …): es compara amb el que diu el seu campanya.yaml."""
    try:
        d = V.dir_de("fin_caixa_01")
    except V.CampanyaError as e:
        pytest.skip(str(e))
    v = V.vista(d)
    assert v["pareto"] == {"eixos": None, "motiu": _MOTIU_REGLA}
    assert [e["nom"] for e in v["etapes"]] == ["R1_A", "R1_I"]
    assert v["estat_yaml"] == _estat_del_yaml(d)                           # tal com és al yaml, sigui quin sigui
    assert v["metriques"] == [] and v["pareto"]["eixos"] is None           # cap objectiu d'eficiència (ni eixos ni mètriques)


def test_campanya_amb_regla_com_a_proposta_amb_un_fitxer_de_prova(tmp_path):
    """El cas «proposta» es prova amb una còpia de fin_caixa_01 a la qual es posa `estat: proposta` (no amb l'estat de neudet)."""
    try:
        real = V.dir_de("fin_caixa_01")
    except V.CampanyaError as e:
        pytest.skip(str(e))
    dst = tmp_path / "fin_caixa_01"
    shutil.copytree(real, dst)
    import re
    y = dst / "campanya.yaml"
    txt = y.read_text(encoding="utf-8")
    txt, n1 = re.subn(r"(?m)^estat: .*$", "estat: proposta", txt, count=1)
    txt, n2 = re.subn(r"(?m)^draft: .*$", "draft: true", txt, count=1)
    assert n1 == n2 == 1
    y.write_text(txt, encoding="utf-8")
    v = V.vista(dst)
    assert v["estat_yaml"] == "proposta" and v["pareto"] == {"eixos": None, "motiu": _MOTIU_REGLA}
    assert [e["nom"] for e in v["etapes"]] == ["R1_A", "R1_I"]
