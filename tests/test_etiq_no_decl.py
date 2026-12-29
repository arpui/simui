"""test_etiq_no_decl.py — UI-ETIQ-NO-DECL: el cens `etapes_no_declarades` (contracte UI **v1.27**, §13c; neudet `ec36a2d`).

Què es fixa
-----------
- **La UI no té cap còpia del criteri.** El repartiment entre `etapes[]` i `etapes_no_declarades` el fa
  `_al_flux` **de neudet**, carregat de `NEUDET_ROOT` per ruta com fan els seus propis tests
  (`neudet/tests/test_v127_no_decl.py:15`). A `src/simui` no hi ha cap `def _al_flux` ni `def _base` ni
  `def _apartats`, i cap literal `_anterior_`/`_aturada_`: si hi aparegués, la UI s'hauria escrit el criteri
  per la seva compte.
- **Test bessó, en dues parts.** (1) Sobre la mateixa fixture que ells (`test_v127_no_decl.py:115-143` i
  `:146-159`), el seu generador i el nostre `manifest_provisional` reparteixen igual; (2) sobre les campanyes
  reals amb `campanya_ui.json`, el nostre provisional diu el mateix flux i el mateix cens que el manifest
  que ells van escriure (regenerats l'última vegada a `06de072`).
- La forma del cens: `anterior: null` (mai `false`), `candidats` traduït de `candidats_csv`, `dir` la seva
  carpeta, cap predecessor ni número endevinat pel nom.
- **La forma del cens, mirall del seu `KEYS_ETAPA`.** La divergència que havíem escrit (4 claus al cens, sense
  `verificada_per` ni `figures`) la va tancar el coordinador per decret (`7585843`) i neudet la va publicar
  (`06de072`): l'entrada del cens surt de la **mateixa `_etapa()`** que la de flux
  (`neudet/scripts/disseny/manifest_campanya.py:249,:255`). Aquí es fixa el mirall — el mateix joc de 20 claus (16 + 4 de MAN-FORAT),
  com a molt una de més (`motiu_aturada`), `anterior: null` — i que pels dos camins la UI arriba a la **mateixa**
  conclusió (`verifica` i els candidats marcats com a verificats). Si ells tornen a retallar el cens, peta aquí.
- **La pantalla** (`index.html`): el cens es pinta en una secció a part, «Etapes no declarades al yaml», cada
  targeta amb l'etiqueta «etapa no declarada al yaml» i sense cap bloc de Pareto. El tros pur (marcadors
  `NO-DECL-DEF-BEGIN/END`) es corre amb **node** sobre la vista real de neudet i ha de donar el mateix
  repartiment que el Python; si el JS fusiona el cens amb el flux o se l'inventa, peta aquí.
- Conseqüència mesurada: a `c04_draft` el que ha corregut de veritat és al cens, així que les columnes de
  Pareto (que es comparen contra els csv del flux) queden sense poder-se comprovar.
- Un neudet vell (sense `_al_flux`) peta dient on buscar-lo, en lloc de repartir com li sembla.
Sense neudet, els tests amb dades reals es salten.
"""
from __future__ import annotations

import ast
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

SRC = ROOT / "src" / "simui"
CENS = "etapes_no_declarades"
GEN = "scripts/disseny/manifest_campanya.py"          # el que escriu `campanya_ui.json`
MOTIU_SENSE_CSV = "encara no hi ha cap candidats.csv: les mètriques del Pareto no es poden comprovar"


def _neudet():
    try:
        return V.neudet_root()
    except (V.CampanyaError, D.DesignError) as e:
        pytest.skip(f"neudet no és present: {e}")


def _per_nom(llista):
    return {e["nom"]: e for e in llista}


@pytest.fixture(scope="module")
def c04():
    try:
        return V.dir_de("c04_draft")
    except (V.CampanyaError, D.DesignError) as e:
        pytest.skip(str(e))


# ── la UI no s'ha escrit el criteri ─────────────────────────────────────────

def test_a_src_simui_no_hi_ha_una_copia_del_criteri():
    for f in sorted(SRC.glob("*.py")):
        defnoms = {n.name for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))) if isinstance(n, ast.FunctionDef)}
        copiades = defnoms & {"_al_flux", "_base", "_apartats", "_json_aturada"}
        assert not copiades, f"{f}: redefineix el criteri de neudet ({sorted(copiades)})"
    text = "\n".join(f.read_text(encoding="utf-8") for f in sorted(SRC.glob("*.py")))
    text += (SRC / "static" / "index.html").read_text(encoding="utf-8")
    for pat in ("_anterior_", "_aturada_"):
        assert pat not in text, f"src/simui conté {pat}: la regex d'apartats (`APARTAT`) és de neudet"
    codi = (SRC / "campanya_vista.py").read_text(encoding="utf-8")
    assert codi.count("mn._al_flux(") == 1, "el criteri només es pot cridar com a atribut del mòdul de neudet"


def test_el_criteri_que_s_usa_es_el_fitxer_de_neudet():
    mn = V._manifest_neudet()
    assert Path(mn.__file__) == _neudet() / GEN
    # la taula de veritat que ells es fixen a si mateixos (`test_v127_no_decl.py:23-32`), sobre el mateix yaml
    et = {"S1": {}, "S1b": {}}
    assert [mn._al_flux(n, et) for n in
            ("S1", "S1_anterior_2026-11-01", "S1_aturada_2026-11-02_2", "S1_g4", "S1_g4_anterior_2026-11-03")] == [True] * 5
    assert [mn._al_flux(n, et) for n in
            ("S1_draft", "S1_draft_g4", "S1_v2", "S1_v2_anterior_2026-11-03", "S9_res")] == [False] * 5


# ── bessó 1: la mateixa fixture, els dos costats ────────────────────────────

