"""cfast.py — el Laboratori d'espectrometria C-FAST (LAB-CFAST). Només lectura de `NEUDET_ROOT/disseny/cfast/`.

C-FAST és un **estudi multicampanya**: les 134 respostes G4 no són d'una campanya, són 32 campanyes i 15 etapes
de les quals surten 106 *hash* de geometria diferents. Per això la vista no parteix d'una campanya (com
`esp3_campanya`) sinó del propi banc, i la navegació és bidireccional: de la font i del banc es va a la
geometria i la resposta, i de la resposta es torna a la campanya d'origen (`campanya` + `cami` de cada R).

Aquest mòdul **no calcula res**: ni la FOM, ni ràtios, ni mitjanes, ni recompte de nodes retirats. Llegeix el
que neudet ha escrit i el lliura tal qual; els veredictes viatgen literals des dels documents de
`docs/site/espectrometria/ESP3_CFAST_*.md`. Si una dada no hi és, no hi és: la vista diu on buscar-la i el
mòdul la apunta a `falten` amb el camí exacte.

**Un salt fora de `disseny/cfast/`**, aprovat per Albert el 21-12-2026: les **posicions** dels tubs i
l'**ε(E) per tub** no són al banc, són al fitxer d'origen de cada campanya. Neidet ja va escriure el camí —
`pre_b2/pesos.json#detectors[].fitxer` apunta a `disseny/campanyes/<id>/<cami>[/motors/<m>]/resultats_tub.json`
i, dins, `candidats[<hash>].tubs[].{x, y, z, tipus, eps, sig}`. El hash es comprova abans d'unir, igual que a
la resta de taules, i el camí es pren de la dada, mai d'una cadena escrita aquí.

El que **no** s'inventa mai: els camps que la documentació **retira**. `sigint_domina` i
`B_domini_amb_sigint` encara els escriu `cf3_comptadors.json`, però `ESP3_CFAST_SIGINT.md` diu que no s'han
de citar. Sorten de `comptadors()` i queden anotats a `RETIRATS`.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from simphy.mcgen import design as DES

from . import ancores_neudet as ANC
from .esp3_ui import Esp3Error, _carrega_json, citable, meta_de

#: arrel de tot el banc.
CFAST_REL = "disseny/cfast/"
#: Salt fora del banc: el fitxer d'origen de cada geometria, que `pre_b2/pesos.json#detectors[].fitxer`
#: ja apunta. Llegeix `_tubs()`; el camí no s'escriu mai aquí.
CAMpanyes_REL = "disseny/campanyes/"
#: Segon salt fora del banc, aprovat pel coordinador el 21-12-2026: el **catàleg de tubs** de neidet, on cada
#: `tipus` del banc (`lnd_252285`, `lnd_252399`, …) té les seves cotes. És una **consulta**, no un càlcul:
#: s'hi llegeix el que hi ha i no se'n dedueix res. Vegeu `_catalog_tubs()`.
CATALOG_REL = "mc/geant4/detector/config/tubs.json"
#: Dues magnituds, no una divergència (coordinador, 21-12): `Rcan` és el **radi del tub**; el `r_ext` de
#: `neudet.disseny.candidat.DIMS` és el **radi de col·locació** (tub + anell d'aire) de la geometria `_v0` antiga i
#: congelada. Només els `lnd300_v0_*` el porten diferent de `Rcan`; per a cap altre tipus no ho ha de ser.
NOTA_RADIS = ("`Rcan` és el radi del tub (catàleg `mc/geant4/detector/config/tubs.json`); el `r_ext` del dissenyador "
              "(`src/neudet/disseny/candidat.py:34`) és el radi de col·locació, amb l'anell d'aire de 0,8 mm "
              "(1,35 − 1,27) de la geometria `_v0` antiga i congelada, d'abans de la regla «cap volum implícit» del "
              "23-10 (`src/neudet/disseny/candidat.py:38`, `:50-53`). Són dues magnituds i totes dues valen.")
TUBS_V0_RADI_COLLOCACIO = ("lnd300_v0_4atm", "lnd300_v0_6atm", "lnd300_v0_8atm", "lnd300_v0_10atm")
#: Les cotes del catàleg que la Galeria hi pot mostrar tal quals. El catàleg dona **radis** (`Rcan`, `Ractive`,
#: `Rpassive`) i longituds, no diàmetres: aquí no es multiplica per 2, perquè això ja seria calcular.
CATALOG_CLAUS = ("model", "alies", "material_paret", "he3_atm",
                 "Rcan", "RMother", "LMother", "Ractive", "Rpassive",
                 "Lactive", "Lpassive", "L_total_cm")
#: l'índex que neudet escriu per a la UI quan tanqui el contracte (§9.2): encara no hi és, vegeu `pendents()`.
GALERIA_REL = "disseny/cfast/simui/"      # l'índex és a `_ruta("simui/index.json")`: `_ruta` ja penja de CFAST_REL
GALERIA_ESQUEMA = "cfast_galeria_v1"
#: Prefix del nom **llarg** que el coordinador va aprovar el 21-12-2026 (divergència C.1):
#: `neudet_cfast_<fase>_v<N>`, s'adopta quan pugi la versió. La Galeria accepta **tots dos** noms.
GALERIA_ESQUEMA_LLARG = "neudet_cfast_galeria_v"
INDEX_REL = "index.json"
CORBES_REL = "corbes.json.gz"
#: quantes files de `cf4c/interpolacio.csv` van a la payload. La taula no és gran però sí que és densa, i la
#: vista ja ensuma amb els percentils de neidet; `truncat` diu quan s'ha retallat.
INTERP_MOSTRA = 400

#: Camps que `cf3_comptadors.json` escriu i `ESP3_CFAST_SIGINT.md:9-10` retira: «les dades són bones; el
#: criteri, no». Es lleixen fora de `comptadors()` perquè la UI no els Citï per error.
RETIRATS: Tuple[Tuple[str, str], ...] = (
    ("sigint_domina", "docs/site/espectrometria/ESP3_CFAST_SIGINT.md"),
    ("B_domini_amb_sigint", "docs/site/espectrometria/ESP3_CFAST_SIGINT.md"),
)

#: La llista curta del que **falta** perquè neudet l'exporti. No és una queixa: és el que la vista ha de dir
#: on buscar, i el que el coordinador pot demanar. Cada entrada diu el camp, on viuria i per què no s'inventa.
FALTS: Tuple[Dict[str, str], ...] = (
    # El `diàmetre` del tub **ja no hi és** (coordinador 21-12): surt del catàleg de neidet,
    # `mc/geant4/detector/config/tubs.json`, i `_catalog_tubs()` el llegeix per `tipus`. Queda el que falta.
    {"camp": "`id` de la demanda",
     "on_buscar": "cap artefacte de C-FAST no en porta cap",
     "per_què": "la §9.2 la demana i avui no hi ha cap clau que la faci servir."},
    {"camp": "`generador` i `mètode` del dissenyador",
     "on_buscar": "`cf4c/meta.json#extra.generador` = `\"PCG64\"` és el generador d'**aleatoris**, no el del "
                  "disseny; `M1R/pareto.json` té `ajust`/`validacio` però no diu quin generador invers (I.2–I.4) ho va fer",
     "per_què": "sense això no es pot dir, per un candidat, si ve del generador directe o del invers."},
    {"camp": "`llavor` (el valor, no un booleà)",
     "on_buscar": "`cf4c/meta.json#extra.llavor` = `20261221` ja hi és, però només per als comptes aleatoris; "
                  "a `M1R/replica.json`, `fonts[k].seed_hash_E` i `parells[].seed_comuna` segueixen sent booleans",
     "per_què": "els booleans diuen si la llavor era comuna, no quina era; no reprodueixen res."},
    {"camp": "`pressupost` consumit (segons de GPU)",
     "on_buscar": "el sidecar `meta.json` porta `runtime` = `{created_utc, host, python, argv, device, env}`; `device` és `\"cpu\"` però no hi ha durada",
     "per_què": "la §9.2 fixa el pressupost en temps de GPU, i avui no hi ha cap segons escrits enlloc."},
    {"camp": "`previst` vs `verificat` com a parella explícita",
     "on_buscar": "`ESP3_DISSENY_INVERS.md` (:135) ho demana: «el guany previst i el mesurat»",
     "per_què": "cap artefacte porta les dues xifres juntes; avui només hi ha la verificada."},
    {"camp": "`A` (agrupació) com a clau de candidat",
     "on_buscar": "`pre_b2/pesos.json#detectors[]` té `estimadors.{principal,secundari,suma}`, no una clau `A`",
     "per_què": "sense la clau no es pot saber, per un candidat, a quina agrupació pertany."},
    {"camp": "l'esquelet sencer del mapa I0",
     "on_buscar": "cap artefacte sota `disseny/cfast/` s'hi acosta",
     "per_què": "la §9.2 demana eixos, energies, capes, normalització i hash del motor; avui no existeixen."},
    {"camp": "el pressupost i la demanda de CF.4a i CF.4c",
     "on_buscar": "sí que hi ha `meta.json` amb `git`, `inputs`, `runtime` i `warnings`; el que no hi és és cap "
                  "segons consumits i cap `id_demanda`",
     "per_què": "es poden datar i citar, però no dir quant van costar ni de quina demanda surten."},
    {"camp": "CF.4a per candidat a les files de `registres`",
     "on_buscar": "l'índex vivent `disseny/cfast/simui/index.json` **ja** porta la clau `cf4a` (neudet `438b53ab`) "
                  "amb `fitxer`, `meta`, `sha256` i `esquema`, i `index_cf4a()` en comprova el `sha256` contra el "
                  "fitxer; el que no hi és és cap camp de CF.4a **dins de cada fila** de `registres`",
     "per_què": "el resum de CF.4a és del banc sencer, no per candidat: les files de `registres` porten "
                "`campanya, clau_L1b, etapa, fitxer, font, hash, index_R, llindar_keV, mateix_hash, motor, n_tubs, "
                "nom, tipus_tubs` i cap de CF.4a. Els candidats del demo hi entraran quan neudet els exporti; la vista "
                "llegeix el que hi hagi i no n'espera cap."},
)

#: On el contracte de neidet es diu una cosa i l'altra diu una altra. No es trien: es mostren les dues i es
#: demana que es tanquin. Aquestes tres surten de llegir `ESP3_DISSENY_INVERS.md` contra els artefactes.
DIVERGENCIES: Tuple[Dict[str, str], ...] = (
    {"quin": "el nom de l'esquema",
     "una": "`ESP3_DISSENY_INVERS.md:379` diu `cfast_galeria_v1` (forma curta)",
     "altra": "7 esquemes del banc porten `neudet_cfast_<fase>_v1` i només 2 porten la curta `cfast_<fase>_v1`",
     "estat": "decisió del coordinador (21-12): el llarg `neudet_cfast_<fase>_v<N>` s'adopta quan pugi la "
              "versió i el curt continua valent; la Galeria accepta **tots dos** noms (`_esquema_admes`). "
              "Queda tancar-ho amb neidet quan exporti, i amb el test que ho fixa"},
    {"quin": "les capes del mapa I0",
     "una": "la §9.2 (:393) en llista quatre: eficiència, contrast, complementarietat, incertesa",
     "altra": "`ESP3_DISSENY_INVERS.md:280` en llista cinc: resposta absoluta, contrast espectral, complementarietat, incertesa i **factibilitat**",
     "estat": "a tancar amb neidet: falta `factibilitat`, i la primera no s'anomena igual"},
    {"quin": "els talls espacials",
     "una": "l'encàrrec de LAB-CFAST en demana dos (XY i XZ)",
     "altra": "`ESP3_DISSENY_INVERS.md:133` en demana tres: **XY, XZ i YZ**",
     "estat": "reservats els tres a `PENDENTS`; la vista no els implementa"},
)

#: Les peces que arribaran més endavant. Es llisten per patró: si el dia d'avant neudet les escriu, surten
#: sense tocar el codi; si no, la vista diu que encara no hi són. Cap valor se'n dedueix.
PENDENTS: Tuple[Tuple[str, str, str], ...] = (
    ("B2", "disseny/cfast/B2/", "el material de B2: `ESP3_CFAST_B2_MATERIALS.md` i `ESP3_CFAST_B2_REVISIO.md` "
                                "ja ho descriuen; les dades de `B2/` encara no hi són."),
    ("cf4c", "disseny/cfast/cf4c/", "comptes aleatoris: **ja hi són** i `cf4c()` els llegeix "
                                    "(percentils de `resum.json`, `comptes.csv.gz` i `interpolacio.csv`)."),
    ("cf4a", "disseny/cfast/cf4a/", "les dues finestres: **ja hi són** i `cf4a()` les llegeix "
                                    "(definicions i família de `resum.json`, i les dues taules de 156.780 files)."),
    ("i0_talls", "disseny/cfast/simui/", "els talls espacials XY, XZ i **YZ** del mapa invers I0 "
                                         "(`ESP3_DISSENY_INVERS.md:133`): la pestanya ja hi és a la UI, buida, "
                                         "i s'omplirà quan l'esquema tanqui. Amb posició del tall, selector "
                                         "d'energia o finestra i selector de capa."),
)

#: El contracte §9.2 (`ESP3_DISSENY_INVERS.md`, ESP3_DISSENY_INVERS de neidet): **proposat**, encara no
#: exportat. Viu aquí perquè la vista pugui dir, camp a camp, quin hi és i quin falta — no perquè hi hagi res.
CONTRACTE_92_CANDIDAT: Tuple[str, ...] = (
    "id_geometria", "hash_motor", "tubs", "A", "pesos", "id_demanda",
    "metriques_ajust", "metriques_validacio", "generador", "metode", "llavor",
    "pressupost_consumit", "previst", "verificat", "procedencia",
)
CONTRACTE_92_MAPA: Tuple[str, ...] = (
    "eixos", "energies", "capes", "normalitzacio", "hash_motor",
)
#: Les quatre capes de la §9.2. La :280 en diu cinc i la primera no s'anomena igual — vegeu `DIVERGENCIES`.
CONTRACTE_92_CAPES: Tuple[str, ...] = ("eficiencia", "contrast", "complementarietat", "incertesa")

#: La convenció d'esquemes del banc, tal com està escrita ara: `neudet_cfast_<fase>_v1` (7 fitxers) i
#: `cfast_<fase>_v1` (2). `cfast_galeria_v1` segueix la curta; la llarga seria `neudet_cfast_galeria_v1`.
#: Es llisten aquí perquè la proposta a neidet triï una, no perquè la UI triï.
ESQUEMES_BANC: Tuple[str, ...] = (
    "neudet_cfast_l1_v1", "neudet_cfast_sigint_v1", "neudet_cfast_banc_v1", "neudet_cfast_b1_v1",
    "neudet_cfast_l2b_v1", "neudet_cfast_m1r_resum_v1", "neudet_cfast_m1r_pareto_v1",
    "neudet_cfast_m1r_replica_v1", "cfast_transfer_v1", "cfast_pre_b2_v1",
    "cfast_cf4a_v1", "cfast_cf4c_v1", "cfast_galeria_v1",
)


#: Mapa invers I0 (§B de la proposta, contracte §9.2 de neidet: `neudet.disseny.contracte_s92.mapa_i0`). La UI el
#: **llegeix i el valida**; no el construeix ni en calcula res. Les cinc capes i els tres talls són els del contracte.
I0_REL = "i0/mapa.json"
I0_CAPES: Tuple[str, ...] = ("resposta_absoluta", "contrast_espectral", "complementarietat", "incertesa", "factibilitat")
I0_TALLS: Tuple[str, ...] = ("XY", "XZ", "YZ")
#: L'eix del qual surt la `coord_cm` de cada tall (XY és a una z, XZ a una y, YZ a una x).
I0_EIX_COORD = {"XY": "z", "XZ": "y", "YZ": "x"}
#: Generadors d'**aleatoris** (no del dissenyador): el contracte els rebutja a `generador` i van a `rng`.
I0_RNG_CONEGUTS = frozenset({"pcg64", "pcg64dxsm", "mt19937", "philox", "sfc64", "default_rng", "randomstate", "random"})
#: El text de la marca que el coordinador del núvol ha ordenat (21-12-2026) per a un mapa I0 que neidet declara
#: provisional. L'**estat** no el fixa la UI (22-12-2026): es llegeix de `ombra.json#provisional` (`_i0_estat`).
I0_PROVISIONAL = "provisional (Fase 1 no aprovada)"
I0_DEFINITIU = "definitiu (neidet ja no el declara provisional)"
I0_ESTAT_NO_DECLARAT = "estat no declarat al meta de neidet"
#: El mapa real (13 MB) és **fora de git**, al worktree de neidet; el seu camí i el seu sha256 els donarà el `meta`
#: de neidet. Mentre no hi sigui, no s'endevina cap camp: la ruta i el sha256 esperat s'hi passen explícits.
I0_ENV_MAPA = "SIMUI_I0_MAPA"
I0_ENV_SHA256 = "SIMUI_I0_SHA256"
I0_OMBRA = "ombra.json"   # el punter de neidet, al costat del mapa: `meta.fitxers.mapa_json.{path,bytes,sha256}`
I0_SHA256_MIN = 16   # PLA_I0.md de neidet cita el sha256 amb 16 hexadecimals; no se n'accepten de més curts
_I0_CACHE: Dict[Tuple[str, int, int], Dict[str, Any]] = {}

def _arrel() -> Path:
    return DES.neudet_root() / CFAST_REL


def _on_buscar() -> str:
    neu = DES.neudet_root()
    return (f"NEUDET_ROOT={neu} apunta al repo de neudet; el banc C-FAST és a {neu / CFAST_REL} "
            f"(L1, L1b, L2, L2b, M1R, transfer, pre_b2 i B2_MAT). Qui ho escriu és `scripts/espectro/"
            f"esp3_cfast_*.py`; els documents del banc són a `docs/site/espectrometria/ESP3_CFAST_*.md`.")


def _ruta(rel: str) -> Path:
    return _arrel() / rel


def _peça(rel: str, claus: Sequence[str], què: str) -> Dict[str, Any]:
    """Un JSON del banc amb les seves claus estructurals comprovades, la seva provenance i si és citable.

    Si falta una clau estructural s'atura dient qui l'ha d'escriure: una taula a mitges es pinta com a
    buida i sembla que la dada no hi fos, i aquí mai no es confon «no hi és» amb «no se sap llegir».
    """
    ruta = _ruta(rel)
    d = _carrega_json(ruta, què)
    falta = [k for k in claus if k not in d]
    if falta:
        raise Esp3Error(
            f"cfast: {ruta} no porta {falta} (hi ha {sorted(d)}). Qui ho escriu és "
            f"`scripts/espectro/esp3_cfast_*.py` i la UI no dedueix cap clau. {_on_buscar()}")
    meta = d.get("meta") if isinstance(d.get("meta"), dict) else meta_de(ruta)
    return {"rel": CFAST_REL + rel, "doc": d, "meta": meta, "citables": citable(d, meta)}


def _files(rel: str) -> Dict[str, Any]:
    """Un CSV (o `.csv.gz`) del banc: columnes reals i files com a mapes de cadenes.

    Les columnes es llegeixen del fitxer, no d'una llista escrita aquí: si neidet n'afegeix una, surta.
    """
    ruta = _ruta(rel)
    if not ruta.is_file():
        raise Esp3Error(f"cfast: no hi ha {ruta}. {_on_buscar()}")
    abre = gzip.open if ruta.suffix == ".gz" else open
    with abre(ruta, "rt", encoding="utf-8", newline="") as f:  # type: ignore[arg-type]
        llegidor = csv.DictReader(f)
        columnes = list(llegidor.fieldnames or [])
        files = [dict(r) for r in llegidor]
    if not columnes:
        raise Esp3Error(f"cfast: {ruta} no té capçalera: no es pot presentar com a taula. {_on_buscar()}")
    return {"rel": CFAST_REL + rel, "columnes": columnes, "files": files, "n": len(files),
            "meta": meta_de(ruta)}


def _num(v: Optional[str]) -> Optional[float]:
    """Un camp CSV a número, o `None` si ve buit: `energia.csv#control_S` ve buit de franc i `0` no és el mateix."""
    if v is None or v == "":
        return None
    try:
        return float(v)
    except ValueError:
        return None


def _comptadors_bruts() -> Dict[str, Any]:
    """`L1/cf3_comptadors.json`, amb el `index_R` posat a mà.

    Aquest fitxer és l'únic del banc que **no** porta `index_R` per registre: l'índex és la posició a `R[]`.
    Es deixa escrit aquí perquè tota la resta del mòdul (i la UI) trigui per `index_R` igual que la resta de
    taules, i perquè el dia que neidet afegeixi la clau no cal canvi: manda la clau.
    """
    p = _peça("L1/cf3_comptadors.json", ("schema", "n_R", "R"), "el comptador de L1")
    doc = p["doc"]
    n = doc.get("n_R")
    if n != len(doc["R"]):
        raise Esp3Error(
            f"cfast: L1/cf3_comptadors.json diu `n_R`={n} pero `R[]` en té {len(doc['R'])}: "
            f"qui ho escriu és `esp3_cfast_l1.py`. {_on_buscar()}")
    regs = []
    for i, r in enumerate(doc["R"]):
        clau = r.get("index_R")
        regs.append({**r, "index_R": i if clau is None else clau, "index_R_posicio": i})
    return {**p, "n_R": n, "R": regs}


def _treu_retirats(m: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """Elimina d'un bloc `M0`/`M1` els camps retirats per la documentació i diu quins n'han sortit."""
    surten = [k for k, _ in RETIRATS if k in m]
    return {k: v for k, v in m.items() if k not in surten}, surten


def _mesura(r: Dict[str, Any]) -> Dict[str, Any]:
    """Els blocs `M0`/`M1` d'una R, sense els camps retirats."""
    out: Dict[str, Any] = {}
    for banda in ("M0", "M1"):
        if isinstance(r.get(banda), dict):
            net, surten = _treu_retirats(r[banda])
            out[banda] = {**net, "_retirats": surten}
    return out


