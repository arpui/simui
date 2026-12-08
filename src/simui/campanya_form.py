"""campanya_form.py — el formulari de «Definició de campanya» (contracte simphy_ui.md §4, C1).

Què és i què no
---------------
- `defaults()` és el `campanya.yaml` de **c04_draft**, llegit de neudet (no es copia), amb les energies de `validacions.json` (no les de c04).
- `schema()` és el que el formulari necessita saber, i ve de neudet:
    · els tipus de generador: el registre `GENERADORS` de `neudet.disseny.generadors`, i la seva
      ajuda: el paràgraf del docstring del mòdul (`generadors.py`), llegit en temps d'execució;
    · els camps de cada tipus: la taula `CAMPS` d'aquí, on cada clau porta la línia de
      `generadors.py` on neudet la llegeix. El test bessó comprova que la clau hi és, a aquella
      línia, i que no n'hi falta cap tipus;
    · les mètriques, sentits, pesos, cerca i xarxa: LLISTES TANCADES. Cada valor porta la línia de
      neudet on es llegeix (`METRIQUES_LINIA`, `CERQUES_LINIA`, …). `schema()` comprova que el
      registre de neudet diu exactament això, i si no ho diu, peta dient quin fitxer cal mirar;
    · els tubs: `tubs.json` (el catàleg de neudet), amb la marca de validat només si hi ha
      `validacions.json`. Si no n'hi ha, es diu «sense registre de validació (CAMP-1 pendent)».
- `to_yaml(form)` escriu el `campanya.yaml` d'esborrany amb les claus de neudet, en el mateix
  ordre. Valida la FORMA (que neudet la pugui llegir) i els valors dins de les llistes tancades
  (`FormError` amb el camp). Si un candidat és vàlid o no, ho diu neudet (`Campanya(dir).candidats`).
  `to_yaml` no necessita neudet: les llistes tancades estan aquí, amb les seves línies, i el test
  bessó comprova que són les de neudet.

El YAML, quan és una data (`creada: 2026-10-26`), es llegeix com a data: el formulari la porta com
a text ISO i `to_yaml` l'escriu sense cometes perquè neudet la llegeixi com a data.
"""
from __future__ import annotations

import ast
import copy
import datetime as _dt
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

from simphy.mcgen import design as DES
from simphy.mcgen import mc_sources as MS
from simphy.mcgen import detector_config as DC

from . import ancores_neudet as ANC

#: el campanya.yaml de referència, relatiu a l'arrel de neudet
C04_YAML = "disseny/campanyes/c04_draft/campanya.yaml"
#: fitxers de neudet d'on es llegeixen les llistes: només el nom; el directori és `_DIS` (el paquet)
#: o `_SCRIPTS` (els scripts). Els noms van així perquè l'auditoria de referències no els confongui
#: amb rutes d'aquest repo.
_DIS = ("src", "neudet", "disseny")
_SCRIPTS = ("scripts", "disseny")
_CONTRACTES = ("docs", "site", "contractes")     # els contractes de neudet (p. ex. `simphy_ui.md`), quan una dada encara no és al codi
GENERADORS_PY = "generadors.py"
OBJECTIUS_PY = "objectius.py"
CERCA_PY = "cerca.py"
CAMPANYA_PY = "campanya.py"
CAIXA_10A_PY = "caixa_10a.py"
AVALUADOR_PY = "avaluador.py"
CANDIDAT_PY = "candidat.py"
FITXA_PY = "fitxa.py"
# MB01-PARELLES (neudet 26-11): les línies d'on neudet diu cada regla; el test bessó i `_linia` les segueixen si neudet es mou
FORAT_ALT_LINIA = 32                         # fitxa.py: FORAT_ALTERNATIVA (forat {forma, costat_cm|radi_cm}, alternatiu a forat_cm)
FORAT_LINIA = 442                             # candidat.py: def violacions_forat
#: MB10A (neudet 27-11): les línies de fitxa.py on neudet diu el què és cada camp de `domini.bloc.reflectors` i `domini.bloc.barres`
EXTRES_10A_REFLECTORS_LINIA = 45                    # fitxa.py: EXTRES_10A («domini.bloc.reflectors»)
EXTRES_10A_BARRES_LINIA = 52                         # fitxa.py: EXTRES_10A («domini.bloc.barres»)
FORMES_FORAT_LINIA = 240                    # candidat.py: FORMES_FORAT
FORMA_FORAT = ("quadrat", "cilindre")
PARELLA_CLAU = "espai_parella_cm"             # UNA sola font del nom (Albert 29-11; abans sep_parella_cm): el test bessó el llegeix de neudet
PARELLA_LINIA = 625                          # generadors.py: def _parella_anell
#: PECA-TUB (coordinador amb Albert, 1-12): una PEÇA del catàleg `peces.json` com a tipus d'una tongada d'anells o punts, amb `gir` (0 | 90) i,
#: si porta parella, `espai_parella_cm`. Els números són només PISTES (no `*_LINIA`: sense àncora); la línia real es troba pel text (`_troba`).
CATALEG_PECES_PY = "cataleg_peces.py"
PECA_GIR_PISTA = 157                         # generadors.py: gir ∈ GIRS (valors dels atributs)
PECA_GIR_TOKEN = 'if nom == "gir"'
PECA_GIR_SENSE_PISTA = 243                   # generadors.py: ⛔ `gir` però cap tipus és una peça
PECA_FONT_PISTA = 255                        # generadors.py: ⛔ les peces només es col·loquen amb `anells` i `punts`
PECA_ESPAI_PISTA = 504                       # generadors.py: def _espais_peces (espai_parella_cm, z)
PECA_PARELLA_PISTA = 719                     # generadors.py: ⛔ `parella: true` amb una peça
#: MB10A-B (neudet 29-11): la font `tpe_lliure` i què n'exigeix neudet (cada ⛔ és d'on es llegeix)
TPE_CTX_LINIA = 1007                         # generadors.py: ⛔ «demana domini.tpe i domini.col_locacio»
TPE_MOSTRES_LINIA = 1015                    # generadors.py: ⛔ «cal seleccio: {mostres: N}» (no s'enumera)
TPE_LLAVOR_LINIA = 1073                     # generadors.py: ⛔ seleccio.llavor ≠ col_locacio.mostreig.llavor
TPE_TIPUS_LINIA = 1079                      # generadors.py: ⛔ un sol `tipus` a la tongada
TPE_EIX_LINIA = 1084                        # generadors.py: ⛔ només eix z
TPE_FITXA_LINIA = 533                        # fitxa.py: `elif font == "tpe_lliure"` (seleccio.mostres i tipus obligatoris)
#: MB10A-C1 (neudet 30-11, MB10A-C1 → main 55be2999): la malla 3D de peces (`domini.c1` + font `c1`). Cada línia és d'on neudet ho diu.
MALLA_PECES_PY = "malla_peces.py"
C1_NZ_LINIA = 36                             # malla_peces.py: NZ_C1 = 7 (centre + 3 parelles)
C1_CLAUS_LINIA = 332                         # malla_peces.py: CLAUS_C1 (font, nz, dz_cm, materials, bases)
C1_CLAUS_BASE_LINIA = 333                    # malla_peces.py: CLAUS_BASE (font, de, variant, buit_parella_cm, orbites)
C1_VALIDA_LINIA = 336                        # malla_peces.py: def violacions_c1_yaml (el jutge de `domini.c1`)
C1_CTX_LINIA = 1126                          # generadors.py: ⛔ «demana `domini.c1`»
C1_TIPUS_LINIA = 1136                        # generadors.py: ⛔ «c1: un sol `tipus` a la tongada»
C1_EIX_LINIA = 1138                          # generadors.py: ⛔ «c1: només eix z»
PECES_PY = "peces.py"                        # DOMINI-PECES (neudet 1-12, contracte v1.35 §31)
PECES_CLAUS_LINIA = 44                       # peces.py: CLAUS_PECES (simetria, simetria_z, patrons_per_defecte, llarg_cm, posicions)
PECES_VALIDA_LINIA = 107                     # peces.py: def violacions_peces_yaml (el jutge de `domini.peces`)
PECES_CTX_LINIA = 1180                       # generadors.py: ⛔ «`posicions.font: peces` demana `domini.peces`»
PECES_FITXA_LINIA = 540                      # fitxa.py: `elif font == "peces"` (tipus obligatori; domini.peces)
C1_FITXA_LINIA = 528                         # fitxa.py: `elif font == "c1"` (tipus obligatori; domini.c1)
PARELLA_FALTA_LINIA = 529                    # fitxa.py: parella sense espai_parella_cm (falten)
PARETO_ARRELS_LINIA = 1196                   # campanya.py: ob.pareto[-1], ob.pareto[0]
GRAELLA_PAPER_LINIA = 33                     # objectius.py: GRAELLA_PAPER_MEV (24 energies del paper)
PAPER_LINIA = 35                             # objectius.py: PAPER {mètrica: (tipus, E_max)}
MAI_AUTO_LINIA = 117                          # objectius.py: MAI_AUTO (no surten soles a `informatives: auto`)
PUNTS_PAPER_LINIA = 336                      # objectius.py: _punts_paper (⛔ si falta un punt de la graella al domini)
VERIFICA_G4_PY = "verifica_g4.py"
#: contracte §4: fraccions axials d'exemple (NO és una llista de neudet: neudet accepta qualsevol (0, 1])
CD_FRACCIONS = [0, 0.25, 0.5, 0.75, 1]
CD_ARCS_DEG = [360, 180]
SENSE_REGISTRE = "sense registre de validació (CAMP-1 pendent)"
_ID = re.compile(r"^[A-Za-z0-9_\-]+$")
_DATA_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ENTRADA = re.compile(r"^    ([a-z_]+)\s+·\s*(.*)$")          # «    nom  · text» dins d'un docstring de neudet
TUB = "__TUB__"                                                 # marca de la plantilla: el tub triat

# ── llistes tancades: cada valor és on neudet el diu ─────────────────────────
# Clau = valor acceptat; valor = línia (1-based) del fitxer on hi ha el valor. El test bessó comprova
# que la línia el conté; `schema()` comprova que els registres de neudet són exactament aquestes claus.

#: mètriques (objectius.py): el nom entre cometes, dins del registre
METRIQUES_LINIA: Dict[str, int] = {
    "eps_mitja": 71, "cv": 72, "rang": 73, "planor_f": 78, "eps_min": 80, "cd_cm2": 94, "eps_gamma": 95,   # METRIQUES
    "eps_av_10": 85, "eps_av_5": 89, "F_5": 91, "F_8": 92, "F_10": 93,                # PAPER (MB01-PARELLES P4; eps_av_5: COMPOSICIO, additiva)
    "eps5_eps1": 96,                               # PAPER (tipus «q»): quocient ε(5 MeV)/ε(1 MeV), mbg_A02 — neudet cceb0837
    "q_rang": 123, "q_monoton": 124, "res_E": 125,                                    # METRIQUES_GRUP (MET2)
    "N_obj": 152, "sE_N": 153, "n_ef": 154,                                           # METRIQUES_GRUP2 (IND)
    "res_E_k": 193, "err_grups": 194,                                              # METRIQUES_GRUP3 (MET3)
}
#: les mètriques que neudet afegeix soles al Pareto o a la restricció (objectius.py:257-259)
AUTO_LINIA = 319
#: sentit (objectius.py:425: `1 if s == "max" else -1`): «max»; qualsevol altra cosa és min
SENTITS = ("max", "min")
SENTITS_LINIA = 500
#: les mètriques que neudet afegeix soles (objectius.py: GEOMETRIQUES, GRUP, GRUP2, GRUP3)
AUTO_NOMS = {"cd_cm2", "q_rang", "q_monoton", "res_E", "N_obj", "sE_N", "n_ef", "res_E_k", "err_grups"}
#: les mètriques per defecte de l'objectiu (objectius.py:245): les que no són geomètriques ni de SOROLL
DEFECTE_NOMS = ("eps_mitja", "cv", "rang", "eps_min")
#: pesos (objectius.py): `cfg.get("pesos", "uniforme")` i el `elif` de letargia
PESOS_LINIA: Dict[str, int] = {"uniforme": 294, "letargia": 296}
PESOS_DEFECTE_LINIA = 292
#: energies: «totes» (objectius.py:226); subconjunt dins de la graella (objectius.py:231)
ENERGIES_LINIA = 286
GRAELLA_LINIA = 287
K_SIGMA_LINIA = 322
ERR_GRUPS_CAL_LINIA = 236        # «err_grups: cal objectius.grups_MeV» (és l'única mètrica que en vol)
#: ε-restricció per defecte (objectius.py:255)
RESTRICCIO_LINIA = 317
#: valors de la mètrica per defecte de l'objectiu, i què fa neudet si el camp manca
DEFECTE_NOMS_LINIA = 301
#: OBJ (contracte §14, cicle nou): la taula de neudet (`objectius.taula_objectius`) és la font de la llista de
#: mètriques per finalitat, dels àlies i dels operadors: NO se'n copia res aquí (FORM-COPIA-UI, 2026-11-19 — la
#: còpia `FINALITAT_METRIQUES` va quedar sense `planor_f` i tombava el formulari de `mb10b_ref`). La validació
#: (`_errors_objectius_nou`) i `schema()` la llegeixen en directe; una mètrica nova a neudet s'accepta sense tocar simui.
#: `schema()` només comprova el que no pot canviar sols: que cada mètrica que la taula declara existeixi a la llista
#: de neudet, i que les línies citades siguin les reals.
FINALITATS_LINIA = 599                       # FINALITATS: Dict[str, dict] = {
TAULA_LINIA = 1367                           # def taula_objectius()
#: `eps_gamma` surt permesa perquè neudet la porta a `informatives` (família D «soroll»); NO pot decidir: la UI ho
#: filtra amb `taula_objectius()["soroll"]["mai_decideix"]`, que ve de `SOROLL` de neudet (contracte §21)
PESOS_NOUS = ("letargia", "uniforme")         # i {espectre: <fitxer>}
CLAUS_NOVES = ("finalitat", "objectius", "informatives", "preferencia", "restriccions")
CLAUS_VELLES = ("metriques", "pareto", "restriccio", "c_cv")
#: cerca (cerca.py): el registre `@registra("…")` i el camp que llegeix
CERQUES_LINIA: Dict[str, int] = {"exhaustiva": 37, "aleatoria": 42, "halving": 49}
CERCA_DEFECTE_LINIA = 31                       # tipus = spec.get("tipus", "exhaustiva")
CERCA_EXEC_DEFECTE_LINIA = 175                 # campanya.py: e.get("cerca", {"tipus": "exhaustiva"})
#: camps de cada tipus de cerca: (clau, tipus, mínim, obligatori, línia, descripció)
CERCA_CAMPS: Dict[str, List[Dict[str, Any]]] = {
    "exhaustiva": [
        {"clau": "n", "tipus": "enter", "minim": 1, "obligatori": False, "linia": 39,
         "descripcio": "neutrons per candidat; per defecte avaluacio.n_cribratge (campanya.py:141)"},
    ],
    "aleatoria": [
        {"clau": "mostres", "tipus": "enter", "minim": 1, "obligatori": True, "linia": 45,
         "descripcio": "candidats a l'atzar; sense ell, neudet falla (spec[\"mostres\"])"},
        {"clau": "llavor", "tipus": "enter", "minim": None, "obligatori": False, "linia": 44,
         "descripcio": "llavor del sorteig (per defecte 0)"},
        {"clau": "n", "tipus": "enter", "minim": 1, "obligatori": False, "linia": 46,
         "descripcio": "neutrons per candidat; per defecte avaluacio.n_cribratge"},
    ],
    "halving": [
        {"clau": "n_inicial", "tipus": "enter", "minim": 1, "obligatori": False, "linia": 51,
         "descripcio": "neutrons del cribratge; per defecte avaluacio.n_cribratge"},
        {"clau": "n_final", "tipus": "enter", "minim": 1, "obligatori": False, "linia": 51,
         "descripcio": "neutrons de la ronda final; per defecte avaluacio.n_final"},
        {"clau": "fraccio", "tipus": "num", "minim": 0, "maxim": 1, "exclou_minim": True, "obligatori": False, "linia": 54,
         "descripcio": "fracció dels candidats que passen (per defecte 0,1). neudet no en comprova el rang"},
        {"clau": "min_finalistes", "tipus": "enter", "minim": 1, "obligatori": False, "linia": 54,
         "descripcio": "mínim de finalistes, encara que la fracció en doni menys (per defecte 5)"},
    ],
}
#: avaluació (campanya.py / avaluador.py)
XARXES_LINIA: Dict[str, int] = {"A": 233, "B1": 233}
XARXA_DEFECTE_LINIA = 119
MODES_LINIA: Dict[str, int] = {"lots": 189, "per_energia": 189, "continu": 189}
MODE_DEFECTE_LINIA = 118
CD_MODE_REGLA_LINIA = 121                      # «Cd: cal mode continu i xarxa B1»
#: camps numèrics d'avaluació: (clau, línia de campanya.py que els llegeix, mínim, descripció)
AVALUACIO_CAMPS: Dict[str, Dict[str, Any]] = {
    "n_cribratge": {"linia": 141, "minim": 1, "defecte": 200000,
                    "descripcio": "neutrons per candidat al cribratge (la cerca els usa com a N per defecte)"},
    "n_final": {"linia": 142, "minim": 1, "defecte": 2000000,
                "descripcio": "neutrons per candidat a la ronda final (halving)"},
    "lot": {"linia": 135, "minim": 1, "defecte": 500000,
            "descripcio": "primaris per lot de GPU; per sobre, neudet els parteix en lots (avaluador.py:182)"},
}
GEOM_VECT_LINIA = 136
GEOM_VECT_DEFECTE = True
#: E12-CERT (2026-11-27): mode elàstic de la xarxa i les taules CM de H i C (campanya.py:427, avaluador.py:62)
ELASTIC_KIN_MODES_LINIA = 62
ELASTIC_KIN_YAML_LINIA = 427
#: XARXA-PER-ENERGIA (coordinador 2026-11-28): estructura i exclusivitat (campanya.py:495, xarxa_per_energia_cfg)
XARXA_PER_ENERGIA_LINIA = 495


def _elastic_kin_modes() -> Optional[List[str]]:
    """`ELASTIC_KIN_MODES` de neudet (`avaluador.py`), o None si el neudet instal·lat no ho publica."""
    try:
        DES._neudet()
        from neudet.disseny.avaluador import ELASTIC_KIN_MODES
        return list(ELASTIC_KIN_MODES)
    except Exception:                                            # noqa: BLE001
        return None


def _xarxa_regla() -> Optional[str]:
    """`REGLA` de neudet (`xarxa_energia.py`), o None si el neudet instal·lat no ho publica."""
    try:
        DES._neudet()
        from neudet.disseny.xarxa_energia import REGLA
        return str(REGLA)
    except Exception:                                            # noqa: BLE001
        return None

#: Cd (candidat.py): fracció 0 = sense Cd; si no, (0, 1]. Arc (0, 360] (candidat.py:219-224)
CD_FRACCIO_LINIA = 221
CD_ARC_LINIA = 224
#: font (candidat.py:256 docstring)
FONT_LINIA = 256
FONT_TIPUS = ["iso", "feix"]
EIXOS = ["x", "y", "z"]
#: l'eix per defecte del feix (candidat.py:289)
EIX_DEFECTE_LINIA = 289
#: la nota ("**Què:**") que neudet copia al resum (campanya.py:245)
NOTA_LINIA = 245
#: la graella de slots (generadors.py): pas no nul, i ocupats
SLOTS_PAS_LINIA = 184

#: Les tongades (GEN-U, contracte UI v1.3 §10): FONTS, LLIGAMS i ATRIBUTS són els de `neudet.disseny.generadors`.
#: Les descripcions són el text del formulari (no una dada de neudet).
FONTS_TEXT = {
    "punts": "posicions fixes (x, y, z) que escrius una a una",
    "malla": "una malla de posicions permeses: se'n trien k per candidat (k = 1: un tub a cada punt)",
    "anells": "anells (radi r, n tubs, angle φ); r, n i φ poden ser un valor, una llista o un rang",
    "dat": "un candidat fix d'un fitxer .dat",
    "tpe_lliure": "tPE en òrbites D2 dins del nucli massís (posicions contínues, a l'atzar): demana domini.tpe i domini.col_locacio",
    "c1": "malla 3D de peces sobre candidats de B ja triats (patró PE|aire per òrbita D2): demana domini.tpe, domini.col_locacio i domini.c1",
    "peces": "llista lliure de peces tPE (posicions i orientació; la simetria només en fa les còpies): demana domini.tpe, domini.col_locacio i domini.peces",
}
LLIGAMS_TEXT = {
    "global": "tots els tubs de la tongada iguals (un valor per candidat)",
    "grup": "igual dins de cada grup (anell o grup de punts); cada grup pot ser diferent",
    "tub": "cada tub pot ser diferent",
}
MALLA_FORMES = ["quadrada", "hexagonal", "polar"]
INTERN_TRADUCCIO = ("_antic",)              # camps que neudet afegeix en traduir un `generador` antic; la UI no els escriu


class FormError(ValueError):
    """Un formulari que no es pot escriure com a campanya.yaml. El missatge diu què cal canviar."""


# ── neudet: els valors per defecte i els tipus ──────────────────────────────