def _fixture(d: Path, csv_a: list, pla: bool = False) -> Path:
    """La fixture de neudet (`test_v127_no_decl.py:115-126`): el yaml de `c0_2a0511` (declara `S1`) i directoris
    d'`etapes/`; `csv_a` són els que tenen `candidats.csv` (els altres no apareixen enlloc). `pla` és com el
    seu cas c04 (`:151`): CONF-PLA només existeix si hi ha PLA.md (`manifest_campanya.py:258`)."""
    d.mkdir(parents=True)
    shutil.copy(_neudet() / "disseny/campanyes/c0_2a0511/campanya.yaml", d / "campanya.yaml")
    if pla:
        (d / "PLA.md").write_text("# %s\n\n## S1 · prova\n\nPregunta: quina?\n" % d.name, encoding="utf-8")
    for e in csv_a:
        (d / "etapes" / e).mkdir(parents=True)
        (d / "etapes" / e / "candidats.csv").write_text("nom,hash\nr4_t0,c26e3ff49e11\nr1_t2,9f3ab21c00aa\n",
                                                        encoding="utf-8")
    (d / "etapes" / "S1_sense_csv").mkdir()
    return d


def _genera_ells(d: Path) -> dict:
    nd = _neudet()
    r = subprocess.run([sys.executable, str(nd / GEN), str(d)], capture_output=True, text=True, cwd=str(nd),
                       env={"PYTHONPATH": "%s:%s" % (nd / "src", Path.home() / "projects/simnet/src"),
                            "PATH": "/usr/bin:/bin", "HOME": str(Path.home())})
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads((d / "campanya_ui.json").read_text(encoding="utf-8"))


def _compareix(man: dict, prov: dict, d: Path) -> None:
    """El que diu el seu manifest i el que diu el nostre provisional, comparats nom per nom."""
    assert [e["nom"] for e in prov["etapes"]] == [e["nom"] for e in man["etapes"]], d
    assert [c["nom"] for c in prov[CENS]] == [c["nom"] for c in man[CENS]], d
    for c_ells, c_nostra in zip(man[CENS], prov[CENS]):
        assert c_ells["candidats_csv"] == c_nostra["candidats"] == "etapes/%s/candidats.csv" % c_ells["nom"]
        assert c_nostra["dir"] == "etapes/%s" % c_ells["nom"]
        # al cens d'ells `n_candidats` són les files del csv; al nostre provisional, `n_csv` (`n_candidats`
        # compta els candidats del `resultats_tub.json`, com a `etapes[]`: mateixa regla, mateixa asimetria)
        assert c_ells["n_candidats"] == c_nostra["n_csv"] == 2
        assert c_ells["anterior"] is None and c_nostra["anterior"] is None


TOTS = ["S1", "S1_anterior_2026-11-01", "S1_g4", "S1_draft", "S1_draft_g4", "S1_v2"]


def test_besso_a_la_fixture_de_ells_repartim_igual(tmp_path):
    d = _fixture(tmp_path / "cx", TOTS)
    man, prov = _genera_ells(d), V.manifest_provisional(d)
    assert {e["nom"] for e in man["etapes"]} == {"S1", "S1_anterior_2026-11-01", "S1_g4"}   # ells: :62
    assert {c["nom"] for c in man[CENS]} == {"S1_draft", "S1_draft_g4", "S1_v2"}            # ells: :70
    _compareix(man, prov, d)
    assert "executada" not in _per_nom(prov["etapes"])["S1"]      # S1 té execució pròpia: CONF-PLA no hi entra


def test_besso_cas_c04_etapa_declared_sense_execucio(tmp_path):
    """`test_v127_no_decl.py:146-159`: només corre una variant. L'etapa declarada surt a `etapes` amb
    `executada: false` i la variant al cens; el nostre provisional fa el mateix, i el `pla` és el text de
    neudet (`seccio_pla`), no res escrit aquí."""
    d = _fixture(tmp_path / "cy", ["S1_draft"], pla=True)
    man, prov = _genera_ells(d), V.manifest_provisional(d)
    assert [c["nom"] for c in man[CENS]] == ["S1_draft"]
    _compareix(man, prov, d)
    assert _per_nom(man["etapes"])["S1"]["executada"] is False
    nostra = _per_nom(prov["etapes"])["S1"]
    assert nostra["executada"] is False and nostra["candidats"] is None
    assert nostra["pla"] == _per_nom(man["etapes"])["S1"]["pla"]      # el mateix `seccio_pla` d'ells, secció sencera
    assert "Pregunta: quina?" in nostra["pla"]


def test_sense_PLA_md_NO_HI_HA_cap_entrada_executada_false(tmp_path):
    """CONF-PLA es nodreix de `PLA.md`: sense ell, l'etapa declarada que no ha corregut no surt a cap banda,
    ni a ells (`manifest_campanya.py:258`) ni aquí. La UI no l'inventa."""
    d = _fixture(tmp_path / "cw", ["S1_draft"])
    man, prov = _genera_ells(d), V.manifest_provisional(d)
    assert [e["nom"] for e in man["etapes"]] == [] and [c["nom"] for c in man[CENS]] == ["S1_draft"]
    _compareix(man, prov, d)


# ── bessó 2: les campanyes reals ────────────────────────────────────────────

def _la_llista_la_ui(id_: str) -> bool:
    try:
        V.dir_de(id_)
        return True
    except (V.CampanyaError, D.DesignError):
        return False