def _volts(v: Any) -> List[Any]:
    return list(v) if isinstance(v, (list, tuple, set)) else [v]


def sel_de(text: Optional[str]) -> Optional[List[float]]:
    """La selecció de la URL (`?index_R=17,21,71`) a llista de girs: `None` si no se'n demana cap, i llavors
    surten **totes** les files. Un valor que no sigui un número no es descarta en silenci: peta dient què s'ha
    llegit, perquè una selecció mal escrita que filtres qui sap què és pitjor que un error."""
    if text is None or str(text).strip() == "":
        return None
    out = []
    for x in str(text).replace(";", ",").split(","):
        x = x.strip()
        if x == "":
            continue
        try:
            out.append(float(x))
        except ValueError:
            raise Esp3Error(f"cfast: la selecció {text!r} no és una llista de `index_R`; "
                            f"{x!r} no és un número. {_on_buscar()}")
    return out or None


def _hash_de(r: Dict[str, Any]) -> str:
    """El *hash* d'una fila, de la clau que la taula que sigui: `L1b/banc/cr_per_forma.csv` i
    `L1b/sigint_l1b.csv` guarden `R` com a `<cami>#<hash>` i la resta porta `hash` a vista."""
    camí, _, h = str(r.get("R", "")).rpartition("#")
    return str(h or r.get("hash") or "")


def _triar(files: List[Dict[str, Any]], index_R: Optional[Any] = None,
           hash_: Optional[Any] = None, forma: Optional[Any] = None,
           falten: Optional[List[str]] = None, taula: str = "la taula") -> List[Dict[str, Any]]:
    """Filtra files de qualsevol taula del banc per la **selecció** de la UI: `index_R`, `hash` o `forma`.
    Sense cap filtre en surten totes: el filtre tria què es mostra, mai no n'hi afegeix ni n'hi treu.

    Cada taula del banc porta un subconjunt diferent de columnes (`cr_per_forma.csv` només en té `forma`,
    `L2/sigint.csv` només `index_R`, `energia.csv` ni `forma`…). Un filtre sobre una columna que la taula no
    porta **no s'aplica** i ho escriu a `falten`: aplicar-lo de valent buidaria la taula en silenci, i una
    taula buida per un filtre que no li correspon es llegeix com a «aquesta R no hi és».
    """
    out = files
    for clau, valor, clau_fila, volta in (("index_R", index_R, "index_R", _num),
                                          ("hash", hash_, None, _hash_de),
                                          ("forma", forma, "forma", lambda v: str(v))):
        if valor is None:
            continue
        if clau != "hash" and not any(clau in r for r in out):
            if falten is not None:
                falten.append(f"{taula} no porta la columna `{clau}`: el filtre per `{clau}` no s'hi pot "
                              f"aplicar i en surten totes les files (no s'han esborrat en silenci).")
            continue
        volts = {float(v) for v in _volts(valor)} if clau == "index_R" else {str(v) for v in _volts(valor)}
        treu = _hash_de if clau_fila is None else (lambda r: volta(r.get(clau_fila)))
        out = [r for r in out if treu(r) in volts]
    return out


def comptadors(index_R: Optional[Any] = None) -> Dict[str, Any]:
    """El banc brut de L1: les R, els seus *hash*, la campanya i l'etapa d'origen, el nombre de tubs, el
    llindar i els tipus de tub. La provenance de qui ho va generar viatja amb el fitxer.

    Per defecte surten **totes** les R, amb els seus `llindar_keV` nuls tal com són (32 de les 134 no en
    tenen): no es filtra ni s'ordena per cap criteri de benvolença. `index_R` és la selecció de la UI.
    """
    p = _comptadors_bruts()
    totes = [{k: v for k, v in r.items() if k not in ("M0", "M1")} | {"index_R": r["index_R"], **_mesura(r)}
             for r in p["R"]]
    R = _triar(totes, index_R=index_R)
    # Els recomptes (n_R, hashes, campanyes, etapes) són del **banc sencer**, no de la selecció: si canviessin
    # amb el filtre, la Galeria no podria dir «134 respostes, 106 hashes» mentre es mira una sola R.
    per_hash: Dict[str, List[int]] = {}
    for r in totes:
        per_hash.setdefault(str(r.get("hash")), []).append(r["index_R"])
    campanyes: Dict[str, List[int]] = {}
    for r in totes:
        campanyes.setdefault(str(r.get("campanya")), []).append(r["index_R"])
    return {"n_R": p["n_R"], "n_hashes": len(per_hash), "R": R, "n_seleccionades": len(R),
            "campanyes": [{"campanya": c, "index_R": i} for c, i in sorted(campanyes.items())],
            "etapes": sorted({str(r.get("etapa")) for r in totes}),
            "tipus_tubs": sorted({t for r in totes for t in (r.get("tipus_tubs") or [])}),
            "per_hash": per_hash, "hashos_repetits": {k: v for k, v in per_hash.items() if len(v) > 1},
            "banc": p["doc"].get("banc"), "convencions": p["doc"].get("convencions"),
            "meta": p["meta"], "citables": p["citables"]}


#: Les claus de `tubs[]` al fitxer d'origen que la Galeria hi pot mostrar tal quals. El que no hi és no
#: s'afegeix aquí: si neidet l'escriu, la vista el llegirà de la fila. Les **cotes** del tub no venen d'aquí
#: sinó del catàleg (`_catalog_tubs()`), per `tipus`.
TUBS_CLAUS = ("i", "x", "y", "z", "tipus", "sentit", "forat", "he3_atm")


def _catalog_tubs(falten: List[str]) -> Dict[str, Dict[str, Any]]:
    """El catàleg de tubs de neidet (`CATALOG_REL`), indexat per `nom`, amb les cotes de `CATALOG_CLAUS`.

    És una **consulta**: s'hi llegeix el fitxer tal com és, no se'n dedueix cap valor. El catàleg dona
    **radis i longituds** (`Rcan`, `Ractive`, `Lactive`, …), no diàmetres, i aquí no es multiplica per 2.
    Si el fitxer no hi és, la vista diu on buscar i retorna buit: un tub sense cotes es mostra sense cotes,
    mai no s'inventa.
    """
    ruta = DES.neudet_root() / CATALOG_REL
    if not ruta.is_file():
        falten.append(f"el catàleg de tubs {ruta} no hi és: els tipus del banc (`lnd_252285`, `lnd_252399`, …) "
                      f"queden sense cotes. Qui l'escriu és `mc/geant4/detector/config/` de neidet "
                      f"(`FillDetParameters`, `PCDetectorConstruction.cc`). {_on_buscar()}")
        return {}
    doc = _carrega_json(ruta, "el catàleg de tubs de neidet")
    tubs = doc.get("tubs")
    if not isinstance(tubs, list):
        falten.append(f"{ruta.name} no porta `tubs` com a llista: els tipus del banc queden sense cotes. "
                      f"{_on_buscar()}")
        return {}
    return {t["nom"]: {c: t[c] for c in CATALOG_CLAUS if c in t}
            for t in tubs if isinstance(t, dict) and t.get("nom")}


def _origen(cami: Any, i_r: int, falten: List[str]) -> Optional[Path]:
    """Obre el fitxer d'origen que `pre_b2/pesos.json` apunta. El camí ve de la dada, mai d'una plantilla.

    Es rebutja qualsevol camí absolut o que surti del repo (`..`): és una ruta que ve d'un fitxer, i la UI
    no obre el que li digui un JSON sense comprovar on acaba.
    """
    if not cami or not isinstance(cami, str):
        falten.append(f"index_R={i_r}: `pre_b2/pesos.json#detectors[]` no porta `fitxer`; "
                      f"sense ell no hi ha geometria d'origen. {_on_buscar()}")
        return None
    p = Path(cami)
    if p.is_absolute() or ".." in p.parts:
        falten.append(f"index_R={i_r}: `fitxer`={cami!r} no és un camí relatiu dins del repo; "
                      f"no s'obre. {_on_buscar()}")
        return None
    ruta = DES.neudet_root() / cami
    if not ruta.is_file():
        falten.append(f"index_R={i_r}: el fitxer d'origen {ruta} no hi és, tot i que "
                      f"`pesos.json#detectors[]` l'apunta. Qui l'escriu és "
                      f"`src/neudet/disseny/resultats_tub.py`. {_on_buscar()}")
        return None
    return ruta