def _jsonable(x: Any) -> Any:
    """Dates de YAML → text ISO, recursivament (el formulari és JSON)."""
    if isinstance(x, dict):
        return {k: _jsonable(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_jsonable(v) for v in x]
    if isinstance(x, (_dt.date, _dt.datetime)):
        return x.isoformat()
    return x


def de_fitxer(f: Path, marca: bool = False) -> Dict[str, Any]:
    """Un `campanya.yaml` de neudet com a dict per al formulari (dates com a text ISO). Mai no l'escriu.
    `marca=True` (una campanya que s'obre per modificar-la, no una plantilla): hi afegeix `_no_editables` i `_conserva`
    (vegeu `marca_no_editables`), perquè el desat no perdi mai cap clau."""
    f = Path(f)
    if not f.exists():
        raise DES.DesignError(f"no trobo {f}: cal un campanya.yaml de neudet")
    data = yaml.safe_load(f.read_text())
    if not isinstance(data, dict):
        raise DES.DesignError(f"{f}: el campanya.yaml no és un diccionari")
    form = a_inventari(_jsonable(_a_tongades(data)))
    return marca_no_editables(form) if marca else form


# ── INV (contracte UI §10c): el formulari és «primer els tubs disponibles, després on van» ──
#: clau del formulari (no del yaml) amb la nota de conversió d'una campanya antiga: {convertida: [...], nomes_lectura: motiu|None}
CONVERSIO = "_conversio"
#: claus del formulari (no del yaml): les rutes del yaml que la UI no sap editar (es conserven) i les claus que cal deixar tal com són en desar
NO_EDITABLES = "_no_editables"
CONSERVA = "_conserva"
#: claus només del formulari: mai no van al yaml
CLAUS_FORMULARI = (CONVERSIO, NO_EDITABLES, CONSERVA)

_L = None                                    # fulla: el valor sencer és editable (o gestionat) per la UI
_CD = _L
#: L'arbre del que la UI sap EDITAR d'un campanya.yaml. `None` = fulla; dict = les claus conegudes; `{"*": …}` = qualsevol clau amb
#: aquest subarbre; `[sub]` = llista d'elements amb el subarbre. Tot el que no hi és es CONSERVA (regla de l'Albert, 27-11: el formulari
#: MAI no perd una clau en desar) i la UI ho avisa («clau no editable des de la UI: es conserva»). Les claus que gestiona la UI i no
#: s'editen (id, creada, estat, draft, fitxa, confirmacio, resum, pendents, deriva_de, substituïda_*) no s'avisen.
_EDITABLE: Dict[str, Any] = {
    "id": _L, "creada": _L, "estat": _L, "draft": _L, "fitxa": _L, "confirmacio": _L, "resum": _L, "pendents": _L,
    "deriva_de": _L, "substituïda_per": _L, "substituïda_data": _L, "substituïda_motiu": _L,
    "domini": {
        "bloc": {"material": _L, "densitat_gcm3": _L, "mides_cm": _L, "forat_cm": _L, "forma": _L, "radi_cm": _L, "alzada_cm": _L,
                 "forat": {"forma": _L, "costat_cm": _L, "radi_cm": _L}},
        "energies_MeV": _L, "entre": _L, "tipus_tub": _L, "diagnostic": _L, "cossos": _L, "humitat_relativa_pct": _L, "temperatura_C": _L,
        "font": {"tipus": _L, "pos_cm": _L},
        "restriccions": {"n_tubs": _L, "marge_bloc_cm": _L, "sep_min_cm": _L, "r_min_font_cm": _L},
        # MB10A-C1: les claus són les de `malla_peces.CLAUS_C1` / `CLAUS_BASE` (el test bessó les compara amb neudet)
        # DOMINI-PECES: les claus són les de `peces.CLAUS_PECES` / `CLAUS_POSICIO` (el test bessó les compara amb neudet)
        "peces": {"simetria": _L, "simetria_z": _L, "patrons_per_defecte": _L, "llarg_cm": _L, "a_partir_de": _L,
                  "posicions": [{"peca": _L, "x": _L, "y": _L, "z": _L, "eix": _L, "gir": _L, "var_x": _L, "var_y": _L, "var_z": _L,
                                 "patrons": _L, "espai_parella_cm": _L, "llarg_cm": _L}]},
        "c1": {"font": _L, "nz": _L, "dz_cm": _L, "materials": _L,
               "bases": [{"font": _L, "de": _L, "variant": _L, "espai_parella_cm": _L,
                          "orbites": [{"tipus": _L, "x": _L, "y": _L, "rot": _L}]}]},
    },
    "etapes": {"*": {
        "que": _L, "pregunta": _L, "de": _L, "n_tubs": _L, "cerca": _L, "generador": _L,
        "composicio": {"de": _L, "anells_cd": _L, "filtre_cm": _L, "objectius": _L, "candidats": _L, "k": _L,
                       "max_combinacions": _L, "de_motor": _L, "k_per_base": _L, "objectius_F5": _L},      # COMPOSICIO (neudet 27-11, contracte §30): composicio.py CLAUS_*
        "tongades": [{
            "nom": _L, "inventari": _L, "seleccio": _L, "eix": _L, "max_candidats": _L, "tipus": _L, "cd": _CD, "gir": _L,
            "posicions": {
                "font": _L, "n_total": _L, "ordenats": _L, "malla": _L, "z": _L, "forma": _L, "r": _L, "theta": _L, "k": _L,
                "pas_cm": _L, "r_min_cm": _L, "r_max_cm": _L, "x": _L, "y": _L,
                "anells": [{"r": _L, "n": _L, "phi": _L, "z": _L, "eix": _L, "fixats": _L, "tipus": _L, "cd": _CD,
                            "parella": _L, PARELLA_CLAU: _L, "gir": _L, "espai_parella_cm": _L}],
                "punts": [{"x": _L, "y": _L, "z": _L, "eix": _L, "tipus_permesos": _L, "tipus": _L, "cd": _CD, "gir": _L,
                           "espai_parella_cm": _L}],
            },
        }],
    }},
    "objectius": _L,
    "avaluacio": {"xarxa": _L, "mode": _L, "n_cribratge": _L, "n_final": _L, "lot": _L, "geom_vect": _L, "ckpts": _L,
                  "motors": _L, "geometria": _L, "elastic_kin_mode": _L,
                  "elastic_cm_taules": {"H": _L, "C": _L},
                  "xarxa_per_energia": {"llindar_MeV": _L,
                                        "baix": {"ckpts": _L, "elastic_kin_mode": _L, "elastic_cm_taules": {"H": _L, "C": _L}},
                                        "alt": {"ckpts": _L, "elastic_kin_mode": _L, "elastic_cm_taules": {"H": _L, "C": _L}}}},
    "verificacio": {"hits": _L, "mon_mig_cm": _L, "energies_MeV": _L, "millors_F5": _L, "control": _L, "quants": _L, "n_per_energia": _L},         # energies_MeV: VER-24E (contracte §31 v1.30)
}


def claus_no_editables(form: Any) -> List[str]:
    """Les rutes (`domini.font.con`, `etapes.S1.motors`, …) d'un formulari que la UI no sap editar: es conserven tal com són en
    desar, i la pantalla les ensenya. Les claus del formulari (que comencen per `_`) no hi compten."""
    out: List[str] = []

    def camina(x: Any, arbre: Any, ruta: str) -> None:
        if arbre is None:
            return
        if isinstance(arbre, list):
            for i, v in enumerate(x if isinstance(x, list) else []):
                camina(v, arbre[0], "%s[%d]" % (ruta, i))
            return
        if not isinstance(x, dict):
            return
        for k, v in x.items():
            if isinstance(k, str) and k.startswith("_") and not ruta:
                continue
            r = "%s.%s" % (ruta, k) if ruta else str(k)
            sub = arbre.get(k, arbre.get("*", False)) if "*" in arbre else arbre.get(k, False)
            if sub is False:
                out.append(r)
            else:
                camina(v, sub, r)

    camina(form, _EDITABLE, "")
    return out


def marca_no_editables(form: Dict[str, Any]) -> Dict[str, Any]:
    """Afegeix `_no_editables` (les rutes que la UI no edita) i `_conserva` (les claus que el desat ha de deixar tal com són:
    `domini.tipus_tub`, que SIMPLIFICA treu quan les tongades són explícites, però en un yaml que ja el porta és seu)."""
    if not isinstance(form, dict):
        return form
    ne = claus_no_editables(form)
    if ne:
        form[NO_EDITABLES] = ne
    if isinstance((form.get("domini") or {}).get("tipus_tub"), (list, str)):
        form[CONSERVA] = ["domini.tipus_tub"]
    return form


def _lletra(i: int) -> str:
    s, i = "", i + 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _un(v: Any) -> Tuple[bool, Any]:
    """(és un sol valor, el valor) d'un atribut: valor, llista d'un element o {valors: [un]}."""
    if isinstance(v, dict) and "valors" in v:
        v = v["valors"]
    if isinstance(v, list):
        return (len(v) == 1, v[0] if len(v) == 1 else v)
    return (True, v)


def _cd_simple(cd: Any) -> Tuple[bool, Dict[str, Any]]:
    """(és un sol valor, el Cd normalitzat {fraction[, arc, centre]}). Fracció 0 = sense Cd (arc i centre no compten)."""
    cd = cd if isinstance(cd, dict) else {"fraction": 0}
    vals = {}
    for k in ("fraction", "arc", "centre"):
        if k in cd:
            ok, v = _un(cd[k]) if not isinstance(cd[k], dict) else (False, cd[k])
            if not ok:
                return False, cd
            vals[k] = v
    if not vals.get("fraction"):
        return True, {"fraction": 0}
    return True, {k: vals[k] for k in ("fraction", "arc", "centre") if k in vals}


def _cd_trivial(cd: Any) -> bool:
    ok, c = _cd_simple(cd)
    return ok and not c.get("fraction")


def _n_fix(n: Any) -> Optional[int]:
    """L'n d'un anell si és un sol enter (valor, llista d'un, rang de == a); si no, None."""
    if isinstance(n, dict) and {"de", "a"} <= set(n):
        return int(n["de"]) if n["de"] == n["a"] else None
    ok, v = _un(n)
    return int(v) if ok and isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _converteix_tongada(t: Dict[str, Any], tub0: Optional[str]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Una tongada d'abans (`tipus` per tongada, anell o punt) → la mateixa amb `inventari` de recursos (els mateixos tubs a cada
    candidat). (tongada nova, None) o (None, per què no es pot)."""
    t = copy.deepcopy(t)
    pos = t.get("posicions") or {}
    font = pos.get("font")
    sel = t.get("seleccio", "exhaustiu")
    if sel not in (None, "exhaustiu"):
        return None, "fa servir «mostres»: amb un inventari el sorteig seria un altre"
    ok_t, tp_t = _un(t.get("tipus", tub0))
    cd_t = t.get("cd")
    llig_t = (cd_t or {}).get("lligam", "global") if isinstance(cd_t, dict) else "global"
    ok_cdt, cdn_t = _cd_simple(cd_t)
    for k in ("tipus", "cd"):
        t.pop(k, None)
    if font == "malla":
        if not ok_t or not tp_t:
            return None, "la malla prova un ventall de tipus (cada tub, un dels tipus): no és un inventari fix"
        k = pos.get("k", 1)
        if not isinstance(k, int) or k < 1:
            return None, "la malla no diu quants tubs (k)"
        if not ok_cdt and llig_t not in ("global", "tub"):
            return None, "el Cd en ventall té lligam «%s»" % llig_t
        cd = cdn_t if ok_cdt else dict(cd_t)
        t["inventari"] = [{"nom": "A", "tipus": tp_t, "quantitat": k, "cd": cd}]
        return t, None
    if font not in ("anells", "punts"):
        return None, "font %r" % font
    its = pos.get("anells") if font == "anells" else pos.get("punts")
    claus, ns = [], []
    for i, q in enumerate(its or []):
        ok, tp = _un(q.get("tipus", tp_t))
        if not ok or not tp:
            return None, "%s %d prova un ventall de tipus" % ("l'anell" if font == "anells" else "el punt", i + 1)
        cdq = q.get("cd", cd_t)
        okc, cdn = _cd_simple(cdq)
        if not okc:
            if q.get("cd") is not None:
                return None, "%s %d té un ventall de Cd propi" % ("l'anell" if font == "anells" else "el punt", i + 1)
            cdn = None                                   # el ventall de la tongada: només amb un sol recurs (es mira a sota)
        claus.append((tp, json.dumps(cdn, sort_keys=True)))
        ns.append(1 if font == "punts" else _n_fix(q.get("n")))
    unics = list(dict.fromkeys(claus))
    if not ok_cdt and (len(unics) > 1 or llig_t not in ("global", "tub")):
        return None, "el Cd de la tongada és un ventall i hi ha més d'un tipus de tub (o lligam «%s»)" % llig_t
    noms = {k: _lletra(i) for i, k in enumerate(unics)}
    if font == "anells":
        nt = pos.get("n_total")
        if len(unics) == 1:
            tot = nt if isinstance(nt, int) else (sum(ns) if all(n is not None for n in ns) else None)
            if tot is None:
                return None, "els anells tenen n variable i cap n_total: no hi ha un nombre de tubs fix"
            quant = {unics[0]: tot}
        else:
            if any(n is None for n in ns):
                return None, ("hi ha anells de tipus diferents amb n variable (p. ex. c02 S3): un inventari fix no ho pot dir en "
                              "una sola tongada")
            if isinstance(nt, int) and nt != sum(ns):
                return None, "n_total %d no és la suma dels anells (%d): cap candidat" % (nt, sum(ns))
            quant = {}
            for k, n in zip(claus, ns):
                quant[k] = quant.get(k, 0) + n
        if not sum(quant.values()):
            return None, "cap tub"
        for q, k, n in zip(its, claus, ns):
            q.pop("tipus", None); q.pop("cd", None)
            if len(unics) > 1:
                q["n"] = n
                if n:
                    q["fixats"] = {noms[k]: n}
        pos.pop("n_total", None)
    else:
        quant = {}
        for k in claus:
            quant[k] = quant.get(k, 0) + 1
        for q, k in zip(its, claus):
            q.pop("tipus", None); q.pop("cd", None)
            if len(unics) > 1:
                q["tipus_permesos"] = [noms[k]]
    inv = []
    for k in unics:
        if not quant.get(k):
            continue
        cd = json.loads(k[1]) if k[1] != "null" else dict(cd_t)
        inv.append({"nom": noms[k], "tipus": k[0], "quantitat": quant[k], "cd": cd})
    t["inventari"] = inv
    return t, None


def a_inventari(form: Dict[str, Any]) -> Dict[str, Any]:
    """INV: cada tongada del formulari en la forma nova (inventari de recursos `[{nom, tipus, quantitat, cd}]`, sense `tipus` ni
    `cd` per anell, punt o tongada). Una tongada d'abans es converteix (els mateixos tubs a cada candidat; ho comprova el test
    contra neudet) i ho diu a `_conversio.convertida`; si no es pot, la campanya s'obre en **només lectura** i
    `_conversio.nomes_lectura` diu per què. `{tipus: n}` (INV-T) passa a llista amb nom = tipus."""
    form = copy.deepcopy(form)
    et = form.get("etapes") if isinstance(form, dict) else None
    if not isinstance(et, dict):
        return form
    dom = form.get("domini") or {}
    tub0 = (dom.get("tipus_tub") or [None])[0]
    conv, ro = [], []
    for nom, e in et.items():
        ts = (e or {}).get("tongades") if isinstance(e, dict) else None
        if not isinstance(ts, list):
            continue
        for i, t in enumerate(ts):
            if not isinstance(t, dict):
                continue
            font = (t.get("posicions") or {}).get("font")
            on = "etapa %s, tongada «%s»" % (nom, t.get("nom", i))
            if font in ("dat", "tpe_lliure", "c1", "peces"):          # DOMINI-PECES: `peces` tampoc no té inventari. MB10A-C1: `c1` tampoc no té inventari (les posicions són les `bases`). MB10A-B: `tpe_lliure` no té inventari (neudet: n_tpe surt de `col_locacio`)
                continue
            inv = t.get("inventari")
            if isinstance(inv, list):
                continue
            if font == "anells" and isinstance(t.get("seleccio"), dict) and "mostres" in t["seleccio"]:
                continue                                    # PECA-TUB (coordinador, 2-12): anells amb mostreig és legítim (B01): no s'hi converteix (un inventari canviaria el sorteig) però tampoc es congela
            if font == "anells" and any(isinstance(x, dict) and x.get("simetria") is not None
                                        for x in (t.get("posicions") or {}).get("anells") or []):
                continue                                    # ANELLS-EDITABLES (2-12): anells amb `simetria` (B01, exhaustiu) no tenen `n`: el nombre de tubs surt de la simetria, no hi ha inventari a derivar; mai només lectura
            if isinstance(inv, dict):                       # INV-T: {tipus: n} → recursos amb nom = tipus
                its = (t.get("posicions") or {}).get("anells") or (t.get("posicions") or {}).get("punts") or []
                if not all(_cd_trivial(x.get("cd")) for x in [t] + list(its)):
                    ro.append("%s: inventari amb Cd per tongada o per anell (el Cd ara és del recurs)" % on)
                    continue
                t["inventari"] = [{"nom": k, "tipus": k, "quantitat": q, "cd": {"fraction": 0}} for k, q in inv.items()]
                for x in [t] + list(its):
                    x.pop("cd", None)
                conv.append("%s: inventari {tipus: n} → recursos (nom = tipus)" % on)
                continue
            nou, motiu = _converteix_tongada(t, tub0)
            if nou is None:
                ro.append("%s: %s" % (on, motiu))
                continue
            ts[i] = nou
            conv.append("%s: %s" % (on, ", ".join("%s = %d × %s" % (r["nom"], r["quantitat"], r["tipus"]) for r in nou["inventari"])))
    if conv or ro:
        form[CONVERSIO] = {"convertida": conv, "nomes_lectura": "; ".join(ro) or None}
    return form


def _neteja_traduccio(x: Any) -> Any:
    """Treu els camps propis de la traducció (`_antic`, `nom_candidat`, `params` de la tongada de `punts`): no són al contracte."""
    if isinstance(x, dict):
        return {k: _neteja_traduccio(v) for k, v in x.items() if k not in INTERN_TRADUCCIO and k not in ("nom_candidat", "params")}
    if isinstance(x, list):
        return [_neteja_traduccio(v) for v in x]
    return x


def _explicita(t: Dict[str, Any]) -> Dict[str, Any]:
    """Els valors que la fitxa (`fitxa: 1`) exigeix explícits i que la traducció deixa per defecte: `seleccio`, `z`, `phi` i
    `eix`. Cap no canvia el candidat: són els valors per defecte de neudet (exhaustiu, z = 0, φ = 0, eix z)."""
    t.setdefault("seleccio", "exhaustiu")
    pos = t.get("posicions") or {}
    f = pos.get("font")
    if f == "malla":
        pos.setdefault("z", 0)
    if f == "punts":
        for q in pos.get("punts") or []:
            q.setdefault("z", 0)
    if f == "anells":
        for a in pos.get("anells") or []:
            a.setdefault("phi", 0)
    if f in ("punts", "anells", "malla") and "eix" not in t:
        its = pos.get("punts") if f == "punts" else pos.get("anells") if f == "anells" else []
        if not its or any("eix" not in q for q in its):
            t["eix"] = "z"
    return t


def _a_tongades(data: Dict[str, Any]) -> Dict[str, Any]:
    """Un campanya.yaml amb `generador` (antic) → el mateix amb `tongades` (GEN-U), traduït per neudet
    (`generadors.tradueix_antic`): els mateixos candidats i hashes. No toca el que ja porta `tongades`."""
    et = data.get("etapes") if isinstance(data, dict) else None
    if not isinstance(et, dict) or not any(isinstance(e, dict) and "generador" in e for e in et.values()):
        return data
    _, gen = DES._neudet()
    dom = data.get("domini") or {}
    restr = dom.get("restriccions") or {}
    out = copy.deepcopy(data)
    for nom, e in out["etapes"].items():
        if isinstance(e, dict) and "generador" in e and "tongades" not in e:
            ctx = dict(tipus=list(dom.get("tipus_tub") or []), n_tubs=e.get("n_tubs", restr.get("n_tubs")),
                       restriccions=restr, arrel=".")
            ts = [_explicita(t) for t in _neteja_traduccio(gen.tradueix_antic(e["generador"], ctx))]
            e2 = {}
            for k, v in e.items():                           # `tongades` al lloc de `generador`
                e2["tongades" if k == "generador" else k] = ts if k == "generador" else v
            out["etapes"][nom] = e2
    return out


def defaults() -> Dict[str, Any]:
    """El `campanya.yaml` de c04_draft de neudet (dict, dates com a text ISO) **amb les energies del domini de neudet**.

    c04_draft és una campanya antiga i no es toca: `domini.energies_MeV` d'una campanya nova NO surt d'allà sinó de la font única,
    `validacions.json` (`domini.energies_MeV.per_defecte`; = `objectius.GRAELLA_PAPER_MEV`, les 24 E del paper fins a 10 MeV).
    Si neudet no la publica, error amb on buscar-ho (mai s'inventen energies)."""
    d = de_fitxer(DES.neudet_root() / C04_YAML)
    dom = energies_domini()
    if dom is None:
        raise DES.DesignError("energies per defecte: neudet no publica `domini.energies_MeV.per_defecte` a validacions.json "
                              f"({DC.config_dir() / 'validacions.json'}; = objectius.py GRAELLA_PAPER_MEV): actualitza neudet")
    d.setdefault("domini", {})["energies_MeV"] = list(dom["per_defecte"])
    return d


# Contracte UI §19 (font per defecte d'una campanya nova): font isòtropa sobre l'eix, a 5 cm de la cara z− del bloc, entre = buit.
# El 5 cm és del contracte (no és a neudet); la UI només l'aplica, neudet jutja la font (FONT-A/B).
FONT_CARA_CM = 5
FONT_CARA_MM_ERROR = 0.1                    # §19: neudet dona error si la font és a menys d'1 mm d'una cara (en cm)


def font_defecte(mides_cm) -> Dict[str, Any]:
    """§19: `{tipus: iso, pos_cm: [0, 0, −(mides_cm[2]/2 + 5)]}`."""
    if not _llista_de(mides_cm, _pos, 3):
        raise DES.DesignError("font per defecte: calen les tres mides del bloc (domini.bloc.mides_cm), en cm")
    z = -(float(mides_cm[2]) / 2 + FONT_CARA_CM)
    return {"tipus": "iso", "pos_cm": [0, 0, int(z) if z == int(z) else z]}


def font_avis(domini: Dict[str, Any]) -> Optional[str]:
    """`dins` | `cara` | None: la font iso és dins del bloc o a menys d'1 mm d'una cara (§19; neudet FONT-A/B). Només avís.
    §22: amb `forma: cilindre` la distància es mesura a la cara cilíndrica i a les dues bases; sense `radi_cm`/`alzada_cm`
    no hi ha bloc per comparar i no se n'inventa cap (§22: aquests dos camps no tenen valor per defecte)."""
    f = domini.get("font") or {}
    b = domini.get("bloc") or {}
    if f.get("tipus") != "iso" or not _llista_de(f.get("pos_cm"), _num, 3):
        return None
    p = [float(x) for x in f["pos_cm"]]
    if b.get("forma") == "cilindre":
        if not (_pos(b.get("radi_cm")) and _pos(b.get("alzada_cm"))):
            return None
        d = [math.hypot(p[0], p[1]) - float(b["radi_cm"]), abs(p[2]) - float(b["alzada_cm"]) / 2]
    else:
        m = b.get("mides_cm")
        if not _llista_de(m, _pos, 3):
            return None
        d = [abs(x) - float(h) / 2 for x, h in zip(p, m)]                     # <0: dins de la franja d'aquell eix
    if all(x < -FONT_CARA_MM_ERROR for x in d):
        return "dins"
    if all(x <= FONT_CARA_MM_ERROR for x in d):
        return "cara"
    return None


# Contracte UI §17 (ENTRE-MAT): domini.entre i, amb aire_humit, domini.humitat_relativa_pct i domini.temperatura_C (obligatoris).
# Valors del contracte, usats només mentre neudet no els publica (`font.ENTRE_VALIDS`, `entre.constants_mf()`); amb neudet nou es llegeixen d'allà.
ENTRE_CONTRACTE = ("buit", "aire", "aire_humit")
ENTRE_HR = {"min": 0, "max": 100, "defecte": 50}                  # §17: 0–100, defecte 50 % (Albert, 2026-11-09)
ENTRE_T = {"min": -40, "max": 50, "defecte": 20}                  # §17: −40…50, defecte 20 °C
ENTRE_FONT_CONTRACTE = "contracte UI §17 (2026-11-09); neudet encara no ho publica: espera el pull de neudet"


def entre_info() -> Dict[str, Any]:
    """Els valors de `domini.entre` i els rangs, de neudet si els publica (`neudet.disseny.font.ENTRE_VALIDS`,
    `neudet.disseny.entre.constants_mf()`); si no, els del contracte §17, i ho diu (`font`)."""
    valids, f_valids = list(ENTRE_CONTRACTE), ENTRE_FONT_CONTRACTE
    t = dict(ENTRE_T); f_t = ENTRE_FONT_CONTRACTE
    try:
        DES._neudet()
        import importlib
        fm = importlib.import_module("neudet.disseny.font")
        if hasattr(fm, "ENTRE_VALIDS"):
            valids, f_valids = list(fm.ENTRE_VALIDS), "neudet.disseny.font.ENTRE_VALIDS"
        try:
            c = importlib.import_module("neudet.disseny.entre").constants_mf()
            t["min"], t["max"] = c["kHumidTmin_C"], c["kHumidTmax_C"]
            f_t = "neudet.disseny.entre.constants_mf() (MaterialFactory.cc)"
        except Exception:                                          # noqa: BLE001  (neudet vell, sense el bloc ENTRE-MAT)
            pass
    except DES.DesignError:
        pass
    return {"valids": valids, "font_valids": f_valids,
            "humitat_relativa_pct": dict(ENTRE_HR, font=ENTRE_FONT_CONTRACTE + " (rang 0–100 també a neudet.disseny.entre.valida)"),
            "temperatura_C": dict(t, font=f_t, defecte=ENTRE_T["defecte"]),
            "defecte": "buit"}


def entre_propietats(entre: str, hr: Optional[float] = None, t: Optional[float] = None) -> Dict[str, Any]:
    """§17b i §23 del contracte (UI-ENTRE-FRAC): la fracció d'H₂O en massa, la densitat i la fórmula **abans de desar**.
    Les dona neudet (`neudet.disseny.entre.propietats_entre`), que és la mateixa funció que escriu el bloc `entre` del
    `campanya_ui.json` i la que construeix el material a Geant4. La UI no calcula res ni en fa còpia: si neudet dona
    error (HR que falta, T fora de la fórmula de Magnus, HR/T amb `aire`), es torna el seu text tal qual."""
    try:
        DES._neudet()
        from neudet.disseny.entre import propietats_entre
    except DES.DesignError as exc:
        return {"ok": False, "font": None, "error": f"neudet no és present: {exc}"}
    except ImportError as exc:
        return {"ok": False, "font": None,
                "error": f"aquest neudet no té `propietats_entre` (ENTRE-PROP, 2026-11-10): {exc}"}
    try:
        p = propietats_entre(entre, humitat_relativa_pct=hr, temperatura_C=t)
    except (ValueError, TypeError) as exc:
        return {"ok": False, "font": "neudet.disseny.entre.propietats_entre()", "error": str(exc)}
    return dict(p, ok=True, font="neudet.disseny.entre.propietats_entre()")


# ── forma del bloc i cossos (contracte §22 v1.19 i §25 v1.22, 2026-11-12) ──────────────────
# §25 és la correcció que el coordinador fa al seu propi §24, i és el vocabulari que HI HA a
# `neudet/disseny/cossos.py`. Des de la fila `COSSOS-YAML` de neudet (2026-11-13) `fitxa.py` també valida
# `domini.cossos` al `campanya.yaml`: la UI no els inventa ni els descarta — els pinta, els valida per
# contracte i ho diu en paraules; el veredicte complet (material al registre `domini.materials_cossos`, ρ —lliure
# des de `COSSOS-MAT`/v1.28, amb l'excepció de l'ÚNIC ρ del `Galactic`) el dona «Comprova».
FORMA_BLOC = ("cub", "cilindre")
FORMA_BLOC_DEFECTE = "cub"                    # §22: absent = `cub`; els yaml vells no el porten i els hashos no canvien
FORMA_BLOC_TEXT = {"cub": "cub (caixa: `mides_cm`)", "cilindre": "cilindre (`radi_cm` + `alzada_cm`)"}

#: §25 + UNIF-XARXA v2: `forma` és `caixa | cilindre | tub` — el que hi ha a `neudet/disseny/cossos.py::FORMES_COS`
FORMES_COS = ("caixa", "cilindre", "tub")
#: UNIF-XARXA v2: `eix` és `x | y | z` opcional per a `cilindre` i `tub` (absent = z; refusat a `caixa`)
EIXOS_COS = ("x", "y", "z")
#: UNIF-XARXA v2 (`cossos.py::CLAUS_RESERVADES`): `regio` i `transport` per cos són RESERVATS; usar-los rebota
FORMES_RESERVADES = ("esfera", "con", "semiespai")
CAMPS_RESERVATS = ("regio", "transport")
#: claus del bloc retirades en YAML a UNIF-XARXA v2 (`candidat.py:490`) — tots els cossos van a `domini.cossos`
CLAUS_BLOC_RETIRADES = ("reflectors", "barres", "forat_quadrat", "forat_quadrat_cm")
MIDES_COS: Dict[str, Tuple[str, ...]] = {                                  # les mides que demana cada forma (§25)
    "caixa": ("mides_cm",),                                                # costats TOTALS, com la primera línia del `.dat`
    "cilindre": ("radi_cm", "alzada_cm"),
    "tub": ("radi_int_cm", "radi_ext_cm", "alzada_cm"),                    # colimador: cilindre buidat
}
#: §25 (v1.22) tret: les semides del §24 no hi són; tenir semides i totals al mateix contracte era un parany
SEMIDES_FORA = ("dx_cm", "dy_cm", "dz_cm")
MIDES_COS_TOTES = tuple(dict.fromkeys(c for m in MIDES_COS.values() for c in m))
COS_DENSITAT = "densitat_gcm3"                                             # §25: obligatòria (cap valor implícit)
COS_OBLIGATORIS = ("nom", "material", "forma", "pos_cm", COS_DENSITAT)
COS_OPCIONALS: Tuple[str, ...] = ("eix",)                                  # UNIF-XARXA v2: `eix` opcional en cilindre/tub (absent = z)
COSSOS_CONTRACTE = ("contracte `simphy_ui.md` §25 (v1.22, 2026-11-12: corregeix el §24) i §22 + UNIF-XARXA v2; "
                    "és el vocabulari de `neudet/disseny/cossos.py` (compartit per tots els motors). Què en fa neudet "
                    "al `campanya.yaml` AVUI ho diu el rètol de dalt, llegit del seu codi (`fitxa.py`), no copiat aquí")
COSSOS_CANVI_24 = ("§25 (v1.22) corregeix el §24 (v1.21): `box` → `caixa`; `dx_cm`/`dy_cm`/`dz_cm` (semides) → "
                   "`mides_cm` amb els costats TOTALS; `pos_cm` = **centre per a totes les formes** (ja no «base per "
                   "cilindre/con»); i `regio`, `transport`, `esfera`, `con` i `semiespai` queden RESERVATS — "
                   "si un yaml els porta, reboten en paraules, mai en silenci (`eix` s'accepta a cilindre/tub).")
#: materials que **el contracte ja ha decidit** però que neudet encara no registra. §5 de `COORDINACIO.md` (v1.28,
#: 2026-11-14, ordre directa de l'Albert) obre el registre de cossos a **{Pb, PE, Air, buit}** — «en cossos, hauria de
#: permetre's altres materials com el propi Air o Aire humit o PE… no cal validar aquest material» i, per a `buit`,
#: «poder definir un cos sense material» (Albert, 14-11: un tub que tanca el buit al voltant de la font), amb la decisió
#: de la nit del 14-11 (§5, verificat al checkout local): **el `buit` d'un cos és `Galactic`** — el mateix material que
#: l'app Geant4 ja construeix per al món (`DetectorConstruction.cc`), cap material nou. La fila `COSSOS-MAT` de neudet
#: **ha executat la decisió** (a `main` del neudet, mesurat aquí 15-11: el registre ja no és una constant del codi sinó
#: `domini.materials_cossos` de `validacions.json`, que llegeix `materials_cossos()` de `materials.py`, i `Galactic`
#: hi és). Per això la llista queda **buida** — com estava dissenyat, l'entrada es buida sola el dia que neudet el
#: registrin i `S.materials` el passa sol. El mecanisme queda: un material decidit i encara no registrat sortiria aquí
#: **marcat** (amb on està escrit), mai com a registre, i «Comprova» el rebutja en paraules.
MATERIALS_COSSOS_CONTRACTE: Tuple[Dict[str, str], ...] = ()
AVIS_NEUDET_CAMPS = "neudet encara no valida aquests camps"
AVIS_COSSOS_MOTOR = ("UNIF-XARXA v2: `domini.cossos` és llegida per tots els motors (xarxa, Geant4, OpenMC). "
                     "Els materials de `motor.MAT_XARXA` es transporten directament; qualsevol altre material "
                     "(com Pb sense `domini.mon.transport.cossos`) fa que `comprova` aturi amb «material no transportable per la xarxa».")
#: l'estat del Pb en les dues potes que mana §6 B (no és un veredicte de neudet: és el contracte, i ho diu)
ESTAT_PIOM = (
    {"pota": "Geant4", "text": "vàlid ara (`verificacio.g4_cossos: true`): l'app munta els cossos; ε citable només de Geant4.",
     "font": COSSOS_CONTRACTE},
    {"pota": "Xarxa", "text": "pendent el lliurament de simnet (handoff 2026-11-11_plom_xarxa_simnet). "
                              "Mentre no hi sigui, un disseny amb cossos de Pb és «no dissenyable amb la xarxa», no «incorrecte».",
     "font": COSSOS_CONTRACTE},
)


COMPOSICIO_PY = "composicio.py"
COMPOSICIO_DE_LINIA = 598                    # campanya.py: composicio.de ha de ser una etapa de xarxa (no composició)


def _mod_composicio():
    """`neudet.disseny.composicio` de NEUDET_ROOT/src (les claus, els valors per defecte i `falten_composicio` són seus)."""
    DES._neudet()
    from neudet.disseny import composicio
    return composicio


def _errors_composicio(f: Dict[str, Any]) -> List[str]:
    """Etapes de composició (neudet `composicio.falten_composicio`, que és `fitxa.falten`): les regles les diu neudet i aquí només
    s'hi crida; a més, `de` ha de ser una etapa de xarxa (`campanya.py:433`). Una etapa amb `composicio` no porta tongades."""
    et = f.get("etapes") if isinstance(f.get("etapes"), dict) else {}
    e: List[str] = []
    mod = None
    for nom, etapa in et.items():
        if not isinstance(etapa, dict) or etapa.get("composicio") is None:
            continue
        mod = mod or _mod_composicio()
        e += mod.falten_composicio(nom, etapa)
        de = (etapa.get("composicio") or {}).get("de") if isinstance(etapa.get("composicio"), dict) else None
        if de is not None:
            b = et.get(de)
            if not isinstance(b, dict) or "composicio" in b or ("generador" not in b and "tongades" not in b):
                e.append(f"etapes.{nom}.composicio.de = {de!r}: ha de ser una etapa de xarxa (amb `tongades`), no de composició "
                         f"({CAMPANYA_PY}:{COMPOSICIO_DE_LINIA})")
    return e


TUB_SOL_LINIA = 381                          # campanya.py: `if self.geometria == "tub_sol":` (E12-BANC)


def _errors_bloc_tub_sol(bloc: Dict[str, Any], ruta: str) -> List[str]:
    """E12-BANC (neudet `campanya.py:332-342`): amb `avaluacio.geometria: tub_sol` no hi ha bloc de PE: `mides_cm` [0, 0, 0],
    `forat_cm` 0 (o absent), cap `forat`, i `forma` absent o cub. Una campanya de «tub sol» és vàlida i la UI no la rebutja."""
    ref = f"{CAMPANYA_PY}:{TUB_SOL_LINIA}"
    e: List[str] = []
    if bloc.get("forma") not in (None, "cub"):
        e.append(f"{ruta}.forma: amb avaluacio.geometria: tub_sol no hi ha bloc de PE, la forma no s'aplica ({ref})")
    m = bloc.get("mides_cm")
    if not (isinstance(m, list) and len(m) == 3 and all(_num(v) and v == 0 for v in m)):
        e.append(f"{ruta}.mides_cm: amb tub_sol cal [0, 0, 0] (cap bloc de PE; {ref})")
    if bloc.get("forat_cm", 0) != 0 or bloc.get("forat") is not None:
        e.append(f"{ruta}.forat_cm/forat: amb tub_sol cal forat_cm 0 i cap `forat` ({ref})")
    return e


def _errors_bloc(bloc: Dict[str, Any], ruta: str = "domini.bloc", tub_sol: bool = False) -> List[str]:
    """§22: `forma: cub|cilindre` (absent = cub), `radi_cm`/`alzada_cm` només amb cilindre i **sense valor per defecte**,
    `mides_cm` només amb cub. La mutual exclusió és la regla de §4 de `cilindre_i_plom.md`. `tub_sol`: vegeu `_errors_bloc_tub_sol`."""
    if tub_sol:
        return _errors_bloc_tub_sol(bloc, ruta) + ([f"{ruta}.densitat_gcm3: un número positiu (g/cm³) o null"]
                                                  if bloc.get(COS_DENSITAT) is not None and not _pos(bloc.get(COS_DENSITAT)) else [])
    e: List[str] = []
    for k in CLAUS_BLOC_RETIRADES:
        if k in bloc:
            e.append(f"{ruta}.{k}: clau retirada (UNIF-XARXA) — declara tots els cossos a `domini.cossos`")
    forma = bloc.get("forma")
    if forma is not None and forma not in FORMA_BLOC:
        return [f"{ruta}.forma: cal {' o '.join(FORMA_BLOC)} (§22; absent = {FORMA_BLOC_DEFECTE})"]
    if forma == "cilindre":
        for c in ("radi_cm", "alzada_cm"):
            if not _pos(bloc.get(c)):
                e.append(f"{ruta}.{c}: obligatori amb forma: cilindre, un número > 0 i sense valor per defecte (§22)")
        if "mides_cm" in bloc:
            e.append(f"{ruta}.mides_cm: només amb forma: cub; amb cilindre les mides són `radi_cm` i `alzada_cm` (§22)")
    else:
        if not _llista_de(bloc.get("mides_cm"), _pos, 3):
            e.append(f"{ruta}.mides_cm: tres mides positives en cm, p. ex. [30, 30, 80]")
        for c in ("radi_cm", "alzada_cm"):
            if bloc.get(c) is not None:
                e.append(f"{ruta}.{c}: només amb forma: cilindre; sense `forma: cilindre` no hi ha d'esser (§22)")
    if "forat_cm" in bloc and not (_num(bloc["forat_cm"]) and bloc["forat_cm"] >= 0):
        e.append(f"{ruta}.forat_cm: un número ≥ 0 (cm)")
    e += _errors_forat(bloc, ruta)
    if bloc.get(COS_DENSITAT) is not None and not _pos(bloc.get(COS_DENSITAT)):
        e.append(f"{ruta}.{COS_DENSITAT}: un número positiu (g/cm³) o null")
    return e


def _errors_forat(bloc: Dict[str, Any], ruta: str) -> List[str]:
    """MB01-PARELLES P3 (neudet, `candidat.violacions_forat`, `fitxa.FORAT_ALTERNATIVA`): `forat: {forma: quadrat, costat_cm}` o
    `{forma: cilindre, radi_cm}`, alternatiu a `forat_cm` (mai els dos) i **sense valor per defecte** (ni la forma ni la mida)."""
    f = bloc.get("forat")
    if f is None:
        return []
    ref = f"{CANDIDAT_PY}:{FORAT_LINIA}"
    if "forat_cm" in bloc:
        return [f"{ruta}.forat: `forat` i `forat_cm` alhora: el forat es declara d'una sola manera ({ref})"]
    if not isinstance(f, dict):
        return [f"{ruta}.forat: cal {{forma: quadrat, costat_cm: <c>}} o {{forma: cilindre, radi_cm: <r>}} ({ref})"]
    forma = f.get("forma")
    if forma not in FORMA_FORAT:
        return [f"{ruta}.forat.forma: cal {' o '.join(FORMA_FORAT)}, sense valor per defecte ({ref})"]
    camp = "costat_cm" if forma == "quadrat" else "radi_cm"
    e = []
    altres = sorted(set(f) - {"forma", camp})
    if altres:
        e.append(f"{ruta}.forat: camps no reconeguts amb forma {forma}: {', '.join(altres)} (només `forma` i `{camp}`; {ref})")
    if f.get(camp) is None:
        e.append(f"{ruta}.forat.{camp}: obligatori amb forma: {forma}, sense valor per defecte ({ref})")
    elif not _pos(f[camp]):
        e.append(f"{ruta}.forat.{camp}: un número > 0 en cm ({ref})")
    return e


def _errors_cossos(cossos: Any, ruta: str = "domini.cossos") -> List[str]:
    """§25: llista explícita de cossos — absent = cap cos, **cap fila ni valor implícit**. Segueix l'ordre del
    `violacions_cossos` de neudet (`disseny/cossos.py`): primer els camps i formes **reservats** (es refusen en
    paraules, mai s'ignoren), després els obligatoris, després les mides de la forma, i l'aritmètica (mides > 0,
    `radi_int < radi_ext`, `pos_cm` centre) només si abans no s'ha dit res — com a neudet: un typo no pot donar un
    cos amb les mides equivocades i la tanda seguiria. El veredicte del **registre** (els materials de
    `domini.materials_cossos` de `validacions.json`, la ρ lliure per a Pb, PE i Air i l'ÚNIC ρ del `Galactic`) és de
    neudet: «Comprova» el torna tal com és; aquí no se'n copia cap número."""
    if cossos is None:
        return []
    if not isinstance(cossos, list):
        return [f"{ruta}: ha de ser una llista de cossos (o absent = cap cos) (§25)"]
    e: List[str] = []
    noms: List[str] = []
    for i, c in enumerate(cossos):
        r = f"{ruta}[{i}]"
        if not isinstance(c, dict):
            e.append(f"{r}: cada cos ha de ser un objecte amb {', '.join(COS_OBLIGATORIS)} i les mides de la seva forma (§25)")
            continue
        e_r: List[str] = []
        f = c.get("forma")
        # 1 · camps reservats: refusats en paraules, mai ignorats (§25)
        for k in CAMPS_RESERVATS:
            if k in c:
                e_r.append(f"{r}.{k}: camp reservat — encara no acceptat per neudet (§25); no s'ignora en silenci")
        # 2 · forma reservada: el motiu del §25 abans que un genèric «no és vàlida»
        if f in FORMES_RESERVADES:
            e_r.append(f"{r}.forma: «{f}» — forma reservada, encara no acceptada per neudet (§25)")
        # 3 · obligatoris: cap valor implícit (els textos buits del formulari compten com a absent)
        for k in COS_OBLIGATORIS:
            if c.get(k) in ((None, "") if k in ("nom", "material", "forma") else (None,)):
                e_r.append(f"{r}.{k}: obligatori, cap valor implícit (§25)")
        # 4 · mides segons la forma; un camp d'una altra forma (o una semides del §24) es rebota
        if f in FORMES_COS:
            claus = MIDES_COS[f]
            permeses = set(COS_OBLIGATORIS) | set(claus) | set(CAMPS_RESERVATS)   # les reservades ja són a (1)
            if f in ("cilindre", "tub"):
                permeses.add("eix")                                                # UNIF-XARXA v2: `eix` opcional en cilindre/tub
            altres = sorted(k for k in c if k not in permeses)
            if altres:
                e_r.append(f"{r}: porta {', '.join('`%s`' % a for a in altres)}, que no és un camp de la forma: {f} "
                           f"(un typo donaria un cos amb les mides equivocades i la tanda seguiria) (§25)")
            if f in ("cilindre", "tub") and c.get("eix") not in (None, "") and c.get("eix") not in EIXOS_COS:
                e_r.append(f"{r}.eix: «{c.get('eix')}» no és vàlid (cal {' | '.join(EIXOS_COS)})")
            for k in claus:
                if c.get(k) in (None, ""):
                    e_r.append(f"{r}.{k}: obligatori amb forma: {f}, cap valor implícit (§25)")
        elif f not in (None, "") and f not in FORMES_RESERVADES:
            e_r.append(f"{r}.forma: «{f}» no és vàlida (cal {' | '.join(FORMES_COS)}; reservats: "
                       f"{' | '.join(FORMES_RESERVADES)} — §25)")
        # 5 · aritmètica només si (1)-(4) no han dit res: com el `Cos` de neudet, però sense el registre (ρ del Pb)
        if not e_r and f in FORMES_COS:
            if not _llista_de(c.get("pos_cm"), _num, 3):
                e_r.append(f"{r}.pos_cm: [x, y, z] en cm — el centre del cos per a totes les formes (§25)")
            mides = list(c.get("mides_cm")) if f == "caixa" else [c.get(k) for k in MIDES_COS[f]]
            if len(mides) != (3 if f == "caixa" else len(MIDES_COS[f])) or not all(_pos(v) for v in mides):
                e_r.append(f"{r}: les mides han de ser números > 0 (§25: cap valor implícit)")
            if f == "tub" and _num(c.get("radi_int_cm")) and _num(c.get("radi_ext_cm")) and c["radi_int_cm"] >= c["radi_ext_cm"]:
                e_r.append(f"{r}: tub amb radi_int_cm {c['radi_int_cm']} ≥ radi_ext_cm {c['radi_ext_cm']} "
                           "(un tub és un cilindre buidat) (§25)")
            # §5 v1.28: `densitat_gcm3` és un PARÀMETRE lliure (no un certificat) — l'única comprovació d'aquí és la
            # mateixa que fa el `Cos` de neudet: que sigui un número > 0. Quin ρ és el bo no ho decideix la UI.
            if not _pos(c.get(COS_DENSITAT)):
                e_r.append(f"{r}.{COS_DENSITAT}: ha de ser un número > 0 (§25: cap valor implícit; §5 v1.28: ρ lliure, "
                           "no certificat per la UI)")
        e += e_r
        if isinstance(c.get("nom"), str) and c["nom"]:
            noms.append(c["nom"])
    dup = sorted({n for n in noms if noms.count(n) > 1})
    if dup:
        e.append(f"{ruta}: nom de cos repetit: {', '.join(dup)} (el nom és el volum Geant4 `cos_<nom>`) (§25)")
    return e


def _errors_caixa_10a(bloc: Dict[str, Any]) -> List[str]:
    """§26 (MB10A): si `domini.bloc.reflectors` o `domini.bloc.barres` hi són, neudet valida el
    contingut amb `violacions_reflectors`/`violacions_barres` de `caixa_10a.py` (neudet 27-11).
    Ausents = cap fila: mai s'inventa un reflector ni una barra. El veredicte de neudet surt tal com és."""
    if not isinstance(bloc, dict):
        return []
    reflectors = bloc.get("reflectors")
    barres = bloc.get("barres")
    if reflectors is None and barres is None:
        return []
    try:
        import importlib
        DES._neudet()
        c = importlib.import_module("neudet.disseny.caixa_10a")
    except Exception:                                          # noqa: BLE001  (neudet absent o vell: mai s'inventa)
        return []
    e: List[str] = []
    if reflectors is not None:
        e += c.violacions_reflectors(reflectors)
    if barres is not None:
        e += c.violacions_barres(barres)
    return e


def font_defecte_bloc(bloc: Dict[str, Any]) -> Dict[str, Any]:
    """§19 amb la forma del bloc: amb `cilindre` el recalcul és −(`alzada_cm`/2 + 5) (§6 E de `cilindre_i_plom.md`).
    No inventiona res: si falta la llargada, peta dient quin camp."""
    if not isinstance(bloc, dict):
        raise DES.DesignError("font per defecte: cal el bloc del moderador (domini.bloc)")
    if bloc.get("forma") == "cilindre":
        if not _pos(bloc.get("alzada_cm")):
            raise DES.DesignError("font per defecte: amb forma: cilindre cal domini.bloc.alzada_cm (> 0, sense valor per defecte)")
        z = -(float(bloc["alzada_cm"]) / 2 + FONT_CARA_CM)
        return {"tipus": "iso", "pos_cm": [0, 0, int(z) if z == int(z) else z]}
    return font_defecte(bloc.get("mides_cm"))


def estat_geometria_neudet() -> Dict[str, Any]:
    """Què fa neudet, AVUI, amb els camps de §22 i §25 — llegit del seu codi, no decidit aquí.
    `fitxa.py` valida `domini.bloc.forma` (CIL-F-A012, 2026-11-12) i, des de la fila `COSSOS-YAML`
    (2026-11-13), també `domini.cossos` amb `violacions_cossos` de `disseny/cossos.py` (PLOM F-B0).
    Es llegeix el fitxer cada cop: si neudet es mou, el rètol de la UI es mou amb ell."""
    out: Dict[str, Any] = {"bloc": {}, "cossos": {}}
    try:
        text = _neudet_path(FITXA_PY).read_text(encoding="utf-8").splitlines()
    except DES.DesignError as exc:
        return {"error": str(exc)}
    hi = lambda token: next((i + 1 for i, l in enumerate(text) if token in l), None)
    lin = hi("domini.bloc.forma")
    out["bloc"] = {"validat": lin is not None,
                   "on": f"{FITXA_PY}:{lin}" if lin else None,
                   "text": (f"neudet ja valida «domini.bloc.forma» ({FITXA_PY}:{lin}): «cub|cilindre», i amb cilindre "
                            f"`radi_cm` i `alzada_cm` són obligatoris — cap valor implícit" if lin
                            else AVIS_NEUDET_CAMPS + ": «domini.bloc.forma» no és a " + FITXA_PY)}
    lin_c = hi("domini.cossos")
    costat = None
    try:
        import importlib
        DES._neudet()                                        # és el que posa neudet a l'abast (com a `entre_propietats`)
        c = importlib.import_module("neudet.disseny.cossos")
        ma = importlib.import_module("neudet.detector.materials")
    except Exception:                                          # noqa: BLE001  (neudet absent o vell, sense PLOM F-B0)
        pass
    else:
        # `COSSOS-MAT` (v1.28): el registre de materials de cossos ja no és una constant del codi — és
        # `domini.materials_cossos` de `validacions.json`, que llegeix `materials_cossos()`. Si no hi és o és buit,
        # surt el seu ValueError amb on buscar-lo: MAI INVENTIS, mai una llista buida passada en silenci.
        costat = {"formes": list(getattr(c, "FORMES_COS", ())),
                  "eixos": list(getattr(c, "EIXOS_COS", EIXOS_COS)),
                  "mides": {k: list(v) for k, v in (getattr(c, "MIDES_COS", {}) or {}).items()},
                  "camps_reservats": list(getattr(c, "CLAUS_RESERVADES", CAMPS_RESERVATS)),
                  "materials": list(ma.materials_cossos()),
                  "on": "disseny/cossos.py"}
    out["cossos"] = {"validat": lin_c is not None, "on": f"{FITXA_PY}:{lin_c}" if lin_c else None,
                     "sidecar": costat,
                     "text": (f"neudet valida `domini.cossos` ({FITXA_PY}:{lin_c}) amb el vocabulari de §25 "
                              f"(`disseny/cossos.py`: {'|'.join(costat['formes']) if costat else ''}); el veredicte "
                              f"complet — el registre de materials i la ρ (lliure per a Pb, PE i Air; única per al "
                              f"`Galactic`, el `buit` de l'app) — el dona «Comprova» tal com surt de neudet"
                              if lin_c else
                              AVIS_NEUDET_CAMPS + ": neudet no llegeix `domini.cossos` del campanya.yaml"
                              + (f"; el que té és el vocabulari intern del sidecar de Geant4 ({costat['on']}: "
                                 f"{'|'.join(costat['formes'])} amb {', '.join(sorted({m for v in costat['mides'].values() for m in v}))}, "
                                 f"materials {'|'.join(costat['materials'])})."
                                 if costat else ""))}
    return out


#: el registre de materials de la **xarxa** és a simnet; aquí el llegeix `ast` del seu fitxer — no s'importa simnet
#: (no és al nostre entorn) i no se'n copia cap nom. `GAMMA_MATERIALS` és la taula on cada material té un `mat_id`
#: estable (el que porta l'embedding de la xarxa).
MATERIALS_XARXA_FITXER = ("src", "simnet", "neutron_net", "materials.py")


def materials_xarxa() -> Dict[str, Any]:
    """Els materials que té registrats **la xarxa** (simnet), llegits del seu propi fitxer: `GAMMA_MATERIALS` de
    `<simnet>/src/simnet/neutron_net/materials.py`. NO és el registre de cossos: el que neudet accepta a
    `domini.cossos` és `domini.materials_cossos` de `validacions.json` —des de `COSSOS-MAT` (v1.28), llegit live per
    `materials_cossos()` de `neudet/detector/materials.py`— i el seu propi missatge diu que un de nou «és canvi de
    registre (`validacions.json · domini.materials_cossos`) i passa pel coordinador». Per això la taula pinta els de
    la xarxa marcats i «Comprova» en torna el rebot de neudet tal com surt; la UI no n'afegeix ni en corregeix cap
    (MAI INVENTIS)."""
    root = MS.owner_root("simnet")
    if root is None:
        return {"disponible": False, "materials": [],
                "motiu": "no es troba simnet (`SIMNET_ROOT`): la UI no inventa materials"}
    f = root.joinpath(*MATERIALS_XARXA_FITXER)
    if not f.is_file():
        return {"disponible": False, "materials": [],
                "motiu": f"no hi és {f}: la UI no inventa materials"}
    def literal(n):                                              # `dict(mat_id=0, …)` no és un literal: cal desmuntar-lo
        if isinstance(n, ast.Dict):
            return {literal(k): literal(v) for k, v in zip(n.keys, n.values)}
        if isinstance(n, (ast.List, ast.Tuple)):
            return [literal(e) for e in n.elts]
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "dict" and not n.args:
            return {k.arg: literal(k.value) for k in n.keywords}
        return ast.literal_eval(n)

    vars_: Dict[str, Any] = {}
    for b in ast.parse(f.read_text(encoding="utf-8")).body:
        if isinstance(b, ast.Assign):
            for t in b.targets:
                if isinstance(t, ast.Name):
                    try:
                        vars_[t.id] = literal(b.value)
                    except Exception:                                  # noqa: BLE001  (una assignació no literal)
                        pass
    mat = vars_.get("GAMMA_MATERIALS")
    if not isinstance(mat, dict) or not mat:
        return {"disponible": False, "materials": [], "motiu": f"`GAMMA_MATERIALS` no és a {f} (o és buit)"}
    files = [(k, v) for k, v in mat.items() if isinstance(v, dict)]
    return {"disponible": True, "on": "/".join(MATERIALS_XARXA_FITXER), "arxiu": str(f),
            # NOMÉS el nom i el `mat_id`: la ρ de la taula de simnet no ve aquí (§25 — `densitat_gcm3` l'escriu qui
            # omple la taula, i des de v1.28 neudet tampoc no la iguala a cap ρ del registre: és paràmetre;
            # «Comprova» el torna tal com surt).
            "materials": [{"nom": k, "mat_id": v.get("mat_id")}
                          for k, v in sorted(files, key=lambda kv: (kv[1].get("mat_id") is None, kv[1].get("mat_id")))],
            "alias": {k: str(v) for k, v in (vars_.get("MATERIAL_ALIASES") or {}).items()},
            "n_de_la_xarxa": vars_.get("N_GAMMA_MATERIALS")}


def _mat_xarxa_neudet() -> Dict[str, Any]:
    """Taula única de materials transportables per la xarxa (`motor.MAT_XARXA` i `MAT_ALIES_XARXA` de neudet).
    Llegida live de neudet, mai copiada aquí."""
    try:
        import importlib
        DES._neudet()
        m = importlib.import_module("neudet.disseny.motor")
    except Exception:                                          # noqa: BLE001
        return {"disponible": False, "materials": {}, "alies": {}}
    tab = getattr(m, "MAT_XARXA", None)
    al = getattr(m, "MAT_ALIES_XARXA", None)
    if not isinstance(tab, dict):
        return {"disponible": False, "materials": {}, "alies": {}}
    nets = {
        nom: {k: v for k, v in info.items() if k in ("codi", "E_min_MeV", "E_max_MeV", "transport", "provisional", "backlog", "nota")}
        for nom, info in tab.items() if isinstance(info, dict)
    }
    return {"disponible": True, "materials": nets, "alies": dict(al or {})}


def _plantilles_cossos(neudet_mats: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Plantilles opcionals («+ plantilla») per afegir cossos ràpidament a `domini.cossos` sense inventar
    valors implícits en obrir o desar: només s'afegeixen quan qui omple el formulari prem el botó."""
    if not neudet_mats:
        return []
    mats = set(neudet_mats)
    rho_aire = None
    rho_sst = None
    try:
        import importlib
        DES._neudet()
        entre = importlib.import_module("neudet.disseny.entre")
        rho_aire = float(entre.composicio({"entre": "aire"})["rho_gcm3"])
        motor = importlib.import_module("neudet.disseny.motor")
        rho_sst = float((getattr(motor, "MAT_XARXA", {}).get("SST_PC") or {}).get("rho") or 0) or None
    except Exception:                                          # noqa: BLE001
        pass
    out: List[Dict[str, Any]] = []
    if "PE" in mats:
        out.append({"id": "bloc_pe", "etiqueta": "+ plantilla: bloc PE",
                    "cos": {"nom": "bloc_pe", "material": "PE", "forma": "caixa",
                            "mides_cm": [10.0, 7.0, 70.0], "pos_cm": [0.0, 0.0, 0.0], "densitat_gcm3": 0.95}})
        out.append({"id": "reflector_pe", "etiqueta": "+ plantilla: reflector PE",
                    "cos": {"nom": "reflector_px", "material": "PE", "forma": "caixa",
                            "mides_cm": [4.0, 35.0, 60.0], "pos_cm": [27.0, 0.0, 5.0], "densitat_gcm3": 0.95}})
    if "SST_PC" in mats and rho_sst is not None:
        out.append({"id": "barra_sst", "etiqueta": "+ plantilla: barra SST_PC",
                    "cos": {"nom": "barra_00", "material": "SST_PC", "forma": "cilindre",
                            "radi_cm": 0.5, "alzada_cm": 74.0, "pos_cm": [0.0, 0.0, 0.0], "densitat_gcm3": rho_sst}})
    if "Air" in mats and rho_aire is not None:
        out.append({"id": "forat_aire", "etiqueta": "+ plantilla: forat d'aire",
                    "cos": {"nom": "forat_quadrat", "material": "Air", "forma": "caixa",
                            "mides_cm": [7.0, 7.0, 70.0], "pos_cm": [0.0, 0.0, 0.0], "densitat_gcm3": rho_aire}})
    return out


def cosos_info(neudet: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """El vocabulari de §25 + UNIF-XARXA v2, per al formulari i el visor. Són les paraules del contracte, no dades de neudet:
    per això cada bloc porta on està escrit i què fa neudet avui (`neudet` — `estat_geometria_neudet`, llegit
    del seu codi). `materials` i `mat_xarxa` són les llistes tancades del registre de neudet: es llegeixen live."""
    sidecar = (neudet or {}).get("sidecar") or {}
    mats_neudet = sidecar.get("materials")
    return {"formes": [{"valor": f, "text": f} for f in (sidecar.get("formes") or FORMES_COS)],
            "eixos": list(sidecar.get("eixos") or EIXOS_COS),
            "formes_reservades": list(FORMES_RESERVADES),
            "camps_reservats": list(sidecar.get("camps_reservats") or CAMPS_RESERVATS),
            "claus_bloc_retirades": list(CLAUS_BLOC_RETIRADES),
            "semides_fora": list(SEMIDES_FORA), "canvi_25": COSSOS_CANVI_24,
            "mides": {f: list(MIDES_COS[f]) for f in FORMES_COS},
            "obligatoris": list(COS_OBLIGATORIS), "opcionals": list(COS_OPCIONALS), "densitat": COS_DENSITAT,
            "defecte_files": 0, "pos_cm": "centre del cos, per a totes les formes (§25)",
            "materials": mats_neudet,
            "mat_xarxa": _mat_xarxa_neudet(),
            "plantilles": _plantilles_cossos(mats_neudet),
            "materials_nota": "§25 + UNIF-XARXA v2: el registre de materials per a cossos és de neudet i la UI el llegeix live: "
                              "`materials_cossos()` (`neudet/detector/materials.py`) llegeix `domini.materials_cossos` "
                              "de `validacions.json` i `motor.MAT_XARXA` diu quins transporta la xarxa — aquí no se'n "
                              "copia ni se n'inventa cap nom. El `buit` d'un cos és `Galactic`.",
            "materials_xarxa": materials_xarxa(),
            "materials_contracte": [dict(m) for m in MATERIALS_COSSOS_CONTRACTE],
            "estat_piom": list(ESTAT_PIOM), "avis_transport": AVIS_COSSOS_MOTOR,
            # §5 de COORDINACIO, decisió de contracte **v1.28** (14-11 vespre, ordre directa de l'Albert: «per la xarxa sí
            # q cal ser restrictius i avisar»), decisió **(3) «xarxa: restrictiva + avís»**: un material transportat
            # declarat amb ρ ≠ la del ckpt d'entrenament ⇒ avís explícit + xifra no citable (règim `AVI_MON_PB`); la ρ
            # que fa servir la xarxa és el seu registre, no la taula. Avui els cossos **no es transporten** (§5 v1.28 (3)
            # in fine i §25: `transport` per cos RESERVAT), per això l'avís es penja en present condicional.
            "avis_rho_xarxa": "aquest material és a la xarxa: avui els cossos no els transporta el motor (§25, "
                              "`transport` per cos RESERVAT), així que la ρ que escrius només la llegeix l'app Geant4; "
                              "el dia que el món transporti cossos, la xarxa és restrictiva — el seu ρ serà el del "
                              "registre de simnet, no el de la taula, i una ρ que no coincideixi amb la del ckpt "
                              "d'entrenament dona avís explícit i xifra no citable (§5 de COORDINACIO v1.28, decisió "
                              "(3) «xarxa: restrictiva + avís», amb la fila `COSSOS-MAT` de neudet que ho executa). "
                              "La UI ho avisa en paraules: no ho calcula i no corregeix cap número.",
            "neudet": neudet or {}, "avis_neudet": (neudet or {}).get("text") or AVIS_NEUDET_CAMPS,
            "font": COSSOS_CONTRACTE,
            "nota_densitat": "§25: `densitat_gcm3` és obligatòria (cap valor implícit) i l'escrius tu. §5 v1.28 "
                             "(decisió (2), l'Albert: «donat un material el tenim per qualsevol densitat… no estic "
                             "parlant de certificar aquesta densitat») **ja és executada** per la fila `COSSOS-MAT` "
                             "de neudet (mesurat aquí a `main`): ρ és paràmetre, no certificat — neudet, com aquí, "
                             "només exigeix que sigui un número > 0 (la vella igualtat ρ == ρ del registre per al Pb "
                             "ha mort amb aquella fila; els bessons en registren l'acord). L'única excepció és "
                             "`Galactic`: el `buit` de l'app és UN sol material i si la seva ρ no és la de l'app "
                             "(bloc `BUIT` de `MaterialFactory.cc`), neudet la refusa en paraules i l'app Geant4 en "
                             "FATAL. «Comprova» i l'execució tornen el missatge de neudet tal com és."}


#: on simphy guarda els escenaris com a dada (a l'arrel de simphy, no aquí); els vells són de §24
ESCENARIS_SIMPHY = ("data", "mcgen", "escenarios")


def caixa_10a_info() -> Dict[str, Any]:
    """Què fa neudet, AVUI, amb els camps de `domini.bloc.reflectors` i `domini.bloc.barres` — llegit del seu
    codi (`neudet/disseny/caixa_10a.py`), no decidit aquí. Es llegeix el fitxer cada cop: si neudet es mou, el
    rètol de la UI es mou amb ell."""
    out: Dict[str, Any] = {"reflectors": {}, "barres": {}}
    try:
        text = _neudet_path(FITXA_PY).read_text(encoding="utf-8").splitlines()
    except DES.DesignError as exc:
        return {"error": str(exc)}
    hi = lambda token: next((i + 1 for i, l in enumerate(text) if token in l), None)
    lin_r = hi("domini.bloc.reflectors")
    lin_b = hi("domini.bloc.barres")
    try:
        import importlib
        DES._neudet()                                        # és el que posa neudet a l'abast
        c = importlib.import_module("neudet.disseny.caixa_10a")
    except Exception:                                          # noqa: BLE001  (neudet absent o vell)
        c = None
    costat = None
    if c is not None:
        costat = {"claus_reflectors": list(getattr(c, "CLAUS_REFLECTORS", ())),
                  "claus_barres": list(getattr(c, "CLAUS_BARRES", ())),
                  "cares": list(getattr(c, "CARES", ())),
                  "davants": list(getattr(c, "DAVANTS", ())),
                  "materials_reflectors": list(getattr(c, "MATERIAL_REFLECTORS", ())),
                  "materials_barres": list(c.materials_barres()) if hasattr(c, "materials_barres") else [],
                  "material_barres_defecte": getattr(c, "MATERIAL_BARRES_DEFECTE", None),
                  "on": "disseny/caixa_10a.py"}
    out["reflectors"] = {"validat": lin_r is not None, "on": f"{FITXA_PY}:{lin_r}" if lin_r else None,
                          "sidecar": costat,
                          "text": (f"neudet valida «domini.bloc.reflectors» ({FITXA_PY}:{lin_r}) amb el vocabulari de "
                                   f"`caixa_10a.py` ({'|'.join(costat['claus_reflectors']) if costat else ''}); "
                                   f"el veredicte complet — el registre de materials i les ρ — el dona «Comprova» "
                                   f"tal com surt de neudet" if lin_r else
                                   AVIS_NEUDET_CAMPS + ": neudet no llegeix `domini.bloc.reflectors` del campanya.yaml")}
    out["barres"] = {"validat": lin_b is not None, "on": f"{FITXA_PY}:{lin_b}" if lin_b else None,
                     "sidecar": costat,
                     "text": (f"neudet valida «domini.bloc.barres» ({FITXA_PY}:{lin_b}) amb el vocabulari de "
                              f"`caixa_10a.py` ({'|'.join(costat['claus_barres']) if costat else ''}); "
                              f"el veredicte complet el dona «Comprova» tal com surt de neudet" if lin_b else
                              AVIS_NEUDET_CAMPS + ": neudet no llegeix `domini.bloc.barres` del campanya.yaml")}
    return out


def caixa_10a_info_ui() -> Dict[str, Any]:
    """El vocabulari de `domini.bloc.reflectors` i `domini.bloc.barres` per al formulari i el visor.
    Les llistes tancades són de neudet (`caixa_10a.py`): es llegeixen live, no se'n copien."""
    info = caixa_10a_info()
    sidecar = (info.get("reflectors") or {}).get("sidecar") or {}
    return {"claus_reflectors": sidecar.get("claus_reflectors"),
            "claus_barres": sidecar.get("claus_barres"),
            "cares": sidecar.get("cares"),
            "davants": sidecar.get("davants"),
            "materials_reflectors": sidecar.get("materials_reflectors"),
            "materials_barres": sidecar.get("materials_barres"),
            "material_barres_defecte": sidecar.get("material_barres_defecte"),
            "fitxer": "disseny/caixa_10a.py",
            "neudet": info}


def _carpeta_escenaris() -> Optional[Path]:
    try:
        from simphy.mcgen import paths
        d = Path(paths.repo_root())
    except Exception:                                            # noqa: BLE001
        return None
    for p in ESCENARIS_SIMPHY:
        d = d / p
    return d if d.is_dir() else None


def _avis_format_components(e: Dict[str, Any]) -> Optional[str]:
    """Divergència escrita (simphy TUB-SENTIT, vocabulari 1.22): un escenari pot portar `components` (el format del motor:
    `component: bloc|tub`, `sentit`…) en lloc de `cossos`. La taula `domini.cossos` de la UI només llegeix `cossos`: aquest
    escenari no es pot carregar a la taula i la UI no el converteix (no inventa la correspondència)."""
    if e.get("cossos") is None and isinstance(e.get("components"), list):
        return ("l'escenari és del format `components` de simphy (vocabulari "
                f"{e.get('vocabulari')}), no del de `cossos`: la taula no el pot carregar i la UI no el converteix")
    return None


def escenaris_simphy() -> Dict[str, Any]:
    """Els escenaris que **simphy** ja té com a dada (`data/mcgen/escenarios/*.json`): la UI els llegeix, no els
    copia ni els inventa. Són el camí que tanca el cercle taula →yaml→ escenari → Geant4. Cada un porta els errors
    que donaria amb les regles de §25: si l'escenari és de §24 (porta `eix`/`regio`/`transport` o semides), **rebot
    en paraules** — el divergent queda escrit, no corregit: la dada és de simphy i no s'escriu des d'aquí."""
    d = _carpeta_escenaris()
    if d is None:
        return {"disponible": False, "escenaris": [],
                "motiu": "no es troba `data/mcgen/escenarios` a l'arrel de simphy "
                         "(`SIMPHY_ROOT` / `simphy.mcgen.paths.repo_root()`)"}
    out = []
    for p in sorted(d.glob("*.json")):
        try:
            e = json.loads(p.read_text(encoding="utf-8"))
        except Exception as ex:                                  # noqa: BLE001
            out.append({"nom": p.stem, "arxiu": str(p), "error": f"no s'ha pogut llegir: {ex}"})
            continue
        cos = e.get("cossos")
        out.append({"nom": e.get("nom") or p.stem, "arxiu": str(p), "vocabulari": e.get("vocabulari"),
                    "n_cossos": len(cos) if isinstance(cos, list) else None,
                    "n_components": len(e["components"]) if isinstance(e.get("components"), list) else None,
                    "avis_format": _avis_format_components(e),
                    "què": e.get("_què"), "pendent": e.get("_pendent"), "errors": _errors_cossos(cos)})
    return {"disponible": True, "carpeta": str(d), "escenaris": out}


def escenari_cossos(nom: str) -> Dict[str, Any]:
    """Un escenari de simphy passat a la taula `domini.cossos`: els camps tal com són, sense emplenar ni corregir res.
    Si l'escenari no compleix §25, es diu quins errors donaria (la UI no l'arregla: la divergència queda escrita)."""
    d = _carpeta_escenaris()
    if d is None:
        raise DES.DesignError("no es troba `data/mcgen/escenarios` a l'arrel de simphy: comprova `SIMPHY_ROOT` "
                              "(la UI no inventa escenaris)")
    for p in sorted(d.glob("*.json")):
        e = json.loads(p.read_text(encoding="utf-8"))
        if p.stem != nom and e.get("nom") != nom:
            continue
        claus = COS_OBLIGATORIS + COS_OPCIONALS + MIDES_COS_TOTES + (COS_DENSITAT,)
        mes = [c for c in (e.get("cossos") or []) if isinstance(c, dict)]
        mon = e.get("mon")
        return {"nom": e.get("nom") or p.stem, "arxiu": str(p), "vocabulari": e.get("vocabulari"),
                "què": e.get("_què"), "pendent": e.get("_pendent"), "cossos": mes,
                "avis_format": _avis_format_components(e),
                "mon_transport": (mon or {}).get("transport") if isinstance(mon, dict) else None,
                "camps_fora": sorted({k for c in mes for k in c if k not in claus}),
                "errors": _errors_cossos(mes)}
    raise DES.DesignError(f"l'escenari «{nom}» no és a {d}: la UI no inventa escenaris "
                          "(`escenaris_simphy()` en llista els que hi ha)")


def _fitxa():
    """`neudet.disseny.fitxa` (registre i regla de validació de neudet), o None si no hi és."""
    try:
        DES._neudet()
        from neudet.disseny import fitxa
        return fitxa
    except Exception:                                            # noqa: BLE001
        return None


#: contracte §18: el text que neudet posa a tot arreu on surt una xifra d'una campanya de diagnòstic
DIAGNOSTIC_TEXT = "diagnòstic, no citable"
CKPT_BASE = "BASELINE"


def ckpts_disponibles() -> Optional[Dict[str, List[str]]]:
    """DIAG-UI (contracte §18): els ckpts que neudet sap resoldre per material, `{material: [nom, …]}`: els directoris de
    `<simnet>/data/material/<M>/ckpt/neutro/` amb `ckpt_final.pt` (el mateix lloc on `Campanya.ckpts_yaml` els busca; no se'n fa còpia).
    BASELINE primer. None si simnet no és trobable."""
    root = MS.owner_root("simnet")
    if root is None:
        return None
    out: Dict[str, List[str]] = {}
    for mat in sorted((root / "data" / "material").glob("*")):
        noms = sorted(p.parent.name for p in (mat / "ckpt" / "neutro").glob("*/ckpt_final.pt"))
        if noms:
            out[mat.name] = sorted(noms, key=lambda n: (n != CKPT_BASE, n))
    return out


def energies_domini() -> Optional[Dict[str, Any]]:
    """El domini d'energies de neudet (validacions.json, secció `domini`, CAMP-2): {min, max, per_defecte}.
    La campanya tria les energies que vulgui; neudet certifica que siguin dins de min–max (fitxa.py).
    `per_defecte` és la graella de sempre (11 energies). None si el registre no hi és."""
    reg = _validacions()
    d = ((reg or {}).get("domini") or {}).get("energies_MeV")
    if not (isinstance(d, dict) and isinstance(d.get("per_defecte"), list) and d["per_defecte"]):
        return None
    return {"min": d.get("min"), "max": d.get("max"), "max_diagnostic": d.get("max_diagnostic"),
            "taula_cm_per_sobre_de_MeV": d.get("taula_cm_per_sobre_de_MeV"), "taula_cm_mode": d.get("taula_cm_mode"),
            "validat_PE_min": d.get("validat_PE_min"),
            "per_defecte": [float(x) for x in d["per_defecte"]], "nota": d.get("nota"),
            "font": "validacions.json · domini.energies_MeV"}


def _validacions() -> Optional[Dict[str, Any]]:
    """`validacions.json` del config de neudet, si existeix (CAMP-1). Si no, None: no hi ha registre."""
    f = DC.config_dir() / "validacions.json"
    if not f.exists():
        return None
    data = json.loads(f.read_text())
    return data if isinstance(data, dict) else {}


def cd_avis() -> str:
    """El límit del Cd que declara neudet (`validacions.json`, secció `cd`: el «Límit: …» de CERT-Cd), o «» si no
    n'hi ha. Cd és validat a tots els tubs genèrics del catàleg: no hi ha avís general. Qui no el té validat (counterGSI,
    lnd300_v0_*) surt a la certificació de neudet (`comprova_campanya`: Cd no validat). Sense registre, no hi ha límit."""
    cd = (_validacions() or {}).get("cd")
    for e in (cd.values() if isinstance(cd, dict) else []):
        m = re.search(r"Límit:\s*(.+)$", str(e.get("motiu", "")) if isinstance(e, dict) else "")
        if m:
            return f"Límit del Cd (CERT-Cd, validacions.json): {m.group(1).strip()}"
    return ""


# ── neudet: les llistes i les explicacions, llegides del codi ────────────────

def _neudet_path(fitxer: str, dir_=_DIS) -> Path:
    f = DES.neudet_root().joinpath(*dir_, fitxer)
    if not f.exists():
        raise DES.DesignError(f"no trobo {fitxer} a neudet ({f})")
    return f


#: Àncores a neudet que ja no es troben (avís d'una línia; mai una excepció en execució: Albert/coordinador 2-12). Els TESTS les
#: exigeixen (`ANCORES_ESTRICTES = True`, o `SIMUI_ANCORES_ESTRICTES=1`); la UI, no: cita la línia que tenia i continua.
ANCORES_ESTRICTES = os.environ.get("SIMUI_ANCORES_ESTRICTES") == "1"
ANCORES_PERDUDES: Dict[str, str] = {}


def _troba(fitxer: str, linia: int, token: str, dir_=_DIS) -> int:
    """La línia de `fitxer` de neudet que conté `token`: la citada si encara el conté; si neudet ha mogut el
    codi, la més propera que el contingui. Si el text ja no hi és enlloc: en execució **no peta** (es queda la línia citada i
    s'anota a `ANCORES_PERDUDES`, amb un avís d'una línia a stderr, un sol cop); amb `ANCORES_ESTRICTES` (tests) peta
    dient què ha canviat. Un número de línia exacte trencava la UI a cada edició de neudet (2026-10-26)."""
    lines = _neudet_path(fitxer, dir_).read_text(encoding="utf-8").splitlines()
    if 1 <= linia <= len(lines) and token in lines[linia - 1]:
        return linia
    hits = [i + 1 for i, l in enumerate(lines) if token in l]
    if not hits:
        msg = (f"neudet ha canviat: {fitxer} ja no conté «{token}» (era a la línia {linia}). Cal revisar la llista "
               f"a campanya_form.py")
        if ANCORES_ESTRICTES:
            raise DES.DesignError(msg)
        if f"{fitxer}:{token}" not in ANCORES_PERDUDES:
            ANCORES_PERDUDES[f"{fitxer}:{token}"] = msg
            print(f"[simui] avís: {msg}", file=sys.stderr)
        return linia
    return min(hits, key=lambda n: abs(n - linia))


def _linia(fitxer: str, linia: int, token: str, dir_=_DIS) -> str:
    """El text de la línia de `fitxer` de neudet que conté `token` (vegeu `_troba`)."""
    lines = _neudet_path(fitxer, dir_).read_text(encoding="utf-8").splitlines()
    n = _troba(fitxer, linia, token, dir_)
    return lines[n - 1] if 1 <= n <= len(lines) else ""


def _comentari(fitxer: str, linia: int, dir_=_DIS, token: Optional[str] = None) -> str:
    """El comentari `# …` de la línia de neudet (la que conté `token`, si se'n dona); «» si no n'hi ha."""
    l = _linia(fitxer, linia, token, dir_) if token else \
        _neudet_path(fitxer, dir_).read_text(encoding="utf-8").splitlines()[linia - 1]
    return l.split("#", 1)[1].strip() if "#" in l else ""


def _entrades_docstring(fitxer: str, dir_=_DIS) -> Dict[str, Dict[str, Any]]:
    """Les entrades «    nom  · text» del docstring del mòdul de neudet: {nom: {text, linia}}.
    El paràgraf és el text de l'entrada i les seves línies de continuació (més indentades)."""
    mod = ast.parse(_neudet_path(fitxer, dir_).read_text(encoding="utf-8"))
    doc = mod.body[0] if mod.body else None
    if not (isinstance(doc, ast.Expr) and isinstance(doc.value, ast.Constant) and isinstance(doc.value.value, str)):
        raise DES.DesignError(f"{fitxer}: el mòdul no té docstring: no hi ha on llegir l'ajuda")
    out: Dict[str, Dict[str, Any]] = {}
    actual = None
    for k, l in enumerate(doc.value.value.splitlines()):
        m = _ENTRADA.match(l)
        if m:
            actual = m.group(1)
            out[actual] = {"parts": [m.group(2).strip()], "linia": doc.lineno + k}
        elif actual and l.startswith(" " * 10) and l.strip():
            out[actual]["parts"].append(l.strip())
        else:
            actual = None
    return {n: {"text": " ".join(v["parts"]), "linia": v["linia"]} for n, v in out.items()}


def _metriques_neudet(obj) -> Dict[str, Dict[str, Any]]:
    """Els registres de mètriques de neudet, en una sola taula: {nom: {familia, sentit, descripcio}}."""
    out: Dict[str, Dict[str, Any]] = {}
    soroll = set(obj.SOROLL)                                   # neudet: les mètriques d'artefacte que mai decideixen
    for familia, reg in (("base", obj.METRIQUES), ("grup MET2", obj.METRIQUES_GRUP),
                         ("IND", obj.METRIQUES_GRUP2), ("MET3", obj.METRIQUES_GRUP3)):
        for nom, v in reg.items():
            if familia == "base":
                sentit, desc = v[1], v[2]
            else:
                sentit, desc = v[0], v[1]
            calaix = familia                                      # no reassignar `familia`: és la del bucle de dalt
            if nom in obj.GEOMETRIQUES:
                calaix = "geomètrica (x03)"
            if nom in soroll:
                calaix = "soroll (x08)"
            out[nom] = {"familia": calaix, "sentit": sentit, "descripcio": desc,
                        "decideix": nom not in soroll}
    return out


def _comprova_llista(nom: str, neudet_noms, pinned) -> None:
    """La llista tancada de neudet és la que hi ha aquí. Si no, peta dient què ha canviat."""
    if set(neudet_noms) != set(pinned):
        raise DES.DesignError(
            f"neudet ha canviat {nom}: té {sorted(neudet_noms)} i simphy {sorted(pinned)}. "
            f"Cal revisar campanya_form.py ({nom}_LINIA) i els tests")


def _mods_neudet():
    """(objectius, cerca) de neudet, importats de NEUDET_ROOT/src."""
    DES._neudet()
    from neudet.disseny import cerca, objectius
    return objectius, cerca


def _taula_objectius() -> Dict[str, Any]:
    """La taula d'objectius de neudet, llegida en directe (contracte §14): mètriques per finalitat, àlies i
    operadors. FORM-COPIA-UI: és l'única font — simui no en guarda cap còpia."""
    return _mods_neudet()[0].taula_objectius()


def _schema_objectius(obj) -> Dict[str, Any]:
    met = _metriques_neudet(obj)
    _comprova_llista("metriques", met, METRIQUES_LINIA)
    for nom, linia in METRIQUES_LINIA.items():
        _linia(OBJECTIUS_PY, linia, f'"{nom}"')
    if not all(m["sentit"] in SENTITS for m in met.values()):
        raise DES.DesignError(f"neudet ha canviat els sentits de les mètriques ({OBJECTIUS_PY}): cal revisar SENTITS")
    _linia(OBJECTIUS_PY, SENTITS_LINIA, '"max"')
    _linia(OBJECTIUS_PY, ERR_GRUPS_CAL_LINIA, "err_grups: cal objectius.grups_MeV")
    _linia(OBJECTIUS_PY, AUTO_LINIA, "for n in [p[0] for p in self.pareto]")
    _linia(OBJECTIUS_PY, PESOS_DEFECTE_LINIA, 'cfg.get("pesos", "uniforme")')
    _linia(OBJECTIUS_PY, PESOS_LINIA["letargia"], 'w == "letargia"')
    _linia(OBJECTIUS_PY, PESOS_LINIA["uniforme"], 'w == "uniforme"')
    _linia(OBJECTIUS_PY, K_SIGMA_LINIA, 'pareto_k_sigma')
    _linia(OBJECTIUS_PY, GRAELLA_PAPER_LINIA, "GRAELLA_PAPER_MEV")
    _linia(OBJECTIUS_PY, PAPER_LINIA, "PAPER")
    _linia(OBJECTIUS_PY, MAI_AUTO_LINIA, "MAI_AUTO")
    _linia(OBJECTIUS_PY, PUNTS_PAPER_LINIA, "def _punts_paper")
    _linia(OBJECTIUS_PY, ENERGIES_LINIA, 'sel == "totes"')
    _linia(OBJECTIUS_PY, RESTRICCIO_LINIA, 'cfg.get("restriccio")')
    _linia(OBJECTIUS_PY, DEFECTE_NOMS_LINIA, 'cfg.get("metriques"')
    _linia(CAMPANYA_PY, NOTA_LINIA, '"**Què:**')
    _linia(FITXA_PY, 35, '"objectius.pesos"')
    _linia(OBJECTIUS_PY, FINALITATS_LINIA, "FINALITATS: Dict[str, dict] = {")
    _linia(OBJECTIUS_PY, TAULA_LINIA, "def taula_objectius()")
    taula = obj.taula_objectius()                          # OBJ: la font única (contracte §14)
    # FORM-COPIA-UI: la taula mana — una mètrica nova s'accepta sense tocar simui. Només es comprova el que
    # no pot ser nou sols: que tot el que la taula declara és una mètrica de neudet (si no, neudet se'n contradiu).
    for fin, v in taula["finalitats"].items():
        for m in v["metriques"]:
            if m not in met:
                raise DES.DesignError(f"la taula d'objectius de neudet ({OBJECTIUS_PY}, taula_objectius) declara "
                                      f"«{m}» a la finalitat {fin} i no és a la seva llista de mètriques")
    for a, b in taula["alies"].items():
        if b not in met:
            raise DES.DesignError(f"l'àlies «{a}» de la taula de neudet ({OBJECTIUS_PY}, taula_objectius) apunta a "
                                  f"«{b}», que no és una mètrica de neudet")
    d = obj.Objectiu({}, [1.0])                             # els defaults, llegits de neudet (no copiats)
    metriques = []
    for nom, linia in METRIQUES_LINIA.items():
        m = met[nom]
        metriques.append({"nom": nom, "familia": m["familia"], "sentit": m["sentit"], "decideix": m["decideix"],
                          "descripcio": m["descripcio"], "fitxer": OBJECTIUS_PY, "linia": linia,
                          "requereix": ({"clau": "objectius.grups_MeV", "fitxer": OBJECTIUS_PY,
                                         "linia": ERR_GRUPS_CAL_LINIA} if nom == "err_grups" else None)})
    pes_doc = (obj.pesos_letargia.__doc__ or "").strip().split("\n")[0]
    return {
        "metriques": metriques,
        "metriques_defecte": {"valors": list(DEFECTE_NOMS), "fitxer": OBJECTIUS_PY, "linia": DEFECTE_NOMS_LINIA},
        "sentits": [{"valor": s, "fitxer": OBJECTIUS_PY, "linia": SENTITS_LINIA} for s in SENTITS],
        "energies": {"totes": {"fitxer": OBJECTIUS_PY, "linia": ENERGIES_LINIA},
                     "graella": {"fitxer": OBJECTIUS_PY, "linia": GRAELLA_LINIA}},
        "pesos": [
            {"valor": "uniforme", "descripcio": "pesos iguals per energia (objectius.py:209)",
             "fitxer": OBJECTIUS_PY, "linia": PESOS_LINIA["uniforme"]},
            {"valor": "letargia", "descripcio": pes_doc, "fitxer": OBJECTIUS_PY,
             "linia": PESOS_LINIA["letargia"]},
        ],
        "pesos_defecte": {"valor": "uniforme", "fitxer": OBJECTIUS_PY, "linia": PESOS_DEFECTE_LINIA,
                          "fitxa": {"fitxer": FITXA_PY, "linia": 35}},
        "pareto": {"n": 2, "defecte": [list(x) for x in d.pareto],
                   "motiu": "campanya.py: els gràfics usen ob.pareto[-1] i [0]",
                   "fitxer": CAMPANYA_PY, "linia": PARETO_ARRELS_LINIA, "auto": {"fitxer": OBJECTIUS_PY, "linia": AUTO_LINIA}},
        "pareto_k_sigma": {"defecte": float(d.k_sigma), "minim": 0, "fitxer": OBJECTIUS_PY,
                           "linia": K_SIGMA_LINIA,
                           "descripcio": "frontera robusta: només domina qui guanya per més de k·σ. "
                                         "Amb k = 0 és la frontera de Pareto (objectius.py, frontera_robusta)"},
        "altres": [
            {"clau": "comptes_ref", "defecte": d.comptes_ref, "fitxer": OBJECTIUS_PY, "linia": 249,
             "descripcio": "comptes de referència de res_E, N_obj i sE_N (sense comentari a neudet)"},
            {"clau": "N_font", "defecte": d.N_font, "fitxer": OBJECTIUS_PY, "linia": 250,
             "descripcio": _comentari(OBJECTIUS_PY, 250, token='"N_font"')},
            {"clau": "sE_obj", "defecte": d.sE_obj, "fitxer": OBJECTIUS_PY, "linia": 251,
             "descripcio": _comentari(OBJECTIUS_PY, 251, token='"sE_obj"')},
            {"clau": "delta_q", "defecte": d.delta_q, "fitxer": OBJECTIUS_PY, "linia": 252,
             "descripcio": _comentari(OBJECTIUS_PY, 252, token='"delta_q"')},
            {"clau": "grups_MeV", "defecte": [], "fitxer": OBJECTIUS_PY, "linia": 253,
             "descripcio": _comentari(OBJECTIUS_PY, 253, token='"grups_MeV"') + " (cal per a err_grups)"},
            {"clau": "restriccio", "defecte": {"maxim": d.restriccio["maxim"], "sobre": d.restriccio["sobre"],
                                              "c": []}, "fitxer": OBJECTIUS_PY, "linia": RESTRICCIO_LINIA,
             "descripcio": "ε-restricció: maximitzar «maxim» amb «sobre» ≤ c; sense c, no n'hi ha"},
        ],
        # OBJ (contracte §14): el bloc del cicle nou, tal com el dona neudet (frases, preguntes, valors per defecte)
        "cicle_nou": dict(taula, fitxer=OBJECTIUS_PY, linia=TAULA_LINIA),
        # MB01-PARELLES P4: les mètriques del paper sobre la graella de 24 energies, tal com les dona neudet (no una còpia)
        "paper": {"metriques": {n: list(v) for n, v in obj.PAPER.items()},
                  "graella_MeV": [float(x) for x in obj.GRAELLA_PAPER_MEV],
                  "mai_auto": sorted(obj.MAI_AUTO), "fitxer": OBJECTIUS_PY, "linia": GRAELLA_PAPER_LINIA,
                  "punts": PUNTS_PAPER_LINIA, "mai_auto_linia": MAI_AUTO_LINIA}
    }


def _schema_cerca(cer, ajudes: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    _comprova_llista("cerca", cer.CERQUES, CERQUES_LINIA)
    _linia(CAMPANYA_PY, CERCA_EXEC_DEFECTE_LINIA, '"cerca"')
    for nom, linia in CERQUES_LINIA.items():
        _linia(CERCA_PY, linia, f'registra("{nom}")')
    _linia(CERCA_PY, CERCA_DEFECTE_LINIA, 'spec.get("tipus", "exhaustiva")')
    tipus = []
    for nom, linia in CERQUES_LINIA.items():
        a = ajudes.get(nom)
        if a is None:
            raise DES.DesignError(f"neudet: {CERCA_PY} no té l'entrada «{nom}» al docstring")
        tipus.append({"valor": nom, "ajuda": a["text"], "fitxer": CERCA_PY, "linia": linia,
                      "linia_ajuda": a["linia"]})
    for nom, camps in CERCA_CAMPS.items():
        for c in camps:
            _linia(CERCA_PY, c["linia"], f'"{c["clau"]}"')
    return {"fitxer": CERCA_PY, "tipus": tipus, "defecte": {"valor": "exhaustiva", "fitxer": CERCA_PY,
                                        "linia": CERCA_DEFECTE_LINIA,
                                        "exec_fitxer": CAMPANYA_PY, "exec_linia": CERCA_EXEC_DEFECTE_LINIA},
            "camps": CERCA_CAMPS}


#: MOTORS-UI (contracte §26, v1.23, 2026-11-18): els motors de comparació que declara el contracte de neudet.
#: neudet encara no llegeix `avaluacio.motors` (SALTS-B pendent): la font és el contracte, no una línia de codi,
#: fins que neudet ho publiqui (mateixa regla que `ENTRE_FONT_CONTRACTE`).
MOTORS_CONTRACTE = ("B1", "salts", "openmc_gpu")
MOTORS_FONT_CONTRACTE = ("contracte `simphy_ui.md` §26 (v1.23, 2026-11-18); neudet encara no llegeix "
                         "avaluacio.motors: espera el pull de neudet (SALTS-B)")


def _schema_avaluacio() -> Dict[str, Any]:
    for nom, linia in XARXES_LINIA.items():
        _linia(AVALUADOR_PY, linia, f'"{nom}"')
    for nom, linia in MODES_LINIA.items():
        _linia(AVALUADOR_PY, linia, f'"{nom}"')
    _linia(CAMPANYA_PY, CD_MODE_REGLA_LINIA, 'mode != "continu"')
    _linia(CAMPANYA_PY, MODE_DEFECTE_LINIA, 'av_cfg.get("mode"')
    _linia(CAMPANYA_PY, XARXA_DEFECTE_LINIA, 'av_cfg.get("xarxa"')
    _linia(CAMPANYA_PY, GEOM_VECT_LINIA, 'geom_vect')
    _linia(CAMPANYA_PY, 137, 'gpus')
    for clau, c in AVALUACIO_CAMPS.items():
        _linia(CAMPANYA_PY, c["linia"], clau)
    return {
        "fitxer": CAMPANYA_PY,
        "xarxa": {"valors": [
            {"valor": "A", "descripcio": "xarxa fent tota la feina (valor per defecte)",
             "fitxer": AVALUADOR_PY, "linia": XARXES_LINIA["A"]},
            {"valor": "B1", "descripcio": "recorregut i grup de canal amb TAULES Σ del Geant4 de referència "
                                          "(obligatori amb Cd)", "fitxer": AVALUADOR_PY,
             "linia": XARXES_LINIA["B1"]}], "defecte": "A", "fitxer": CAMPANYA_PY,
            "linia": XARXA_DEFECTE_LINIA},
        "mode": {"valors": [
            {"valor": "lots", "descripcio": "totes les energies al mateix bucle de passos (per defecte)",
             "fitxer": AVALUADOR_PY, "linia": MODES_LINIA["lots"]},
            {"valor": "per_energia", "descripcio": "bit a bit el probe, una energia cada vegada",
             "fitxer": AVALUADOR_PY, "linia": MODES_LINIA["per_energia"]},
            {"valor": "continu", "descripcio": "motor continu: geometria per neutró; obligatori amb Cd",
             "fitxer": CAMPANYA_PY, "linia": CD_MODE_REGLA_LINIA}], "defecte": "lots",
            "fitxer": CAMPANYA_PY, "linia": MODE_DEFECTE_LINIA},
        "camps": {k: {"minim": c["minim"], "defecte": c["defecte"], "fitxer": CAMPANYA_PY,
                      "linia": c["linia"], "descripcio": c["descripcio"]} for k, c in AVALUACIO_CAMPS.items()},
        "geom_vect": {"defecte": GEOM_VECT_DEFECTE, "fitxer": CAMPANYA_PY, "linia": GEOM_VECT_LINIA,
                      "descripcio": "geometria vectoritzada: ×1,8 més ràpida, i idèntica (disseny/README.md, "
                                    "§13, línia 299)"},
        "motor": {"fitxer": CAMPANYA_PY, "descripcio": "neudet no el llegeix: el motor el tria «xarxa»"},
        "gpus": {"fitxer": CAMPANYA_PY, "linia": 137,
                 "descripcio": "GPUs i pesos de repartiment (treballador.py), només en mode continu"},
        # MOTORS-UI (§26): la llista ve del contracte de neudet (el codi encara no la publica, SALTS-B pendent);
        # `_troba` en segueix la línia si el contracte es mou, i peta si els noms canvien — com amb les altres.
        "motors": {"valors": [{"valor": m, "font": MOTORS_FONT_CONTRACTE} for m in MOTORS_CONTRACTE],
                   "fitxer": "docs/site/contractes/simphy_ui.md", "dir": _CONTRACTES,
                   "linia": _troba("simphy_ui.md", 856, "openmc_gpu", _CONTRACTES),
                   "descripcio": "comparar motors: els mateixos candidats, energies i N per a tots; Geant4 verifica la unió dels finalistes"},
        # E12-CERT (2026-11-27): el mode elàstic és opcional (None = neudet tal com és) i les taules, només amb `table`
        "elastic_kin_mode": {"valors": [{"valor": m, "fitxer": AVALUADOR_PY,
                                        "linia": _troba(AVALUADOR_PY, ELASTIC_KIN_MODES_LINIA, "ELASTIC_KIN_MODES")}
                                       for m in (_elastic_kin_modes() or [])],
                             "defecte": None, "fitxer": CAMPANYA_PY,
                             "linia": _troba(CAMPANYA_PY, ELASTIC_KIN_YAML_LINIA, "elastic_kin_yaml"),
                             "descripcio": "None = la xarxa tal com és, sense cap clau al `config`; \"off\"/\"table\" = valor explícit"},
        "elastic_cm_taules": {"fitxer": CAMPANYA_PY,
                             "linia": _troba(CAMPANYA_PY, ELASTIC_KIN_YAML_LINIA, "elastic_kin_yaml"),
                             "descripcio": "taules CM elàstiques {H: csv, C: csv}, camins relatius a simnet; obligatòries amb elastic_kin_mode: table"},
        # XARXA-PER-ENERGIA (coordinador 2026-11-28): llindar + ckpts/mode/taules per braç; neudet ho llegeix a campanya.py:495
        "xarxa_per_energia": {"fitxer": CAMPANYA_PY,
                              "linia": _troba(CAMPANYA_PY, XARXA_PER_ENERGIA_LINIA, "xarxa_per_energia_cfg"),
                              "llindar_MeV": {"linia": _troba(CAMPANYA_PY, XARXA_PER_ENERGIA_LINIA, "xarxa_per_energia_cfg"),
                                                "descripcio": "E ≤ llindar → braç `baix`; E > llindar → braç `alt` (neudet: zona(), xarxa_energia.py)"},
                              "regla": _xarxa_regla()},
    }


def _mon_mig_cm() -> Dict[str, Any]:
    """§17: `verificacio.mon_mig_cm` (opcional; mig costat del món de Geant4 quan la font és lluny). La línia, de neudet si ja ho llegeix."""
    d = {"llegit": True, "descripcio": "opcional: mig costat (cm) del món de Geant4 quan la font és lluny (p. ex. 110 amb la font a −100); "
                                       "sense ell, el món de l'app (75 cm) (contracte UI §17)"}
    try:
        d.update(fitxer=CAMPANYA_PY, linia=_troba(CAMPANYA_PY, 384, "mon_mig_cm"))
    except DES.DesignError:
        d.update(fitxer=CAMPANYA_PY, linia="?", descripcio=d["descripcio"] + " [neudet encara no ho llegeix: espera el pull de neudet]")
    return d


VERIF_ENERGIES_PY = "verif_energies.py"


def _mod_verif_energies():
    """`neudet.disseny.verif_energies` (VER-24E, contracte §31): `violacions` és seva. None si el neudet instal·lat encara no la té."""
    try:
        DES._neudet()
        from neudet.disseny import verif_energies
        return verif_energies
    except Exception:                                            # noqa: BLE001
        return None


def _verif_energies() -> Dict[str, Any]:
    """§31 (v1.30): `verificacio.energies_MeV` (opcional; llista estrictament creixent en MeV que ha de contenir les del domini). La
    línia, de neudet si ja ho llegeix; la graella del paper que s'ofereix és la d'`objectius.py` (la mateixa del botó del domini)."""
    d = {"llegit": True, "fitxer": VERIF_ENERGIES_PY,
         "descripcio": "opcional (contracte §31): la graella pròpia de la verificació Geant4, en MeV, estrictament creixent; ha de contenir "
                       "totes les energies del domini; no limita la xarxa. Buida = sense clau: Geant4 usa les del domini"}
    m = _mod_verif_energies()
    if m is None:
        return dict(d, llegit=False, linia="?",
                    descripcio=d["descripcio"] + " [neudet encara no ho llegeix: espera el pull de neudet]")
    d["linia"] = _troba(VERIF_ENERGIES_PY, 1, "def violacions")
    return d


def _errors_verif_energies(f: Dict[str, Any]) -> List[str]:
    """`verificacio.energies_MeV` (§31): les regles són de neudet (`verif_energies.violacions` i, per «ha de contenir les del domini»,
    `fitxa.falten`); aquí només s'hi crida. Sense la clau no es diu res (el viatge no canvia)."""
    ver = f.get("verificacio") if isinstance(f.get("verificacio"), dict) else None
    if ver is None or ver.get("energies_MeV") is None:
        return []
    m = _mod_verif_energies()
    if m is None:
        return ["verificacio.energies_MeV: el neudet instal·lat encara no llegeix la clau (contracte §31, v1.30): treu-la o actualitza neudet"]
    e = list(m.violacions(ver))
    fx = _fitxa()
    if not e and fx is not None:
        cfg = copy.deepcopy(f)
        for k in CLAUS_FORMULARI:
            cfg.pop(k, None)
        try:
            e += [x for x in fx.falten(cfg) if x.startswith("verificacio.energies_MeV")]
        except Exception:                                        # noqa: BLE001  (formulari incomplet: ja es queixaran els altres camps)
            pass
    return e


def _schema_verificacio() -> Dict[str, Any]:
    l_q = _troba(VERIFICA_G4_PY, 927, 'ver.get("quants")', _SCRIPTS)
    l_n = _troba(VERIFICA_G4_PY, 926, 'ver.get("n_per_energia")', _SCRIPTS)
    _linia(FITXA_PY, 70, '"n_per_energia"')
    _linia(FITXA_PY, 105, '"n_per_energia"')
    _linia(FITXA_PY, 108, '"hits"')
    return {"quants": {"llegit": True, "fitxer": VERIFICA_G4_PY, "linia": l_q,
                       "descripcio": "quants candidats van a Geant4 (verifica_g4.py el llegeix del yaml; --quants el "
                                     "sobreescriu i el meta ho diu, AFINA-N)"},
            "n_per_energia": {"llegit": True, "fitxer": VERIFICA_G4_PY, "linia": l_n,
                              "descripcio": "primaris per energia a Geant4 (verifica_g4.py el llegeix del yaml; --n el "
                                            "sobreescriu i el meta ho diu, AFINA-N)"},
            "hits": {"llegit": True, "fitxer": FITXA_PY, "linia": 108,
                     "descripcio": "mode del bolcat de Geant4, obligatori (G4-COMPACT): «all» (tots els passos) o "
                                   "«detect» (només les files He3(n,p), ~60 vegades menys disc)"},
            "millors_F5": {"llegit": True, "fitxer": VERIFICA_G4_PY, "linia": _troba(VERIFICA_G4_PY, 932, 'ver.get("millors_F5")', _SCRIPTS),
                           "descripcio": "opcional (neudet de2289fe): enter ≥ 1, els N millors per F(5) de l'etapa que van a Geant4 (+ el control); "
                                         "sense la clau, tot com abans (quants/frontera). --noms, --criteris i --sense-cerca manen"},
            "control": {"llegit": True, "fitxer": VERIFICA_G4_PY, "linia": _troba(VERIFICA_G4_PY, 934, 'ver.get("control")', _SCRIPTS),
                        "descripcio": "opcional: hash (o prefix ≥ 6) o nom d'un candidat de l'etapa que s'afegeix als millors si no hi és; "
                                      "només té efecte amb `millors_F5`"},
            "mon_mig_cm": _mon_mig_cm(),
            "energies_MeV": _verif_energies(),
            "porta": {"llegit": False, "fitxer": FITXA_PY, "linia": 105,
                      "descripcio": "text lliure que neudet ja no exigeix (SIMPLIFICA, 2026-11-05); la porta que "
                                    "compta és la del PLA.md de la campanya"}}


def _schema_plantilles() -> Dict[str, Any]:
    """Les tongades que el formulari posa en triar una font. Cada una porta `tipus`, `cd.fraction` i `eix`
    explícits i `seleccio`: la fitxa de neudet ho exigeix (fitxa.py, GEN-U). `__TUB__` és el tipus de tub del domini."""
    base = {"tipus": [TUB], "cd": {"fraction": 0}, "eix": "z", "seleccio": "exhaustiu"}
    return {
        "punts": {"nom": "tongada", "posicions": {"font": "punts", "punts": [{"x": 0, "y": 0, "z": 0}]}, **copy.deepcopy(base)},
        "malla": {"nom": "tongada", "posicions": {"font": "malla", "forma": "quadrada", "k": 1, "z": 0,
                                                   "x": [0], "y": [0]}, **copy.deepcopy(base)},
        "anells": {"nom": "tongada", "posicions": {"font": "anells", "anells": [
            {"r": {"de": 5, "a": 5, "pas": 1}, "n": {"de": 4, "a": 4}, "phi": 0}]}, **copy.deepcopy(base)},
        "dat": {"nom": "tongada", "posicions": {"font": "dat", "dat": ""}, "seleccio": "exhaustiu"},
        # MB10A-B: font contínua, no s'enumera; el nombre de mostres no s'inventa (neudet el vol: fitxa.py:519): buit fins que l'escrius
        "tpe_lliure": {"nom": "tongada", "posicions": {"font": "tpe_lliure"}, "seleccio": {}, **{k: copy.deepcopy(v) for k, v in base.items() if k != "seleccio"}},
        # MB10A-C1: les posicions són `domini.c1.bases`; exhaustiu = totes les variants (16^òrbites per base), o {mostres, llavor}
        "c1": {"nom": "tongada", "posicions": {"font": "c1"}, **copy.deepcopy(base)},
        # DOMINI-PECES: les posicions són `domini.peces.posicions`; l'`eix` és de cada posició (el de la tongada s'ignora)
        "peces": {"nom": "tongada", "posicions": {"font": "peces"}, **{k: copy.deepcopy(v) for k, v in base.items() if k != "eix"}},
    }


def _z_centre_buit0(CAND: Any, e: Dict[str, Any]) -> Optional[float]:
    """`candidat.z_centre_parella(tipus, 0)` de neudet (nom oficial o àlies); `None` si neudet no pot (sense cossos al catàleg)."""
    for nom in (e.get("nom"), e.get("alies")):
        if nom:
            try:
                return round(float(CAND.z_centre_parella(nom, 0.0)), 4)
            except (ValueError, AttributeError, KeyError):
                continue
    return None


def _mides_tub(e: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Les dimensions d'un tub del catàleg, llegides d'on les llegeixen Geant4 i neudet (res no es copia).
    Les que importen per saber si el tub CAP són les de `neudet.disseny.candidat.DIMS` (les que neudet fa servir per col·locar-lo:
    radi exterior i extensió en z de tot el tub, que no és la de la paret d'acer ni la del gas); el gas actiu, la paret i la pressió
    surten de `DC.TUBE_TYPES` (`tubs.json` i `tubGeneric.cc`). `None` si el tipus no es pot resoldre.

    Si el catàleg declara `L_total_cm` (longitud física total, connectors inclòs), el total i els extrems en z venen d'aquí: el
    cos d'acer va de `dZpv − (Lpassive/2 + ZwallD)` fins a `dZpv + (Lpassive/2 + ZwallD)` i el connector el estén fins al total.
    `DIMS` (el forat) no és la longitud total física ni s'hi ha de fer servir per al total."""
    DES._neudet()
    from neudet.disseny import candidat as CAND
    for nom in (e.get("nom"), e.get("alies")):
        if not nom:
            continue
        try:
            tt = DC.TUBE_TYPES[nom]
        except Exception:                                   # noqa: BLE001 — sense mides, el selector no les mostra
            continue
        d = CAND.DIMS.get(nom)
        if d:
            r_ext, zlo, zhi = d["r_ext"], d.get("z_min", -d["mitja_llargada"]), d.get("z_max", d["mitja_llargada"])
        else:                                               # el forat del tub: el que ocupa dins del bloc
            r_ext, zlo, zhi = tt.hole_radius_cm, -tt.hole_length_cm / 2, tt.hole_length_cm / 2
        l_total = e.get("L_total_cm")
        if isinstance(l_total, (int, float)) and not isinstance(l_total, bool) and l_total > 0:
            l_total = float(l_total)
            dZpv, Lpassive, ZwallD = e.get("dZpv"), e.get("Lpassive"), e.get("ZwallD")
            if dZpv is not None and Lpassive is not None and ZwallD is not None:
                env = float(Lpassive) / 2 + float(ZwallD)
                zlo = float(dZpv) - env                     # el cos d'acer comença aquí
                zhi = zlo + l_total                          # l'extrem físic (connector); amb el catàleg: = conn_z_hi_cm
            else:
                zhi = zlo + l_total                         # el zlo de DIMS i la longitud total del catàleg
            llargada_total_cm = l_total
        else:
            llargada_total_cm = zhi - zlo
        return {"diametre_cm": round(2 * r_ext, 3), "llargada_total_cm": round(llargada_total_cm, 3),
                "z_min_cm": round(zlo, 3), "z_max_cm": round(zhi, 3),
                "llargada_activa_cm": round(tt.gas_length_cm, 3), "z_activa_cm": round(tt.gas_dz_cm, 3), "radi_gas_cm": round(tt.gas_radius_cm, 3),
                "llargada_paret_cm": round(tt.wall_length_cm, 3),
                "pressio_atm": (round(tt.gas_pressure_atm, 3) if tt.gas_pressure_atm else None),
                "paret": e.get("material_paret") or None,
                # PARELLES: els dos camps que neudet llegeix de la zona activa (`ACTIU_CAT`) (informatius).
                "dZav_cm": (float(e.get("dZav")) if e.get("dZav") is not None else None),
                "lactive_cm": (float(e.get("Lactive")) if e.get("Lactive") is not None else None),
                # PARELLES (buit_parella_cm): la z del tub + d'una parella amb buit 0, de `neudet.candidat.z_centre_parella` (no es calcula
                # aquí); amb buit b és z0 + b/2 (neudet: `z = buit/2 − z_lo`; el test bessó ho comprova). `None` si el catàleg no té cossos.
                "z_centre_buit0_cm": _z_centre_buit0(CAND, e)}
    return None


def _schema_composicio() -> Dict[str, Any]:
    """Les claus de l'etapa de composició, els seus valors per defecte i l'avís, tal com els té neudet (`composicio.py`); cap còpia."""
    c = _mod_composicio()
    return {"obligades": list(c.CLAUS_OBLIGADES), "opcionals": list(c.CLAUS_OPCIONALS),
            "k_defecte": c.K_DEFECTE, "max_combinacions_defecte": c.MAX_COMBINACIONS_DEFECTE,
            "candidats": ["tots", "frontera"], "anells_cd": ["tots"],
            "metriques_eps": [k for k, v in c.PAPER.items() if v[0] == "av"],
            "metriques_F": [k for k, v in c.PAPER.items() if v[0] == "F"],
            "avis": c.AVIS, "fitxer": COMPOSICIO_PY, "contracte": "simphy_ui.md §30"}


def _peces_neudet():
    """El mòdul `neudet.disseny.cataleg_peces` (catàleg de peces: `peces.json` al costat de `tubs.json`) o None si el neudet de
    NEUDET_ROOT encara no el té (PECA-TUB sense fusionar): llavors el formulari no ofereix peces i ho diu; res no s'inventa."""
    DES._neudet()
    import importlib
    try:
        return importlib.import_module("neudet.disseny.cataleg_peces")
    except ModuleNotFoundError as ex:
        if ex.name != "neudet.disseny.cataleg_peces":
            raise
        return None


def _schema_peca_tub() -> Dict[str, Any]:
    """Les peces del catàleg de neudet (`cataleg_peces.PECES`), tal com són, i els girs que accepta (`GIRS`)."""
    CP = _peces_neudet()
    if CP is None:
        return {"disponible": False, "llista": [], "girs": [], "fitxer": CATALEG_PECES_PY,
                "motiu": f"el neudet de {DES.neudet_root()} no té catàleg de peces ({CATALEG_PECES_PY}, `peces.json`): "
                         "PECA-TUB encara no hi és fusionat"}
    _linia(CATALEG_PECES_PY, 20, "GIRS = ")
    _linia(CATALEG_PECES_PY, 60, "PECES: ")
    _linia(GENERADORS_PY, PECA_GIR_PISTA, PECA_GIR_TOKEN)
    _linia(GENERADORS_PY, PECA_GIR_SENSE_PISTA, "però cap tipus és una peça")
    _linia(GENERADORS_PY, PECA_FONT_PISTA, "les peces només es col·loquen amb `anells` i `punts`")
    _linia(GENERADORS_PY, PECA_ESPAI_PISTA, "def _espais_peces")
    _linia(GENERADORS_PY, PECA_PARELLA_PISTA, "`parella: true` amb una peça")
    llista = [{"nom": n, "tipus_tub": p.tipus_tub, "parella": bool(p.parella),
               "espai_cm": list(p.espai_cm) if p.espai_cm is not None else None,
               "empremta_cm": list(p.empremta_cm), "llarg_cm": p.llarg_cm,
               "parametres": dict(p.defecte)} for n, p in CP.PECES.items()]       # UNIFICAR-PECES: els paràmetres i el seu valor per defecte, tal com els dona el catàleg
    try:
        from neudet.disseny import peces as _pc
        simetries = [k for k in _pc.MIRALLS if k != "cap"]
    except ImportError:
        simetries = []
    return {"disponible": True, "llista": llista, "girs": list(CP.GIRS), "simetries_anell": simetries, "fitxer": CATALEG_PECES_PY,
            "ruta": str(CP.RUTA), "motiu": ""}


def schema() -> Dict[str, Any]:
    """Les fonts de tongada i els seus camps, llistes tancades de neudet, tubs del catàleg i estat de la
    validació. Tot ve de neudet, amb la línia on es llegeix."""
    _, gen = DES._neudet()                             # importa neudet.disseny.generadors de NEUDET_ROOT
    obj, cer = _mods_neudet()
    tongades = {"fonts": [{"valor": f, "text": FONTS_TEXT[f]} for f in gen.FONTS if f in FONTS_TEXT],
                "lligams": [{"valor": l, "text": LLIGAMS_TEXT[l]} for l in gen.LLIGAMS if l in LLIGAMS_TEXT],
                "atributs": list(gen.ATRIBUTS), "formes": MALLA_FORMES,
                "max_candidats": gen.MAX_CANDIDATS, "fitxer": GENERADORS_PY,
                "tpe_ctx": f"{GENERADORS_PY}:{TPE_CTX_LINIA}"}
    falta = [f for f in gen.FONTS if f not in FONTS_TEXT] + [l for l in gen.LLIGAMS if l not in LLIGAMS_TEXT]
    if falta:
        raise DES.DesignError(f"neudet té fonts o lligams que el formulari no coneix: {falta}")
    reg = _validacions()
    F = _fitxa()
    tubs = []
    for e in DC.read_catalog():
        nom = e.get("nom")
        if reg is None or F is None:
            validat, estat, motiu = None, SENSE_REGISTRE, ""
        else:
            # la regla de quina entrada val (àlies, patrons «lnd_sk*») és de neudet: `fitxa._entrada_tub`
            _, v = F._entrada_tub(reg, nom)
            estat = (v or {}).get("estat") or "no_validat"
            motiu = (v or {}).get("motiu") or ("no hi ha veredicte al registre" if v is None else "")
            validat = estat == "validat"
        tubs.append({"nom": nom, "alies": e.get("alies"), "validat": validat, "estat": estat,
                     "motiu": motiu, "mides": _mides_tub(e)})
    eg = estat_geometria_neudet()                         # §22/§25: què valida neudet avui, llegit del seu codi
    _linia(FITXA_PY, FORAT_ALT_LINIA, "FORAT_ALTERNATIVA = [")
    _linia(CANDIDAT_PY, FORAT_LINIA, "def violacions_forat")
    _linia(CANDIDAT_PY, FORMES_FORAT_LINIA, "FORMES_FORAT = ")
    _linia(GENERADORS_PY, PARELLA_LINIA, "def _parella_anell")
    _linia(GENERADORS_PY, PARELLA_LINIA + 2, f"`{PARELLA_CLAU}`")            # neudet diu la clau al docstring de _parella_anell
    _linia(GENERADORS_PY, TPE_CTX_LINIA, "demana `domini.tpe` i `domini.col_locacio`")
    _linia(GENERADORS_PY, TPE_MOSTRES_LINIA, "cal `seleccio: {mostres: N}`")
    _linia(GENERADORS_PY, TPE_LLAVOR_LINIA, "seleccio.llavor %s")
    _linia(GENERADORS_PY, TPE_TIPUS_LINIA, "un sol `tipus` a la tongada")
    _linia(GENERADORS_PY, TPE_EIX_LINIA, "només eix z")
    _linia(FITXA_PY, TPE_FITXA_LINIA, 'font == "tpe_lliure"')
    _linia(FITXA_PY, PARELLA_FALTA_LINIA, f'a.get("parella") and a.get("{PARELLA_CLAU}") is None')
    _linia(CAMPANYA_PY, PARETO_ARRELS_LINIA, "ob.pareto[-1], ob.pareto[0]")
    _linia(CANDIDAT_PY, FONT_LINIA, "feix")
    _linia(CANDIDAT_PY, EIX_DEFECTE_LINIA, 'eix')
    _linia(CANDIDAT_PY, CD_FRACCIO_LINIA, "cd_fraction fora de")
    _linia(CANDIDAT_PY, CD_ARC_LINIA, "cd_arc_deg fora de")
    _linia(GENERADORS_PY, SLOTS_PAS_LINIA, "pas")
    _linia(CAMPANYA_PY, COMPOSICIO_DE_LINIA, '"composicio" in b')
    c1 = _schema_c1()
    return {
        "neudet": str(DES.neudet_root()),
        "tongades": tongades,
        "composicio": _schema_composicio(),
        "plantilles": _schema_plantilles(),
        "tipus_tub": tubs,
        "peca_tub": _schema_peca_tub(),
        "parella": {"clau": PARELLA_CLAU, "fitxer": FITXA_PY, "linia": PARELLA_FALTA_LINIA,
                    "ajuda": "espai entre els tubs, com es mesura al muntatge", "minim": 0},
        "energies_domini": energies_domini(),
        "diagnostic": {"text": DIAGNOSTIC_TEXT, "base": CKPT_BASE, "ckpts": ckpts_disponibles(),
                       "max_diagnostic": (energies_domini() or {}).get("max_diagnostic"),
                       "nota": "contracte §18: energies per sobre del màxim validat fins a `max_diagnostic` (de neudet, validacions.json) "
                               "i ckpts no BASELINE; els resultats no són citables"},
        "validacio": {"registre": reg is not None,
                      "motiu": "" if reg is not None else SENSE_REGISTRE},
        "cd": {"fraccio": {"minim": 0, "maxim": 1, "fitxer": CANDIDAT_PY, "linia": CD_FRACCIO_LINIA,
                           "descripcio": "fracció axial coberta: 0 = sense Cd; si no, (0, 1]"},
               "arc": {"minim": 0, "maxim": 360, "fitxer": CANDIDAT_PY, "linia": CD_ARC_LINIA,
                       "descripcio": "arc del Cd en graus, (0, 360] quan hi ha Cd"},
               "centre_deg": 0, "avis": cd_avis(), "exemples_contracte": CD_FRACCIONS},
        "font": {"tipus": [{"valor": t, "fitxer": CANDIDAT_PY, "linia": FONT_LINIA} for t in FONT_TIPUS],
                 "eixos": [{"valor": e, "fitxer": CANDIDAT_PY, "linia": FONT_LINIA} for e in EIXOS],
                 "eix_defecte": {"valor": "z", "fitxer": CANDIDAT_PY, "linia": EIX_DEFECTE_LINIA},
                 "entre": entre_info(),
                 "defecte": {"cara_cm": FONT_CARA_CM, "tolerancia_cara_cm": FONT_CARA_MM_ERROR, "entre": "buit",
                             "font": "contracte UI §19 (2026-11-09)",
                             "cilindre": "§6 E de `cilindre_i_plom.md`: amb forma: cilindre el recalcul és −(alzada_cm/2 + cara_cm)"}},
        "bloc": {"formes": [{"valor": f, "text": FORMA_BLOC_TEXT[f]} for f in FORMA_BLOC],
                 "defecte": FORMA_BLOC_DEFECTE, "font": COSSOS_CONTRACTE, "neudet": eg.get("bloc") or {},
                 "mesura": "θ_max i f de la geometria que hi ha al formulari ja surten a l'avís de la font (els calcula "
                           "neudet i la UI els reprodueix tal com són). La comparació cilindre contra caixa del mateix "
                           "volum — l'argument de per què el selector de forma importa — és una mesura de neudet: "
                           "`docs/site/proves/2026-11-12_CIL_F_A012/resultat.md`. Aquí no se'n copia cap número.",
                 "avis_neudet": (eg.get("bloc") or {}).get("text") or AVIS_NEUDET_CAMPS,
                 "nota": "§22 i §8.8: el camp és `domini.bloc.forma` i al formulari és «Forma del bloc»; absent = "
                         "`cub`, els yaml vells no el porten i els seus fitxers i hashos no canvien. No té res a veure "
                         "amb `generador.posicions.forma` (la malla). `radi_cm` i `alzada_cm` no tenen valor per defecte."},
        "cossos": cosos_info(eg.get("cossos")),
        "caixa_10a": caixa_10a_info_ui(),
        "escenaris": escenaris_simphy(),
        "objectius": _schema_objectius(obj),
        "cerca": _schema_cerca(cer, _entrades_docstring(CERCA_PY)),
        "avaluacio": _schema_avaluacio(),
        "verificacio": _schema_verificacio(),
        "c1": c1,
        "peces": _schema_peces(),
    }


# ── el formulari → campanya.yaml ────────────────────────────────────────────

def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _pos(x) -> bool:
    return _num(x) and x > 0


def _enter(x, minim: int = 1) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and x >= minim


def _llista_de(x, ok, n: Optional[int] = None) -> bool:
    """Una llista no buida (de `n` elements, si es diu) amb tots els elements que passen `ok`."""
    if not isinstance(x, list) or not x or (n is not None and len(x) != n):
        return False
    return all(ok(v) for v in x)


def _errors_entre(dom: Dict[str, Any]) -> List[str]:
    """§17: entre ∈ valids; amb aire_humit, HR (0–100) i T obligatòries i dins del rang; sense aire_humit no hi poden ser."""
    info = entre_info()
    ent = dom.get("entre", "buit")
    hum = [k for k in ("humitat_relativa_pct", "temperatura_C") if dom.get(k) is not None]
    if ent not in info["valids"]:
        return [f"domini.entre: cal {' o '.join(info['valids'])} (contracte UI §17)"]
    if ent != "aire_humit":
        return [f"domini.{k}: només amb domini.entre: aire_humit (§17)" for k in hum]
    e: List[str] = []
    for k in ("humitat_relativa_pct", "temperatura_C"):
        r = info[k]
        v = dom.get(k)
        if v is None:
            e.append(f"domini.{k}: obligatori amb aire_humit, sense valor implícit (§17)")
        elif not _num(v) or not (r["min"] <= v <= r["max"]):
            e.append(f"domini.{k}: un número entre {r['min']:g} i {r['max']:g} (§17)")
    return e


#: generadors.py: `def _k` (`k = t["posicions"].get("k", ctx.get("n_tubs"))`: «malla sense `k`» si tampoc n'hi ha). Només pista (`_troba`).
N_TUBS_PISTA = 1098


def _n_tubs_cal(etapes: Any) -> bool:
    """Neudet només llegeix `domini.restriccions.n_tubs` quan una malla no porta `k` ni `inventari` (`generadors.py:_k`) o amb el
    `generador` antic; una campanya d'anells/punts/peces (B01, B01b) no el porta ni el necessita. Sense etapes, o amb una
    estructura que no es reconeix, es manté l'exigència (no es dedueix res)."""
    if not isinstance(etapes, dict) or not etapes:
        return True
    for et in etapes.values():
        if not isinstance(et, dict):
            return True
        if "generador" in et:
            return True
        for t in et.get("tongades") or []:
            pos = t.get("posicions") if isinstance(t, dict) else None
            if not isinstance(pos, dict):
                return True
            if pos.get("font") == "malla" and "k" not in pos and not (isinstance(t, dict) and t.get("inventari")):
                return True
    return False


def _errors_domini(dom: Dict[str, Any], tub_sol: bool = False, n_tubs_cal: bool = True) -> List[str]:
    e: List[str] = []
    bloc = dom.get("bloc") if isinstance(dom.get("bloc"), dict) else {}
    if not isinstance(dom.get("bloc"), dict):
        e.append("domini.bloc: falta el bloc (material, la forma amb les seves mides, forat_cm, densitat_gcm3)")
    e += _errors_bloc(bloc, tub_sol=tub_sol)    # §22: forma del bloc (absent = cub), mides i claus retirades (UNIF-XARXA)
    e += _errors_cossos(dom.get("cossos"))      # §25 + UNIF-XARXA v2: llista explícita ordenada de cossos (absent = cap cos)
    e += _errors_domini_c1(dom)                 # MB10A-C1: `domini.c1` (absent = campanya sense C1, com abans)
    e += _errors_domini_peces(dom)              # DOMINI-PECES: `domini.peces` (absent = campanya sense peces)
    mon = dom.get("mon")
    if mon is not None:
        if not isinstance(mon, dict):
            e.append("domini.mon: un diccionari (`transport`: cert o fals; §22 i §25)")
        elif "transport" in mon and not isinstance(mon["transport"], bool):
            e.append("domini.mon.transport: cert o fals; fals = els cossos fora del bloc no els transporta el motor (§22)")
    font = dom.get("font") if isinstance(dom.get("font"), dict) else {}
    if font.get("tipus") not in FONT_TIPUS:
        e.append(f"domini.font.tipus: cal {' o '.join(FONT_TIPUS)} (candidat.py:{FONT_LINIA})")
    elif font["tipus"] == "iso":
        if not _llista_de(font.get("pos_cm"), _num, 3):
            e.append("domini.font.pos_cm: tres coordenades en cm, p. ex. [0, 0, 0]")
    else:
        if font.get("eix") not in EIXOS:
            e.append(f"domini.font.eix: cal {' o '.join(EIXOS)} (feix, candidat.py:{FONT_LINIA})")
        if not _llista_de(font.get("desplacament_cm"), _num, 2):
            e.append("domini.font.desplacament_cm: dues coordenades en cm (feix)")
    e += _errors_entre(dom)
    if not _llista_de(dom.get("energies_MeV"), _pos):
        e.append("domini.energies_MeV: una llista de energies positives en MeV")
    else:
        en = dom["energies_MeV"]
        if len(set(float(x) for x in en)) != len(en):
            e.append("domini.energies_MeV: hi ha energies repetides (neudet ho para: objectius.pesos_letargia)")
        # contracte §8: fora de min–max neudet ho certifica com a «prohibit» (atura sempre): el formulari ja no ho
        # deixa passar. Entre min i validat_PE_min és «no_validat» (només avisa en draft): ho decideix neudet.
        g = energies_domini()
        diag = dom.get("diagnostic") is True
        if g is not None and g.get("min") is not None and g.get("max") is not None:
            # DIAG-UI (§18): amb `domini.diagnostic: true` neudet deixa passar només les energies PER SOBRE del màxim (fitxa.py)
            # DIAG-UI2: el límit de diagnòstic el publica neudet (`max_diagnostic`); sense ell no se n'inventa cap: no es deixa passar res
            md = g.get("max_diagnostic")
            fora = [x for x in en if not (g["min"] <= float(x) <= g["max"])
                    and not (diag and md is not None and g["max"] < float(x) <= md)]
            if fora:
                if diag and md is None and any(float(x) > g["max"] for x in fora):
                    e.append(f"domini.energies_MeV: {', '.join('%g' % x for x in fora)} MeV: neudet no publica `max_diagnostic` a validacions.json "
                             f"(domini.energies_MeV); sense ell el diagnòstic no té límit conegut (contracte §18)")
                else:
                    lim = (f"; amb diagnòstic, fins a {md:g} MeV" if md is not None else "")
                    e.append(f"domini.energies_MeV: {', '.join('%g' % x for x in fora)} MeV fora del domini permès "
                             f"{g['min']:g}–{g['max']:g} MeV{lim} (validacions.json; contracte §8/§18: «prohibit»)")
    if "diagnostic" in dom and not isinstance(dom["diagnostic"], bool):
        e.append("domini.diagnostic: sí o no (contracte §18)")
    tt = dom.get("tipus_tub")                  # SIMPLIFICA: neudet el deriva dels tipus de les tongades; el formulari ja no l'escriu
    if tt is not None and not (isinstance(tt, list) and tt and all(isinstance(t, str) and t for t in tt)):
        e.append("domini.tipus_tub: una llista de noms de tub (del catàleg), o res (neudet el deriva de les tongades)")
    r = dom.get("restriccions") if isinstance(dom.get("restriccions"), dict) else {}
    nt = r.get("n_tubs")
    # MB10A-B: en mode massís (`domini.col_locacio`) el nombre de tPE el dona `col_locacio.n_tpe`: neudet no llegeix `n_tubs`
    # (campanya.py:661 el passa a un `ctx` que `tpe_lliure` no consulta) i `mb10a_02` no el porta.
    massis = dom.get("col_locacio") is not None
    # `n_tubs` és opcional: absent només és error si alguna tongada el necessita (`_n_tubs_cal`); si hi és, ha de ser vàlid.
    if not (isinstance(nt, int) and not isinstance(nt, bool) and nt >= 1) and not (nt is None and (massis or not n_tubs_cal)):
        e.append("domini.restriccions.n_tubs: un enter ≥ 1")
    for k in ("marge_bloc_cm", "sep_min_cm", "r_min_font_cm"):
        if k in r and r[k] is not None and not (_num(r[k]) and r[k] >= 0):
            e.append(f"domini.restriccions.{k}: un número ≥ 0 (cm) o buit")
    return e


def _valor_o_rang(v: Any) -> bool:
    """Un número, una llista de números, o un rang {de, a, pas} (generadors.py: `valors`)."""
    if isinstance(v, dict):
        return _num(v.get("de")) and _num(v.get("a")) and (v.get("pas", 1) is None or _pos(v.get("pas", 1)))
    if isinstance(v, list):
        return bool(v) and all(_num(x) for x in v)
    return _num(v)


def _errors_rang(v: Any, ruta: str, nom: str, enter: bool = False, maxim: Optional[float] = None) -> List[str]:
    """Un valor, una llista o un rang {de, a, pas} amb sentit: de ≤ a, pas > 0 (neudet divideix pel pas a
    `generadors.valors`: amb pas 0 o buit peta amb ZeroDivisionError/TypeError, sense dir quin camp és).
    Per als tubs (`enter`): enters ≥ 0, pas enter ≥ 1 i, si hi ha `maxim` (n_total), a ≤ maxim.
    Cada missatge comença pel camp exacte (el `data-p` de la pàgina), perquè la pàgina el marqui."""
    ok = (lambda x: isinstance(x, int) and not isinstance(x, bool) and x >= 0) if enter else _num
    tipus = "un enter ≥ 0" if enter else "un número"
    if isinstance(v, dict):
        e = []
        for k in ("de", "a"):
            if not ok(v.get(k)):
                e.append(f"{ruta}.{k}: {nom} «{'de' if k == 'de' else 'a'}» ha de ser {tipus}")
        pas = v.get("pas", 1)
        if enter and not (isinstance(pas, int) and not isinstance(pas, bool) and pas >= 1):
            e.append(f"{ruta}.pas: el pas de {nom} ha de ser un enter ≥ 1 (en blanc = 1)")
        elif not enter and not _pos(pas):
            e.append(f"{ruta}.pas: el pas de {nom} ha de ser > 0 (en blanc = 1)")
        if not e:
            if v["de"] > v["a"]:
                e.append(f"{ruta}.a: {nom}: «a» ({v['a']:g}) ha de ser ≥ «de» ({v['de']:g})")
            elif v["a"] > v["de"] and pas > v["a"] - v["de"]:
                e.append(f"{ruta}.pas: el pas de {nom} ({pas:g}) és més gran que l'interval {v['de']:g}–{v['a']:g}")
            if maxim is not None and v["a"] > maxim:
                e.append(f"{ruta}.a: {nom}: «a» ({v['a']:g}) no pot passar de n_total ({maxim:g})")
        return e
    if isinstance(v, list):
        if not v or not all(ok(x) for x in v):
            return [f"{ruta}: {nom}: una llista no buida; cada element, {tipus}"]
        if maxim is not None and max(v) > maxim:
            return [f"{ruta}: {nom}: cap valor pot passar de n_total ({maxim:g})"]
        return []
    if not ok(v):
        return [f"{ruta}: {nom} ha de ser {tipus}, una llista o un rang de–a amb pas"]
    if maxim is not None and v > maxim:
        return [f"{ruta}: {nom} ({v:g}) no pot passar de n_total ({maxim:g})"]
    return []


def _punts_cd(v: Any, ruta: str) -> List[Tuple[str, float]]:
    """Els números que posa l'usuari (amb el camp on són) d'un valor, una llista o un rang {de, a, pas} de Cd.
    D'un rang només els extrems: si són dins del domini, tot el que hi ha entremig també ho és."""
    if isinstance(v, dict):
        return [(f"{ruta}.{k}", v[k]) for k in ("de", "a")]
    if isinstance(v, list):
        return [(f"{ruta}.{i}", x) for i, x in enumerate(v)]
    return [(ruta, v)]


def _errors_cd(cd: Any, ruta: str) -> List[str]:
    """Cd: `fraction`, `arc` i `centre` són un valor, una llista o un rang {de, a, pas} (`generadors._opcions_cd`
    els multiplica). Fracció 0 o (0, 1]; arc (0, 360] si hi ha Cd (candidat.py:219-224). Amb fracció 0 no hi ha
    Cd i l'arc i el centre no es miren (neudet no els multiplica)."""
    if not isinstance(cd, dict):
        return [f"{ruta}: cal {{fraction, arc, centre}}"]
    e: List[str] = []
    for k, nom in (("fraction", "la fracció de Cd"), ("arc", "l'arc de Cd"), ("centre", "el centre de Cd")):
        if k in cd:
            e += _errors_rang(cd[k], f"{ruta}.{k}", nom)
    if e:
        return e
    fr = _punts_cd(cd.get("fraction", 0), f"{ruta}.fraction")
    for camp, x in fr:
        if not 0 <= x <= 1:
            return [f"{camp}: un número entre 0 i 1 (0 = sense Cd; candidat.py:{CD_FRACCIO_LINIA})"]
    if all(x == 0 for _, x in fr):
        return []
    for camp, x in _punts_cd(cd.get("arc", 360), f"{ruta}.arc"):
        if not 0 < x <= 360:
            return [f"{camp}: un número en (0, 360] (candidat.py:{CD_ARC_LINIA})"]
    return []


def _llista_attr(v: Any) -> Any:
    """Els valors d'un atribut (`tipus`, `eix`): un valor, una llista o {valors, lligam} → la llista, o None si no és llegible."""
    if isinstance(v, dict):
        v = v.get("valors")
    if isinstance(v, list):
        return v if v else None
    return [v] if isinstance(v, str) and v else None


def _errors_atributs(a: Any, ruta: str, eixos_ok: bool = True) -> List[str]:
    """`tipus`, `cd` i `eix` d'una tongada, d'un punt o d'un anell (valor, llista o {valors, lligam})."""
    e: List[str] = []
    if not isinstance(a, dict):
        return e
    for k in ("tipus", "eix"):
        if k not in a:
            continue
        v = a[k]
        if isinstance(v, dict):
            if "lligam" in v and v["lligam"] not in tuple(LLIGAMS_TEXT):
                e.append(f"{ruta}.{k}.lligam: {v['lligam']!r} no és {', '.join(tuple(LLIGAMS_TEXT))}")
        ll = _llista_attr(v)
        if ll is None or not all(isinstance(x, str) and x for x in ll):
            e.append(f"{ruta}.{k}: un valor, una llista no buida, o {{valors, lligam}}")
        elif k == "eix":
            for x in ll:
                if x not in EIXOS:
                    e.append(f"{ruta}.eix: {x!r} no és x, y ni z")
    if "cd" in a:
        cd = a["cd"]
        if isinstance(cd, dict) and "lligam" in cd and cd["lligam"] not in tuple(LLIGAMS_TEXT):
            e.append(f"{ruta}.cd.lligam: {cd['lligam']!r} no és {', '.join(tuple(LLIGAMS_TEXT))}")
        e += _errors_cd(cd, f"{ruta}.cd")
    return e


def _valors_gir(v: Any) -> Optional[List[Any]]:
    """Els valors d'un `gir`: un valor, una llista o {valors, lligam} → la llista; None si no és llegible."""
    if isinstance(v, dict):
        v = v.get("valors")
    if isinstance(v, list):
        return v or None
    return None if v is None or isinstance(v, (dict, str)) and not v else [v]


def _errors_peca_tub(t: Dict[str, Any], rt: str) -> List[str]:
    """PECA-TUB: una peça del catàleg com a `tipus` d'anells i punts, amb `gir` (0 | 90; tongada = per defecte, anell/punt el sobreescriu)
    i, si la peça porta parella, `espai_parella_cm` (valor o {de, a}; sense valor per defecte aquí: l'omet i neudet usa els espais del
    catàleg). El que neudet comprova (generadors.py) es repeteix aquí amb la línia; el «gir sense peça» d'un anell o punt NO és error: neudet només ho mira a nivell de tongada, i la UI n'avisa (coordinador 1-12)."""
    e: List[str] = []
    pos = t.get("posicions") if isinstance(t.get("posicions"), dict) else {}
    font = pos.get("font")
    try:
        CP = _peces_neudet()
    except DES.DesignError:        # neudet no es pot importar des de NEUDET_ROOT: sense catàleg, i `schema()["peca_tub"]` ja ho diu
        CP = None
    peces = dict(CP.PECES) if CP is not None else {}
    girs = tuple(CP.GIRS) if CP is not None else ()
    inv = t.get("inventari")
    inv_tips = ([r.get("tipus") for r in inv if isinstance(r, dict)] if isinstance(inv, list) else list(inv) if isinstance(inv, dict) else [])
    inv_tips = [x for x in inv_tips if isinstance(x, str)]
    elements: List[Any] = []
    if font in ("anells", "punts") and isinstance(pos.get(font), list):
        elements = [(f"{rt}.posicions.{font}.{i}", q) for i, q in enumerate(pos[font]) if isinstance(q, dict)]

    def tips_de(q: Dict[str, Any]) -> List[str]:
        if inv_tips:
            return inv_tips
        ll = _llista_attr(q.get("tipus")) if q.get("tipus") is not None else None
        if ll is None:
            ll = _llista_attr(t.get("tipus"))
        return [x for x in (ll or []) if isinstance(x, str)]

    usos = [(rt, t)] + elements
    if CP is None:
        for ra, q in usos:
            for k in ("gir", "espai_parella_cm"):
                if k in q:
                    e.append(f"{ra}.{k}: neudet no té catàleg de peces ({CATALEG_PECES_PY} no és a {DES.neudet_root()}): "
                             f"`{k}` només té sentit amb una peça")
        return e
    # una peça només es col·loca amb anells i punts
    totes = [x for x in (inv_tips + (_llista_attr(t.get("tipus")) or [])) if x in peces]
    if font not in ("anells", "punts") and totes:
        e.append(f"{rt}.{'inventari' if inv_tips else 'tipus'}: {totes[0]} és una peça; les peces només es col·loquen amb `anells` i "
                 f"`punts` (font «{font}»; {GENERADORS_PY}:{_troba(GENERADORS_PY, PECA_FONT_PISTA, 'les peces només es col·loquen')})")
    # `gir`: valors vàlids, a la tongada i a cada anell/punt
    for ra, q in usos:
        if "gir" not in q:
            continue
        g = q["gir"]
        if isinstance(g, dict) and "lligam" in g and g["lligam"] not in tuple(LLIGAMS_TEXT):
            e.append(f"{ra}.gir.lligam: {g['lligam']!r} no és {', '.join(tuple(LLIGAMS_TEXT))}")
        ll = _valors_gir(g)
        mal = [] if ll is None else [x for x in ll if isinstance(x, bool) or x not in girs]
        if ll is None:
            e.append(f"{ra}.gir: un valor ({' | '.join(map(str, girs))} graus), una llista o {{valors, lligam}}")
        elif mal:
            e.append(f"{ra}.gir: {mal[0]!r} (cal {' | '.join(map(str, girs))}: graus; {GENERADORS_PY}:"
                     f"{_troba(GENERADORS_PY, PECA_GIR_PISTA, PECA_GIR_TOKEN)})")
    # «gir» sense peça: a la tongada (neudet) i a cada anell/punt (nostre)
    tips_t = tips_de(t)
    if "gir" in t and any(x not in (None, 0) for x in (_valors_gir(t["gir"]) or [])) and not (
            any(x in peces for x in tips_t) or any(x in peces for _, q in elements for x in tips_de(q))):
        e.append(f"{rt}.gir: cap tipus és una peça ({', '.join(tips_t) or 'cap tipus'}): el gir només s'aplica a peces del catàleg "
                 f"({GENERADORS_PY}:{_troba(GENERADORS_PY, PECA_GIR_SENSE_PISTA, 'però cap tipus és una peça')})")
    for ra, q in elements:
        tp = tips_de(q)
        pcs = [x for x in tp if x in peces]
        # (coordinador 1-12: el «gir sense peça» d'un anell o punt NO és error aquí: la UI només n'avisa (`cPecaCamps`), fins que
        # neudet ho validi a nivell d'element; a la tongada sí que és error, perquè neudet ho refusa)
        par = [x for x in pcs if peces[x].parella]
        esp = q.get("espai_parella_cm")
        lin = f"{GENERADORS_PY}:{_troba(GENERADORS_PY, PECA_ESPAI_PISTA, 'def _espais_peces')}"
        if esp is not None and not par and not (q.get("parella") is True and not pcs):   # `parella: true` de tubs: `_errors_parella`
            e.append(f"{ra}.espai_parella_cm: cap tipus és una peça amb parella ({', '.join(tp) or 'cap tipus'}); {lin}")
        if esp is not None and par:
            er = _errors_rang(esp, f"{ra}.espai_parella_cm", "l'espai de la parella")
            e += er
            if not er and min([esp["de"], esp["a"]] if isinstance(esp, dict) else esp if isinstance(esp, list) else [esp]) < 0:
                e.append(f"{ra}.espai_parella_cm: cal ≥ 0 i almenys un valor; mai negatiu ({lin})")
        if pcs and q.get("parella"):
            e.append(f"{ra}.parella: una peça ja porta la seva parella (o no) al catàleg: treu `parella`/`{PARELLA_CLAU}` i, si cal, digues "
                     f"`espai_parella_cm` ({GENERADORS_PY}:{_troba(GENERADORS_PY, PECA_PARELLA_PISTA, '`parella: true` amb una peça')})")
        if par and q.get("z") is not None:
            e.append(f"{ra}.z: amb una peça amb parella la z de cada tub surt de l'espai de la parella; treu `z` ({lin})")
    return e


def _errors_font(pos: Any, ruta: str, inventari: bool = False, total: Optional[int] = None, amb_peca: bool = False) -> List[str]:
    if not isinstance(pos, dict):
        return [f"{ruta}: cal un diccionari amb `font`"]
    f = pos.get("font")
    if f not in tuple(FONTS_TEXT):
        return [f"{ruta}.font: {f!r} no és una font (n'hi ha: {', '.join(tuple(FONTS_TEXT))})"]
    e: List[str] = []
    if f == "punts":
        ps = pos.get("punts")
        if not isinstance(ps, list) or not ps:
            return [f"{ruta}.punts: una llista no buida de punts {{x, y, z}}"]
        for i, q in enumerate(ps):
            rp = f"{ruta}.punts.{i}"
            if not isinstance(q, dict):
                e.append(f"{rp}: cal un diccionari amb x i y")
                continue
            for k in ("x", "y", "z"):
                if k in q:                                    # PUNTS-V: un valor, una llista o un rang {de, a, pas}
                    e += _errors_rang(q[k], f"{rp}.{k}", f"{k} del punt {i + 1}")
                elif k != "z":
                    e.append(f"{rp}.{k}: falta «{k}» (punt {i + 1})")
            e += _errors_atributs(q, rp)
    elif f == "malla":
        forma = pos.get("forma")
        if forma not in MALLA_FORMES:
            e.append(f"{ruta}.forma: {forma!r} no és {', '.join(MALLA_FORMES)}")
        if not _enter(pos.get("k", 1)):
            e.append(f"{ruta}.k: un enter ≥ 1 (tubs per candidat)")
        if "z" in pos and not _num(pos["z"]):
            e.append(f"{ruta}.z: un número (cm)")
        if forma == "polar":
            for k in ("r", "theta"):
                if k not in pos:
                    e.append(f"{ruta}.{k}: falta «{k}» (malla polar)")
                elif not _valor_o_rang(pos[k]):
                    e.append(f"{ruta}.{k}: una llista de números, o un rang {{de, a, pas}}")
        elif forma in MALLA_FORMES:
            if "pas_cm" in pos:
                if not _pos(pos["pas_cm"]):
                    e.append(f"{ruta}.pas_cm: un número positiu (cm); generadors.py hi divideix")
            elif forma == "hexagonal":
                e.append(f"{ruta}.pas_cm: falta «pas_cm» (malla hexagonal)")
            else:
                for k in ("x", "y"):
                    if k not in pos:
                        e.append(f"{ruta}.{k}: falta «{k}» (o «pas_cm») a la malla quadrada")
                    elif not _valor_o_rang(pos[k]):
                        e.append(f"{ruta}.{k}: una llista de números (cm), o un rang {{de, a, pas}}")
    elif f == "anells":
        an = pos.get("anells")
        if not isinstance(an, list) or not an:
            return [f"{ruta}.anells: una llista no buida d'anells {{r, n, phi}}"]
        nt = pos.get("n_total")
        nt = nt if isinstance(nt, int) and not isinstance(nt, bool) else None
        if inventari and total:                        # INV: el total dels recursos fa de n_total
            nt = total
        for i, a in enumerate(an):
            ra = f"{ruta}.anells.{i}"
            if not isinstance(a, dict):
                e.append(f"{ra}: cal un diccionari amb r i n")
                continue
            sim = a.get("simetria")                        # UNIFICAR-PECES (neudet 9a197fb0): `simetria` dona el nombre de tubs
            if sim is not None:
                try:
                    DES._neudet()
                    from neudet.disseny import peces as _pc_mirall          # UNA font d'ordre i de noms: peces.MIRALLS (neudet)
                    valides = tuple(k for k in _pc_mirall.MIRALLS if k != "cap")
                except (DES.DesignError, ImportError):
                    valides = ("x", "y", "xy")
                if sim not in valides:
                    e.append(f"{ra}.simetria: {sim!r} (cal {' | '.join(valides)}; sense simetria, treu la clau; {GENERADORS_PY})")
                if a.get("n") is not None:
                    e.append(f"{ra}.n: `simetria` ja dona el nombre de tubs (un lloc base i les seves còpies); treu `n` ({GENERADORS_PY})")
                if a.get("phi") == "mig_pas":
                    e.append(f"{ra}.phi: `mig_pas` no té sentit amb `simetria` (φ és l'angle del lloc base, un nombre; {GENERADORS_PY})")
            for k in ("r", "n"):
                if k == "n" and (inventari or sim is not None):   # INV: sense `n` = lliure; simetria: el nombre surt de la simetria
                    continue
                if k not in a:
                    e.append(f"{ra}.{k}: falta «{k}» (anell {i + 1})")
            if "r" in a:
                e += _errors_rang(a["r"], f"{ra}.r", f"r de l'anell {i + 1}")
                if isinstance(a["r"], dict) and not e and a["r"]["de"] < 0:
                    e.append(f"{ra}.r.de: r de l'anell {i + 1} ha de ser ≥ 0")
            if "n" in a:
                e += _errors_rang(a["n"], f"{ra}.n", f"tubs de l'anell {i + 1}", enter=True, maxim=nt)
            if "phi" in a and a["phi"] != "mig_pas" and not _valor_o_rang(a["phi"]):
                e.append(f"{ra}.phi: graus (un valor, llista o rang) o «mig_pas»")
            e += _errors_parella(a, ra, i, amb_peca or _te_peca(a))
            e += _errors_atributs(a, ra)
    elif f == "dat":
        if not isinstance(pos.get("dat"), str) or not pos["dat"].strip():
            e.append(f"{ruta}.dat: el camí d'un fitxer .dat")
    return e


def _te_peca(q: Any) -> bool:
    """Alguns dels `tipus` (text o llista) és una peça del catàleg. Sense catàleg (neudet no present), no."""
    try:
        es_peca = _peces_neudet().es_peca
    except (DES.DesignError, AttributeError):
        return False
    tips = q.get("tipus") if isinstance(q, dict) else q
    tips = tips if isinstance(tips, list) else [tips]
    return any(isinstance(x, str) and es_peca(x) for x in tips)


def _errors_parella(a: Dict[str, Any], ra: str, i: int, amb_peca: bool = False) -> List[str]:
    """MB01-PARELLES (neudet, `generadors._parella_anell`, `fitxa.falten`): `parella: true` (bool) = cada lloc és un forat amb DOS
    tubs coaxials invertits; cal `buit_parella_cm` (valor, llista o {de, a, pas}, ≥ 0, **sense valor per defecte**: l'espai entre els
    tubs, 0 = es toquen), la `z` en surt (no es posa) i, sense parella, la clau és un error (neudet no la llegeix en silenci).
    El nom de la clau és `PARELLA_CLAU` (el test bessó comprova que és el de neudet); `sep_parella_cm` ja no existeix."""
    e: List[str] = []
    p, bp = a.get("parella"), a.get(PARELLA_CLAU)
    nom = f"anell {i + 1}"
    if a.get("sep_parella_cm") is not None:
        e.append(f"{ra}.sep_parella_cm: ja no existeix, neudet el refusa; és `{PARELLA_CLAU}` (espai entre els tubs, 0 = es toquen) "
                 f"({GENERADORS_PY}:{PARELLA_LINIA})")
    if p is not None and not isinstance(p, bool):
        return e + [f"{ra}.parella: {p!r} (cal true o false; {GENERADORS_PY}:{PARELLA_LINIA})"]
    if not p:
        if bp is not None and not amb_peca:         # amb peces, l'espai és de la peça (PECA-TUB), no de `parella` (generadors._parella_anell)
            e.append(f"{ra}.{PARELLA_CLAU}: sense `parella: true` neudet ho refusa ({GENERADORS_PY}:{PARELLA_LINIA})")
        return e
    if bp is None:
        return e + [f"{ra}.{PARELLA_CLAU}: `parella: true` necessita l'espai entre els tubs (cm; 0 = es toquen), sense valor "
                    f"per defecte ({FITXA_PY}:{PARELLA_FALTA_LINIA})"]
    if a.get("z") is not None:
        e.append(f"{ra}.z: amb `parella` la z de cada tub surt de `{PARELLA_CLAU}` (simètrica respecte del centre); treu `z` "
                 f"({GENERADORS_PY}:{PARELLA_LINIA})")
    er = _errors_rang(bp, f"{ra}.{PARELLA_CLAU}", f"espai entre els tubs de la parella de l'{nom}")
    e += er
    if not er:
        mn = min([bp["de"], bp["a"]] if isinstance(bp, dict) else bp if isinstance(bp, list) else [bp])
        if mn < 0:
            e.append(f"{ra}.{PARELLA_CLAU}: cal ≥ 0 i almenys un valor; mai negatiu ({GENERADORS_PY}:{PARELLA_LINIA})")
    return e


def _errors_inventari(t: Dict[str, Any], rt: str) -> List[str]:
    """INV-T / INV (contracte UI §10b–c): `inventari` (recursos `[{nom, tipus, quantitat, cd}]` o `{tipus: quantitat}`) en lloc de
    `tipus`; el total és el nombre de tubs. Les xifres (combinacions, simetria) i els impossibles de fixats les diu neudet, en
    paraules; aquí només la forma i el que neudet també refusa."""
    e: List[str] = []
    pos = t.get("posicions") if isinstance(t.get("posicions"), dict) else {}
    font = pos.get("font")
    inv = t.get("inventari")
    nomf = "punts" if font == "punts" else "anells"
    items = pos.get("punts") if font == "punts" else pos.get("anells") if font == "anells" else []
    items = [q for q in (items or []) if isinstance(q, dict)]
    if inv is None:
        for i, q in enumerate(items):
            for k in ("tipus_permesos", "fixats"):
                if k in q:
                    e.append(f"{rt}.posicions.{nomf}.{i}.{k}: només amb `inventari` a la tongada")
        return e
    if isinstance(inv, dict):
        if not (inv and all(isinstance(k, str) and k and _enter(v) for k, v in inv.items())):
            return [f"{rt}.inventari: {{tipus: quantitat (enter ≥ 1)}}, amb almenys un tipus"]
        disp = dict(inv)
    elif isinstance(inv, list):
        if not inv:
            return [f"{rt}.inventari: cal almenys un recurs (tipus i quantitat): els tubs que tens"]
        disp = {}
        for j, r in enumerate(inv):
            rr = f"{rt}.inventari.{j}"
            if not isinstance(r, dict):
                e.append(f"{rr}: cal {{tipus, quantitat, cd}}")
                continue
            nom = str(r.get("nom") or _lletra(j))
            if nom in disp:
                e.append(f"{rr}.nom: «{nom}» ja és el d'un altre recurs")
            if not isinstance(r.get("tipus"), str) or not r.get("tipus"):
                e.append(f"{rr}.tipus: quin tub és")
            if not _enter(r.get("quantitat")):
                e.append(f"{rr}.quantitat: un enter ≥ 1")
            if r.get("cd") is not None:
                e += _errors_cd(r["cd"], f"{rr}.cd")
                ll = r["cd"].get("lligam") if isinstance(r["cd"], dict) else None
                if ll not in (None, "global", "tub"):
                    e.append(f"{rr}.cd.lligam: global (tots els tubs del recurs igual) o tub (cada tub el seu)")
            disp[nom] = r.get("quantitat") if _enter(r.get("quantitat")) else 0
        if e:
            return e
    else:
        return [f"{rt}.inventari: una llista de recursos [{{tipus, quantitat, cd}}]"]
    total = sum(disp.values())
    if font == "dat":
        e.append(f"{rt}: una tongada «dat» no admet inventari")
    if "tipus" in t:
        e.append(f"{rt}.tipus: amb inventari el tipus el dona l'inventari (treu `tipus`)")
    for i, q in enumerate(items):
        rq = f"{rt}.posicions.{nomf}.{i}"
        if "tipus" in q:
            e.append(f"{rq}.tipus: amb inventari el tipus el dona l'inventari (treu `tipus`)")
        tp = q.get("tipus_permesos")
        if tp is not None:
            if not (isinstance(tp, list) and tp and all(isinstance(x, str) for x in tp)):
                e.append(f"{rq}.tipus_permesos: una llista de recursos de l'inventari")
            else:
                fora = [x for x in tp if x not in disp]
                if fora:
                    e.append(f"{rq}.tipus_permesos: {', '.join(fora)} no és a l'inventari ({', '.join(disp)})")
        fx = q.get("fixats")
        if fx is not None:
            if font != "anells":
                e.append(f"{rq}.fixats: només als anells (en un punt, `tipus_permesos`)")
            elif not (isinstance(fx, dict) and all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in fx.values())):
                e.append(f"{rq}.fixats: {{recurs: quantitat}}")
            else:
                fora = [x for x in fx if x not in disp]
                if fora:
                    e.append(f"{rq}.fixats: {', '.join(fora)} no és a l'inventari ({', '.join(disp)})")
    if font == "punts" and len(items) != total:
        e.append(f"{rt}.posicions.punts: {len(items)} punts i l'inventari té {total} tubs (n'hi ha d'haver tants com tubs)")
    if font == "malla" and pos.get("k", 1) != total:
        e.append(f"{rt}.posicions.k: ha de ser el total de l'inventari ({total}); la UI el posa sola")
    nt = pos.get("n_total")
    if font == "anells" and nt is not None and nt != total:
        e.append(f"{rt}.posicions.n_total: {nt} no és el total de l'inventari ({total}); l'inventari fa de n_total")
    return e


def _malla_peces():
    """El mòdul `neudet.disseny.malla_peces` (MB10A-C1) de NEUDET_ROOT, o `None` si aquest neudet encara no té C1."""
    if not _neudet_path_existeix(MALLA_PECES_PY):
        return None
    DES._neudet()
    import importlib
    return importlib.import_module("neudet.disseny.malla_peces")


def _neudet_path_existeix(fitxer: str, dir_=_DIS) -> bool:
    return DES.neudet_root().joinpath(*dir_, fitxer).exists()


def _schema_c1() -> Optional[Dict[str, Any]]:
    """MB10A-C1: el que el formulari sap de la malla de peces, TOT llegit de neudet (claus, nombre de llesques, materials, patrons) amb la
    línia on neudet ho diu. `None` si el neudet de NEUDET_ROOT encara no té C1 (llavors el formulari no n'ofereix l'edició)."""
    M = _malla_peces()
    if M is None:
        return None
    _linia(MALLA_PECES_PY, C1_NZ_LINIA, "NZ_C1 = ")
    _linia(MALLA_PECES_PY, C1_CLAUS_LINIA, "CLAUS_C1 = ")
    _linia(MALLA_PECES_PY, C1_CLAUS_BASE_LINIA, "CLAUS_BASE = ")
    _linia(MALLA_PECES_PY, C1_VALIDA_LINIA, "def violacions_c1_yaml")
    _linia(GENERADORS_PY, C1_CTX_LINIA, "demana `domini.c1`")
    _linia(GENERADORS_PY, C1_TIPUS_LINIA, "un sol `tipus` a la tongada")
    _linia(GENERADORS_PY, C1_EIX_LINIA, "només eix z")
    _linia(FITXA_PY, C1_FITXA_LINIA, 'font == "c1"')
    return {"fitxer": MALLA_PECES_PY, "nz": M.NZ_C1, "claus": list(M.CLAUS_C1), "claus_base": list(M.CLAUS_BASE),
            "materials": [M.PE, M.AIR], "orbites_tipus": ["g", "x", "y"], "orbites_rot": [0, 90],
            "patrons": ["".join(str(v) for v in M.llesques_de_patro(p)) for p in M.PATRONS_C1],
            "linies": {"nz": C1_NZ_LINIA, "claus": C1_CLAUS_LINIA, "claus_base": C1_CLAUS_BASE_LINIA, "valida": C1_VALIDA_LINIA,
                       "ctx": f"{GENERADORS_PY}:{C1_CTX_LINIA}", "fitxa": f"{FITXA_PY}:{C1_FITXA_LINIA}"},
            "ajuda": "C1: 16 patrons z-simètrics (centre + 3 parelles; 1 = peça PE, 0 = buit/aire) per òrbita D2; el mateix patró a tots els tPE "
                     "de l'òrbita. Les posicions (x, y) i els tubs són els de la base (un finalista de B); no hi ha límits radials."}


def _peces_mod():
    """El mòdul `neudet.disseny.peces` (DOMINI-PECES, contracte v1.35 §31) de NEUDET_ROOT, o `None` si aquest neudet no el té."""
    if not _neudet_path_existeix(PECES_PY):
        return None
    DES._neudet()
    import importlib
    return importlib.import_module("neudet.disseny.peces")


#: Ajuda curta de cada camp de `domini.peces` (encàrrec DOMINI-PECES §6): és el text del formulari, no una dada de neudet
PECES_AJUDA = {
    "simetria": "cap = llista lliure (cada fila és una peça); x, y o xy = dones el semiplà/quadrant i neudet en fa les còpies",
    "simetria_z": "true: els patrons són palíndroms (4 xifres: centre + 3); false: 7 xifres lliures al llarg de l'eix de la peça",
    "patrons_per_defecte": "tots, o una llista de codis (entre cometes) per a les posicions sense `patrons`; 1 = PE, 0 = buit",
    "llarg_cm": "llargada de la peça al llarg del seu eix (7 llesques)",
    "x": "x, y: centre del tPE (cm, des del centre de la caixa)",
    "y": "x, y: centre del tPE (cm, des del centre de la caixa)",
    "z": "centre de la peça al llarg de z (cm); en mode lliure pot ser qualsevol",
    "var": "var_x|var_y|var_z: desplaçament de cerca sobre la base (cm): un nombre n = ±n, o un rang asimètric {de, a} (de ≤ a; p. ex. -3..0); 0 o absent = fix",
    "eix": "eix llarg de la peça: x | y | z (un vector [a,b,c] és fase 2: neudet ho diu en expandir)",
    "gir": "gir al voltant del seu eix (graus): 0 | 90 | llista [0, 90] (cerca) | {de, a}",
    "patrons": "patrons d'aquesta posició (tots o llista de codis); si no, `patrons_per_defecte`",
    "espai_parella_cm": "només si és parella de tubs: espai entre els fons (cm); nombre, llista o {de, a}; 0 = es toquen",
}


def _schema_peces() -> Optional[Dict[str, Any]]:
    """DOMINI-PECES: el que el formulari sap de `domini.peces`, TOT llegit de neudet (claus, simetries, tipus de peça, patrons) amb la línia on
    neudet ho diu. `None` si el neudet de NEUDET_ROOT encara no té DOMINI-PECES (llavors el formulari no n'ofereix l'edició)."""
    P = _peces_mod()
    if P is None:
        return None
    _linia(PECES_PY, PECES_CLAUS_LINIA, "CLAUS_PECES = ")
    _linia(PECES_PY, PECES_VALIDA_LINIA, "def violacions_peces_yaml")
    _linia(GENERADORS_PY, PECES_CTX_LINIA, "demana `domini.peces`")
    _linia(FITXA_PY, PECES_FITXA_LINIA, 'font == "peces"')
    return {"fitxer": PECES_PY, "claus": list(P.CLAUS_PECES), "claus_opc": list(P.CLAUS_PECES_OPC),
            "claus_posicio": list(P.CLAUS_POSICIO), "claus_posicio_opc": list(P.CLAUS_POSICIO_OPC),
            "simetries": list(P.SIMETRIES), "tipus_peca": list(P.TIPUS_PECA), "npat": P.NPAT,
            "patrons_tots": {"7": list(P.patrons_tots(False)), "4": list(P.patrons_tots(True))},
            "limit_tubs_avis": P.LIMIT_TUBS_AVIS, "inventari_tipus": P.INVENTARI_TIPUS,
            "linies": {"claus": PECES_CLAUS_LINIA, "valida": PECES_VALIDA_LINIA,
                       "ctx": f"{GENERADORS_PY}:{PECES_CTX_LINIA}", "fitxa": f"{FITXA_PY}:{PECES_FITXA_LINIA}"},
            "ajuda": PECES_AJUDA}


def _errors_domini_peces(dom: Dict[str, Any]) -> List[str]:
    """DOMINI-PECES: `domini.peces` el jutja NEUDET (`peces.violacions_peces_yaml`, la mateixa funció que `fitxa.falten`); es mostren tal com
    les diu neudet. La comprovació contra `domini.tpe.variants` (parelles) la fa `comprova` de neudet, no el formulari."""
    pe = dom.get("peces")
    if pe is None:
        return []
    P = _peces_mod()
    if P is None:
        return [f"domini.peces: aquest neudet no té DOMINI-PECES ({PECES_PY}); cal un neudet amb el contracte v1.35 §31 (d9b34187 o posterior)"]
    e = list(P.violacions_peces_yaml(pe))
    if dom.get("tpe") is None or dom.get("col_locacio") is None:
        e.append(f"domini.peces: demana `domini.tpe` i `domini.col_locacio` (les peces tPE, les barres i els tubs són els de B; "
                 f"{CAMPANYA_PY}: `_peces_del_yaml`)")
    bl = dom.get("bloc") if isinstance(dom.get("bloc"), dict) else {}
    if bl.get("densitat_gcm3") is None:
        e.append("domini.peces: demana `domini.bloc.densitat_gcm3` (les peces en porten una ρ: cap valor implícit)")
    if dom.get("c1") is not None:
        e.append("domini.peces i domini.c1 alhora: les posicions són a un sol lloc (`domini.peces`; «òrbita» ara és «posició»)")
    return e


def _errors_peces_tongada(t: Dict[str, Any], rt: str, dom: Optional[Dict[str, Any]]) -> List[str]:
    """DOMINI-PECES: la tongada `font: peces` (les posicions les DECLARA `domini.peces`). Cada regla és la d'un ⛔ de neudet i en porta la línia."""
    e: List[str] = []
    dom = dom if isinstance(dom, dict) else {}
    if dom.get("peces") is None:
        e.append(f"{rt}.posicions.font: `peces` demana `domini.peces` al formulari: simetria, posicions, patrons… ({GENERADORS_PY}:{PECES_CTX_LINIA}, "
                 f"{FITXA_PY}:{PECES_FITXA_LINIA})")
    if t.get("tipus") is None:
        e.append(f"{rt}.tipus: el de les variants de `domini.tpe` ({FITXA_PY}:{PECES_FITXA_LINIA})")
    elif len(_llista_attr(t["tipus"]) or [None]) != 1:
        e.append(f"{rt}.tipus: un sol tipus a la tongada ({PECES_PY}: `entorn_de`)")
    if t.get("inventari") is not None:
        e.append(f"{rt}: una tongada «peces» no admet inventari (les posicions són `domini.peces.posicions`)")
    return e


def _errors_domini_c1(dom: Dict[str, Any]) -> List[str]:
    """MB10A-C1: `domini.c1` el jutja NEUDET (`malla_peces.violacions_c1_yaml`, la mateixa funció que `fitxa.falten`): claus desconegudes,
    `nz` ≠ 7, materials ≠ PE|Air, òrbites mal formades, variant fora de `domini.tpe.variants`… Es mostren tal com les diu neudet."""
    c1 = dom.get("c1")
    if c1 is None:
        return []
    M = _malla_peces()
    if M is None:
        return [f"domini.c1: aquest neudet no té la malla de peces C1 ({MALLA_PECES_PY}); cal un neudet amb MB10A-C1 (55be2999 o posterior)"]
    e = list(M.violacions_c1_yaml(c1, dom.get("tpe")))
    if dom.get("tpe") is None or dom.get("col_locacio") is None:
        e.append(f"domini.c1: demana `domini.tpe` i `domini.col_locacio` (les peces tPE, les barres i els tubs són els de B; "
                 f"{CAMPANYA_PY}: `_c1_del_yaml`)")
    bl = dom.get("bloc") if isinstance(dom.get("bloc"), dict) else {}
    if bl.get("densitat_gcm3") is None:
        e.append("domini.c1: demana `domini.bloc.densitat_gcm3` (les peces de la malla en porten una ρ: cap valor implícit)")
    return e


def _errors_c1_tongada(t: Dict[str, Any], rt: str, dom: Optional[Dict[str, Any]]) -> List[str]:
    """MB10A-C1: la tongada `font: c1` (les posicions (x, y) les DECLARA `domini.c1.bases`). Cada regla és la d'un ⛔ de neudet i en porta la línia."""
    e: List[str] = []
    dom = dom if isinstance(dom, dict) else {}
    if dom.get("c1") is None:
        e.append(f"{rt}.posicions.font: `c1` demana `domini.c1` al formulari: font, nz, dz_cm, materials i bases ({GENERADORS_PY}:{C1_CTX_LINIA}, "
                 f"{FITXA_PY}:{C1_FITXA_LINIA})")
    if t.get("tipus") is None:
        e.append(f"{rt}.tipus: el de les variants de `domini.tpe` que porten les bases ({FITXA_PY}:{C1_FITXA_LINIA})")
    elif len(_llista_attr(t["tipus"]) or [None]) != 1:
        e.append(f"{rt}.tipus: un sol tipus a la tongada ({GENERADORS_PY}:{C1_TIPUS_LINIA})")
    eix = t.get("eix")
    if eix is not None and (_llista_attr(eix) or ["?"]) != ["z"]:
        e.append(f"{rt}.eix: només z (les columnes de peces van al llarg del bloc; {GENERADORS_PY}:{C1_EIX_LINIA})")
    if t.get("inventari") is not None:
        e.append(f"{rt}: una tongada «c1» no admet inventari (les posicions són `domini.c1.bases`)")
    return e


def _errors_tpe_lliure(t: Dict[str, Any], rt: str, dom: Optional[Dict[str, Any]]) -> List[str]:
    """MB10A-B: la tongada `font: tpe_lliure` (les posicions les posa `domini.col_locacio`; neudet jutja tpe i col_locacio, aquí només
    el que la tongada n'exigeix). Cada regla és la d'un ⛔ de neudet i en porta la línia."""
    e: List[str] = []
    dom = dom if isinstance(dom, dict) else {}
    if dom.get("tpe") is None or dom.get("col_locacio") is None:
        e.append(f"{rt}.posicions.font: `tpe_lliure` demana `domini.tpe` i `domini.col_locacio` al yaml ({GENERADORS_PY}:{TPE_CTX_LINIA})")
    sel = t.get("seleccio")
    if not (isinstance(sel, dict) and sel.get("mostres") is not None):
        e.append(f"{rt}.seleccio: `tpe_lliure` té posicions contínues i no s'enumera: cal {{mostres: N}} ({GENERADORS_PY}:{TPE_MOSTRES_LINIA}, "
                 f"{FITXA_PY}:{TPE_FITXA_LINIA})")
    else:
        mostreig = (dom.get("col_locacio") or {}).get("mostreig") if isinstance(dom.get("col_locacio"), dict) else None
        ll = mostreig.get("llavor") if isinstance(mostreig, dict) else None
        if "llavor" in sel and isinstance(ll, int) and sel["llavor"] != ll:
            e.append(f"{rt}.seleccio.llavor: {sel['llavor']} ≠ domini.col_locacio.mostreig.llavor {ll} (la llavor és una de sola; "
                     f"{GENERADORS_PY}:{TPE_LLAVOR_LINIA})")
    if t.get("tipus") is None:
        e.append(f"{rt}.tipus: el de les variants de `domini.tpe` ({FITXA_PY}:{TPE_FITXA_LINIA})")
    elif (_llista_attr(t["tipus"]) or [None]) and len(_llista_attr(t["tipus"]) or [None]) != 1:
        e.append(f"{rt}.tipus: un sol tipus a la tongada ({GENERADORS_PY}:{TPE_TIPUS_LINIA})")
    eix = t.get("eix")
    if eix is not None and (_llista_attr(eix) or ["?"]) != ["z"]:
        e.append(f"{rt}.eix: només z (la parella és coaxial; {GENERADORS_PY}:{TPE_EIX_LINIA})")
    if t.get("inventari") is not None:
        e.append(f"{rt}: una tongada «tpe_lliure» no admet inventari")
    return e


def _errors_tongades(ts: Any, ruta: str, dom: Optional[Dict[str, Any]] = None) -> List[str]:
    if not isinstance(ts, list) or not ts:
        return [f"{ruta}: una llista no buida de tongades"]
    e: List[str] = []
    noms: List[str] = []
    for i, t in enumerate(ts):
        rt = f"{ruta}.{i}"
        if not isinstance(t, dict):
            e.append(f"{rt}: cal un diccionari amb nom i posicions")
            continue
        nom = t.get("nom")
        if not isinstance(nom, str) or not nom.strip():
            e.append(f"{rt}.nom: cal un nom (únic dins de l'etapa)")
        elif nom in noms:
            e.append(f"{rt}.nom: «{nom}» ja és el d'una altra tongada de l'etapa")
        else:
            noms.append(nom)
        pos = t.get("posicions")
        inv_t = t.get("inventari")
        tot_inv = (sum(r.get("quantitat") or 0 for r in inv_t if isinstance(r, dict) and _enter(r.get("quantitat")))
                   if isinstance(inv_t, list) else sum(v for v in inv_t.values() if _enter(v)) if isinstance(inv_t, dict) else None)
        e += _errors_font(pos, f"{rt}.posicions", inventari=inv_t is not None, total=tot_inv or None,
                      amb_peca=_te_peca(t) or any(_te_peca({"tipus": r.get("tipus")}) for r in (inv_t if isinstance(inv_t, list) else []) if isinstance(r, dict)))
        if isinstance(pos, dict) and pos.get("font") == "tpe_lliure":
            e += _errors_tpe_lliure(t, rt, dom)
        if isinstance(pos, dict) and pos.get("font") == "c1":
            e += _errors_c1_tongada(t, rt, dom)
        if isinstance(pos, dict) and pos.get("font") == "peces":
            e += _errors_peces_tongada(t, rt, dom)
        if isinstance(pos, dict) and pos.get("font") == "dat" and any(k in t for k in ("tipus", "cd", "eix")):
            e.append(f"{rt}: una tongada «dat» és un candidat fix: no porta tipus, cd ni eix")
        e += _errors_atributs(t, rt)
        e += _errors_peca_tub(t, rt)
        e += _errors_inventari(t, rt)
        sel = t.get("seleccio", "exhaustiu")
        if sel != "exhaustiu":
            if not isinstance(sel, dict) or not _enter(sel.get("mostres", 0)):
                e.append(f"{rt}.seleccio: «exhaustiu» o {{mostres: N (enter ≥ 1), llavor: s}}")
            elif "llavor" in sel and not isinstance(sel["llavor"], int):
                e.append(f"{rt}.seleccio.llavor: un enter")
        mc = t.get("max_candidats")
        if mc is not None and not _enter(mc, 0):
            e.append(f"{rt}.max_candidats: un enter ≥ 0 (0 = sense límit)")
    return e


def _metriques_valides() -> List[str]:
    return list(METRIQUES_LINIA)


def _errors_objectius(f: Dict[str, Any]) -> List[str]:
    """Llistes tancades d'objectius (objectius.py): mètriques, energies, pesos, Pareto, k·σ."""
    ob = f.get("objectius")
    if ob is None:
        return []
    if not isinstance(ob, dict):
        return ["objectius: cal un diccionari"]
    e: List[str] = []
    noms = set(_metriques_valides())
    dom = f.get("domini") if isinstance(f.get("domini"), dict) else {}
    graella = dom.get("energies_MeV") if isinstance(dom.get("energies_MeV"), list) else []
    if "finalitat" in ob or any(k in ob for k in CLAUS_NOVES):
        return _errors_objectius_nou(ob, graella)
    m = ob.get("metriques")
    if m is not None:
        if not isinstance(m, list) or not m:
            e.append("objectius.metriques: una llista (no buida) de mètriques de neudet")
        else:
            for x in m:
                if x not in noms:
                    e.append(f"objectius.metriques: «{x}» no és una mètrica de neudet "
                             f"(n'hi ha: {', '.join(sorted(noms))}; les llegeix {OBJECTIUS_PY})")
    en = ob.get("energies_MeV", "totes")
    if en != "totes":
        if not isinstance(en, list) or not en:
            e.append(f"objectius.energies_MeV: «totes» o una llista de energies de domini.energies_MeV "
                     f"(objectius.py:{ENERGIES_LINIA})")
        else:
            for x in en:
                if not (_num(x) and any(abs(x - g) < 1e-9 for g in graella)):
                    e.append(f"objectius.energies_MeV: {x!r} no és a domini.energies_MeV "
                             f"(objectius.py:{GRAELLA_LINIA}: ha d'estar dins de la graella)")
    pw = ob.get("pesos", "uniforme")
    if not (isinstance(pw, str) and pw in PESOS_LINIA):
        e.append(f"objectius.pesos: cal {' o '.join(PESOS_LINIA)} (objectius.py:{PESOS_DEFECTE_LINIA}-"
                 f"{PESOS_LINIA['letargia']})")
    k = ob.get("pareto_k_sigma")
    if k is not None and not (_num(k) and k >= 0):
        e.append(f"objectius.pareto_k_sigma: un número ≥ 0 (objectius.py:{K_SIGMA_LINIA})")
    pa = ob.get("pareto")
    if pa is not None:
        if not (isinstance(pa, list) and len(pa) >= 1):
            e.append(f"objectius.pareto: una llista de parells [mètrica, max|min], almenys un (neudet n'usa el primer i l'últim: "
                     f"{CAMPANYA_PY}:{PARETO_ARRELS_LINIA}; un de sol val: és l'eix X i l'Y alhora)")
        else:
            base = set(m) if isinstance(m, list) else set(DEFECTE_NOMS)
            for i, p in enumerate(pa):
                if not (isinstance(p, list) and len(p) == 2):
                    e.append(f"objectius.pareto[{i}]: cal [mètrica, max|min]")
                    continue
                nom, sentit = p
                if nom not in noms:
                    e.append(f"objectius.pareto[{i}]: «{nom}» no és una mètrica de neudet")
                elif nom not in base and nom not in AUTO_NOMS:
                    e.append(f"objectius.pareto[{i}]: «{nom}» no és a objectius.metriques: neudet no la "
                             f"calcularia (objectius.py:{AUTO_LINIA})")
                if sentit not in SENTITS:
                    e.append(f"objectius.pareto[{i}]: el sentit ha de ser max o min (objectius.py:{SENTITS_LINIA})")
    return e


def _nom_obj(x: Any, alies: Dict[str, str]) -> Any:
    return alies.get(x, x) if isinstance(x, str) else x


def _errors_paper(noms: List[Any], graella: List[Any]) -> List[str]:
    """MB01-PARELLES P4 (neudet, `objectius._punts_paper`): les mètriques del paper (`ob.PAPER`: `eps_av_10`, `eps_av_5`, `F_5`,
    `F_8`, `F_10` i `eps5_eps1`) es calculen
    sobre els 24 punts de `GRAELLA_PAPER_MEV` ≤ E_max; si al domini en falta un (o hi és repetit), neudet fa ⛔. Es diu abans,
    en paraules. Els punts i les E_max són de neudet (`_mods_neudet`), no una còpia."""
    ob = _mods_neudet()[0]
    paper = [n for n in dict.fromkeys(noms) if isinstance(n, str) and n in ob.PAPER]
    e: List[str] = []
    for n in paper:
        emax = ob.PAPER[n][1]
        for g in ob.GRAELLA_PAPER_MEV:
            if g > emax + 1e-12:
                continue
            k = sum(1 for x in graella if _num(x) and abs(x - g) <= 1e-9 * max(g, 1e-12))
            if k == 0:
                e.append(f"objectius: «{n}» és sobre els punts de la graella del paper ≤ {emax:g} MeV i a domini.energies_MeV falta "
                         f"{g:g} MeV (objectius.py:{PUNTS_PAPER_LINIA}); poseu-hi la graella del paper (24 energies)")
                break
            if k > 1:
                e.append(f"objectius: «{n}»: {g:g} MeV és repetida a domini.energies_MeV ({k} vegades; objectius.py:{PUNTS_PAPER_LINIA})")
                break
    return e


def _noms_demanats(ob: Dict[str, Any], alies: Dict[str, str]) -> List[Any]:
    """Els noms de mètrica que `normalitza` de neudet posaria a l'objectiu: els que decideixen, les informatives **demanades** (les
    automàtiques no inclouen `MAI_AUTO`), la preferència i les restriccions."""
    noms: List[Any] = []
    for x in ob.get("objectius") or []:
        noms.append(_nom_obj(x[0] if isinstance(x, list) and x else x, alies))
    inf = ob.get("informatives", "auto")
    if isinstance(inf, list):
        noms += [_nom_obj(x, alies) for x in inf]
    pref = ob.get("preferencia")
    if isinstance(pref, dict):
        noms += [_nom_obj(pref.get(k), alies) for k in ("maxim", "sobre")]
    for r in ob.get("restriccions") or []:
        if isinstance(r, list) and r:
            noms.append(_nom_obj(r[0], alies))
    return noms


def _errors_objectius_nou(ob: Dict[str, Any], graella: List[Any]) -> List[str]:
    """OBJ (contracte §14): la FORMA del bloc del cicle nou (finalitat → objectius → informatives → preferència →
    restriccions → pesos), amb les llistes llegides de la taula de neudet (`_taula_objectius()`, sense còpia:
    FORM-COPIA-UI). Què vol dir i si es pot calcular (un sol canal, grups sense energia…) ho diu neudet
    (`comprova.json.objectius.avisos`)."""
    e: List[str] = []
    taula = _taula_objectius()
    finalitats = {k: tuple(v["metriques"]) for k, v in taula["finalitats"].items()}
    alies, operadors = taula["alies"], tuple(taula["operadors"])
    fin = ob.get("finalitat")
    if fin not in finalitats:
        return [f"objectius.finalitat: cal {' o '.join(finalitats)} (objectius.py:{FINALITATS_LINIA})"]
    perm = finalitats[fin]
    vells = [k for k in CLAUS_VELLES if k in ob]
    if vells:
        e.append(f"objectius: amb finalitat, {', '.join(vells)} ja no es fan servir (els que decideixen són "
                 f"`objectius`, les que s'informen `informatives` i la tria `preferencia`)")
    of = lambda x, on: (None if _nom_obj(x, alies) in perm else
                        f"objectius.{on}: «{x}» no és de la finalitat {fin} (n'hi ha: {', '.join(perm)})")
    objs = ob.get("objectius")
    if objs is not None:
        if not (isinstance(objs, list) and 1 <= len(objs) <= 3):
            e.append("objectius.objectius: d'1 a 3 objectius, cadascun [mètrica, max|min]")
        else:
            vist = []
            for i, x in enumerate(objs):
                if isinstance(x, str):
                    nom, sentit = x, None
                elif isinstance(x, list) and len(x) == 2:
                    nom, sentit = x
                else:
                    e.append(f"objectius.objectius.{i}: cal [mètrica, max|min]")
                    continue
                if of(nom, f"objectius.{i}"):
                    e.append(of(nom, f"objectius.{i}"))
                if sentit is not None and sentit not in SENTITS:
                    e.append(f"objectius.objectius.{i}: el sentit ha de ser max o min")
                if _nom_obj(nom, alies) in vist:
                    e.append(f"objectius.objectius.{i}: «{nom}» hi és dues vegades")
                vist.append(_nom_obj(nom, alies))
    inf = ob.get("informatives", "auto")
    if inf != "auto":
        if not isinstance(inf, list):
            e.append("objectius.informatives: «auto» o una llista de mètriques de la finalitat")
        else:
            e += [x for x in (of(n, f"informatives.{i}") for i, n in enumerate(inf)) if x]
    pref = ob.get("preferencia")
    if pref is not None:
        if not isinstance(pref, dict) or set(pref) - {"maxim", "sobre", "c"}:
            e.append("objectius.preferencia: {maxim, sobre, c: [números]}")
        else:
            for k in ("maxim", "sobre"):
                if pref.get(k) is not None and of(pref[k], f"preferencia.{k}"):
                    e.append(of(pref[k], f"preferencia.{k}"))
            c = pref.get("c")
            if c is not None and not (isinstance(c, list) and all(_num(x) for x in c)):
                e.append("objectius.preferencia.c: una llista de números (p. ex. 0.1, 0.2)")
    rs = ob.get("restriccions")
    if rs is not None:
        if not isinstance(rs, list):
            e.append("objectius.restriccions: una llista de [mètrica, operador, valor]")
        else:
            for i, r in enumerate(rs):
                if not (isinstance(r, list) and len(r) == 3):
                    e.append(f"objectius.restriccions.{i}: cal [mètrica, {' | '.join(operadors)}, valor]")
                    continue
                if of(r[0], f"restriccions.{i}.0"):
                    e.append(of(r[0], f"restriccions.{i}.0"))
                if r[1] not in operadors:
                    e.append(f"objectius.restriccions.{i}.1: l'operador és {' | '.join(operadors)}")
                if not _num(r[2]):
                    e.append(f"objectius.restriccions.{i}.2: el valor ha de ser un número")
    pw = ob.get("pesos", "letargia")
    if not (pw in PESOS_NOUS or (isinstance(pw, dict) and set(pw) == {"espectre"})):
        e.append("objectius.pesos: letargia, uniforme o {espectre: <fitxer>}")
    elif isinstance(pw, dict) and not (isinstance(pw["espectre"], str) and pw["espectre"].strip()):
        e.append("objectius.pesos.espectre: el camí del fitxer de l'espectre (relatiu a la campanya)")
    en = ob.get("energies_MeV", "totes")
    if en != "totes" and not (isinstance(en, list) and en and all(_num(x) and any(abs(x - g) < 1e-9 for g in graella) for x in en)):
        e.append(f"objectius.energies_MeV: «totes» o energies de domini.energies_MeV (objectius.py:{GRAELLA_LINIA})")
    k = ob.get("pareto_k_sigma")
    if k is not None and not (_num(k) and k >= 0):
        e.append(f"objectius.pareto_k_sigma: un número ≥ 0 (objectius.py:{K_SIGMA_LINIA})")
    g = ob.get("grups_MeV")
    if g is not None and not (isinstance(g, list) and all(isinstance(x, list) and len(x) == 2 and all(_num(y) for y in x)
                                                            and x[0] < x[1] for x in g)):
        e.append("objectius.grups_MeV: una llista de [E_min, E_max] (MeV), amb E_min < E_max")
    for kk in ("comptes_ref", "N_font", "sE_obj", "delta_q"):
        if ob.get(kk) is not None and not (_num(ob[kk]) and ob[kk] > 0):
            e.append(f"objectius.{kk}: un número > 0")
    en_ob = en if isinstance(en, list) else graella                  # neudet: `energies[idx]` = les energies triades de l'objectiu
    e += _errors_paper(_noms_demanats(ob, alies), en_ob)
    return e


def _errors_avaluacio(f: Dict[str, Any]) -> List[str]:
    av = f.get("avaluacio")
    if av is None:
        return []
    if not isinstance(av, dict):
        return ["avaluacio: cal un diccionari"]
    e: List[str] = []
    if "xarxa" in av and av["xarxa"] not in XARXES_LINIA:
        e.append(f"avaluacio.xarxa: cal {' o '.join(XARXES_LINIA)} (avaluador.py:{XARXES_LINIA['A']})")
    if "mode" in av and av["mode"] not in MODES_LINIA:
        e.append(f"avaluacio.mode: cal {' o '.join(MODES_LINIA)} (avaluador.py:{MODES_LINIA['lots']})")
    for clau, c in AVALUACIO_CAMPS.items():
        if clau in av and not _enter(av[clau], c["minim"]):
            e.append(f"avaluacio.{clau}: un enter ≥ {c['minim']} (campanya.py:{c['linia']})")
    if "geom_vect" in av and not isinstance(av["geom_vect"], bool):
        e.append(f"avaluacio.geom_vect: sí o no (campanya.py:{GEOM_VECT_LINIA})")
    if "motors" in av:                                             # MOTORS-UI (§26): la llista tancada del contracte
        ms = av["motors"]
        if not (isinstance(ms, list) and ms and all(isinstance(x, str) for x in ms)):
            e.append(f"avaluacio.motors: una llista de noms de motor ({' · '.join(MOTORS_CONTRACTE)}) — {MOTORS_FONT_CONTRACTE}")
        else:
            fora = [x for x in ms if x not in MOTORS_CONTRACTE]
            if fora:
                e.append(f"avaluacio.motors: {' '.join(fora)} no són a la llista del contracte ({' · '.join(MOTORS_CONTRACTE)}) — {MOTORS_FONT_CONTRACTE}")
    # XARXA-PER-ENERGIA (coordinador 2026-11-28): quan la xarxa per energia existeix, els ckpts/el mode elàstic globals
    # són incoherents (cada braç declara els seus); la exclusió es diu a continuació, amb un sol missatge.
    si_xarxa = "xarxa_per_energia" in av
    if "ckpts" in av and not si_xarxa:                           # DIAG-UI (§18): un ckpt per material, de la llista de neudet
        ck = av["ckpts"]
        if not (isinstance(ck, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in ck.items())):
            e.append("avaluacio.ckpts: un diccionari {material: nom_de_ckpt} (campanya.py)")
        elif ck:
            if (f.get("domini") or {}).get("diagnostic") is not True:
                e.append("avaluacio.ckpts: només amb domini.diagnostic: true (contracte §18: els ckpts no BASELINE són de diagnòstic)")
            disp = ckpts_disponibles()
            for m, v in ck.items():
                if disp is not None and v not in (disp.get(m) or []):
                    e.append(f"avaluacio.ckpts.{m} = {v}: neudet no el troba (n'hi ha: {', '.join(disp.get(m) or []) or 'cap'})")
    # E12-CERT (2026-11-27): el mode elàstic només off | table; taules només amb table; table obliga a les taules
    modes = _elastic_kin_modes()
    si_global = not si_xarxa
    if "elastic_kin_mode" in av and si_global:
        mk = av["elastic_kin_mode"]
        if mk is not None and (modes is None or mk not in modes):
            e.append(f"avaluacio.elastic_kin_mode: cal {' o '.join(modes or ['off', 'table'])} (avaluador.py:{ELASTIC_KIN_MODES_LINIA})")
    if "elastic_cm_taules" in av and si_global:
        taules = av["elastic_cm_taules"]
        if "elastic_kin_mode" not in av or av.get("elastic_kin_mode") is None:
            e.append("avaluacio.elastic_cm_taules sense avaluacio.elastic_kin_mode (cal el mode explícit)")
        elif av["elastic_kin_mode"] == "off":
            e.append("avaluacio.elastic_kin_mode: off amb elastic_cm_taules: les taules només amb `table`")
        elif av["elastic_kin_mode"] == "table":
            t = taules if isinstance(taules, dict) else {}
            faltants = [k for k in ("H", "C") if not (isinstance(t.get(k), str) and t[k].strip())]
            if faltants:
                e.append(f"avaluacio.elastic_kin_mode: table sense avaluacio.elastic_cm_taules {', '.join(faltants)} (csv, campanya.py:{ELASTIC_KIN_YAML_LINIA})")
    # XARXA-PER-ENERGIA (coordinador 2026-11-28): estructura i exclusivitat, com neudet (campanya.py:495)
    if "xarxa_per_energia" in av:
        x = av["xarxa_per_energia"]
        if not isinstance(x, dict) or set(x) != {"llindar_MeV", "baix", "alt"}:
            e.append(f"avaluacio.xarxa_per_energia: calen exactament {{llindar_MeV, baix, alt}} (campanya.py:{XARXA_PER_ENERGIA_LINIA})")
        else:
            glob = [k for k in ("ckpts", "elastic_kin_mode", "elastic_cm_taules") if k in av]
            if glob:
                e.append("avaluacio.xarxa_per_energia amb avaluacio.%s global: cada braç (baix/alt) declara els seus" % ", ".join(glob))
            try:
                ll = float(x["llindar_MeV"])
            except (TypeError, ValueError):
                e.append("avaluacio.xarxa_per_energia.llindar_MeV: cal un nombre (MeV)")
                ll = None
            else:
                if not ll > 0:
                    e.append(f"avaluacio.xarxa_per_energia.llindar_MeV = {x['llindar_MeV']!r}: cal > 0")
            md = modes or ["off", "table"]
            for b in ("baix", "alt"):
                v = x[b]
                if not isinstance(v, dict) or not set(v) <= {"ckpts", "elastic_kin_mode", "elastic_cm_taules"}:
                    e.append(f"avaluacio.xarxa_per_energia.{b}: només ckpts, elastic_kin_mode, elastic_cm_taules")
                    continue
                ck = v.get("ckpts")
                if not (isinstance(ck, dict) and ck and all(isinstance(k, str) and isinstance(w, str) for k, w in ck.items())):
                    e.append(f"avaluacio.xarxa_per_energia.{b}.ckpts: cal un diccionari {{material: nom_o_camí}} explícit")
                mk = v.get("elastic_kin_mode")
                if mk is None:
                    e.append(f"avaluacio.xarxa_per_energia.{b}.elastic_kin_mode: cal declarar-lo (off | table)")
                else:
                    if mk not in md:
                        e.append(f"avaluacio.xarxa_per_energia.{b}.elastic_kin_mode: cal {' o '.join(md)} (avaluador.py:{ELASTIC_KIN_MODES_LINIA})")
                    tb = v.get("elastic_cm_taules")
                    if mk == "off" and tb is not None:
                        e.append(f"avaluacio.xarxa_per_energia.{b}.elastic_kin_mode: off amb elastic_cm_taules: les taules només amb `table`")
                    elif mk == "table":
                        t = tb if isinstance(tb, dict) else {}
                        faltants = [k for k in ("H", "C") if not (isinstance(t.get(k), str) and t[k].strip())]
                        if faltants:
                            e.append(f"avaluacio.xarxa_per_energia.{b}.elastic_kin_mode: table sense elastic_cm_taules {', '.join(faltants)} (csv, campanya.py:{ELASTIC_KIN_YAML_LINIA})")
    return e


def _errors_cerca(f: Dict[str, Any]) -> List[str]:
    e: List[str] = []
    for nom, etapa in (f.get("etapes") or {}).items():
        if not isinstance(etapa, dict) or "cerca" not in etapa:
            continue
        ce = etapa["cerca"]
        ruta = f"etapes.{nom}.cerca"
        if not isinstance(ce, dict) or ce.get("tipus") not in CERQUES_LINIA:
            e.append(f"{ruta}.tipus: cal {' | '.join(CERQUES_LINIA)} (cerca.py:{CERQUES_LINIA['exhaustiva']}…)")
            continue
        for c in CERCA_CAMPS[ce["tipus"]]:
            clau = c["clau"]
            if clau not in ce:
                if c["obligatori"]:
                    e.append(f"{ruta}: falta «{clau}» (cerca {ce['tipus']}, cerca.py:{c['linia']})")
                continue
            v = ce[clau]
            if c["tipus"] == "enter":
                ok = _enter(v, c["minim"]) if c["minim"] is not None else (isinstance(v, int) and not isinstance(v, bool))
                cal = f"un enter ≥ {c['minim']}" if c["minim"] is not None else "un enter"
            else:
                ok = _num(v) and v > c["minim"] and v <= c["maxim"]
                cal = f"un número en ({c['minim']}, {c['maxim']}]"
            if not ok:
                e.append(f"{ruta}.{clau}: {cal} (cerca.py:{c['linia']})")
    return e


def _errors(f: Any) -> List[str]:
    if not isinstance(f, dict):
        return ["el formulari no és un diccionari"]
    e: List[str] = []
    if not isinstance(f.get("id"), str) or not _ID.match(f.get("id") or ""):
        e.append("id: cal un identificador amb lletres, xifres, «_» o «-» (p. ex. c05_prova)")
    if not isinstance(f.get("domini"), dict):
        e.append("falta el bloc domini")
    else:
        av = f.get("avaluacio")
        e += _errors_domini(f["domini"], tub_sol=isinstance(av, dict) and av.get("geometria") == "tub_sol",
                           n_tubs_cal=_n_tubs_cal(f.get("etapes")))
    et = f.get("etapes")
    if not isinstance(et, dict) or not et:
        e.append("etapes: cal almenys una etapa")
    else:
        for nom, etapa in et.items():
            if isinstance(etapa, dict) and "generador" in etapa and "tongades" in etapa:
                e.append(f"etapes.{nom}: porta `generador` i `tongades`; només una de les dues")
            if isinstance(etapa, dict) and "tongades" in etapa:
                e += _errors_tongades(etapa["tongades"], f"etapes.{nom}.tongades", f.get("domini"))
    if "draft" in f and not isinstance(f["draft"], bool):
        e.append("draft: sí o no (fitxa.py: decideix)")
    mm = (f.get("verificacio") or {}).get("mon_mig_cm") if isinstance(f.get("verificacio"), dict) else None
    if mm is not None and not _pos(mm):
        e.append("verificacio.mon_mig_cm: un número > 0 (cm) o buit (§17)")
    ver = f.get("verificacio") if isinstance(f.get("verificacio"), dict) else {}
    if "millors_F5" in ver and not _enter(ver["millors_F5"]):                     # neudet `millors_per_F`: «cal un enter > 0»
        e.append("verificacio.millors_F5: un enter ≥ 1 (els N millors per F(5) que van a Geant4) o buit")
    for k_, txt_ in (("quants", "quants: un enter ≥ 1 (candidats que van a Geant4; `limita(quants)`) o buit"),
                     ("n_per_energia", "n_per_energia: un enter ≥ 1 (primaris per energia a Geant4; verifica_g4 en fa `int(n)`) o buit")):
        if k_ in ver and not _enter(ver[k_]):
            e.append("verificacio." + txt_)
    if "control" in ver and not (isinstance(ver["control"], str) and ver["control"].strip()):
        e.append("verificacio.control: un hash o un nom de candidat (text) o buit")
    e += _errors_objectius(f)
    e += _errors_avaluacio(f)
    e += _errors_cerca(f)
    e += _errors_composicio(f)
    e += _errors_verif_energies(f)
    return e


class _Dumper(yaml.SafeDumper):
    """Les dates ISO que són text es escriuen sense cometes: neudet les llegirà com a data."""


def _repr_str(dumper, s: str):
    if _DATA_ISO.match(s):
        return dumper.represent_scalar("tag:yaml.org,2002:timestamp", s)
    return dumper.represent_scalar("tag:yaml.org,2002:str", s)


_Dumper.add_representer(str, _repr_str)

CAPSALERA = ("# Esborrany generat per simphy («Definició de campanya», C1). La validesa dels candidats\n"
             "# la dona neudet: Campanya(dir).candidats(etapa). Vegeu docs/site/contractes/simphy_ui.md §4.\n")


def _sense_pas_buit(x: Any) -> Any:
    """Un rang amb `pas` buit (el camp de la pàgina en blanc) és el pas per defecte de neudet (1,
    `generadors.valors`): la clau no s'escriu. Amb `pas: null` neudet peta (TypeError)."""
    if isinstance(x, dict):
        if {"de", "a"} <= set(x) and "pas" in x and x["pas"] is None:
            x = {k: v for k, v in x.items() if k != "pas"}
        return {k: _sense_pas_buit(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_sense_pas_buit(v) for v in x]
    return x


def _tipus_explicits(form: Dict[str, Any]) -> bool:
    """Cada tongada de cada etapa diu els seus tipus (a la tongada, a tots els seus punts/anells, o amb `inventari`; `dat` no en
    porta). Només llavors `domini.tipus_tub` sobra: neudet el deriva dels tipus de les tongades (SIMPLIFICA). Si alguna tongada
    deixa el tipus al domini (un yaml antic traduït), la clau es manté: treure-la canviaria el tipus per defecte i els hashes."""
    for e in (form.get("etapes") or {}).values():
        for t in (e.get("tongades") or []) if isinstance(e, dict) else []:
            pos = t.get("posicions") or {}
            if pos.get("font") == "dat" or "tipus" in t or "inventari" in t:
                continue
            its = pos.get("punts") if pos.get("font") == "punts" else pos.get("anells") if pos.get("font") == "anells" else None
            if not its or not all(isinstance(q, dict) and "tipus" in q for q in its):
                return False
    return True


def retira_pendents_orfes(data: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Treu de `pendents` els que senyalen una ruta que ja no és res al yaml, i els torna com a avís.

    Un `pendent` (neudet, `fitxa.violacions_pendents`) senyala un valor que JA HI ÉS i cal confirmar; si la ruta
    no és res, neudet refusa tota la campanya. Això passa quan el formulari mateix treu el camp: p. ex. en canviar
    les posicions de `punts` a `anells`, el pendent de `…posicions.punts` queda penjat i ja no es pot desar res.
    El pendent d'un valor que ja no existeix no té res a confirmar: es retira, però **mai en silenci** (es
    torna i la pantalla l'ensenya). La ruta es resol amb la funció de neudet (`fitxa._ruta`), no amb una còpia;
    sense neudet no es toca res (ja se'n queixarà). `domini.tipus_tub` es deixa a neudet: el formulari el
    treu perquè neudet el deriva."""
    pend = data.get("pendents") if isinstance(data, dict) else None
    fx = _fitxa()
    if not isinstance(pend, list) or fx is None or not hasattr(fx, "_ruta"):
        return data, []
    mantinguts, retirats = [], []
    for x in pend:
        r = x.get("ruta") if isinstance(x, dict) else None
        if r and not str(r).startswith("domini.tipus_tub") and fx._ruta(data, r) is None:
            retirats.append({"ruta": r, "descripcio": x.get("descripcio"),
                             "motiu": f"`{r}` ja no és al yaml (l'has canviat o tret): no hi ha res a confirmar"})
        else:
            mantinguts.append(x)
    if not retirats:
        return data, []
    data = dict(data)
    if mantinguts:
        data["pendents"] = mantinguts
    else:
        data.pop("pendents", None)
    return data, retirats




# ── desar amb mínim canvi: només es reescriuen les fulles canviades ──────────
# El dump complet reserialitza todo el fitxer (comentaris, cometes i reenvoltat):
# per això, si l'original es llegeix i es valida, es reescriuen només les línies
# de les fulles canviades (les altres línies es queden exactament igual). Què no
# es reconeix, o la validació final falla, fa recalar al dump complet. No hi ha
# cap risc: la validació final compara el text resultant amb el formulari.

_RESERVADAS = {"true", "false", "null", "yes", "no", "on", "off", "~"}
_PLAIN_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]*( [A-Za-z0-9][A-Za-z0-9_.\-]*)*$")
_FORA_OK = re.compile(r"^[A-Za-z0-9_\-]+$")


class _ScanBail(Exception):
    """El text no és escanejable: el desat recau al dump complet."""


def _indent_of(raw: str) -> int:
    if "\t" in raw:
        raise _ScanBail
    return len(raw) - len(raw.lstrip(" "))


def _flow_end(lines: List[str], i: int, end: int) -> int:
    depth = 0
    j = i
    while j < end:
        raw = lines[j]
        if "'" in raw or '"' in raw or "#" in raw:
            raise _ScanBail
        for c in raw:
            if c in "[{":
                depth += 1
            elif c in "]}":
                depth -= 1
        if depth == 0:
            return j
        j += 1
    raise _ScanBail


def _scan_quoted_leaf(lines: List[str], i: int, end: int, first: str) -> int:
    if first.rstrip().endswith("'"):
        return i
    j = i + 1
    while j < end:
        raw = lines[j]
        s = raw.strip()
        if "\t" in raw:
            raise _ScanBail
        if s.endswith("'"):
            return j
        j += 1
    raise _ScanBail


def _scan_plain_leaf(lines: List[str], i: int, end: int, key_ind: int) -> int:
    """Escanea la continuació d'un escalar pla que comença a la línia `i`."""
    j = i + 1
    while j < end:
        raw = lines[j]
        s = raw.strip()
        if not s:
            break
        if "\t" in raw:
            raise _ScanBail
        ind_j = _indent_of(raw)
        if ind_j <= key_ind:
            break
        if s.startswith("#"):
            raise _ScanBail
        if re.match(r"^[A-Za-z0-9_\-]+:", s):
            break
        if s.startswith("- ") or s == "-":
            break
        j += 1
    return j - 1


def _ser_valor(x: Any) -> str:
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, int):
        return str(x)
    if isinstance(x, float):
        return repr(x)
    if isinstance(x, str):
        if _DATA_ISO.match(x):
            return x
        s = x.replace("'", "''")
        if x.lower() in _RESERVADAS:
            return "'" + s + "'"
        try:
            float(x)
            return "'" + s + "'"
        except ValueError:
            pass
        if _PLAIN_OK.fullmatch(x):
            return x
        return "'" + s + "'"
    if isinstance(x, list):
        return "[" + ", ".join(_ser_valor(v) for v in x) + "]"
    if isinstance(x, dict):
        return "{" + ", ".join(f"{_ser_clau(k)}: {_ser_valor(v)}" for k, v in x.items()) + "}"
    raise _ScanBail


def _ser_clau(k: Any) -> str:
    if isinstance(k, str) and _FORA_OK.fullmatch(k):
        return k
    v = str(k)
    return "'" + v.replace("'", "''") + "'"


def _nav_ruta(data: Any, ruta: str) -> Any:
    cur = data
    for nom in ruta.split("."):
        m = re.match(r"^([A-Za-z0-9_\-]+)(?:\[(\d+)\])?$", nom)
        if not m:
            raise KeyError(ruta)
        cur = cur[m.group(1)]
        if m.group(2) is not None:
            cur = cur[int(m.group(2))]
    return cur


def _scan_map(lines: List[str], i: int, end: int, indent: int, path: str, fulles: List[dict]) -> Tuple[List[dict], int]:
    while i < end:
        raw = lines[i]
        s = raw.strip()
        if not s or s.startswith("#"):
            i += 1
            continue
        ind = _indent_of(raw)
        if ind < indent:
            return fulles, i
        if ind > indent:
            raise _ScanBail
        if not _IND_OK.match(s):
            raise _ScanBail
        m = re.match(r"^([A-Za-z0-9_\-]+):(.*)$", s)
        if not m:
            raise _ScanBail
        key = m.group(1)
        vals = m.group(2).strip()
        r = f"{path}.{key}" if path else key
        if vals == "":
            j = i + 1
            while j < end:
                sj = lines[j].strip()
                if not sj or sj.startswith("#"):
                    j += 1
                    continue
                break
            if j >= end:
                raise _ScanBail
            ind_j = _indent_of(lines[j])
            sj = lines[j].strip()
            if sj.startswith("- ") or sj == "-":
                fulles, i = _scan_seq(lines, j, end, ind_j, r, fulles)
            else:
                if ind_j <= indent:
                    raise _ScanBail
                fulles, i = _scan_map(lines, j, end, ind_j, r, fulles)
            continue
        if vals.startswith("[") or vals.startswith("{"):
            end_idx = _flow_end(lines, i, end)
            fulles.append({"ruta": r, "kind": "flow", "ini": i, "fi": end_idx,
                           "ind": ind, "key": key, "seq_ind": None, "seq_item": False})
            i = end_idx + 1
            continue
        if vals.startswith("'"):
            end_idx = _scan_quoted_leaf(lines, i, end, vals)
            fulles.append({"ruta": r, "kind": "quoted", "ini": i, "fi": end_idx,
                           "ind": ind, "key": key, "seq_ind": None, "seq_item": False})
            i = end_idx + 1
            continue
        end_idx = _scan_plain_leaf(lines, i, end, ind)
        fulles.append({"ruta": r, "kind": "plain", "ini": i, "fi": end_idx,
                       "ind": ind, "key": key, "seq_ind": None, "seq_item": False})
        i = end_idx + 1
    return fulles, i


_IND_OK = re.compile(r"^[A-Za-z0-9_\-]+:")


def _scan_seq(lines: List[str], i: int, end: int, indent: int, path: str, fulles: List[dict]) -> Tuple[List[dict], int]:
    n = 0
    while i < end:
        raw = lines[i]
        s = raw.strip()
        if not s or s.startswith("#"):
            i += 1
            continue
        ind = _indent_of(raw)
        if ind < indent:
            return fulles, i
        if ind > indent:
            raise _ScanBail
        if not (s.startswith("- ") or s == "-"):
            return fulles, i
        r = f"{path}[{n}]"
        content = s[1:].lstrip() if s.startswith("- ") else ""
        if not content:
            raise _ScanBail
        item_ind = indent + 2
        # flow item
        if content.startswith("[") or content.startswith("{"):
            end_idx = _flow_end(lines, i, end)
            fulles.append({"ruta": r, "kind": "flow", "ini": i, "fi": end_idx,
                           "ind": ind, "key": None, "seq_ind": ind, "seq_item": True})
            i = end_idx + 1
            n += 1
            continue
        m = re.match(r"^([A-Za-z0-9_\-]+):(.*)$", content)
        if m is None:
            # scalar item
            if content.startswith("'"):
                end_idx = _scan_quoted_leaf(lines, i, end, content)
                fulles.append({"ruta": r, "kind": "quoted", "ini": i, "fi": end_idx,
                               "ind": ind, "key": None, "seq_ind": ind, "seq_item": True})
                i = end_idx + 1
            else:
                end_idx = _scan_plain_leaf(lines, i, end, ind)
                fulles.append({"ruta": r, "kind": "plain", "ini": i, "fi": end_idx,
                               "ind": ind, "key": None, "seq_ind": ind, "seq_item": True})
                i = end_idx + 1
            n += 1
            continue
        key = m.group(1)
        vals = m.group(2).strip()
        r_key = f"{r}.{key}"
        if vals == "":
            j = i + 1
            while j < end:
                sj = lines[j].strip()
                if not sj or sj.startswith("#"):
                    j += 1
                    continue
                break
            if j >= end:
                raise _ScanBail
            ind_j = _indent_of(lines[j])
            sj = lines[j].strip()
            if sj.startswith("- ") or sj == "-":
                fulles, i = _scan_seq(lines, j, end, ind_j, r_key, fulles)
            else:
                if ind_j <= item_ind:
                    raise _ScanBail
                fulles, i = _scan_map(lines, j, end, ind_j, r_key, fulles)
            fulles, i = _scan_map(lines, i, end, item_ind, r, fulles)
            n += 1
            continue
        if vals.startswith("[") or vals.startswith("{"):
            end_idx = _flow_end(lines, i, end)
            fulles.append({"ruta": r_key, "kind": "flow", "ini": i, "fi": end_idx,
                           "ind": ind, "key": key, "seq_ind": ind, "seq_item": True})
            i = end_idx + 1
        elif vals.startswith("'"):
            end_idx = _scan_quoted_leaf(lines, i, end, vals)
            fulles.append({"ruta": r_key, "kind": "quoted", "ini": i, "fi": end_idx,
                           "ind": ind, "key": key, "seq_ind": ind, "seq_item": True})
            i = end_idx + 1
        else:
            end_idx = _scan_plain_leaf(lines, i, end, ind)
            fulles.append({"ruta": r_key, "kind": "plain", "ini": i, "fi": end_idx,
                           "ind": ind, "key": key, "seq_ind": ind, "seq_item": True})
            i = end_idx + 1
        # les claus restants de l'item (un mapa de seq) continuen després del vals
        # la línia següent (ind item_ind) són les claus restants de l'item
        # escaneja'l
        fulles, i = _scan_map(lines, i, end, item_ind, r, fulles)
        n += 1
    return fulles, i


def _scan_document(lines: List[str]) -> List[dict]:
    """Totes les fulles de la capsa escanejable, amb les línies de la document."""
    fulles: List[dict] = []
    fulles, _ = _scan_map(lines, 0, len(lines), 0, "", fulles)
    return fulles


def _ser_fulla(leaf: dict, valor: Any) -> str:
    ser = _ser_valor(valor)
    if leaf.get("seq_item"):
        # el text de la línia: "{espai}- {clau}: {ser}" o "{espai}- {ser}"
        prefix = " " * leaf["seq_ind"] + "- "
        if leaf["key"]:
            return f"{prefix}{leaf['key']}: {ser}"
        return f"{prefix}{ser}"
    ind = leaf["ind"]
    key = leaf["key"]
    return f"{' ' * ind}{key}: {ser}"


def _patcha_text(final: Dict[str, Any], original: Optional[Path]) -> Optional[str]:
    """El text del fitxer amb només les fulles canviades reescrites; `None` si no es reconeix."""
    if original is None:
        return None
    p = Path(original)
    if not p.is_file():
        return None
    try:
        text = p.read_bytes().decode("utf-8")
    except OSError:
        return None
    try:
        obert = yaml.safe_load(text)
    except yaml.YAMLError:
        return None
    if not isinstance(obert, dict):
        return None
    orig = _jsonable(obert)
    fin = _jsonable(final)
    if orig == fin:
        return None
    try:
        scan = _scan_document(text.splitlines())
    except _ScanBail:
        return None
    diffs = []
    for leaf in scan:
        try:
            a = _nav_ruta(orig, leaf["ruta"])
            b = _nav_ruta(fin, leaf["ruta"])
        except Exception:
            return None
        if a != b:
            diffs.append((leaf, a, b))
    if not diffs:
        return None
    lines = text.splitlines()
    out = list(lines)
    for leaf, _a, b in sorted(diffs, key=lambda d: -d[0]["ini"]):
        nu = _ser_fulla(leaf, b)
        out[leaf["ini"]:leaf["fi"] + 1] = [nu]
    patched = "\n".join(out)
    if text.endswith("\n") and not patched.endswith("\n"):
        patched += "\n"
    try:
        patched_load = yaml.safe_load(patched)
    except yaml.YAMLError:
        return None
    if not isinstance(patched_load, dict) or _jsonable(patched_load) != fin:
        return None
    return patched


def to_yaml(form: Dict[str, Any]) -> str:
    """El `campanya.yaml` d'esborrany (text). Llança `FormError` amb tots els motius si la forma no
    és llegible per neudet, o si un valor és fora d'una llista tancada. No modifica `form`.
    Els pendents orfes es retiren (vegeu `retira_pendents_orfes`); `to_yaml_i_avisos` diu quins."""
    return to_yaml_i_avisos(form)[0]


def _form_sense_marques(form: Any) -> Any:
    return {k: v for k, v in form.items() if k not in CLAUS_FORMULARI} if isinstance(form, dict) else form


def text_original_si_igual(form: Any, original: Optional[Path]) -> Optional[str]:
    """El text del `campanya.yaml` que hi ha a `original`, si el formulari és el que en surt en obrir-lo (res tocat);
    si no, `None`. Desar sense tocar res ha de deixar el fitxer idèntic **byte a byte** (cometes de les dates, comentaris, ordre:
    canviar-ne un byte canvia `confirmacio.hash_yaml`). Les claus del formulari que no són del yaml no compten."""
    if original is None or not Path(original).is_file():
        return None
    try:
        obert = de_fitxer(original, marca=True)
    except (DES.DesignError, yaml.YAMLError, OSError, ValueError):
        return None
    if _form_sense_marques(obert) != _form_sense_marques(form):
        return None
    return Path(original).read_bytes().decode("utf-8")


def to_yaml_i_avisos(form: Dict[str, Any], original: Optional[Path] = None) -> Tuple[str, List[Dict[str, Any]]]:
    """(el yaml, els pendents retirats). El mateix que `to_yaml`, per a qui ha d'ensenyar l'avís. Amb `original` (el
    `campanya.yaml` que es va obrir) i el formulari sense tocar, el text és el d'aquell fitxer, byte a byte."""
    sencer = copy.deepcopy(form)
    form = _sense_pas_buit(copy.deepcopy(form))
    conserva = []
    if isinstance(form, dict):
        for k in CLAUS_FORMULARI:                  # INV: la nota de conversió i les marques són del formulari, no del yaml
            v = form.pop(k, None)
            if k == CONSERVA and isinstance(v, list):
                conserva = v
    errs = _errors(form)
    if errs:
        raise FormError("formulari no vàlid:\n- " + "\n- ".join(errs))
    if isinstance(form.get("domini"), dict) and "domini.tipus_tub" not in conserva and _tipus_explicits(form):
        form["domini"].pop("tipus_tub", None)      # derivat per neudet dels tipus (o inventaris) de les tongades (SIMPLIFICA)
    form, retirats = retira_pendents_orfes(form)
    text = text_original_si_igual(sencer, original)
    if text is not None and not retirats:
        return text, []
    if not retirats:
        patched = _patcha_text(form, original)
        if patched is not None:
            return patched, retirats
    return (CAPSALERA + yaml.dump(form, Dumper=_Dumper, sort_keys=False,
                                  allow_unicode=True, default_flow_style=None, width=110), retirats)


# ── LINIES-ANCORA (coordinador 1-12): cada `*_LINIA` se'n va a neudet a buscar la seva línia ─────────────────────
def _claus_ancores() -> Dict[str, List[str]]:
    return {n: list(globals()[n]) for n in ANC.ANCORES_CLAU}


def ancores_resoltes(root: Optional[Any] = None) -> Dict[str, Optional[int]]:
    """Les àncores de `ancores_neudet` resoltes contra neudet (`root`, o el `NEUDET_ROOT` actual): {id: línia | None}."""
    DES._neudet()
    return ANC.resol(root if root is not None else DES.neudet_root(), CERCA_CAMPS, AVALUACIO_CAMPS, _claus_ancores())


def ancores_valors() -> Dict[str, Any]:
    """Els valors que la UI cita ara mateix, amb els mateixos identificadors que `ancores_resoltes`."""
    out: Dict[str, Any] = {n: globals()[n] for n in ANC.ANCORES}
    for n in ANC.ANCORES_CLAU:
        for k, v in globals()[n].items():
            out[f"{n}[{k}]"] = v
    for t, camps in CERCA_CAMPS.items():
        for c in camps:
            out[f"CERCA_CAMPS[{t}.{c['clau']}]"] = c["linia"]
    for k, c in AVALUACIO_CAMPS.items():
        out[f"AVALUACIO_CAMPS[{k}]"] = c["linia"]
    return out


def aplica_ancores(root: Optional[Any] = None) -> Dict[str, Optional[int]]:
    """Posa a cada constant `*_LINIA` la línia que neudet té ara. El número escrit a mà és només el valor de reserva (sense neudet,
    o si l'àncora ja no hi és: llavors `schema()` peta dient on buscar). Retorna les àncores resoltes."""
    res = ancores_resoltes(root)
    for ident, linia in res.items():
        if linia is None:
            continue
        m = re.fullmatch(r"([A-Z_0-9]+)(?:\[(.*)\])?", ident)
        nom, k = m.group(1), m.group(2)
        if k is None:
            globals()[nom] = linia
        elif nom == "CERCA_CAMPS":
            t, clau = k.split(".", 1)
            next(c for c in CERCA_CAMPS[t] if c["clau"] == clau)["linia"] = linia
        elif nom == "AVALUACIO_CAMPS":
            AVALUACIO_CAMPS[k]["linia"] = linia
        else:
            globals()[nom][k] = linia
    return res


try:
    aplica_ancores()
except Exception:                                                          # noqa: BLE001 — sense neudet, queden els valors de reserva
    pass