def test_besso_a_totes_les_campanyes_amb_manifest_repartim_igual():
    """Sobre els 47 manifests reals de neudet (30 des de `6559acd`; el 31è, `mb10b_anells`, afegit per ells a
    `882facd7`; 5 més de l'endreç mb10b del 23-11, `821a06b6`: `mb10b_cd`, `mb10b_motors`, `mb10b_motors_sensecd`,
    `mb10b_ref`, `mb10b_temps`; el 37è, `mb10b_cd_openmc`, fusionat per ells a `b2ff74e0` del 24-11; 3 més el 24-11
    a `94909d5e`: `c02_cd_2grups`, `c03_3anells_grups`, `cil_test_a012`; 5 de l'E12-CERT del 27-11, `c2fb3401`/`a61ce22d`:
    `lnd_252285_E12CM_base_fin`, `lnd_252285_E12CM_base_np`, `lnd_252285_E12CM_ft1off_np`, `lnd_252285_E12CM_ft1tab_fin`,
    `lnd_252285_E12CM_ft1tab_np`), i els 2 de E12 (`cf2d5a73`/`647cfe7b`, 28-11): `mb10a_01`, `mb_01_10`), el nostre
    provisional diu el mateix flux i el mateix cens que ells — la divergència
    que havíem escrit a `mb10b_anells` és TANCADA: el van regenerar a `821a06b6` (assert dins del bucle). El cens no és buit a 26
    (mesurat el 20-12 a `d8b71e43`; les 13 del 24-11 segueixen ahí, més 13 `mbg_*` del 6 al 15-12); abans, 13 (mesurat 24-11; eren 12
    el 23-11: hi va entrar `c02_cd_2grups` amb `94909d5e` pel seu `S3_ind`;
    `mb10b_motors_sensecd` s'hi ha afegit amb MAN-FORAT `6d06c41b`, que amb el criteri nou compta els directoris
    només-amotors com a execució i hi deixa `S1_interromput_2026-11-20`; abans, `mb10b_cd` s'hi havia afegit amb
    l'endreç `821a06b6`, que hi deixa `S1_prova10k`; eren 10 tornat a mesurar 2026-11-14 a les
    16:15: `cert_lnd_252285_E12_fin` s'hi havia afegit amb la represa PARET-Q2, que ha creat `S0_pq2_p2_amb`/`_sense`
    com a etapa declarada i hi ha deixat les dues variants `_l125k`); de les 26, la UI en llista 18 —`dir_de` mira
    `disseny/campanyes` i prou—, i les altres vuit són a `disseny/certificacio` i a `disseny/experiments`.
    Que la UI les llisti és una altra fila, no aquesta. Llista congelada = dada viscuda: si neudet corre,
    aquesta xifra es mou i el test ho diu; el que no es mou és que les dues parts coincideixen cama a cama."""
    nd = _neudet()
    ds = sorted(f.parent for f in nd.glob("disseny/**/campanya_ui.json") if ".claude" not in f.parts)
    assert len(ds) >= 30, f"només hi ha {len(ds)} manifests: neudet s'ha de remoure (6559acd)"
    amb_cens = []
    for d in ds:
        man = json.loads((d / "campanya_ui.json").read_text(encoding="utf-8"))
        prov = V.manifest_provisional(d)
        if d.name == "mb10b_anells":
            # Divergència de 22-11 TANCADA el 23-11: era un manifest vell (`882facd7`, 19-11) amb `etapes/S1_g4/`
            # entrat després (`0f72de2d`, 20-11). L'endreç mb10b (`821a06b6`, 23-11) el va regenerar i el seu flux
            # diu `S1_g4` igual que el nostre provisional — l'assert queda aquí per si mai tornen enrere.
            assert [e["nom"] for e in prov["etapes"]] == [e["nom"] for e in man["etapes"]] == ["S1", "S1_g4"], d
        elif d.name == "mb10a_01":
            # Divergència de 30-11 (neudet 86118a20, «confirmada Albert 30-11»): el yaml declara `S1_sense_cd` (S2 hi cau a sobre) i el
            # `campanya_ui.json` no s'ha regenerat. El provisional (que llegeix el yaml) la porta i el manifest no: és de neudet,
            # no de la UI. Es fixa aquí: l'única diferència admesa és aquesta etapa; si neudet regenera el manifest, cau a la igualtat.
            nprov, nman = [e["nom"] for e in prov["etapes"]], [e["nom"] for e in man["etapes"]]
            # Divergència d'1-12 (neudet `a8b25e2b`/`abf5ac88`: S1_sense_cd executada i verificada): el manifest regenerat porta `S1_sense_cd`
            # DUES vegades (la de la sortida executada i la declarada, aquesta amb `executada: False`); el provisional en porta una. És de
            # neudet (entrada duplicada al manifest), no de la UI. Es fixa: l'única diferència admesa és aquesta entrada declarada repetida.
            dup = [e for e in man["etapes"] if e["nom"] == "S1_sense_cd" and e.get("executada") is False]
            sense_dup = [e["nom"] for e in man["etapes"] if not (e["nom"] == "S1_sense_cd" and e.get("executada") is False)]
            assert nprov == nman or [n for n in nprov if n != "S1_sense_cd"] == nman or (len(dup) == 1 and sense_dup == nprov), d
        elif d.name == "mb10a_03p":
            # Divergència de 30-11 (neudet a4b6e125, prova de C1 «esborrany»): el `campanya_ui.json` és d'una campanya sense etapes
            # executades (`estat: draft`, `etapes: []`) i el provisional, que llegeix el yaml, hi veu `S1`. És de neudet (el manifest de
            # l'esborrany no declara etapes), no de la UI. Es fixa; si el manifest en porta, cau a la igualtat.
            nprov, nman = [e["nom"] for e in prov["etapes"]], [e["nom"] for e in man["etapes"]]
            assert (nman == [] and nprov == ["S1"]) or nprov == nman, d
        elif d.name == "mbg_D02_camins_nous":
            # Divergència de 15-12 (neudet `eb2d7b80`, SENS-CLEANA): el yaml declara quatre etapes de sensibilitat
            # (`SENS_font_diag_off`, `SENS_font_diag_on`, `SENS_font_dz`, `SENS_mec`) que el `campanya_ui.json`
            # (darrera escriptura: `66687748`) encara no porta. El provisional, que llegeix el yaml, les veu. És de
            # neudet (el manifest va darrere del yaml), no de la UI: mateixa classe que `mb10a_01`. Es fixa; quan
            # neudet regeneri el manifest, cau a la igualtat.
            nprov, nman = [e["nom"] for e in prov["etapes"]], [e["nom"] for e in man["etapes"]]
            sens = {"SENS_font_diag_off", "SENS_font_diag_on", "SENS_font_dz", "SENS_mec"}
            assert (nman == ["S1", "S1_g4"] and [n for n in nprov if n not in sens] == nman) or nprov == nman, d
        else:
            assert [e["nom"] for e in prov["etapes"]] == [e["nom"] for e in man["etapes"]], d
        assert [c["nom"] for c in prov[CENS]] == [c["nom"] for c in (man.get(CENS) or [])], d
        assert all(c["anterior"] is None for c in prov[CENS]), d
        if man.get(CENS):
            amb_cens.append(man["id"])
    # Mesurat el 20-12 a neudet `d8b71e43`: les 13 d'abans (24-11) totes hi són, més 13 campanyes `mbg_*`
    # del 6 al 15-12. Les 5 que llista la UI n'han passat a 18: `dir_de` mira `disseny/campanyes` i totes
    # les `mbg_*` hi viuen.
    assert sorted(amb_cens) == [
        "c02_cd_2grups", "c04_draft", "c0_2anells",
        "cert_lnd_252248", "cert_lnd_252250", "cert_lnd_252285_E",
        "cert_lnd_252285_E12_fin", "cert_lnd_252285_E12_sol_fin",
        "cert_lnd_2523_E12_sol_fin", "cert_rs_p4_1624_213", "mb10b_cd", "mb10b_motors_sensecd",
        "mbg_A01", "mbg_B1g_3d9f30_58x50", "mbg_B1g_3d9f30_58x53", "mbg_B1g_A10Cd_amb", "mbg_B1g_A10Cd_sense",
        "mbg_B2g_A11_g1", "mbg_B2g_TOP10_269f53", "mbg_D02_camins_nous", "mbg_P01_B05", "mbg_P01_B10",
        "mbg_P01_B20", "mbg_fase_1p10_a2_darrere_y", "mbg_fase_1p10_a2_flanc_y", "x06_banc_pe_lnd252285",
    ], f"el cens ha canviat d'abast: {sorted(amb_cens)}. Cal reexplicar la fila: les que la UI llista tenen un significat nou."
    assert sorted(i for i in amb_cens if _la_llista_la_ui(i)) == \
        ["c02_cd_2grups", "c04_draft", "c0_2anells", "mb10b_cd", "mb10b_motors_sensecd", "mbg_A01",
         "mbg_B1g_3d9f30_58x50", "mbg_B1g_3d9f30_58x53", "mbg_B1g_A10Cd_amb", "mbg_B1g_A10Cd_sense",
         "mbg_B2g_A11_g1", "mbg_B2g_TOP10_269f53", "mbg_D02_camins_nous", "mbg_P01_B05", "mbg_P01_B10",
         "mbg_P01_B20", "mbg_fase_1p10_a2_darrere_y", "mbg_fase_1p10_a2_flanc_y"], \
        "la llista de la UI ha canviat; el que diu aquest test de les 26 és el que cal reescriure"