def _tubs(i_r: int, hash_: str, pes: Optional[Dict[str, Any]], falten: List[str],
          corbes: bool = False, cat: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Tubs i pesos d'una R: el que hi ha al banc (`id_tubs`, `interior`, estimadors) més les **posicions** i
    l'**ε(E) per tub** del fitxer d'origen, amb el hash comprovat abans d'unir.

    El número de fila **canvia** entre fitxers (l'ordre de `detectors[]` no és l'ordre de `cf3`), i per això
    la unió es fa per `index_R` *i* per hash: si no quadren, la fila no s'uneix i el motiu queda escrit. El
    hash es torna a comprovar dins del fitxer d'origen (`candidats[<hash>]`): si el hash ja no hi és, la
    geometria d'aquella fila ha canviat i no s'adjunten tubs d'altri.
    """
    if pes is None:
        falten.append(f"index_R={i_r}: no hi ha detector a `pre_b2/pesos.json#detectors[]`. {_on_buscar()}")
        return {"disponible": False, "origen": None, "tubs": None, "energies_MeV": None}

    base = {"disponible": True, "fitxer_origen": pes.get("fitxer"), "id_tubs": pes.get("id_tubs"),
            "interior": pes.get("interior"), "estimadors": pes.get("estimadors"),
            "posicions": None, "eps_per_tub": None}

    ruta = _origen(pes.get("fitxer"), i_r, falten)
    if ruta is None:
        return base
    doc = _carrega_json(ruta, f"el fitxer d'origen de index_R={i_r}")
    candidats = doc.get("candidats")
    if not isinstance(candidats, dict):
        falten.append(f"index_R={i_r}: {ruta.name} no porta `candidats`. {_on_buscar()}")
        return base
    cand = candidats.get(hash_)
    if not isinstance(cand, dict):
        falten.append(f"index_R={i_r}: el hash {hash_} no és a `candidats` de {ruta.name} "
                      f"(hi ha {len(candidats)} candidats): la geometria ha canviat i els tubs "
                      f"que hi hagin són d'una altra. {_on_buscar()}")
        return base
    tubs = cand.get("tubs")
    if not isinstance(tubs, list) or not tubs:
        falten.append(f"index_R={i_r}: `candidats[{hash_}].tubs` de {ruta.name} és buit o no hi és. "
                      f"{_on_buscar()}")
        return base
    base["origen"] = {"cami": str(pes.get("fitxer")), "nom": cand.get("nom"), "ronda": cand.get("ronda"),
                      "n": cand.get("n"), "motor": doc.get("motor"), "etapa": doc.get("etapa"),
                      "campanya": doc.get("campanya")}
    # Les corbes (ε(E), `sig` i comptes) pesen ~17 kB per R i només les demana una selecció: sense `corbes`
    # la fila porta la geometria, no els 24 punts de cada tub.
    # Les **cotes** del tub no venen d'aquí: s'unen del catàleg de neidet pel `tipus`, tal quals. Un `tipus`
    # que el catàleg no coneix queda amb `cotes: None` i s'avança que no hi és; cap valor se'n dedueix.
    cat = cat or {}
    base["tubs"] = [dict(((c, t.get(c)) for c in TUBS_CLAUS if c in t), cotes=cat.get(t.get("tipus")),
                         **({k: t.get(k) for k in ("eps", "sig", "comptes") if corbes} if corbes else {}))
                    for t in tubs]
    base["energies_MeV"] = doc.get("energies_MeV") if corbes else None
    base["corbes"] = corbes
    base["font"] = doc.get("font")
    return base


def graella() -> Dict[str, Any]:
    """La graella de nodes de transport i els trams, tal com els va mesurar CF.0: `L1/cf0_inventari.json`.

    El **buit 0,1–0,5 MeV** no es dedueix mirant les energies: neidet ja l'ha escrit com a tram amb
    `n_interiors: 0`, i aquí surt literal, amb la massa de cada font per tram (`massa_b0_per_tram`) per veure
    si és negligible **després** de mesurar-la, com diu `ESP3_DISSENY_INVERS.md:298`.
    """
    p = _peça("L1/cf0_inventari.json",
              ("schema", "graella_transport_MeV", "n_nodes", "nodes_per_tram", "massa_b0_per_tram"),
              "l'inventari de graella de CF.0")
    doc = p["doc"]
    trams = doc["nodes_per_tram"]
    return {"schema": doc.get("schema"), "graella_MeV": doc.get("graella_transport_MeV"),
            "n_nodes": doc.get("n_nodes"), "trams": trams,
            "buits": [t for t in trams if t.get("n_interiors") == 0],
            "massa_b0_per_tram": doc.get("massa_b0_per_tram"),
            "font_central": doc.get("R_g4_font_central"),
            "meta": p["meta"], "citables": p["citables"]}


def docs() -> Dict[str, Any]:
    """L'annex documental: cada veredicte que la UI cita, amb el `fitxer:línia` **resolt contra neidet** i la
    frase literal. Cap número de línia escrit a mà: `ancores_neudet.resol_cfast` busca la frase i, si el
    document s'ha mogut, la línia va amb ell; si el text ja no hi és, queda a `None` i la vista diu que la
    citació ja no es pot fer.
    """
    root = DES.neudet_root()
    res = ANC.resol_cfast(root)
    cache: Dict[Tuple[Tuple[str, ...], str], List[str]] = {}
    out = []
    for nom, (dir_, fitxer, _) in ANC.ANCORES_CFAST.items():
        lin = res.get(nom)
        txt = None
        if lin is not None:
            k = (dir_, fitxer)
            if k not in cache:
                cache[k] = (root.joinpath(*dir_) / fitxer).read_text(encoding="utf-8").splitlines()
            txt = cache[k][lin - 1]
        out.append({"id": nom, "fitxer": "/".join(dir_ + (fitxer,)), "linia": lin, "text": txt})
    return {"ancores": out, "n": len(out),
            "n_resoltes": sum(1 for x in out if x["linia"] is not None),
            "arrel": str(root)}


def catalog() -> Dict[str, Any]:
    """El catàleg lleuger que omple la selecció: les formes i les fonts de `pre_b2/pesos.json` i els `id`
    d'espectre de `L2b/diagnostic.csv.gz`.

    Són **dades**, no deduccions: si el dia d'avui neidet afegeix una forma o un espectre, surt sense tocar
    res aquí. El CSV es recorre columna a columna (`id`) per no carregar 10.184 files per omplir dos
    desplegables. Cap valor se'n inventa: si el fitxer no hi és, `falten` diu on era.
    """
    falten: List[str] = []
    pes, e = _tenta(_peça, "pre_b2/pesos.json", ("schema", "formes_MeV", "fonts"), "pre_b2/pesos.json")
    falten += [e] if e else []
    doc = (pes or {}).get("doc", {})
    formes = dict(doc.get("formes_MeV") or {})
    ruta = _ruta("L2b/diagnostic.csv.gz")
    ids: List[str] = []
    if ruta.is_file():
        with gzip.open(ruta, "rt", newline="") as f:
            ids = sorted({r["id"] for r in csv.DictReader(f) if r.get("id")})
    else:
        falten.append(f"L2b/diagnostic.csv.gz no hi és ({ruta}): els `id` d'espectre no es poden llistar.")
    return {"banc": CFAST_REL, "schema": doc.get("schema"), "formes": formes, "n_formes": len(formes),
            "fonts": list(doc.get("fonts") or []), "E_MeV": list(doc.get("E_MeV") or []),
            "n_detectors": len(doc.get("detectors") or []), "espectres": ids, "n_espectres": len(ids),
            "meta": (pes or {}).get("meta"), "citables": (pes or {}).get("citables"), "falten": falten}


def galeria(index_R: Optional[Any] = None, corbes: bool = False) -> Dict[str, Any]:
    """La taula de la Galeria: una fila per R amb geometria, tubs, pesos i resposta, unida per `index_R` i
    hash comprovat entre `L1/cf3_comptadors.json` i `pre_b2/pesos.json`.

    Si neudet escriu l'índex `cfast_galeria_v1` (`disseny/cfast/simui/index.json`) manda ell: la lectura
    accepta **qualsevol** nombre de registres d'aquest esquema —no les 134 d'avui— i els candidats nous del
    dissenyador surten sense tocar res. Sense índex, es cau als fitxers de `disseny/cfast/` presents i es diu
    clarament per on va.

    `index_R` és la selecció de la UI (un número o una llista); sense selecció en surten totes. `corbes`
    adereça la ε(E), `sig` i els comptes de cada tub —17 kB per R— i per això només el demana una selecció.
    """
    falten: List[str] = []
    idx, e = _tenta(_galeria_v1)
    falten += [e] if e else []

    comp, e = _tenta(comptadors)
    falten += [e] if e else []
    pes, e = _tenta(_peça, "pre_b2/pesos.json",
                    ("schema", "E_MeV", "formes_MeV", "fonts", "detectors"), "els pesos de pre_b2")
    falten += [e] if e else []

    per_index: Dict[int, Dict[str, Any]] = {}
    if pes:
        for d in pes["doc"]["detectors"]:
            per_index[int(d["index_R"])] = d

    banc = (comp or {}).get("R", [])
    if idx and banc and idx["n_registres"] != len(banc):
        falten.append(f"l'índex `cfast_galeria_v1` porta {idx['n_registres']} registres i `L1/cf3_comptadors.json` "
                      f"{len(banc)} files: no són el mateix banc (la taula va per cf3; mireu `esp3_cfast_index.py`).")
    sel = _triar(banc, index_R=index_R)

    # Les files que **no** s'uneixen es miren sobre el banc sencer, no sobre la selecció: una fila trencada
    # ha de quedar escrita encara que la UI estigui mirant una altra R.
    fora: List[Dict[str, Any]] = []
    for r in banc:
        i_r, h = int(r["index_R"]), str(r.get("hash"))
        d = per_index.get(i_r)
        if d is not None and str(d.get("hash")) != h:
            fora.append({"index_R": i_r, "hash_cf3": h, "hash_pesos": d.get("hash"),
                         "motiu": "el hash de `cf3_comptadors.json` i el de `pre_b2/pesos.json` no quadren "
                                  "per aquest `index_R`: la fila no s'uneix (el número de fila pot canviar)."})

    # El catàleg de tubs es carrega **una vegada** per a tota la taula, no per fila.
    cat = _catalog_tubs(falten)

    files: List[Dict[str, Any]] = []
    for r in sel:
        i_r, h = int(r["index_R"]), str(r.get("hash"))
        d = per_index.get(i_r)
        if d is not None and str(d.get("hash")) != h:
            d = None
        files.append({"index_R": i_r, "hash": h, "campanya": r.get("campanya"), "etapa": r.get("etapa"),
                      "cami": r.get("cami"), "nom": r.get("nom"), "n_tubs": r.get("n_tubs"),
                      "llindar_keV": r.get("llindar_keV"), "tipus_tubs": r.get("tipus_tubs"),
                      "tubs": _tubs(i_r, h, d, falten, corbes=corbes, cat=cat), "mesura": _mesura(r)})

    n = len(banc)
    return {"esquema": (idx or {}).get("esquema") or "reserva (fitxers de disseny/cfast/)",
            "index": idx, "n": n, "n_seleccionades": len(files), "files": files, "fora": fora,
            "E_MeV": (pes or {}).get("doc", {}).get("E_MeV"),
            "formes_MeV": list(((pes or {}).get("doc", {}).get("formes_MeV") or {}).keys()),
            "fonts": (pes or {}).get("doc", {}).get("fonts"),
            "banc": (pes or {}).get("doc", {}).get("banc"),
            "meta": (pes or {}).get("meta"), "citables": (pes or {}).get("citables"),
            "radis": {"tipus_v0": list(TUBS_V0_RADI_COLLOCACIO), "nota": NOTA_RADIS},
            "falten": falten}


def _esquema_admes(esquema: Any) -> bool:
    """Els **dos** noms que la Galeria accepta, com va decidir el coordinador el 21-12-2026 (C.1): el curt
    `cfast_galeria_v1`, que continua valent, i el llarg `neudet_cfast_galeria_v<N>`, que s'adopta quan pugi la
    versió. Un altre nom no s'admet i no se'n dedueix cap alias."""
    if esquema == GALERIA_ESQUEMA:
        return True
    if isinstance(esquema, str) and esquema.startswith(GALERIA_ESQUEMA_LLARG):
        return esquema[len(GALERIA_ESQUEMA_LLARG):].isdigit()
    return False


def _galeria_v1() -> Optional[Dict[str, Any]]:
    """L'índex `cfast_galeria_v1` (`disseny/cfast/simui/index.json`) si neudet l'ha publicat; `None` si no hi és
    (i la Galeria va de reserva).

    Forma real (esquema `cfast_galeria_v1`, escrit per `scripts/espectro/esp3_cfast_index.py` de neidet): `schema`,
    `E_MeV`, `n_R`, `n_hash`, `n_fitxers`, `pesos_sha256` i **`registres`**, una fila per R. Aquí es comprova
    `schema` i que `registres` sigui una llista, i se'n llisten les claus que hi ha de veritat. Cap registre es
    filtra per nombre. Si `n_R` no quadra amb els registres, l'índex és trencat i s'atura.
    """
    ruta = _ruta("simui/" + INDEX_REL)           # `_ruta` ja penja de `disseny/cfast/`: no es repeteix el prefix
    if not ruta.is_file():
        return None
    d = _carrega_json(ruta, "l'índex de la Galeria C-FAST")
    esquema = d.get("schema")
    if not _esquema_admes(esquema):
        raise Esp3Error(
            f"cfast: {ruta} diu `schema`={esquema!r} i la Galeria només n'admet dos: la curta "
            f"{GALERIA_ESQUEMA!r} i la llarga {GALERIA_ESQUEMA_LLARG!r}<N> (decisió del coordinador, 21-12). "
            f"O el contracte ha canviat de nom, o el fitxer no és l'índex de la Galeria. {_on_buscar()}")
    registres = d.get("registres")
    if not isinstance(registres, list):
        raise Esp3Error(
            f"cfast: {ruta} no porta una llista `registres` (hi ha {sorted(d)}). L'escriu "
            f"`scripts/espectro/esp3_cfast_index.py` de neidet; la UI no inventa on és. {_on_buscar()}")
    if isinstance(d.get("n_R"), int) and d["n_R"] != len(registres):
        raise Esp3Error(
            f"cfast: {ruta} diu `n_R`={d['n_R']} però porta {len(registres)} `registres`: l'índex és trencat. "
            f"{_on_buscar()}")
    camps = sorted({k for r in registres if isinstance(r, dict) for k in r})
    return {"esquema": esquema, "rel": CFAST_REL + "simui/" + INDEX_REL, "claus": sorted(d),
            "n_registres": len(registres), "n_R": d.get("n_R"), "n_hash": d.get("n_hash"),
            "n_fitxers": d.get("n_fitxers"), "camps": camps, "registres": registres,
            "cf4a": d.get("cf4a"), "mapa_i0": d.get("mapa_i0"), "meta": meta_de(ruta)}


def comptatge(index_R: Optional[Any] = None, forma: Optional[Any] = None) -> Dict[str, Any]:
    """Fonts, formes admissibles de B1 i la reserva. Les 37 formes del preregistre congelat surten per
    família amb el seu `estat`, i les **cues i buits** es fan visibles amb el que neudet ja hamesurat:
    `nivell_cua`, les mescles declarades i els trams febles de `L1b/sigint_l1b.csv`.

    No es recalcula cap suma ni cap pes: `pes_familia_intern` i `pes_global` són els de neidet.
    """
    falten: List[str] = []
    pre, e = _tenta(_peça, "L2/preregistre_v1.json",
                    ("versio", "estat", "formes", "nivell_cua", "mescles"), "el preregistre de B1")
    falten += [e] if e else []
    l1b, e = _tenta(_files, "L1b/sigint_l1b.csv")
    falten += [e] if e else []
    sig, e = _tenta(_files, "L2/sigint.csv")
    falten += [e] if e else []

    formes = (pre or {}).get("doc", {}).get("formes", {})
    per_familia: Dict[str, List[Dict[str, Any]]] = {}
    for nom, v in formes.items():
        per_familia.setdefault(str(v.get("familia")), []).append({"forma": nom, **v})
    # El preregistre (formes, reserva, mescles) no es filtra mai: és el catàleg sencer, no una fila del banc.
    cues = []
    if l1b:
        camps = ("forma", "familia", "M", "a_extrems", "a_tram_feble", "b_tram_feble",
                 "massa_tram_feble", "dom_t1", "dom_t2", "dom_t5", "dom_t10")
        for r in _triar(l1b["files"], index_R=index_R, forma=forma, falten=falten,
                        taula=f"`{l1b['rel']}`"):
            cues.append({c: r.get(c) for c in camps if c in r})
    variances = []
    if sig:
        camps = ("id", "familia", "index_R", "metode", "part_sigint_var", "part_feble_var",
                 "int_ge_mc", "feble_majoria", "domina_L1")
        for r in _triar(sig["files"], index_R=index_R, forma=forma, falten=falten,
                        taula=f"`{sig['rel']}`"):
            variances.append({c: r.get(c) for c in camps if c in r})
    return {"versio": (pre or {}).get("doc", {}).get("versio"),
            "estat": (pre or {}).get("doc", {}).get("estat"),
            "l3": (pre or {}).get("doc", {}).get("L3"),
            "preregistre": (pre or {}).get("doc", {}).get("preregistre"),
            "nivell_cua": (pre or {}).get("doc", {}).get("nivell_cua"),
            "mescles": (pre or {}).get("doc", {}).get("mescles"),
            "sha256": (pre or {}).get("doc", {}).get("sha256"),
            "n_formes": len(formes), "per_familia": per_familia,
            "reserva": [f for v in per_familia.values() for f in v if f.get("estat") == "reserva"],
            "cues_i_buits": cues, "variances": variances,
            "columnes_sigint": (sig or {}).get("columnes"), "meta": (pre or {}).get("meta"),
            "citables": (pre or {}).get("citables"), "falten": falten}


def suma_ponderacio(index_R: Optional[Any] = None, forma: Optional[Any] = None) -> Dict[str, Any]:
    """Suma vs ponderació del banc: `C/R`, biaix `B` i `ε*` (absoluta i relativa) per forma, tal com els
    escriu `L1b/banc/cr_per_forma.csv`. Aquí la clau de la R és `<cami>#<hash>`, no un `index_R`: la unió
    amb el banc es fa per hash i el motiu, si no quadra, queda escrit. Per això el filtre de la selecció es
    fa per `forma` o per hash, i `index_R` només hi entra si la fila del banc ja porta la clau.
    """
    falten: List[str] = []
    t = _files("L1b/banc/cr_per_forma.csv")
    sel = _triar(t["files"], index_R=index_R, forma=forma, falten=falten, taula=f"`{t['rel']}`")
    per_hash: Dict[str, List[Dict[str, Any]]] = {}
    for r in sel:
        per_hash.setdefault(_hash_de(r), []).append(r)
    resum = _peça("L1b/banc/resum.json", ("schema",), "el resum del banc L1b")
    return {**t, "files": sel, "n_seleccionades": len(sel), "n_hashes": len(per_hash),
            "per_hash": per_hash, "banc_resum": resum, "columnes": t["columnes"], "falten": falten}


def pareto(index_R: Optional[Any] = None) -> Dict[str, Any]:
    """L'ajust i la **retirada de nodes**, separats.

    `M1R/pareto.json` porta per detector una llista de punts amb `variant` (`M0`, `M1c`, `M1a`), `f`, i els
    blocs `ajust` i `validacio` **separats**. La retirada de nodes no es dedueix aquí: la porta el propi
    `variant` de neidet, i la UI només mostra quin és quin. Els inviables de `M1b_proposta` també són de
    neidet i es llisten tal quals.
    """
    p = _peça("M1R/pareto.json", ("schema", "E_MeV", "f", "detectors"), "el pareto de M1R")
    doc = p["doc"]
    det = doc["detectors"]
    variants = sorted({str(pt.get("variant")) for d in det for pt in d.get("punts", [])})
    sel = _triar(det, index_R=index_R)
    return {"schema": doc.get("schema"), "E_MeV": doc.get("E_MeV"), "f": doc.get("f"),
            "fonts": doc.get("fonts"), "variants": variants, "n": len(det),
            "detectors": sel, "n_seleccionades": len(sel),
            "inviables": [{"index_R": d.get("index_R"), "hash": d.get("hash"),
                           "inviables": (d.get("M1b_proposta") or {}).get("inviables")}
                          for d in det if (d.get("M1b_proposta") or {}).get("inviables")],
            "meta": p["meta"], "citables": p["citables"]}


def transferencia(index_R: Optional[Any] = None) -> Dict[str, Any]:
    """Retirades de família vs interpoladors: `transfer/models/models.csv` porta `familia_B` i `familia_eta`
    per fila, i les dues no han de coincidir. Quan no quadren, el model és un **interpolador** creuat; quan
    quadren, la família s'hi ha pogut mantenir. Aquesta comparació la fa la vista amb els dos camps tal
    quals —el mòdul només llegeix i agrupa per compte de files, que no és càlcul físic.
    """
    t = _files("transfer/models/models.csv")
    # Els comptes van sobre la taula **sencera**: «quants models creuen família» és una propietat del banc,
    # no de la selecció que miri la UI.
    creuats: Dict[str, int] = {}
    per_model: Dict[str, int] = {}
    for r in t["files"]:
        per_model[str(r.get("model"))] = per_model.get(str(r.get("model")), 0) + 1
        clau = f"{r.get('familia_B')}|{r.get('familia_eta')}"
        creuats[clau] = creuats.get(clau, 0) + 1
    sel = _triar(t["files"], index_R=index_R)
    resum = _peça("transfer/resum.json", ("schema",), "el resum del transfer")
    return {**t, "files": sel, "n_seleccionades": len(sel),
            "per_model": per_model, "creuaments_familia": creuats,
            "familia_B": sorted({r.get("familia_B") for r in t["files"]}),
            "familia_eta": sorted({r.get("familia_eta") for r in t["files"]}),
            "resum": resum}


def repliques() -> Dict[str, Any]:
    """Procedència i rèpliques: `M1R/replica.json` (quantes fonts, quins parells, `max_delta`, si la llavor
    era comuna i si la rèplica està **acreditada** com a independent) i la provenance de cada fitxer del banc.

    El cas R17/R21 viu aquí: dos `index_R` que comparteixen *hash* i, per tant, la mateixa rèplica.
    """
    p = _peça("M1R/replica.json", ("schema", "fonts", "parells"), "les rèpliques de M1R")
    doc = p["doc"]
    parells = doc["parells"]
    provenencia = []
    for rel in ("L1/cf3_comptadors.json", "L1b/resum.json", "L2/resum.json", "L2b/resum.json",
                "M1R/resum.json", "M1R/pareto.json", "pre_b2/meta.json"):
        ruta = _ruta(rel)
        if not ruta.is_file():
            provenencia.append({"rel": CFAST_REL + rel, "hi_ha": False})
            continue
        m = meta_de(ruta)
        provenencia.append({"rel": CFAST_REL + rel, "hi_ha": True, "meta": m,
                            "citables": citable({}, m)})
    return {"schema": doc.get("schema"), "fonts": doc.get("fonts"), "parells": parells,
            "n_parells": len(parells),
            "delta_no_nul": [x for x in parells if (x.get("max_delta") or 0) != 0],
            "acreditades": [x for x in parells if x.get("independent_acreditada")],
            "provenencia": provenencia, "meta": p["meta"], "citables": p["citables"]}


def l2b(index_R: Optional[Any] = None, id_espectre: Optional[Any] = None) -> Dict[str, Any]:
    """`L2b`: el buit 0,1–0,5 MeV i el diagnòstic per espectre.

    El buit és la casella `D` de `L2b/resum.json` entre 0,1 i 0,5 MeV: es llegeix de la llista, no es
    dedueix de les energies. El diagnòstic es filtra per `id` (espectre) i/o `index_R`, i **les dues
    etiquetes del mètode viatgen**: el CSV diu `M1` i el document diu `M1a`; es mostren les dues.

    `index_R` va primer com a la resta de vistes del mòdul, perquè `tota()` les crida totes per posició.
    """
    falten: List[str] = []
    res, e = _tenta(_peça, "L2b/resum.json", ("schema", "E", "D", "total"), "el resum de L2b")
    falten += [e] if e else []
    diag, e = _tenta(_files, "L2b/diagnostic.csv.gz")
    falten += [e] if e else []
    doc = (res or {}).get("doc", {})
    E = doc.get("E") or []
    buits = [{"E_i": E[i], "E_j": E[i + 1], "D": doc.get("D", [None] * (len(E) - 1))[i]}
             for i in range(len(E) - 1)] if E and doc.get("D") else []
    files = (diag or {}).get("files", [])
    sel = [r for r in files if id_espectre is None or r.get("id") in set(_volts(id_espectre))]
    sel = [r for r in sel if index_R is None or _num(r.get("index_R")) in {float(v) for v in _volts(index_R)}]
    return {"schema": doc.get("schema"), "E": E, "percentils": doc.get("percentils"),
            "total": doc.get("total"), "families": doc.get("families"), "buits": buits,
            "diagnostic": sel, "n_diagnostic": len(sel), "n_diagnostic_total": len(files),
            "columnes": (diag or {}).get("columnes"),
            "etiquetes_metode": {"al_csv": sorted({r.get("metode") for r in files}),
                                 "al_document": "M1a",
                                 "nota": "el CSV diu `M1`; `ESP3_CFAST_L2b.md` diu M1a. Les dues viatgen."},
            # Els ids són àncores de `ancores_neudet.ANCORES_CFAST`; la vista els resol amb `docs()` i cita
            # la frase literal. Cap número de línia escrit aquí.
            "citacions": {"retira_0_134": "L1B_RETIRA", "tautologic": "L1_0_134_TAUTOLOGIC",
                          "no_informa": "L1_NO_INFORMA", "buit": "BUIT_0_1_0_5",
                          "tram_feble": "TRAM_FEBLE"},
            "meta": (res or {}).get("meta"), "citables": (res or {}).get("citables"), "falten": falten}


def energia(index_R: Optional[Any] = None) -> Dict[str, Any]:
    """Espectrometria M2/M3: `pre_b2/energia.csv` (M2, M3 dos grups i M3 per tub).

    L'error va en MeV i **no es retalla**: els extrems arriben fins als 315,125 MeV i surten tots. El
    `coef_sigma` és un coeficient de soroll, **no una σ d'una exposició concreta**, i ho diu la vista amb el
    text del document, no amb un càlcul d'aquí.
    """
    falten: List[str] = []
    t = _files("pre_b2/energia.csv")
    sel = _triar(t["files"], index_R=index_R, falten=falten)
    per_metode: Dict[str, int] = {}
    for r in t["files"]:
        per_metode[str(r.get("metode"))] = per_metode.get(str(r.get("metode")), 0) + 1
    return {**t, "files": sel, "n_seleccionades": len(sel), "per_metode": per_metode,
            "familia": sorted({r.get("familia") for r in t["files"]}),
            "forma_mateix": [r for r in sel if r.get("forma_i") != r.get("forma_j")],
            # L'extrem de la taula no es retalla: l'àncora diu fins a on arriba segons neudet.
            "citacions": {"extrems": "PRE_B2_EXTREMS", "li_pendent": "PRE_B2_LI_PENDENT",
                          "agregacio": "PRE_B2_AGGREGACIO"},
            "falten": falten,
            "meta": _peça("pre_b2/meta.json", ("schema",), "pre_b2")["meta"]}


def soroll(index_R: Optional[Any] = None) -> Dict[str, Any]:
    """M3 amb soroll limitat: `pre_b2/soroll/soroll.csv`, amb `limit_ajust` i `error_solver`.

    Aquí els extrems **no** arriben als 315 MeV (el `maxim` es queda molt per sota): ho diu el propi
    fitxer, i la vista ho mostra perquè no sembli que els 315 MeV s'hagin retallat sinó que aquesta taula
    no els contempla.
    """
    falten: List[str] = []
    t = _files("pre_b2/soroll/soroll.csv")
    sel = _triar(t["files"], index_R=index_R, falten=falten)
    return {**t, "files": sel, "n_seleccionades": len(sel),
            "per_metode": sorted({r.get("metode") for r in t["files"]}),
            "limit_ajust_buits": sum(1 for r in t["files"] if r.get("limit_ajust") in ("", None)),
            # El document diu literalment com ensenyar-ho: el coeficient **no** és una σ d'una exposició i
            # `limit_ajust` va separat del coeficient observat. La vista cita, no ho parafraseja.
            "citacions": {"coef": "PRE_B2_COEF", "limit": "PRE_B2_LIMIT_SEPARAT",
                          "judici": "PRE_B2_JUDICI"},
            "falten": falten,
            "meta": _peça("pre_b2/soroll/meta.json", ("schema",), "el soroll de pre_b2")["meta"]}


def _escombra(rel: str, index_R: Optional[Any] = None, hash_: Optional[Any] = None,
              forma: Optional[Any] = None, mostra: int = 200,
              falten: Optional[List[str]] = None) -> Dict[str, Any]:
    """Un CSV gran del banc es recorre **sense carregar-lo tot**: `cf4a/finestres.csv.gz` en té 156.780.

    Torna quantes files hi ha en total, el recompte per `index_R`, `forma` i `vora_MeV` (recomptes, que són
    llegir) i les primeres `mostra` files de la selecció. Les agregacions que sí que són càlcul —percentils,
    medians, el que sigui— les escriu neidet al seu `resum.json` i aquí es llegeixen, no se'n recalcula cap.

    El filtre és el de `_triar`: una columna que la taula no porta **no s'aplica** i s'anota a `falten`,
    perquè una taula esborrada per un filtre que no li correspon es llegeix com a «aquesta R no hi és».
    """
    ruta = _ruta(rel)
    if not ruta.is_file():
        raise Esp3Error(f"cfast: no hi ha {ruta}. {_on_buscar()}")
    abre = gzip.open if ruta.suffix == ".gz" else open
    n = 0
    per_r: Dict[str, int] = {}
    per_forma: Dict[str, int] = {}
    per_vora: Dict[str, int] = {}
    triades: List[Dict[str, str]] = []
    n_tria = 0
    with abre(ruta, "rt", encoding="utf-8", newline="") as f:  # type: ignore[arg-type]
        llegidor = csv.DictReader(f)
        columnes = list(llegidor.fieldnames or [])
        if not columnes:
            raise Esp3Error(f"cfast: {ruta} no té capçalera: no es pot presentar com a taula. {_on_buscar()}")
        for r in llegidor:
            n += 1
            ir, fm, vo = r.get("index_R"), r.get("forma"), r.get("vora_MeV")
            if ir is not None:
                per_r[ir] = per_r.get(ir, 0) + 1
            if fm is not None:
                per_forma[fm] = per_forma.get(fm, 0) + 1
            if vo is not None:
                per_vora[vo] = per_vora.get(vo, 0) + 1
            if _fila_toca(r, index_R, hash_, forma, columnes, falten, rel):
                n_tria += 1
                if len(triades) < mostra:
                    triades.append(dict(r))
    # `n` és tota la taula, `n_tria` les que passa la selecció i `n_seleccionades` les que **es mostren**:
    # les tres xifres són diferents i confondre-les diria mentides sobre quant hi ha.
    return {"rel": CFAST_REL + rel, "columnes": columnes, "n": n, "n_tria": n_tria,
            "n_seleccionades": len(triades),
            "files": triades, "truncat": n_tria > len(triades),
            "per_index_R": {k: per_r[k] for k in sorted(per_r, key=lambda x: int(x))},
            "per_forma": dict(sorted(per_forma.items())),
            "per_vora_MeV": {k: per_vora[k] for k in sorted(per_vora, key=float)},
            "meta": meta_de(ruta)}


def _fila_toca(r: Dict[str, str], index_R: Optional[Any], hash_: Optional[Any], forma: Optional[Any],
               columnes: Sequence[str], falten: Optional[List[str]], taula: str) -> bool:
    """Una fila passa el filtre? Sense filtre en passa qualsevol; un filtre sobre una columna absent no filtra.

    El mateix judici que `_triar`, fila a fila: aquí les files no caben a la memòria i el filtre s'aplica de
    pas, però la regla no canvia —el filtre tria què es mostra, mai no n'hi afegeix ni n'hi treu.
    """
    for clau, valor, clau_fila, volta in (("index_R", index_R, "index_R", _num),
                                          ("hash", hash_, None, _hash_de),
                                          ("forma", forma, "forma", lambda v: str(v))):
        if valor is None:
            continue
        if clau != "hash" and clau not in columnes:
            note = (f"{taula} no porta la columna `{clau}`: el filtre per `{clau}` no s'hi pot aplicar i "
                    f"en surten totes les files (no s'han esborrat en silenci).")
            if falten is not None and note not in falten:
                falten.append(note)
            continue
        volts = {float(v) for v in _volts(valor)} if clau == "index_R" else {str(v) for v in _volts(valor)}
        got = _hash_de(r) if clau_fila is None else volta(r.get(clau_fila))
        if got not in volts:
            return False
    return True


def cf4a(index_R: Optional[Any] = None, hash_: Optional[Any] = None,
         forma: Optional[Any] = None) -> Dict[str, Any]:
    """CF.4a · les **dues finestres** `[0,0001,b)` i `[b,8]` MeV: `cf4a/{finestres,diagnostics}.csv.gz`.

    Les agregacions per família (previst, avaluable, percentils de `G_sostre` del conjunt) i les **definicions**
    de cada columna les escriu neidet a `cf4a/resum.json`; aquí es llegeixen, no se'n recalcula cap. El que sí
    es fa és **escombrar** les dues taules per dir quantes files hi ha i quines toquen la selecció: 156.780
    files no van a la payload, i una «mostra de files» no és el mateix que «totes les files».

    Compte amb `forma`: aquí la columna `forma` de neidet és la **font** (`C_AmBe`, `S_U235_Al27`, …), no la
    forma del detector de `comptatge`. Es diuen igual i no són el mateix; per això `api.cfast_vista` només
    manda la selecció de la pàgina a les vistes del detector.
    """
    falten: List[str] = []
    # L'índex porta `cf4a` des del 22-12-2026 (ESP3-DISS-F01): el resum es llegeix d'allà i se'n comprova
    # el sha256; si la clau desapareix, pel seu camí de sempre. `registres` no té cap entrada de CF.4a per
    # candidat (les seves files són per geometria i resposta).
    ix, e_ix = _tenta(index_cf4a)
    if e_ix:
        falten.append(e_ix)
    res_rel = "cf4a/resum.json"
    if ix and ix["hi_ha"]:
        res_rel = ix["fitxer"][len(CFAST_REL):]
        if not ix["sha256_ok"]:
            falten.append(f"el sha256 de {ix['fitxer']} no és el de `index.json#cf4a` (el fitxer és "
                          f"{ix['sha256'][:12]}…, l'índex diu {str(ix['ref']['sha256'])[:12]}…): el resum pot ser "
                          f"d'una altra versió que l'índex.")
    res = _peça(res_rel, ("schema", "definitions", "familia", "n_files"), "el resum de CF.4a")
    # La provenance d'aquesta fase no és un `resum.meta.json` sinó un `meta.json` de carpeta, i és ell qui
    # porta les voras i les lectures. Sense ell la xifra no és citable, i aquí no s'inventa: es diu.
    met = _tenta(_peça, "cf4a/meta.json", ("schema", "extra", "git"), "el meta de CF.4a")
    if met[1]:
        falten.append(met[1])
    extra = (met[0] or {}).get("doc", {}).get("extra") or {}
    fin = _tenta(_escombra, "cf4a/finestres.csv.gz", index_R, hash_, forma, 200, falten)
    dia = _tenta(_escombra, "cf4a/diagnostics.csv.gz", index_R, hash_, forma, 200, falten)
    for v, e in (fin, dia):
        if e:
            falten.append(e)
    return {"index_cf4a": ix, "schema": res["doc"]["schema"], "definicions": res["doc"]["definitions"],
            "familia": res["doc"]["familia"], "control_ordre8": res["doc"].get("control_ordre8"),
            "n_files": res["doc"].get("n_files"), "masses_excloses": {"B0": res["doc"].get("masses_excloses_B0"),
                                                                      "B1": res["doc"].get("masses_excloses_B1")},
            "voras_MeV": extra.get("voras"), "lectures": extra.get("lectures"),
            "comunes_15_vores": res["doc"].get("comunes_15_vores"),
            "no_comunes_15_vores": res["doc"].get("no_comunes_15_vores"),
            "ideal_per_forma_vora": res["doc"].get("ideal_per_forma_vora"),
            "finestres": fin[0], "diagnostics": dia[0], "falten": falten,
            "n": (fin[0] or {}).get("n"), "n_tria": (fin[0] or {}).get("n_tria"),
            "n_seleccionades": (fin[0] or {}).get("n_seleccionades"),
            # Aquí el propi `meta.json` **és** el registre de provenance (porta `git`), no un `meta` dins su.
            "meta": met[0]["doc"] if met[0] else None,
            "citables": citable(res["doc"], met[0]["doc"] if met[0] else None)}


def cf4c(index_R: Optional[Any] = None, hash_: Optional[Any] = None,
         forma: Optional[Any] = None) -> Dict[str, Any]:
    """CF.4c · **comptes aleatoris**: `cf4c/comptes.csv.gz` i `cf4c/interpolacio.csv`.

    Els percentils (`mediana`, `p90`, `max`) de `biaix`, `sigma`, `rmse`… els escriu neidet a `cf4c/resum.json`
    per metode i `N_font`; aquí no es torna a calcular res. El `meta.json` porta la **llavor** i el generador
    d'aleatoris, que és el que faltava per dir d'on venien aquests comptes.

    El mateix avís que a `cf4a`: el `forma` d'aquestes files és la **font**, no la forma del detector.
    """
    falten: List[str] = []
    res = _peça("cf4c/resum.json", ("schema", "comptes", "interpolacio"), "el resum de CF.4c")
    com = _tenta(_escombra, "cf4c/comptes.csv.gz", index_R, hash_, forma, 200, falten)
    if com[1]:
        falten.append(com[1])
    interp = _tenta(_files, "cf4c/interpolacio.csv")
    if interp[1]:
        falten.append(interp[1])
    # La taula d'interpolació en té 9.720 i, sencera, seria mig megabyte de payload per a una taula que la
    # vista ensuma amb els percentils de neidet. Es retalla i **es diu**: `n` segueix sendo el del fitxer sencer.
    if interp[0]:
        interp = ({**interp[0], "files": interp[0]["files"][:INTERP_MOSTRA],
                   "truncat": interp[0]["n"] > INTERP_MOSTRA}, interp[1])
    met = _tenta(_peça, "cf4c/meta.json", ("schema", "extra"), "el meta de CF.4c")
    if met[1]:
        falten.append(met[1])
    extra = (met[0] or {}).get("doc", {}).get("extra") or {}
    return {"schema": res["doc"]["schema"], "comptes_resum": res["doc"]["comptes"],
            "interpolacio_resum": res["doc"]["interpolacio"],
            "interpolacio": interp[0], "comptes": com[0],
            "N_font": extra.get("N_font"), "repliques": extra.get("repliques"),
            "llavor": extra.get("llavor"), "generador": extra.get("generador"),
            "warnings": (met[0] or {}).get("doc", {}).get("warnings"),
            "falten": falten,
            "n": (com[0] or {}).get("n"), "n_tria": (com[0] or {}).get("n_tria"),
            "n_seleccionades": (com[0] or {}).get("n_seleccionades"),
            "meta": met[0]["doc"] if met[0] else None,
            "citables": citable(res["doc"], met[0]["doc"] if met[0] else None)}


def index_cf4a() -> Dict[str, Any]:
    """`disseny/cfast/simui/index.json#cf4a`: la referència de neidet a `cf4a/resum.json` (fitxer, meta, `sha256`).

    La clau hi és des del 22-12-2026 (neudet `438b53ab`, ESP3-DISS-F01): CF.4a es llegeix **d'aquí** (no de
    `registres`, on no hi és per candidat). Si un dia deixa d'ho ser, `hi_ha` és fals i el motiu diu on mirar:
    CF.4a torna a llegir-se pel seu camí.
    El `sha256` es comprova contra el fitxer: si no quadra, ho diu (el resum pot ser d'una altra versió).
    """
    ruta = _ruta("simui/" + INDEX_REL)
    if not ruta.is_file():
        return {"hi_ha": False, "ref": None,
                "motiu": f"no hi ha {ruta}: CF.4a es llegeix directament de `disseny/cfast/cf4a/`."}
    d = _carrega_json(ruta, "l'índex de la Galeria C-FAST")
    ref = d.get("cf4a")
    if ref is None:
        return {"hi_ha": False, "ref": None,
                "motiu": f"{ruta} no porta `cf4a` (claus: {sorted(d)}): el resum de CF.4a es llegeix "
                         f"directament de `disseny/cfast/cf4a/`. Qui escriu la clau és "
                         f"`scripts/espectro/esp3_cfast_index.py` de neudet."}
    manca = [k for k in ("fitxer", "sha256") if not isinstance(ref, dict) or not isinstance(ref.get(k), str)]
    if manca:
        raise Esp3Error(f"cfast: `cf4a` de {ruta} no porta {manca} com a cadena (hi ha "
                        f"{sorted(ref) if isinstance(ref, dict) else type(ref).__name__}). Qui l'escriu és "
                        f"`scripts/espectro/esp3_cfast_index.py` de neidet; la UI no n'endevina el camí.")
    rel = Path(ref["fitxer"])
    if rel.is_absolute() or ".." in rel.parts or not str(rel).startswith(CFAST_REL):
        raise Esp3Error(f"cfast: `cf4a.fitxer`={ref['fitxer']!r} de {ruta} no és un camí relatiu dins de "
                        f"`{CFAST_REL}`; no s'obre.")
    fit = DES.neudet_root() / rel
    if not fit.is_file():
        raise Esp3Error(f"cfast: `cf4a.fitxer` de {ruta} apunta a {fit}, que no hi és. {_on_buscar()}")
    sha = hashlib.sha256(fit.read_bytes()).hexdigest()
    return {"hi_ha": True, "ref": ref, "fitxer": ref["fitxer"], "sha256": sha,
            "sha256_ok": sha == ref["sha256"],
            "meta_rel": ref.get("meta") if isinstance(ref.get("meta"), str) else None,
            "motiu": None}


def _finit_i0(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _forma_i0(m: Any) -> Optional[Tuple[int, ...]]:
    """La forma d'una matriu imbricada, o `None` si és irregular o té valors no finits. No copia res."""
    if _finit_i0(m):
        return ()
    if not isinstance(m, list) or not m:
        return None
    fills = [_forma_i0(x) for x in m]
    if any(f is None for f in fills) or len(set(fills)) != 1:
        return None
    return (len(m),) + fills[0]


def valida_mapa_i0(d: Any) -> List[str]:
    """Els problemes del mapa I0 contra el contracte §9.2 (`contracte_s92.mapa_i0`); llista buida = vàlid.

    Mirall de lectura, no de construcció: comprova esquema, eixos, energies, capes (les cinc del contracte, les
    que hi hagin), talls XY/XZ/YZ amb la forma `(n_a, n_b, n_E)`, valors finits, `coord_cm` com a node de l'eix,
    i hash del motor, generador (que no sigui un RNG), mètode i llavor. No normalitza ni recalcula res.
    """
    err: List[str] = []
    if not isinstance(d, dict):
        return [f"el mapa no és un objecte JSON (és {type(d).__name__})"]
    if not (isinstance(d.get("schema"), str) and re.fullmatch(r"neudet_cfast_i0_v[0-9]+", d["schema"])):
        err.append(f"`schema`={d.get('schema')!r}: ha de ser `neudet_cfast_i0_v<N>`")
    eixos = d.get("eixos")
    ex: Dict[str, List[float]] = {}
    if not isinstance(eixos, dict):
        err.append("`eixos`: ha de ser {x, y, z}")
    else:
        for k in ("x", "y", "z"):
            v = eixos.get(k)
            if not isinstance(v, list) or not v or not all(_finit_i0(a) for a in v):
                err.append(f"`eixos.{k}`: llista no buida de nombres finits")
            else:
                ex[k] = v
    E = d.get("energies_MeV")
    if not isinstance(E, list) or not E or not all(_finit_i0(a) for a in E):
        err.append("`energies_MeV`: llista no buida de nombres finits")
        E = None
    for k in ("hash_motor", "generador", "metode"):
        if not (isinstance(d.get(k), str) and d[k].strip()):
            err.append(f"`{k}`: cadena no buida (no {d.get(k)!r})")
    if isinstance(d.get("generador"), str) and d["generador"].strip().lower() in I0_RNG_CONEGUTS:
        err.append(f"`generador`={d['generador']!r} és un generador d'aleatoris, no el del dissenyador: va a `rng`")
    ll = d.get("llavor")
    if isinstance(ll, bool) or not isinstance(ll, int):
        err.append(f"`llavor`: enter (no {ll!r})")
    if "rng" in d and not (isinstance(d["rng"], str) and d["rng"].strip()):
        err.append("`rng`: si hi és, cadena no buida")
    capes = d.get("capes")
    if not isinstance(capes, list) or not capes:
        err.append("`capes`: cal almenys una")
        return err
    vistes = set()
    for c in capes:
        nom = c.get("nom") if isinstance(c, dict) else None
        if nom not in I0_CAPES:
            err.append(f"capa {nom!r}: ha de ser una de {list(I0_CAPES)}")
            continue
        if nom in vistes:
            err.append(f"capa {nom!r} repetida")
        vistes.add(nom)
        if not (isinstance(c.get("normalitzacio"), str) and c["normalitzacio"].strip()):
            err.append(f"capa {nom}: `normalitzacio` ha de ser una cadena no buida")
        talls = c.get("talls")
        if not isinstance(talls, dict) or not talls or not set(talls) <= set(I0_TALLS):
            err.append(f"capa {nom}: `talls` ha de ser un subconjunt no buit de {list(I0_TALLS)}")
            continue
        for t, dades in talls.items():
            if not isinstance(dades, dict) or "mides" not in dades:
                err.append(f"capa {nom}, tall {t}: ha de portar `mides` i `coord_cm`")
                continue
            if len(ex) == 3 and E is not None:
                a, b = (t[0].lower(), t[1].lower())
                esperada = (len(ex[a]), len(ex[b]), len(E))
                forma = _forma_i0(dades["mides"])
                if forma != esperada:
                    err.append(f"capa {nom}, tall {t}: forma {forma} (o valors no finits) ≠ {esperada}")
            co = dades.get("coord_cm")
            if not _finit_i0(co):
                err.append(f"capa {nom}, tall {t}: `coord_cm` ha de ser un nombre finit")
            elif I0_EIX_COORD[t] in ex and co not in ex[I0_EIX_COORD[t]]:
                err.append(f"capa {nom}, tall {t}: `coord_cm`={co} no és un node de l'eix {I0_EIX_COORD[t]}")
    return err


def _i0_ruta() -> Tuple[Path, str]:
    """On és el mapa I0: `SIMUI_I0_MAPA` (camí explícit, fora de git) o `disseny/cfast/i0/mapa.json`."""
    import os
    ex = os.environ.get(I0_ENV_MAPA, "").strip()
    if ex:
        return Path(ex).expanduser(), f"${I0_ENV_MAPA}"
    return _ruta(I0_REL), CFAST_REL + I0_REL


def _i0_esperat(ruta: Path) -> Tuple[Optional[str], Optional[int], Optional[str]]:
    """El sha256 (i els bytes) que s'espera del mapa, i d'on surt: `SIMUI_I0_SHA256` o, si no, el punter que neidet
    escriu a `ombra.json#meta.fitxers.mapa_json` (al costat del mapa; `mapa.json` no porta el seu propi sha256)."""
    import os
    v = os.environ.get(I0_ENV_SHA256, "").strip().lower()
    if v:
        if not re.fullmatch(r"[0-9a-f]{%d,64}" % I0_SHA256_MIN, v):
            raise Esp3Error(f"{I0_ENV_SHA256}={v!r}: ha de ser un sha256 hexadecimal de {I0_SHA256_MIN} a 64 "
                            f"caràcters (el que neidet cita a `ombra.json#meta.fitxers`/PLA_I0.md).")
        return v, None, f"${I0_ENV_SHA256}"
    ombra = ruta.parent / I0_OMBRA
    if not ombra.is_file():
        return None, None, None
    d = _carrega_json(ombra, "el punter del mapa I0 (ombra.json)")
    ref = ((d.get("meta") or {}).get("fitxers") or {}).get("mapa_json") if isinstance(d, dict) else None
    sha = ref.get("sha256") if isinstance(ref, dict) else None
    if not (isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha)):
        raise Esp3Error(f"{ombra}: `meta.fitxers.mapa_json.sha256` ha de ser un sha256 de 64 hexadecimals "
                        f"(és {sha!r}); és el camp on neidet en cita el sha256 del mapa.")
    nb = ref.get("bytes")
    return sha, nb if isinstance(nb, int) and not isinstance(nb, bool) else None, f"{I0_OMBRA}#meta.fitxers.mapa_json"