def test_a_c04_draft_el_que_ha_corregut_és_al_cens_i_no_al_flux(c04):
    """La conseqüència que no havíem vist: `c04_draft` declara `S1` i el que ha corregut són `S1_draft` i la
    seva `_g4`, que v1.27 posa al cens. Les dades hi són igualment —el que canvia és on cauen."""
    m = V.manifest(c04)
    assert m["provisional"] is False
    assert [e["nom"] for e in m["etapes"]] == ["S1"] and m["etapes"][0]["executada"] is False
    assert [c["nom"] for c in m[CENS]] == ["S1_draft", "S1_draft_g4"]
    v = V.vista(c04)
    assert {e["nom"] for e in v["etapes"]} == {"S1"}
    assert [c["nom"] for c in v[CENS]] == ["S1_draft", "S1_draft_g4"]
    assert [len(c["candidats"]) for c in v[CENS]] == [10, 2]              # les dades, com a qualsevol etapa
    assert _per_nom(v[CENS])["S1_draft"]["fitxers"]["dir"] == "etapes/S1_draft"
    assert all(c["anterior"] is None for c in v[CENS])


# ── el mirall de la forma del cens (decret `7585843`, neudet `06de072`) ──────

# el joc de claus que ells es fixen literalment a `tests/test_v127_no_decl.py:46-51`; si en reanomenen o en
# trellen una, peta aquí i a la vegada als seus — és el mateix pacte pels dos costats del contracte.
CLAUS_ETAPA = {"nom", "motor", "etapa_pla", "pla", "resposta", "candidats_csv", "resultats_tub",
               "meta", "figures", "n_candidats", "citable", "verificada_per", "anterior",
               "aturada", "intents_anteriors", "formules",
               "judici", "portes", "motors", "comparacio_motors",   # MAN-FORAT (23-11, neudet `6d06c41b`): additives, mai reanomenades
               "data_inici", "data_fi", "durada_cerca_s"}           # UI-MULTIMOTOR N5 (23-11, neudet `ab1e47cf`): igualment additives


def test_el_cens_porta_el_mateix_joc_de_claus_que_el_flux():
    """Divergència tancada: el cens ja no és minimal. Sobre els 164 manifests reals (els 162 mesurats el 20-12 a
    neudet `d8b71e43` i `c_d3c` afegit el 21-12 amb `1b8bc52e`: els 30 de `06de072` —entre ells `mb10a_01` i
    `mb_01_10`, que abans es comptaven a part—, els 31 posteriors de `DESPRES_DE_06DE072` i els 103 del 3-12 al
    22-12 de `DESPRES_DE_MB10A_D01`), cada entrada de cens porta
    el joc de 23 claus d'una entrada de flux (16 + les 4 additives de MAN-FORAT `6d06c41b` + les 3 de N5 `ab1e47cf`)
    — com a molt una de més, `motiu_aturada` (additiva, decret `7585843`) — i `anterior: null` sempre.
    Neudet se'n fixa el mateix a `test_v127_no_decl.py:46-51`."""
    ds = sorted(f.parent for f in _neudet().glob("disseny/**/campanya_ui.json") if ".claude" not in f.parts)
    # Els 31 manifests que neudet ha afegit després de `06de072` (comprovat 30-11 contra `git ls-tree`): si en surt un de nou,
    # aquí s'hi escriu amb la seva comissió; mai un recompte mut.
    DESPRES_DE_06DE072 = {
        "mb10b_anells": "882facd7 (19-11)",
        "mb10b_cd": "821a06b6 (23-11, endreç mb10b)", "mb10b_motors": "821a06b6", "mb10b_motors_sensecd": "821a06b6",
        "mb10b_ref": "821a06b6", "mb10b_temps": "821a06b6",
        "mb10b_cd_openmc": "b2ff74e0 (24-11)",
        "c02_cd_2grups": "94909d5e (24-11)", "c03_3anells_grups": "94909d5e", "cil_test_a012": "94909d5e",
        "lnd_252285_E12CM_base_fin": "c2fb3401/a61ce22d (27-11, E12-CERT)", "lnd_252285_E12CM_base_np": "a61ce22d",
        "lnd_252285_E12CM_ft1off_np": "a61ce22d", "lnd_252285_E12CM_ft1tab_fin": "a61ce22d", "lnd_252285_E12CM_ft1tab_np": "a61ce22d",
        "mb_01": "89e2ef63 (28-11, proposta jutjada)",
        "lnd_252285_REG_base_np": "c5cc8982 (28-11, banc de regressió <5 MeV)", "lnd_252285_REG_ft1tab_np": "c5cc8982",
        "mb10a_01": "05e3e9fa (30-11, S1 executada amb cossos)", "mb10a_02": "05e3e9fa",
        "mb10a_03": "f419ea84 (30-11, MB10A-C1: manifest nou de mb10a_03)", "mb10a_03p": "a4b6e125 (30-11, prova de C1)",
        "mb10a_B01": "4f27b7f0 (1-12, esborrany de B amb DOMINI-PECES)", "mb10a_B01b": "35a0a80b (1-12, esborrany germà de B01)",
        "mb10a_03p_aire": "590a2490 (2-12)", "mb10a_B01_S2": "2ef8cf2f (2-12)", "mb10a_B01b_S2": "2ef8cf2f", "mb10a_C02": "2ef8cf2f",
        "mb10a_C03": "3e324866 (3-12, C03/C03d)", "mb10a_C03d": "3e324866",
        "mb10a_D01": "7ac21736 (D01, 3-12)",
    }
    # Els 103 manifests que neudet ha afegit entre el 3-12 i el 22-12 (101 mesurats el 20-12 a `d8b71e43`,
    # `c_d3c` afegit el 21-12 i `dis_f0` el 22-12, amb `git log --diff-filter=A -- disseny/**/campanya_ui.json`): mateixa
    # regla, cada un amb la seva comissió.
    DESPRES_DE_MB10A_D01 = {
        # 12-03 (3 campanyes: 3987de03 · 402bc566 · da76751c)
            "mb10a_D02": "3987de03",
            "mb10a_D03": "402bc566",
            "mb10a_G01": "da76751c",
        # 12-04 (1 campanya: 5d67b77d)
            "mb10a_D04": "5d67b77d",
        # 12-06 (1 campanya: e591a7c0)
            "mbg_A01": "e591a7c0",
        # 12-07 (1 campanya: bff06581)
            "mbg_A02": "bff06581",
        # 12-08 (2 campanyes: 61ae1019)
            "lnd_252285_REG_v11base_np": "61ae1019", "lnd_252285_REG_v11clean_np": "61ae1019",
        # 12-09 (2 campanyes: 39dbedfc)
            "mbg_P02_font": "39dbedfc", "mbg_P02_intermedi": "39dbedfc",
        # 12-10 (5 campanyes: 645d8682 · 6f192d91)
            "mbg_P03_ampla": "645d8682", "mbg_P03_control": "645d8682", "mbg_P03_repartida": "645d8682",
            "mbg_P04_ampla": "6f192d91", "mbg_P04_control": "6f192d91",
        # 12-11 (4 campanyes: 653caa04 · 954ce306 · ac324306 · bf6f1660)
            "mbg_A05_veins_af2": "653caa04",
            "mbg_A06_angle": "954ce306",
            "mbg_A07_tpe1_x": "ac324306",
            "mbg_A04_tpe2": "bf6f1660",
        # 12-12 (18 campanyes: 12bd7281 · 3a4476df · 467f1c94 · 5d0e465b · 906e7540 · a72f20b5 · a973c054 · f6a4dd85)
            "mbg_A08_repara_A02": "12bd7281",
            "mbg_A09_control": "3a4476df", "mbg_A09_reforc_y": "3a4476df", "mbg_A09_retall_x": "3a4476df",
            "mbg_A11_tpe2": "467f1c94",
            "mbg_A10_cd_x": "5d0e465b",
            "CD-BONY": "906e7540",
            "mbg_A10_caixa_tpe2": "a72f20b5",
            "caixa_var_t12_y35": "a973c054", "caixa_var_t12_y40": "a973c054", "caixa_var_t12_y45": "a973c054",
            "caixa_var_t4_y35": "a973c054", "caixa_var_t4_y40": "a973c054", "caixa_var_t4_y45": "a973c054",
            "caixa_var_t8_y35": "a973c054", "caixa_var_t8_y40": "a973c054", "caixa_var_t8_y45": "a973c054",
            "mbg_A10_ajust_x": "f6a4dd85",
        # 12-13 (7 campanyes: 0dcc647d · 6ce4f937 · 7c8427d8 · 96d0cfa0 · d1ed3165 · e4d1e5da · f5df30f3)
            "mbg_A11_caixa_y43_t4": "0dcc647d",
            "mbg_A11_confirmacio": "6ce4f937",
            "mbg_A11_lacl3_B1_pmt_peh": "7c8427d8",
            "mbg_A11_caixa_y45_t8": "96d0cfa0",
            "mbg_A11_caixa_y45_t4": "d1ed3165",
            "mbg_A11_b_g4": "e4d1e5da",
            "mbg_A11_lacl3_B1_pmt_lliure": "f5df30f3",
        # 12-14 (18 campanyes: 0290b652 · 15fc5940 · 177e8eb6 · 2f4e7ba2 · 65254d82 · 8698ae35 · 8816acd8 · 9e10b140 · aadd71e4)
            "mbg_D01_diagonals_r4": "0290b652", "mbg_D01_diagonals_r4_54x46": "0290b652",
            "mbg_caixa_3d9f_x46_y42_r3": "15fc5940", "mbg_caixa_3d9f_x48_y42_r3": "15fc5940", "mbg_caixa_3d9f_x50_y42_r2": "15fc5940",
            "mbg_caixa_3d9f_x45_y42_r3": "177e8eb6", "mbg_caixa_3d9f_x48_y42_r2": "177e8eb6",
            "mbg_caixa_3d9f_x45_y42_r4": "2f4e7ba2", "mbg_caixa_3d9f_x50_y42_r3": "2f4e7ba2",
            "mbg_A11_3d9f30_49x46_lacl3_g4": "65254d82",
            "mbg_caixa_3d9f_x46_y42_r2": "8698ae35",
            "mbg_caixa_3d9f_x45_y42_r2": "8816acd8", "mbg_caixa_3d9f_x46_y42_r4": "8816acd8", "mbg_caixa_3d9f_x48_y42_r4": "8816acd8",
            "mbg_fase_1p10": "8816acd8",
            "mbg_D01_diagonals": "9e10b140",
            "mbg_fase_1p10_a2_darrere_y": "aadd71e4", "mbg_fase_1p10_a2_flanc_y": "aadd71e4",
        # 12-15 (38 campanyes: 0f36d919 · 9ac10fcf · d75b01e9)
            "mbg_3d9f_cd_c1_x": "0f36d919", "mbg_3d9f_cd_c2_intermedis": "0f36d919", "mbg_P01_B05": "0f36d919",
            "mbg_P01_B10": "0f36d919", "mbg_P01_B20": "0f36d919",
            "mbg_B1g_3d9f30_58x50": "9ac10fcf", "mbg_B1g_3d9f30_58x53": "9ac10fcf", "mbg_B1g_A06_9586_amb": "9ac10fcf",
            "mbg_B1g_A06_9586_sense": "9ac10fcf", "mbg_B1g_A10Cd_amb": "9ac10fcf", "mbg_B1g_A10Cd_sense": "9ac10fcf",
            "mbg_B1g_A10_amb": "9ac10fcf", "mbg_B1g_A10_sense": "9ac10fcf", "mbg_B1g_A11B_5851_amb": "9ac10fcf",
            "mbg_B1g_A11B_5851_sense": "9ac10fcf", "mbg_B1g_A11B_5853_amb": "9ac10fcf", "mbg_B1g_A11B_5853_sense": "9ac10fcf",
            "mbg_B1g_P04ctrl_amb": "9ac10fcf", "mbg_B1g_P04ctrl_sense": "9ac10fcf", "mbg_B1g_t4y45_amb": "9ac10fcf",
            "mbg_B1g_t4y45_sense": "9ac10fcf", "mbg_B1g_t8y45_amb": "9ac10fcf", "mbg_B1g_t8y45_sense": "9ac10fcf",
            "mbg_B2g_A04_g1": "9ac10fcf", "mbg_B2g_A04_g2": "9ac10fcf", "mbg_B2g_A05_g1": "9ac10fcf",
            "mbg_B2g_A10_g1": "9ac10fcf", "mbg_B2g_A11_g1": "9ac10fcf", "mbg_B2g_CAIXAVAR_cv_t12_y35": "9ac10fcf",
            "mbg_B2g_CAIXAVAR_cv_t12_y40": "9ac10fcf", "mbg_B2g_CAIXAVAR_cv_t12_y45": "9ac10fcf", "mbg_B2g_CAIXAVAR_cv_t4_y40": "9ac10fcf",
            "mbg_B2g_CAIXAVAR_cv_t4_y45": "9ac10fcf", "mbg_B2g_CAIXAVAR_cv_t8_y35": "9ac10fcf", "mbg_B2g_CAIXAVAR_cv_t8_y40": "9ac10fcf",
            "mbg_B2g_TOP10_269f53": "9ac10fcf", "mbg_B2g_TOP10_2993bc": "9ac10fcf",
            "mbg_D02_camins_nous": "d75b01e9",
        # 12-20 (1 campanya: dea65905)
            "c_ref": "dea65905",
        # 12-21 (1 campanya: 1b8bc52e) — LAB-D3C: la primera que llista geometries (`geometries.json`)
        # en comptes de congelar ids per canal (`agrupacions.json`)
            "c_d3c": "1b8bc52e",
        # 12-22 (1 campanya): ESP3-DISS-F01, Fase 0 tancada, manifest nou a `main` de neudet
            "dis_f0": "f4ca4eaa",
    }
    # 12-29 (3 campanyes: 99358777): els `<id>_resultats`, la taula de totes les geometries d'una campanya
    DESPRES_DE_RESULTATS = {
        "fin_caixa_04_resultats": "99358777", "fin_caixa_03_resultats": "99358777", "fin_58x50_01_resultats": "99358777",
    }
    conesgut = set(DESPRES_DE_06DE072) | set(DESPRES_DE_MB10A_D01) | set(DESPRES_DE_RESULTATS)
    noms = {d.name for d in ds}
    assert set(DESPRES_DE_06DE072) <= noms and len(DESPRES_DE_06DE072) == 31, set(DESPRES_DE_06DE072) - noms
    # Divergència fixada (23-12): `dis_f0` surt de l'energia mitjana i neudet la retira a `claude/task-6jn58g`;
    # un neudet sense la campanya no és un neudet trencat: el cens en perd una i ho diu.
    opcionals = {"dis_f0"}
    assert set(DESPRES_DE_MB10A_D01) - opcionals <= noms and len(DESPRES_DE_MB10A_D01) == 103, \
        set(DESPRES_DE_MB10A_D01) - opcionals - noms
    assert set(DESPRES_DE_RESULTATS) <= noms, set(DESPRES_DE_RESULTATS) - noms
    esperats = 167 - len(opcionals - noms)
    assert len(ds) == esperats, f"són {len(ds)} manifests, no {esperats} (30 de `06de072` + 31 de DESPRES_DE_06DE072 + " \
                           f"103 de DESPRES_DE_MB10A_D01 + 3 de DESPRES_DE_RESULTATS): ({len(noms - conesgut)} fora de la llista); si n'hi ha " \
                           f"de nous, afegeix-los amb la seva comissió a la llista que els toqui"
    n_cens = 0
    for d in ds:
        man = json.loads((d / "campanya_ui.json").read_text(encoding="utf-8"))
        for e in man["etapes"]:
            if "executada" not in e:                    # les CONF-PLA (`executada: false`) no surten d'`_etapa`
                assert set(e) - {"espectro", "informes"} == CLAUS_ETAPA, (d, e["nom"])   # `informes`: additiva (neudet §34); `espectro`: additiva (neudet §30, 30-11), només si hi ha directoris
        for c in man[CENS]:
            assert set(c) - {"motiu_aturada", "espectro", "informes"} == CLAUS_ETAPA, (d, c["nom"])
            assert c["anterior"] is None, (d, c["nom"])
            # §6b: qui publica, publica la **carpeta**; els fitxers els posa la vista.
            assert c["figures"] is None or isinstance(c["figures"], str), (d, c["nom"])
            n_cens += 1
    assert n_cens >= 20, f"el cens és buit a tot arreu ({n_cens} entrades): ells en tenen 24 a `06de072`"