def _i0_estat(ruta: Path) -> Dict[str, Any]:
    """L'estat «provisional» del mapa, **tal com neidet el declara**: `ombra.json#provisional` (booleà, al costat del
    mapa). `True` → provisional; `False` → neidet ja no el marca; sense fitxer o sense la clau → `None` (no declarat:
    no se suposa cap valor). Un valor que no és booleà s'atura. La UI no fixa mai aquest estat."""
    ombra = ruta.parent / I0_OMBRA
    if not ombra.is_file():
        return {"provisional": None, "provisional_marca": I0_ESTAT_NO_DECLARAT,
                "provisional_font": f"cap {I0_OMBRA} al costat del mapa ({ombra})"}
    d = _carrega_json(ombra, "el punter del mapa I0 (ombra.json)")
    v = d.get("provisional") if isinstance(d, dict) else None
    if v is None:
        return {"provisional": None, "provisional_marca": I0_ESTAT_NO_DECLARAT,
                "provisional_font": f"{I0_OMBRA} no porta `provisional` (claus: "
                                    f"{sorted(d) if isinstance(d, dict) else type(d).__name__})"}
    if not isinstance(v, bool):
        raise Esp3Error(f"{ombra}: `provisional` ha de ser un booleà (és {v!r}); és el camp on neidet marca "
                        f"l'estat del mapa I0. La UI no l'endevina.")
    return {"provisional": v, "provisional_marca": I0_PROVISIONAL if v else I0_DEFINITIU,
            "provisional_font": f"{I0_OMBRA}#provisional"}


def i0(index_R: Optional[Any] = None) -> Dict[str, Any]:
    """Mapa invers I0, validat contra el contracte §9.2 i amb el **sha256 comprovat**; mai es dibuixa si no passa.

    Cerca `SIMUI_I0_MAPA` (el mapa real és fora de git) o `disseny/cfast/i0/mapa.json`. L'estat provisional el
    llegeix de neidet (`_i0_estat`, `ombra.json#provisional`), no el fixa. Si hi ha sha256 esperat (`SIMUI_I0_SHA256`, complet o
    prefix ≥ 16) i no coincideix, el mapa **no s'envia**; si no n'hi ha, es diu «no verificat». Un mapa que no passa
    el validador tampoc no s'envia. `index_R` s'ignora: el mapa és de l'espai, no d'una R.
    """
    ruta, rel = _i0_ruta()
    base = {"rel": rel, "talls": list(I0_TALLS), "capes_contracte": list(I0_CAPES)}
    if not ruta.is_file():
        base.update({"provisional": None, "provisional_marca": I0_ESTAT_NO_DECLARAT,
                     "provisional_font": "no hi ha mapa"})
        return {**base, "hi_ha": False, "valid": None, "n": 0, "problemes": [],
                "falten": [f"no hi ha {ruta}: el mapa I0 el genera neidet (mentre és provisional, a la branca "
                           f"agent/ESP3-DISS-F01, fora de git) i no és on la UI el cerca. Passa'n el camí a `{I0_ENV_MAPA}` (i el sha256 "
                           f"que en cita neidet a `{I0_ENV_SHA256}`). {_on_buscar()}"]}
    base.update(_i0_estat(ruta))
    esperat, bytes_esp, font_sha = _i0_esperat(ruta)
    st = ruta.stat()
    clau = (str(ruta), st.st_mtime_ns, st.st_size)
    if clau not in _I0_CACHE:
        _I0_CACHE.clear()
        brut = ruta.read_bytes()
        _I0_CACHE[clau] = {"sha": hashlib.sha256(brut).hexdigest(), "d": _carrega_json(ruta, "el mapa invers I0")}
    sha, d = _I0_CACHE[clau]["sha"], _I0_CACHE[clau]["d"]
    sha_ok = None if esperat is None else (sha.startswith(esperat) and bytes_esp in (None, st.st_size))
    base.update({"sha256": sha, "sha256_esperat": esperat, "sha256_font": font_sha, "sha256_ok": sha_ok,
                 "bytes": st.st_size})
    meta = d.get("meta") if isinstance(d.get("meta"), dict) else meta_de(ruta)
    if sha_ok is False:
        return {**base, "hi_ha": True, "valid": False, "n": 0, "meta": meta,
                "problemes": [f"sha256 del fitxer {sha} ({st.st_size} bytes) ≠ l'esperat {esperat}"
                              f"{'' if bytes_esp is None else f' ({bytes_esp} bytes)'}: no és el mapa que neidet cita"],
                "falten": [f"{ruta} no coincideix amb el sha256 de {font_sha}; no es dibuixa. Demana a neidet "
                           f"el fitxer i el sha256 vigents."]}
    prob = valida_mapa_i0(d)
    if prob:
        return {**base, "hi_ha": True, "valid": False, "n": 0, "problemes": prob, "meta": meta,
                "schema": d.get("schema") if isinstance(d, dict) else None,
                "falten": [f"{ruta} no passa el validador del contracte §9.2 ({len(prob)} problemes); no es "
                           f"dibuixa. Qui l'escriu és `neudet.disseny.contracte_s92.mapa_i0`."]}
    presents = [c["nom"] for c in d["capes"]]
    falten = []
    if sha_ok is None:
        falten.append(f"sha256 NO verificat: cap valor esperat (`{I0_ENV_SHA256}` ni `{I0_OMBRA}` al costat del mapa); el del fitxer és {sha}.")
    if len(presents) < len(I0_CAPES):
        falten.append(f"el mapa té {len(presents)} de les {len(I0_CAPES)} capes del contracte; falten "
                      f"{[c for c in I0_CAPES if c not in presents]}.")
    return {**base, "hi_ha": True, "valid": True, "problemes": [], "schema": d["schema"],
            "eixos": d["eixos"], "energies_MeV": d["energies_MeV"], "capes": d["capes"], "n": len(d["capes"]),
            "capes_presents": presents, "capes_absents": [c for c in I0_CAPES if c not in presents],
            "hash_motor": d["hash_motor"], "generador": d["generador"], "metode": d["metode"],
            "llavor": d["llavor"], "rng": d.get("rng"), "meta": meta, "falten": falten}