def test_els_dos_camins_donen_el_mateix_cens_a_c04_draft(c04, tmp_path):
    """El que havíem escrit com a divergència —pel manifest una `_g4` del cens no podia dir quins candidats va
    verificar, i es veia sense figures— no passa amb el manifest de `06de072`: `_de_6b_entrada` tradueix el cens
    igual que el flux i els dos camins coincideixen. El que **sí** que segueix sent diferent és el compte
    `n_candidats`/`n_csv` (asimetria escrita a `_compareix`) i el text del `motor`."""
    man = json.loads((c04 / "campanya_ui.json").read_text(encoding="utf-8"))
    assert _per_nom(man[CENS])["S1_draft_g4"]["verificada_per"] == "S1_draft"      # l'ask (a), satisfeta

    amb = _per_nom(V.vista(c04)[CENS])
    sense = tmp_path / c04.name                       # el mateix directori, sense manifest: camí provisional
    shutil.copytree(c04, sense)
    (sense / "campanya_ui.json").unlink()
    prov = _per_nom(V.vista(sense)[CENS])

    for nom in ("S1_draft", "S1_draft_g4"):
        assert amb[nom]["verifica"] == prov[nom]["verifica"]
        assert amb[nom]["figures"] == prov[nom]["figures"]
        assert sorted((c["nom"], c["g4"]) for c in amb[nom]["candidats"]) == \
               sorted((c["nom"], c["g4"]) for c in prov[nom]["candidats"])
    assert amb["S1_draft_g4"]["verifica"] == "S1_draft"
    verificats = sorted(c["nom"] for c in amb["S1_draft"]["candidats"] if c["g4"])
    assert verificats == sorted(c["nom"] for c in amb["S1_draft_g4"]["candidats"])
    assert amb["S1_draft"]["figures"] == ["etapes/S1_draft/figures/eps_E.png",
                                          "etapes/S1_draft/figures/mapes_frontera.png",
                                          "etapes/S1_draft/figures/pareto.png"]      # l'ask (b), satisfeta


# ── MAN-FORAT: el que el manifest declara per motor, a disc hi és ────────────

CLAUS_MOTOR_RUTA = ("candidats_csv", "resultats_tub", "meta", "figures", "resum", "g4_comparacio")


def test_el_manifest_multi_motor_no_declara_cap_ruta_inexistent():
    """MAN-FORAT (neudet `6d06c41b`): una execució multi-motor declara `motors[]` (cada motor amb els seus
    fitxers i la germana `_g4`), `comparacio_motors` i `portes`. La UI serveix aquestes rutes tal com són,
    així que cadascuna ha d'existir relativa a l'arrel de la campanya — si neudet en publica una que no hi
    és, peta aquí abans que la pàgina enllaci al res. `judici` no es comprova: pot ser text, no camí."""
    ds = sorted(f.parent for f in _neudet().glob("disseny/**/campanya_ui.json") if ".claude" not in f.parts)
    n_motors = 0
    for d in ds:
        man = json.loads((d / "campanya_ui.json").read_text(encoding="utf-8"))
        for e in man["etapes"] + man[CENS]:
            if e.get("comparacio_motors"):
                assert (d / e["comparacio_motors"]).is_file(), (d, e["nom"], e["comparacio_motors"])
            for p in (e.get("portes") or []):
                assert (d / p).exists(), (d, e["nom"], p)
            for m in (e.get("motors") or []):
                n_motors += 1
                for clau in CLAUS_MOTOR_RUTA:
                    if m.get(clau):
                        assert (d / m[clau]).exists(), (d, e["nom"], m["nom"], clau, m[clau])
                for clau, p in (m.get("g4") or {}).items():    # la germana `<motor>_g4/` (`citable` no és ruta)
                    if isinstance(p, str):
                        assert (d / p).exists(), (d, e["nom"], m["nom"], "g4." + clau, p)
    assert n_motors >= 2, f"cap manifest amb `motors[]` ({n_motors}): el test passaria en buit — mb10b_cd en porta 2"