# ── talls I0 amb els tubs dels candidats del demo (LAB-CFAST-NIT5) ─────────────────────────────────────────
#: On són els candidats: `SIMUI_DEMO_CAMPANYES` (carpeta explícita) o `NEUDET_ROOT/disseny/campanyes`. Mentre el demo
#: ESP3-DISS-F01 no és a `main` de neudet, són al worktree de la branca `agent/ESP3-DISS-F01`.
I0_ENV_DEMO = "SIMUI_DEMO_CAMPANYES"
CAMPANYES_REL = "disseny/campanyes"
#: Una campanya és «del demo» si el seu `campanya.yaml` ho declara al `resum` (comença per «DEMO»): la UI no en fixa els ids.
I0_DEMO_MARCA = "DEMO"
#: El candidat amb què comença la vista (ordre del coordinador del núvol, 22-12-2026); la resta, pel seu ordre natural.
I0_CAND_INICIAL = "INV_B3_K4"
#: «Els resultats del demo no són finals fins a la reavaluació a 2·10⁶» (coordinador del núvol, 22-12-2026). Cap fitxer de
#: neudet no declara aquest N de referència: és una constant de la UI, escrita aquí amb la font, i es llista a `falten`.
N_FINAL_DEMO = 2_000_000
#: l'eix del tub quan el sidecar no el porta: contracte FLEX-O de `src/neudet/disseny/candidat.py` («per defecte z»).
EIX_PER_DEFECTE = "z"
EIX_FONT = "src/neudet/disseny/candidat.py (FLEX-O: `eix` x | y | z, per defecte z; el sidecar el porta només si no és z)"
CAND_TUB_COTES = ("Rcan", "LMother", "Lactive", "Lpassive")
_CAND_CACHE: Dict[Tuple[str, int, int], Dict[str, Any]] = {}


def _demo_arrel() -> Tuple[Path, str]:
    import os
    ex = os.environ.get(I0_ENV_DEMO, "").strip()
    if ex:
        return Path(ex).expanduser(), f"${I0_ENV_DEMO}"
    return DES.neudet_root() / CAMPANYES_REL, "NEUDET_ROOT/" + CAMPANYES_REL


def _es_demo(yaml_: Path) -> bool:
    """La campanya es declara del demo al `resum:` del seu yaml (lectura de text, sense interpretar res més)."""
    try:
        for línia in yaml_.read_text(encoding="utf-8").splitlines():
            if línia.startswith("resum:"):
                return línia.split(":", 1)[1].strip().strip("'\"").startswith(I0_DEMO_MARCA)
    except OSError:
        return False
    return False


def _domini_de(yaml_: Path, falten: List[str]) -> Optional[Dict[str, Any]]:
    """`domini` del `campanya.yaml` (bloc, forat, restriccions, font): és el que neudet declara com a zona prohibida."""
    try:
        import yaml
        d = yaml.safe_load(yaml_.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 — es diu, no es calla
        falten.append(f"{yaml_}: no s'ha pogut llegir el domini ({exc}); les zones prohibides no es dibuixen.")
        return None
    dom = d.get("domini") if isinstance(d, dict) else None
    ok = (isinstance(dom, dict) and isinstance(dom.get("bloc"), dict)
          and isinstance(dom["bloc"].get("mides_cm"), list) and len(dom["bloc"]["mides_cm"]) == 3
          and all(_finit_i0(a) for a in dom["bloc"]["mides_cm"]))
    if not ok:
        falten.append(f"{yaml_}: `domini.bloc.mides_cm` ha de ser [x, y, z] finits; les zones prohibides no es dibuixen.")
        return None
    return {"bloc": dom["bloc"], "restriccions": dom.get("restriccions") or {}, "font": dom.get("font") or {},
            "font_fitxer": str(yaml_)}


def _cands_de(ruta: Path, camp: str, etapa: str, cat: Dict[str, Dict[str, Any]],
              problemes: List[str]) -> List[Dict[str, Any]]:
    """Els candidats d'un `resultats_tub.json`: només s'hi llegeix (x, y, z, tipus, eix, eps, sig, n); res no es calcula."""
    st = ruta.stat()
    clau = (str(ruta), st.st_mtime_ns, st.st_size)
    if clau not in _CAND_CACHE:
        if len(_CAND_CACHE) > 400:
            _CAND_CACHE.clear()
        _CAND_CACHE[clau] = _carrega_json(ruta, "els resultats d'un candidat")
    d = _CAND_CACHE[clau]
    E = d.get("energies_MeV") if isinstance(d, dict) else None
    if not (isinstance(E, list) and E and all(_finit_i0(a) for a in E)) or not isinstance(d.get("candidats"), dict):
        problemes.append(f"{ruta}: cal `energies_MeV` (llista de nombres finits) i `candidats` (objecte)")
        return []
    sortida = []
    for h, c in d["candidats"].items():
        tubs = c.get("tubs") if isinstance(c, dict) else None
        n = c.get("n") if isinstance(c, dict) else None
        if not (isinstance(tubs, list) and tubs and isinstance(n, int) and not isinstance(n, bool)):
            problemes.append(f"{ruta}#{h}: cal `tubs` (llista no buida) i `n` (enter); és {n!r}")
            continue
        fets, mal = [], None
        for t in tubs:
            if not (isinstance(t, dict) and all(_finit_i0(t.get(k)) for k in ("x", "y", "z")) and isinstance(t.get("tipus"), str)
                    and all(isinstance(t.get(k), list) and len(t[k]) == len(E) and all(_finit_i0(a) for a in t[k])
                            for k in ("eps", "sig"))):
                mal = f"{ruta}#{h}: tub {t.get('i') if isinstance(t, dict) else t!r}: calen x, y, z finits, `tipus` i `eps`/`sig` amb {len(E)} valors"
                break
            eix = t.get("eix")
            if eix is not None and eix not in ("x", "y", "z"):
                mal = f"{ruta}#{h}: tub {t.get('i')}: `eix` ha de ser x, y o z (és {eix!r})"
                break
            cot = cat.get(t["tipus"])
            fets.append({"i": t.get("i"), "x": t["x"], "y": t["y"], "z": t["z"], "tipus": t["tipus"],
                         "eix": eix or EIX_PER_DEFECTE, "eix_declarat": eix is not None,
                         "he3_atm": t.get("he3_atm"), "eps": t["eps"], "sig": t["sig"],
                         "cotes": None if cot is None else {k: cot[k] for k in CAND_TUB_COTES if k in cot}})
        if mal:
            problemes.append(mal)
            continue
        sortida.append({"id": f"{camp}/{etapa}/{h}", "campanya": camp, "etapa": etapa, "hash": h, "nom": c.get("nom"),
                        "ronda": c.get("ronda"), "n": n, "pareto_rang": c.get("pareto_rang"), "robusta": c.get("robusta"),
                        "energies_MeV": E, "font": d.get("font"), "motor": d.get("motor"), "tubs": fets,
                        "rel": f"{camp}/etapes/{etapa}/resultats_tub.json"})
    return sortida


def i0_candidats(index_R: Optional[Any] = None) -> Dict[str, Any]:
    """Els candidats del demo (tubs: x, y, z, tipus, eix, amb les cotes del catàleg i la N de cada figura), per
    superposar-los als talls del mapa I0. **Només lectura**: res es calcula; el que falta es llista per a neudet.

    Cerca `SIMUI_DEMO_CAMPANYES` o `NEUDET_ROOT/disseny/campanyes/<campanya>/etapes/<etapa>/resultats_tub.json`, només a les
    campanyes que el seu `campanya.yaml` declara del demo (`resum` que comença per «DEMO»). `index_R` s'ignora.
    """
    arrel, font = _demo_arrel()
    falten: List[str] = []
    problemes: List[str] = []
    patró = f"{arrel}/<campanya>/campanya.yaml (resum «{I0_DEMO_MARCA}…») + <campanya>/etapes/<etapa>/resultats_tub.json"
    base: Dict[str, Any] = {"arrel": str(arrel), "arrel_font": font, "buscat": patró, "n_final": N_FINAL_DEMO,
                            "n_final_font": "coordinador del núvol, 22-12-2026 (cap fitxer de neudet no declara l'N final)",
                            "eix_font": EIX_FONT, "inicial": I0_CAND_INICIAL, "inicial_final": None}
    camps = _camps_demo(arrel)
    if not camps:
        return {**base, "hi_ha": False, "n": 0, "candidats": [], "campanyes": {}, "problemes": [],
                "falten": [f"cap candidat del demo: no hi ha {arrel} o cap `campanya.yaml` que hi declari `resum: '{I0_DEMO_MARCA}…'`. "
                           f"Els candidats del demo ESP3-DISS-F01 són a la branca agent/ESP3-DISS-F01 (fora de main); passa'n la carpeta "
                           f"`campanyes/` a `{I0_ENV_DEMO}`."]}
    cat = _catalog_tubs(falten)
    cands: List[Dict[str, Any]] = []
    campanyes: Dict[str, Any] = {}
    for cd in camps:
        yaml_ = cd / "campanya.yaml"
        resum = next((l.split(":", 1)[1].strip().strip("'\"") for l in yaml_.read_text(encoding="utf-8").splitlines()
                      if l.startswith("resum:")), "")
        ava = cd / "resultats" / "avaluacio.json"
        avis = None
        if ava.is_file():
            a = _carrega_json(ava, "l'avaluació d'una campanya")
            avis = a.get("avis") if isinstance(a, dict) else None
        campanyes[cd.name] = {"resum": resum, "domini": _domini_de(yaml_, falten), "avis_avaluacio": avis}
        for rt in sorted((cd / "etapes").glob("*/resultats_tub.json")):
            cands += _cands_de(rt, cd.name, rt.parent.name, cat, problemes)
    # «cerca» o «reavaluació»: ho diu la N de la figura contra l'N de referència, no el nom de la campanya.
    # Quan arribi una campanya de Geant4 del demo (N=400k) no és una xifra «no final» de la xarxa, és un altre
    # motor: s'etiquetarà pel `motor`, no per N (fila al TAULER, 22-12-2026).
    for c in cands:
        c["fase"] = "reavaluació" if c["n"] >= N_FINAL_DEMO else "cerca"
    # La reavaluació de l'inicial és la del demo que acaba per l'etapa inicial i ja ha arribat a l'N de
    # referència (avui `dis_f4_reserva/RES2_INV_B3_K4`); neudet no ho declara, ho dedueix la UI per suffix.
    inicial_final = next((c["id"] for c in cands
                          if c["etapa"].endswith(I0_CAND_INICIAL) and c["fase"] == "reavaluació"), None)
    cands.sort(key=lambda c: (c["etapa"] != I0_CAND_INICIAL, c["campanya"], c["etapa"], c["hash"]))
    sense_cotes = sorted({t["tipus"] for c in cands for t in c["tubs"] if t["cotes"] is None})
    if sense_cotes:
        falten.append(f"tipus de tub sense cotes al catàleg (es dibuixen com a punt): {sense_cotes}. Qui l'escriu és {CATALOG_REL} de neudet.")
    if any(not t["eix_declarat"] for c in cands for t in c["tubs"]):
        falten.append(f"els `resultats_tub.json` no porten `eix` per tub: s'hi llegeix «{EIX_PER_DEFECTE}» pel contracte ({EIX_FONT}). "
                      f"Neudet hauria d'escriure'l explícit perquè la UI no l'hagi de suposar.")
    falten.append("zones prohibides: el `campanya.yaml` dóna `bloc.mides_cm`, `forat_cm`, `marge_bloc_cm` i `r_min_font_cm`, però no el centre del bloc "
                  "ni l'eix del forat: la UI dibuixa el bloc centrat a l'origen (com la graella del mapa) i el forat al llarg de z, amb radi "
                  "`forat_cm` (la `meta.correccio` del mapa diu «forat_r = forat_cm»). Neudet hauria de declarar-ho.")
    falten.append("`eps` i `sig` de `resultats_tub.json` no porten unitat ni definició (només `deteccio`, `sig_tipus`); la UI els mostra tal com són. "
                  "`eps_mitja` del candidat no és al fitxer: no es mostra.")
    falten.append("el mapa porta una sola posició per tall (`coord_cm`: XY z=0, XZ y=−0,5, YZ x=−0,5); el camp 3D és a `camp_mapa.npz` (fora del contracte §9.2): "
                  "sense ell no hi ha selector de posició del tall. Neudet hauria de declarar-hi més posicions si es volen.")
    falten.append("«el millor directe» no és a cap fitxer (`avaluacio.json#avis` diu «una llavor; no estableix quin mètode és millor»): la UI no en tria "
                  "cap, el tries al selector de candidat.")
    falten.append(f"l'N final de la reavaluació ({N_FINAL_DEMO:,}".replace(",", ".") + ") no és a cap fitxer de neudet: és una constant de la UI "
                  "(ordre del coordinador, 22-12-2026). Neudet hauria de declarar-lo (p. ex. `n_final` al `campanya.yaml`).")
    falten.append("quin candidat és la reavaluació de l'inicial no ho declara cap fitxer: la UI ho dedueix per "
                  f"suffix (`{I0_CAND_INICIAL}`) i N ≥ {N_FINAL_DEMO:,}".replace(",", ".") + ". Neudet hauria de declarar-ho "
                  "(p. ex. `reavaluacio_de` al `resultats_tub.json`).")
    return {**base, "inicial_final": inicial_final, "hi_ha": bool(cands), "n": len(cands), "candidats": cands,
            "campanyes": campanyes, "problemes": problemes, "falten": falten}


# ── el demo ESP3-DISS-F01, pas «Demo» (LAB-CFAST) ───────────────────────────────────────────────────────
#: Els exports del dissenyador del demo: `disseny/cfast/dis/<nom>/candidats.json`. La UI no en fixa els noms:
#: surten **tots** els directoris amb `candidats.json` que hi ha sota `dis/`.
DEMO_DIS_REL = "disseny/cfast/dis"
#: El document del demo (§9.3). El text **no es copia aquí**: es cita per àncora (`ANCORES_CFAST`), amb el
#: `fitxer:línia` que `ancores_neudet` resol contra neidet. Aquí només hi ha el camí, per enllaçar-lo.
DEMO_DOC_REL = "docs/site/espectrometria/ESP3_DISSENY_INVERS.md"
#: Les àncores del demo que la pàgina cita literals: què és O, i «Què no demostra».
DEMO_DOC_ANCORES = ("DEMO_O_MEV", "DEMO_QUENOC")
#: Els resultats del demo que ja no són «cap xifra final»: la reavaluació a 2·10⁶ i la verificació a Geant4
#: són motors diferents, i cada columna de la taula porta el `motor` que neidet escriu, no la seva N (ordre
#: d'Albert, 22-12-2026: «etiqueta-la pel motor, no per N»).
DEMO_N_CERCA_REL = "sense_verificacio.N"


def _camps_demo(arrel: Path) -> List[Path]:
    """Les carpetes de `disseny/campanyes/` que el seu `campanya.yaml` declara del demo (`resum` que comença
    per «DEMO»). Cap id de campanya s'escriu aquí: el que n'escriu neudet surt."""
    return sorted(p.parent for p in arrel.glob("*/campanya.yaml") if _es_demo(p)) if arrel.is_dir() else []


def _num_demo(d: Any, clau: str) -> Optional[float]:
    """Un nombre finit del diccionari, o `None` si no hi és. No es converteix res."""
    return float(d[clau]) if isinstance(d, dict) and _finit_i0(d.get(clau)) else None


def _camp_de_procedencia(reg: Dict[str, Any], camps: Sequence[Path], nom: str,
                         falten: List[str]) -> Optional[Path]:
    """La campanya d'origen del candidat: el `fitxer` que `registre.procedencia` declara
    (`disseny/campanyes/<id>/resultats/…`) diu quina és; la UI no ho dedueix del nom de l'export."""
    prov = reg.get("procedencia")
    fitxer = prov.get("fitxer") if isinstance(prov, dict) else None
    if not isinstance(fitxer, str) or not fitxer:
        falten.append(f"{nom}: `registre.procedencia.fitxer` no hi és — sense ell no es pot llegir l'avaluació "
                      f"ni el domini del candidat. Qui ho escriu és l'export del dissenyador (`{DEMO_DIS_REL}/<nom>/candidats.json`).")
        return None
    for c in camps:
        if f"/{c.name}/" in fitxer or fitxer.endswith("/" + c.name):
            return c
    falten.append(f"{nom}: `registre.procedencia.fitxer` = {fitxer!r} no cau a cap campanya del demo "
                  f"({[c.name for c in camps] or 'cap una'}): l'avaluació i el domini no es poden llegir.")
    return None


def _fila_avaluacio(camp: Optional[Path], exp: Dict[str, Any], falten: List[str]
                    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """La fila d'`avaluacio.json` d'aquest candidat, i la clau amb què s'ha trobat. S'uneix per `rol` i, si no
    hi és, per les `etapes` que l'export declara: les dues claus les escriu neidet, la UI no inventa cap unió."""
    if camp is None:
        return None, None
    ruta = camp / "resultats" / "avaluacio.json"
    if not ruta.is_file():
        falten.append(f"{exp['nom']}: no hi ha {ruta.relative_to(DES.neudet_root())}: l'O de la cerca i la de "
                      f"2·10⁶ no es poden llegir. Qui l'escriu és `scripts/disseny/disf_reserva.py` de neidet.")
        return None, None
    d = _carrega_json(ruta, "l'avaluació del demo")
    files = d.get("resultats")
    if not isinstance(files, list):
        falten.append(f"{ruta.relative_to(DES.neudet_root())}: `resultats` no és una llista (és "
                      f"{type(files).__name__}): cap O del demo es pot llegir.")
        return None, None
    rel = str(ruta.relative_to(DES.neudet_root()))
    clau = "rol"
    fila = next((r for r in files if isinstance(r, dict) and r.get("rol") == exp["rol"]), None)
    if fila is None and exp["etapes"]:
        clau = "etapa"
        fila = next((r for r in files if isinstance(r, dict) and r.get("etapa") in exp["etapes"]), None)
    if fila is None:
        falten.append(f"{exp['nom']} (`rol: {exp['rol']}`, etapes {exp['etapes']}): no hi ha cap fila de "
                      f"{rel}#resultats que s'uneix amb l'export. Neidet hauria d'escriure-hi la unió.")
        return None, None
    return fila, f"{rel}#resultats[{clau}={fila.get(clau)}]"


def _demo_exports(dis: Path, falten: List[str]) -> List[Dict[str, Any]]:
    """Els exports del dissenyador del demo, un per mètode, amb el que cada fitxer declara (mai res deduït)."""
    out = []
    for p in sorted(dis.glob("*/candidats.json")):
        rel = str(p.relative_to(DES.neudet_root()))
        d = _carrega_json(p, "l'export de candidats del demo")
        cands = d.get("candidats")
        if not (isinstance(cands, list) and cands and isinstance(cands[0], dict)):
            falten.append(f"{rel}: `candidats` ha de ser una llista amb almenys un candidat (és "
                          f"{type(cands).__name__}).")
            continue
        c0 = cands[0]
        reg = c0.get("registre") if isinstance(c0.get("registre"), dict) else {}
        if not reg:
            falten.append(f"{rel}: el candidat no porta `registre`: ni mètode, ni tubs, ni O. Neidet ho escriu a l'export.")
            continue
        tubs = reg.get("tubs") if isinstance(reg.get("tubs"), list) else []
        out.append({"nom": p.parent.name, "rel": rel, "rol": c0.get("rol"), "avis": d.get("avis"),
                    "schema": d.get("schema"), "sense_verificacio": d.get("sense_verificacio"),
                    "etapes": c0.get("etapes") if isinstance(c0.get("etapes"), list) else [],
                    "registre": reg, "tubs": tubs, "meta": meta_de(p)})
    return out


def _n_verificacio(yaml_: Path, falten: List[str]) -> Tuple[Optional[int], Optional[str], str]:
    """`(n_per_energia, porta, font)` del `campanya.yaml`: l'N i la porta que neidet **declara** per a la
    verificació. Cap suma de lots: si el camp no hi és, `n` queda a `None` i la columna en diu."""
    rel = f"{yaml_.parent.name}/campanya.yaml"
    font = f"{rel}#verificacio.n_per_energia"
    try:
        import yaml
        d = yaml.safe_load(yaml_.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 — es diu, no es calla
        falten.append(f"{rel}: no s'ha pogut llegir el yaml ({exc}): l'N de Geant4 no es pot llegir.")
        return None, None, font
    v = d.get("verificacio") if isinstance(d, dict) else None
    n = v.get("n_per_energia") if isinstance(v, dict) else None
    porta = v.get("porta") if isinstance(v, dict) else None
    return (int(n) if isinstance(n, int) and not isinstance(n, bool) else None), porta, font


def _cerca_candidats(exp: Dict[str, Any], finals: set, falten: List[str]) -> List[Dict[str, Any]]:
    """Tots els candidats de la cerca (200k) d'un export, normalitzats **sense calcular res**: `O`, `sigma`,
    `estat`, `motius` i `eps_min_B0` es llegeixen tal com els escriu neidet, i el que un export no declara
    queda a `None`. Els dos formats que avui escriu neidet (l'export de la base imbrica `M3`/`M2`; els altres
    dos van plans) es llegeixen tots dos."""
    sv = exp.get("sense_verificacio")
    if not isinstance(sv, dict) or not isinstance(sv.get("candidats"), list):
        falten.append(f"{exp['rel']}: no hi ha `sense_verificacio.candidats`: la cerca del mètode "
                      f"{exp['nom']} no es pot dibuixar.")
        return []
    out = []
    for c in sv["candidats"]:
        if not isinstance(c, dict):
            continue
        imbricat = isinstance(c.get("M3"), dict)
        base = c.get("M3") if imbricat else c
        nom = c.get("nom") or c.get("etapa") or base.get("etapa")
        out.append({"mètode": exp["rol"], "export": exp["nom"], "nom": nom,
                    "estat": base.get("estat"), "motius": base.get("motius") or [],
                    "O": _num_demo(base, "O"), "sigma": _num_demo(base, "sigma"),
                    "eps_min_B0": _num_demo(base, "eps_min_B0"), "eps_star": base.get("eps_star"),
                    "eps_star_sigma": base.get("eps_star_sigma"),
                    "finalista": nom in finals,
                    "sota_terra": str(base.get("estat") or "").lower().startswith("sota"),
                    "n": sv.get("N")})
    return out


def demo(index_R: Optional[Any] = None) -> Dict[str, Any]:
    """El demo ESP3-DISS-F01 de dalt a baix: la taula base · directe · invers (O de la cerca, la de 2·10⁶ i la
    de Geant4), les tres geometries a la mateixa escala, el quocient exterior/interior i el biaix
    xarxa/Geant4 per energia, tots els candidats de la cerca, i el control de 3 tubs contra 4.

    **Només lectura i cap càlcul**: cada xifra surt del fitxer que diu la seva `font` (`fitxer#clau`) i els
    veredictes viatgen literals. L'O de la cerca i la de 2·10⁶ es llegeixen d'`avaluacio.json` (`O_200k`,
    `O_2M`, `sigma_2M`), **no** de `previst.valor` de l'export (avui és el de 200k); la de Geant4 surt de
    `judici.json#O.g4` amb el `motor` que neidet escriu (`verificat.motor`) i la N que declara el
    `campanya.yaml` (`verificacio.n_per_energia`). Cada columna es etiqueta pel **motor**, no per la seva N.
    El que falta no es calcula: es diu a `falten` amb el camí exacte. `index_R` s'ignora.
    """
    root = DES.neudet_root()
    falten: List[str] = []
    camps_dir = root / CAMPANYES_REL
    camps = _camps_demo(camps_dir)
    dis = root / DEMO_DIS_REL
    cat = _catalog_tubs(falten)
    exports = _demo_exports(dis, falten) if dis.is_dir() else []
    #: les rutes viatgen relatives (`NEUDET_ROOT/…`): cap camí absolut de la màquina a la payload.
    base: Dict[str, Any] = {"arrel": CAMPANYES_REL, "arrel_font": "NEUDET_ROOT/" + CAMPANYES_REL,
                            "dis": DEMO_DIS_REL, "dis_font": "NEUDET_ROOT/" + DEMO_DIS_REL,
                            "n_final": N_FINAL_DEMO,
                            "n_final_font": "coordinador del núvol, 22-12-2026 (cap fitxer de neudet no declara l'N final)",
                            "doc": DEMO_DOC_REL, "doc_ancores": list(DEMO_DOC_ANCORES),
                            "campanyes_demo": [c.name for c in camps]}
    if not exports:
        falten.append(f"cap export del demo: no hi ha {base['dis_font']}/*/candidats.json. L'escriu el dissenyador de "
                      f"neidet (`scripts/disseny/`); la UI no en inventa cap valor.")
        return {**base, "hi_ha": False, "n": 0, "taula": [], "geometries": [], "xarxa_vs_g4": {},
                "cerca": [], "control_3v4": {}, "problemes": [], "falten": falten}

    # La campanya de Geant4 del demo: la que té `resultats/judici.json`. Cap id escrit aquí.
    g4 = next((c for c in camps if (c / "resultats" / "judici.json").is_file()), None)
    judici = _carrega_json(g4 / "resultats" / "judici.json", "el judici del demo") if g4 else None
    n_g4, porta_g4, n_g4_font = None, None, None
    if g4 is not None:
        n_g4, porta_g4, n_g4_font = _n_verificacio(g4 / "campanya.yaml", falten)
        if n_g4 is None:
            falten.append(f"{g4.name}: `verificacio.n_per_energia` no hi és ({n_g4_font}): la N de Geant4 no es "
                          f"declara i la columna no en porta cap (no se sumen els lots).")
    else:
        falten.append(f"cap campanya del demo té `resultats/judici.json` (a {camps_dir}): la columna de Geant4, "
                      f"el quocient exterior/interior i el control de 3 tubs no es poden llegir.")

    # `sol` (ε* del sòl): el declara l'avaluació i el judici; es llegeix tal qual.
    sol: Dict[str, Any] = {}
    sol_font = None
    for camp, clau in ((camps[0] if camps else None, "avaluacio.json"), (g4, "judici.json")):
        if camp is None:
            continue
        ruta = camp / "resultats" / clau
        if not ruta.is_file():
            continue
        d = _carrega_json(ruta, "l'avaluació del demo")
        if isinstance(d.get("sol"), dict):
            sol = d["sol"]
            sol_font = f"{ruta.relative_to(root)}#sol"
            break
    if not sol:
        falten.append("no hi ha `sol` (ε* del sòl) a `avaluacio.json` ni a `judici.json`: la columna ε*/sòl i la "
                      "línia del sòl no es poden dibuixar. Neidet l'escriu a `scripts/disseny/disf_*.py`.")

    taula: List[Dict[str, Any]] = []
    geometries: List[Dict[str, Any]] = []
    cerca: List[Dict[str, Any]] = []
    finals: set = set()
    for exp in exports:
        reg = exp["registre"]
        camp = _camp_de_procedencia(reg, camps, exp["nom"], falten)
        fila, fila_font = _fila_avaluacio(camp, exp, falten)
        if fila is not None and str(fila.get("estat") or "").lower() == "ok":
            if fila.get("etapa"):
                finals.add(fila["etapa"])
            if fila.get("etapa_origen"):
                finals.add(fila["etapa_origen"])
        # l'O de la cerca i el de la reavaluació: `avaluacio.json`, mai `previst.valor` de l'export
        o_cerca = None
        o_xarxa = None
        if fila is not None:
            if _num_demo(fila, "O_200k") is not None:
                o_cerca = {"valor": _num_demo(fila, "O_200k"), "n": None,
                           "motor": (reg.get("previst") or {}).get("motor") if isinstance(reg.get("previst"), dict) else None,
                           "font": fila_font + ".O_200k" if fila_font else None}
            if _num_demo(fila, "O_2M") is not None:
                o_xarxa = {"valor": _num_demo(fila, "O_2M"), "sigma": _num_demo(fila, "sigma_2M"),
                           "n": N_FINAL_DEMO, "motor": None,
                           "font": fila_font + ".O_2M" if fila_font else None}
        if o_xarxa is None and judici is not None:
            j = ((judici.get("O") or {}).get("xarxa") or {}).get(exp["rol"])
            if isinstance(j, dict) and _num_demo(j, "O") is not None:
                o_xarxa = {"valor": _num_demo(j, "O"), "sigma": _num_demo(j, "sigma"), "n": N_FINAL_DEMO, "motor": None,
                           "font": f"{g4.name}/resultats/judici.json#O.xarxa[{exp['rol']}]",
                           "nota": "cap fila d'`avaluacio.json` s'uneix amb aquest export: la xifra surt del judici, "
                                   "que és el mateix valor; la UI no en dedueix cap unió nova."}
        # la verificació a Geant4: `judici.json#O.g4` (O i σ) i el `motor` de l'export
        o_g4 = None
        if judici is not None:
            jg = ((judici.get("O") or {}).get("g4") or {}).get(exp["rol"])
            if isinstance(jg, dict) and _num_demo(jg, "O") is not None:
                v = reg.get("verificat") if isinstance(reg.get("verificat"), dict) else {}
                o_g4 = {"valor": _num_demo(jg, "O"), "sigma": _num_demo(jg, "sigma"), "n": n_g4,
                        "motor": v.get("motor"), "estat": jg.get("estat"), "motius": jg.get("motius") or [],
                        "font": f"{g4.name}/resultats/judici.json#O.g4[{exp['rol']}]",
                        "motor_font": f"{exp['rel']}#candidats[0].registre.verificat.motor"}
        # base / cas (Geant4): `judici.json#porta_b[<rol>].q`, tal com el escriu neidet
        bc = None
        if judici is not None:
            pb = (judici.get("porta_b") or {}).get(exp["rol"])
            if isinstance(pb, dict):
                bc = {k: pb.get(k) for k in ("q", "delta_O", "sigma_delta", "veredicte")}
                bc["font"] = f"{g4.name}/resultats/judici.json#porta_b[{exp['rol']}]"
        # l'ε* del mètode: el declara l'export per candidat (`sense_verificacio.candidats[].eps_star`), no l'avaluació
        sc = _cerca_candidats(exp, finals, falten)
        cerca += sc
        eps_star = next((c["eps_star"] for c in sc if c["finalista"] and isinstance(c["eps_star"], dict)), None)
        taula.append({"nom": exp["nom"], "rol": exp["rol"], "fitxer": exp["rel"], "avis": exp["avis"],
                      "metode": reg.get("metode"), "generador": reg.get("generador_disseny"),
                      "id_demanda": reg.get("id_demanda"), "llavor": reg.get("llavor"), "A": reg.get("A"),
                      "etapes": exp["etapes"], "estat": (fila or {}).get("estat"),
                      "eps_min_B0": _num_demo(fila, "eps_min_B0"),
                      "o_cerca": o_cerca, "o_xarxa": o_xarxa, "o_g4": o_g4, "base_cas_g4": bc,
                      "eps_star": eps_star,
                      "eps_star_font": f"{exp['rel']}#sense_verificacio.candidats[finalista].eps_star",
                      "eps_min_B0_font": fila_font + ".eps_min_B0" if fila_font else None,
                      "eps_sol": sol or None, "eps_sol_font": sol_font,
                      "problemes": []})
        # la geometria: els tubs de l'export, amb les cotes del catàleg; el bloc, el forat i la font del `domini`
        dom = _domini_de(camp / "campanya.yaml", falten) if camp is not None else None
        if dom is not None:
            dom.pop("font_fitxer", None)   # la font viatja com a `domini_font`, relativa; cap ruta absoluta a la payload
        tubs = []
        for t in exp["tubs"]:
            if not (isinstance(t, dict) and all(_finit_i0(t.get(k)) for k in ("x", "y", "z"))):
                taula[-1]["problemes"].append(f"{exp['rel']}: tub {t!r}: calen x, y, z finits.")
                continue
            cot = cat.get(t.get("tipus"))
            tubs.append({"x": t["x"], "y": t["y"], "z": t["z"], "tipus": t.get("tipus"),
                         "cotes": None if cot is None else {k: cot[k] for k in CAND_TUB_COTES if k in cot}})
        geometries.append({"nom": exp["nom"], "rol": exp["rol"], "fitxer": exp["rel"], "metode": reg.get("metode"),
                           "tubs": tubs, "domini": dom, "n_tubs": len(tubs),
                           "domini_font": (f"{camp.name}/campanya.yaml#domini" if camp is not None else None),
                           "cat_font": CATALOG_REL})

    # es pot confiar en la xarxa? quocient exterior/interior i biaix punt per punt, per energia
    xarxa_vs_g4: Dict[str, Any] = {}
    quocient = {}
    biaix = {}
    if g4 is not None:
        ruta_q = g4 / "resultats" / "quocient_ext_int.json"
        ruta_c = g4 / "resultats" / "control_3v3_xarxa.json"
        rel_q = f"{g4.name}/resultats/quocient_ext_int.json"
        if ruta_q.is_file():
            q = _carrega_json(ruta_q, "el quocient exterior/interior del demo")
            for rol, r in (q.get("res") or {}).items():
                if not isinstance(r, dict):
                    continue
                quocient[rol] = {k: r.get(k) for k in ("E_MeV", "quocient", "sigma_quocient", "interior",
                                                       "sigma_interior", "exterior", "sigma_exterior")}
                quocient[rol]["font"] = f"{rel_q}#res[{rol}]"
        else:
            falten.append(f"no hi ha {ruta_q.relative_to(root)}: el quocient exterior/interior per energia no es pot dibuixar.")
        if judici is not None:
            for rol, r in (judici.get("porta_a") or {}).items():
                if not isinstance(r, dict):
                    continue
                E = (quocient.get(rol) or {}).get("E_MeV") or []
                ppr = r.get("punt_per_punt_rel")
                nota = None
                if isinstance(ppr, list) and ppr and isinstance(E, list) and any(
                        isinstance(x, list) and len(x) != len(E) for x in ppr):
                    ppr = None
                    nota = ("`porta_a[...].punt_per_punt_rel` no té tants valors com la graella declarada "
                            f"({len(E)} energies): no es dibuixa punt per punt.")
                biaix[rol] = {"per_tub": r.get("per_tub"), "grups": r.get("grups"),
                              "E_MeV": E, "punt_per_punt_rel": ppr,
                              "E_font": f"{rel_q}#res[{rol}].E_MeV" if E else None, "nota": nota,
                              "font": f"{g4.name}/resultats/judici.json#porta_a[{rol}]",
                              "porta": porta_g4,
                              "porta_font": f"{g4.name}/campanya.yaml#verificacio.porta" if porta_g4 else None}
        if not ruta_c.is_file():
            falten.append(f"no hi ha {ruta_c.relative_to(root)}: el control de 3 tubs contra 4 no es pot llegir.")

    # control de 3 tubs contra 4: el de la xarxa i el de Geant4, amb els veredictes literals
    control: Dict[str, Any] = {"xarxa": None, "g4": None, "avis": []}
    if judici is not None and isinstance(judici.get("control_g4"), dict):
        control["g4"] = judici["control_g4"]
        control["g4_font"] = f"{g4.name}/resultats/judici.json#control_g4"
    if g4 is not None and (g4 / "resultats" / "control_3v3_xarxa.json").is_file():
        c = _carrega_json(g4 / "resultats" / "control_3v3_xarxa.json", "el control de 3 tubs del demo")
        control["xarxa"] = c.get("control_xarxa")
        control["xarxa_font"] = f"{g4.name}/resultats/control_3v3_xarxa.json#control_xarxa"
        if isinstance(c.get("avis"), str):
            control["avis"].append(c["avis"])
    if isinstance(judici.get("avis"), str) and judici["avis"] not in control["avis"]:
        control["avis"].append(judici["avis"])   # els dos fitxers escriuen el mateix avís: no es repeteix a la pàgina

    sense_cotes = sorted({t["tipus"] for g in geometries for t in g["tubs"] if t["cotes"] is None})
    if sense_cotes:
        falten.append(f"tipus de tub sense cotes al catàleg (es dibuixen com a punt): {sense_cotes}. "
                      f"Qui l'escriu és {CATALOG_REL} de neidet.")
    if any(g["domini"] is None for g in geometries):
        falten.append("el bloc, el forat i la font no són a l'export del dissenyador: es llegeixen del `domini` del "
                      "`campanya.yaml` de la campanya d'origen. Neidet hauria d'exportar-los a `candidats.json` si "
                      "el demo ha de poder llegir-se sense les campanyes.")
    if any(t["o_xarxa"] is None or t["o_cerca"] is None or t["o_g4"] is None for t in taula):
        falten.append("cap columna de la taula pot quedar buida sense dir per què: si una O no surt, és que el "
                      "fitxer que la declara no l'escriu (vegeu les notes de cada fila).")
    falten.append(f"l'O de la cerca i el de la reavaluació es llegeixen d'`avaluacio.json` (`O_200k`, `O_2M`), no de "
                  f"`previst.valor` de l'export (avui és el de 200k). Cap fitxer declara el `motor` de les columnes de "
                  f"xarxa: neidet hauria d'escriure'l a cada fila d'`avaluacio.json`.")
    falten.append(f"l'N de la cerca ({DEMO_N_CERCA_REL}) i l'N de Geant4 (`verificacio.n_per_energia`) els declaren "
                  f"els propis fitxers; l'N de la reavaluació ({N_FINAL_DEMO:,}".replace(",", ".") + ") no: és la "
                  f"constant de la UI ({base['n_final_font']}).")
    falten.append("el biaix punt per punt (`judici.json#porta_a[<rol>].punt_per_punt_rel`) no porta energies ni σ "
                  "propies: la graella es llegeix del quocient de la mateixa campanya. Neidet hauria d'escriure-hi "
                  "`E_MeV` i `sigma` al costat de cada llista.")
    return {**base, "hi_ha": True, "n": len(taula), "taula": taula, "geometries": geometries,
            "xarxa_vs_g4": {"quocient": quocient, "biaix": biaix}, "cerca": cerca,
            "finalistes": sorted(finals), "control_3v4": control, "campanya_g4": g4.name if g4 else None,
            "n_g4": n_g4, "n_g4_font": n_g4_font, "sol": sol or None, "sol_font": sol_font,
            "falten": falten, "problemes": []}


def pendents() -> Dict[str, Any]:
    """B2 marcat com a pendent, els ganxos de `cf4a/` i `cf4c/` preparats per a la lectura additiva, els
    talls espacials XY/XZ del mapa I0 reservats, i la llista curta del que falten perquè neudet ho exporti.

    Els fitxers esperats es busquen per patró: si ja hi són, surten; si no, la vista diu que encara no hi
    són. Cap valor se'n dedueix ni s'inventa.
    """
    arrel = _arrel()
    trobats = []
    for nom, patró, què in PENDENTS:
        # El patró de `PENDENTS` s'escriu des de l'arrel del repo de neidet, i `_arrel()` ja hi és: si no se
        # li treu el prefix, el glob busca `disseny/cfast/disseny/cfast/…` i sempre dóna buit — que és just
        # el «no hi ha res» que la vista ha de poder dir quan de fet sí que hi és.
        rel = patró[len(CFAST_REL):].strip("/")
        base = arrel / rel if rel else arrel
        fitsxers = sorted(str(p.relative_to(arrel)) for p in base.glob("**/*") if p.is_file())
        trobats.append({"pendent": nom, "patró": patró, "què": què, "fitsxers": fitsxers,
                        "hi_ha": base.is_dir() and bool(fitsxers)})
    falts = list(FALTS)
    return {"pendents": trobats, "falts": falts, "divergencies": list(DIVERGENCIES),
            "contracte_92": {"candidat": list(CONTRACTE_92_CANDIDAT), "mapa": list(CONTRACTE_92_MAPA),
                             "capes": list(CONTRACTE_92_CAPES), "esquemes_banc": list(ESQUEMES_BANC),
                             "estat": "proposat: el format encara no ha tancat a neidet",
                             "citacions": {"talls": "DISSENY_TALLS", "capes": "DISSENY_CAPES",
                                           "contracte": "DISSENY_CONTRACTE", "previst": "DISSENY_PREVIST"}},
            "galeria_v1": {"rel": CFAST_REL + "simui/" + INDEX_REL,
                           "hi_ha": _ruta("simui/" + INDEX_REL).is_file()}}


def _tenta(func, *args):
    """`(valor o None, error o None)`: una peça que falta no bloqueja la resta del laboratori; el motiu va a
    `falten` amb el camí exacte i la vista continua amb el que sí que hi ha."""
    try:
        return func(*args), None
    except Esp3Error as exc:
        return None, str(exc)


#: Les vistes lleugeres, que entren enters al resum, i les grans, que només hi entren comptades.
VISTES_LEVES = (("docs", docs), ("graella", graella), ("pendents", pendents), ("repliques", repliques),
                ("catalog", catalog))
VISTES_GREUS = (("comptadors", comptadors), ("galeria", galeria), ("comptatge", comptatge),
                ("suma_ponderacio", suma_ponderacio), ("pareto", pareto), ("transferencia", transferencia),
                ("l2b", l2b), ("energia", energia), ("soroll", soroll),
                ("cf4a", cf4a), ("cf4c", cf4c), ("i0", i0), ("i0_candidats", i0_candidats), ("demo", demo))


def tota(index_R: Optional[Any] = None) -> Dict[str, Any]:
    """El resum del Laboratori C-FAST: les vistes lleugerament enters, i de la resta **només el compte i les
    claus** perquè la pàgina sàpiga què hi ha abans de demanar-ho.

    Les vistes grans (la Galeria, el comptatge, la suma/ponderació, el pareto, L2b, l'energia, el soroll) es
    carreguen per `/api/cfast/<nom>` amb la selecció de la UI. Carregar-les totes de cop són 134 files amb
    tubs, pesos i corbes: cap navegador ho necessita per Dibuixar la pàgina.
    """
    vistes: Dict[str, Any] = {}
    falten: List[str] = []
    for nom, func in VISTES_LEVES:
        v, e = _tenta(func)
        vistes[nom] = v
        falten += [e] if e else []
        falten += list((v or {}).get("falten") or [])
    resum: Dict[str, Any] = {}
    for nom, func in VISTES_GREUS:
        v, e = _tenta(func, index_R)
        falten += [e] if e else []
        falten += list((v or {}).get("falten") or [])
        # `n` és el total del banc i `n_seleccionades` el que deixa passar la selecció: les dues xifres no
        # són intercanviables (la Galeria en lliura 134 i només 2 en mostren) i confondre-les mentiria.
        resum[nom] = {"n": None if v is None else (v.get("n") or v.get("n_R") or v.get("n_formes")
                                                   or v.get("n_diagnostic")),
                      "n_seleccionades": None if v is None else v.get("n_seleccionades"),
                      "claus": sorted(v)[:40] if isinstance(v, dict) else [],
                      "falten": sorted(set((v or {}).get("falten") or []))}
    return {"banc": CFAST_REL, "rel": CFAST_REL, "vistes": vistes, "resum": resum,
            "falten": sorted(set(falten)),
            "nota": "les vistes grans es demanen soles per /api/cfast/<nom>, amb index_R (o `forma`)."}