# ── el Pareto no absorbeix el cens (criteri que no és nostre) ───────────────

def test_les_columnes_de_pareto_sorten_només_del_flux(c04):
    """Les mètriques de `objectius.pareto` es comparen contra els `candidats.csv` de les etapes del flux. A
    `c04_draft` el flux ja no en té cap (les dues que han corregut són al cens), així que la pàgina diu el
    motiu i no pinta columnes. Que el cens hi entri seria canviar un criteri: és per a Albert, no per aquí."""
    p = V.vista(c04)["pareto"]
    assert p["eixos"] == [{"metrica": "eps_mitja", "sentit": "max"}, {"metrica": "cv", "sentit": "min"}]
    assert p["motiu"] == MOTIU_SENSE_CSV


# ── un neudet vell no pot fer que la UI endevini ────────────────────────────

def test_sense_el_criteri_de_neudet_peta_dient_on_buscar_lo(tmp_path, monkeypatch):
    nd = _neudet()
    guardat, V._MAN_NEUDET[:] = list(V._MAN_NEUDET), []
    try:
        monkeypatch.setattr(V, "neudet_root", lambda: tmp_path)
        with pytest.raises(V.CampanyaError, match=str(tmp_path / GEN)):
            V._manifest_neudet()
        (tmp_path / GEN).parent.mkdir(parents=True)
        (tmp_path / GEN).write_text("def res():\n    return 1\n", encoding="utf-8")
        V._MAN_NEUDET[:] = []
        with pytest.raises(V.CampanyaError, match="ec36a2d"):
            V._manifest_neudet()
    finally:
        V._MAN_NEUDET[:] = guardat
        V._manifest_neudet()                        # la resta de tests torna a tenir el de veritat


def test_una_campanya_sense_etapes_no_declarades_no_inventa_res(tmp_path):
    d = tmp_path / "cz"
    d.mkdir()
    (d / "campanya.yaml").write_text("id: cz\ndraft: true\netapes:\n  S1: {}\n", encoding="utf-8")
    m = V.manifest_provisional(d)
    assert m["etapes"] == [] and m[CENS] == []


# ── la pantalla: secció a part, retol, i el cens no va al Pareto ────────────

INDEX = (SRC / "static" / "index.html").read_text(encoding="utf-8")
TARGETA = INDEX.split("function kEtapa(e, noDecl){")[1].split("\nfunction ")[0]


def test_la_targeta_duna_entrada_del_cens_va_retolada_i_sense_pareto():
    """§13c/v1.26: l'etiqueta és «etapa no declarada»; i com que el cens no nodreix les columnes de Pareto
    (decret `7585843`), la seva targeta no pinta cap bloc de Pareto — ni el dibuix ni l'avís de motiu."""
    assert "'etapa no declarada al yaml'" in INDEX
    assert '<span class="tag t-wa">${RETOL_NO_DECL}</span>' in TARGETA
    assert TARGETA.count("kPareto(e, eix)") == 1
    assert "noDecl ? ''" in TARGETA


def test_el_flux_i_el_cens_es_pinten_en_dues_seccions_distintes():
    assert "out.push(kSeccioNoDecl(v, e => kEtapa(e, true)));" in INDEX
    # `.map(kEtapa)` passaria l'índex com a `noDecl`: a partir de la segona etapa del flux tot estaria retolat.
    # UI-MULTIMOTOR S7: el flux el pinta `kEtapesAmbIntents`, que crida `kEtapa(x)` sense segon argument.
    assert "v.etapes.map(kEtapa)" not in INDEX and "kEtapesAmbIntents(v.etapes)" in INDEX


def _campanya_sense_cens():
    for d in sorted({f.parent for f in _neudet().glob("disseny/**/campanya_ui.json") if ".claude" not in f.parts},
                    key=lambda p: p.name):
        if not json.loads((d / "campanya_ui.json").read_text(encoding="utf-8")).get(CENS):
            return d
    pytest.skip("cap campanya té el cens buit: cal-ne una per provar que la secció no s'inventa")


@pytest.mark.skipif(shutil.which("node") is None, reason="cal node per executar les funcions pures de la UI")
def test_el_js_del_cens_dona_el_mateix_repartiment_que_el_python(c04):
    """El tros pur de `index.html` (marcadors `NO-DECL-DEF`) reparteix igual que la vista de Python sobre les
    mateixes dades reals: el cens surt de la clau de neudet, la secció llista els mateixos noms en el mateix
    ordre, i cap entrada del cens no va a les columnes de Pareto."""
    amb, sense = V.vista(c04), V.vista(_campanya_sense_cens())
    assert amb[CENS] and not sense[CENS]
    js = (INDEX.split("// NO-DECL-DEF-BEGIN")[1].split("\n", 1)[1].split("// NO-DECL-DEF-END")[0] +
          "\nconst VS = " + json.dumps([amb, sense]) + ";\n"
          "console.log(JSON.stringify(VS.map(v => [kNoDecl(v).map(e => e.nom), kVaAlPareto(v, true), "
          "kVaAlPareto(v, false), kSeccioNoDecl(v, e => '|' + e.nom)])));")
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True)
    for v, (noms, al_pareto_cens, al_pareto_flux, seccio) in zip((amb, sense), json.loads(r.stdout)):
        assert noms == [e["nom"] for e in v[CENS]]
        assert al_pareto_cens is False
        assert al_pareto_flux is bool(v["pareto"]["eixos"])
        if v[CENS]:
            assert "<h2>Etapes no declarades al yaml</h2>" in seccio
            # UI-MULTIMOTOR S7 (encàrrec 2026-11-23): les targetes del cens van dins el plegat «Proves»;
            # els noms segueixen sent els mateixos, en el mateix ordre.
            assert seccio.endswith(''.join('|' + e["nom"] for e in v[CENS]) + "</details>")
            assert f'data-proves><summary>Proves ({len(v[CENS])})' in seccio
        else:
            assert seccio == ''                     # sense cens, cap secció i cap paraula inventada
