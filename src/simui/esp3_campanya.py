"""esp3_campanya.py — les campanyes REALS d'ESP-3 al Laboratori (LAB-CREF). Només lectura.

Font: `NEUDET_ROOT/disseny/campanyes/<id>/`. Una campanya és «d'ESP-3» si té la seva demanda
(`demanda.yaml`) i l'estructura dels seus detectores, que pot ser les agrupacions congelades
(`agrupacions.json`, ids per canal) o el banc de geometries (`geometries.json`, una llista amb
posicions pròpies); la detecció és genèrica — cap campanya concreta està codificada aquí, qualsevol
campanya futura amb aquestes peces surt a la llista i es llegeix amb els mateixos lectors.

La UI no calcula res: la demanda i les agrupacions viatgen literals; la selecció (`seleccio.json`,
esquema `seleccio_v1`) i l'`esp3_v2` de cada candidat es llegeixen tal com neudet els escriu i es
validen contra els `enums` del propi JSON (com a `esp3_ui.carrega_avaluacio`).

La **verificació** (G4 independent, empalmat, eficiència total, ε per canal) es llegeix de
`verificacio()` i es presenta amb els mateixos lectors genèrics: es busca per patró de fitxer, no
per nom de candidat ni de campanya. Els `R.npz` són a Git des de `868889e0` de neudet (excepció
acotada del `.gitignore` per `resultats/R_*/R.npz`): la fitxa de resposta diu si hi són i no inventa
cap corba a partir dels comptes cruds. MAI INVENTIS.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from simphy.mcgen import design as DES

from .esp3_ui import (CLAUS_ARREL, CLAUS_AVALUACIO, ENUMS_FINESTRA, ENUMS_GLOBAL, Esp3Error,
                      SCHEMA, _carrega_json, citable, meta_de, valida_esp3_v2)

#: arrel de les campanyes de neudet (la mateixa que llegeix `campanya_vista.llista`).
CAMP_REL = "disseny/campanyes/"
#: les peces que fan d'una campanya una campanya d'ESP-3 (detectores, no cap id concret). La demanda és
#: obligatòria; l'estructura dels detectores pot ser `agrupacions.json` (ids congelats per canal) o
#: `geometries.json` (una llista de geometries amb posicions pròpies), i amb qualsevol de les dues la
#: campanya surt a la llista i es llegeix amb els mateixos lectors.
DEMANDA_FITXER = "demanda.yaml"
AGRUPACIONS_FITXER = "agrupacions.json"
GEOMETRIES_FITXER = "geometries.json"
#: claus que ha de portar cada geometria de `geometries.json` perquè es pugui dibuixar sense inventar res.
GEOMETRIES_CLAUS = ("geometries",)
GEO_CLAUS = ("id", "familia", "posicions", "noms_tubs", "k4_geometric", "mides_k4")
#: la selecció §7.1 de la campanya: el veredicte finalista i les lectures per candidat.
SELECCIO_REL = "resultats/seleccio/seleccio.json"
SELECCIO_ESQUEMA = "seleccio_v1"
#: claus estructurals de `seleccio.json` (les escriu `neudet.esp3.seleccio`; aquí només es mira que hi siguin).
SELECCIO_CLAUS = ("schema", "ident", "finalista", "avis")
#: la resposta per tub: `resposta_tubs_v1`, un directori per geometria i motor.
RESPONSES_REL = "resultats/"
RESPONSES_ESQUEMA = "resposta_tubs_v1"
RESPONSES_CLAUS = ("schema", "id_R", "geometria_id", "noms_tubs", "n_tubs", "nE", "normalitzacio")
#: La verificació G4 independent de la campanya (la secció 2 del seu inventari): viu fora de la cerca i en
#: documents propis. Es llegeix per patró, no per nom de candidat: qualsevol campanya que en dugui en porta.
FINESTRES_FITXER = "comparacio_finestres.json"   # G_sostre, N_req, estat i limitant per finestra
FINESTRES_CLAUS = ("finestres", "finestres_MeV", "lectura", "id_R")
EFICIENCIA_GLOB = "resultats/comparacio_verif_*.json"   # eficiència total: verif vs cerca vs directe
EFICIENCIA_CLAUS = ("candidat", "files")
EMPALMAT_GLOB = "resultats/seleccio/empalmat_*.json"    # veredicte de la unió directe↔G4 i les proporcions
EMPALMAT_CLAUS = ("geometria", "criteri", "nodes", "veredicte")
CANALS_GLOB = "etapes/*/canals.json"                    # ε per canal i energia (l'etapa directa)
#: Reserval pels diagnòstics que neudet ha anunciat per a la v1.1. **No són dades**: és l'indret on es
#: llegiran quan hi siguin, i la vista diu si ja n'hi ha cap. Cap valor s'inventa aquí.
DIAGNOSTICS_V11 = (
    ("condicionament", "resultats/**/condicionament*"),
    ("incertesa", "resultats/**/incertesa*"),
    ("agrupacions", "resultats/**/agrupacions*"),
    ("perfil_de_capacitat", "resultats/**/*capacitat*"),
)


def _arrel() -> Path:
    return DES.neudet_root() / CAMP_REL


def _on_buscar() -> str:
    neu = DES.neudet_root()
    return (f"NEUDET_ROOT={neu} apunta al repo de neudet; les campanyes d'ESP-3 hi són a "
            f"{neu / CAMP_REL} (una n'hi ha si té {DEMANDA_FITXER} + {AGRUPACIONS_FITXER} "
            f"o {GEOMETRIES_FITXER}). "
            f"Lectores: {neu}/src/neudet/esp3/ (seleccio.py, resposta.py, empalmat.py).")


def _id_valid(id_: str) -> str:
    if not id_ or "/" in id_ or "\\" in id_ or id_ in (".", ".."):
        raise Esp3Error(f"esp3_campanya: id de campanya no vàlid: {id_!r} (només un nom de directori "
                        f"sota {CAMP_REL}). {_on_buscar()}")
    return id_


def _dir(id_: str) -> Path:
    return _arrel() / _id_valid(id_)


def _yaml(id_: str, fitxer: str) -> Dict[str, Any]:
    ruta = _dir(id_) / fitxer
    if not ruta.is_file():
        raise Esp3Error(f"esp3_campanya: no hi ha {ruta}. {_on_buscar()}")
    text = ruta.read_text(encoding="utf-8")
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover
        raise Esp3Error(f"esp3_campanya: cal el paquet PyYAML per llegir {ruta}") from exc
    try:
        d = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise Esp3Error(f"esp3_campanya: {ruta} no és YAML vàlid ({exc})") from exc
    if not isinstance(d, dict):
        raise Esp3Error(f"esp3_campanya: {ruta} no és un mapa YAML (hi ha {type(d).__name__})")
    return d


def _tenta(func, *args):
    """(valor o None, error o None): una peça que falta no bloqueja la resta de la campanya; el motiu
    va a `falten` i la vista continua amb el que sí que hi ha."""
    try:
        return func(*args), None
    except Esp3Error as exc:
        return None, str(exc)


def campanyes() -> Dict[str, Any]:
    """Les campanyes d'ESP-3 que hi ha a neudet, i per què les altres no en són. Només mira el que hi ha:
    una campanya surt si té demanda i agrupacions; si li falta la selecció, surt igual i ho diu
    (`te_seleccio: false`) —una campanya aturada abans de seleccionar ha de ser consultable."""
    root = _arrel()
    if not root.is_dir():
        raise Esp3Error(f"esp3_campanya: no trobo {root}: neudet no té {CAMP_REL}. {_on_buscar()}")
    out: List[Dict[str, Any]] = []
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        if not (d / DEMANDA_FITXER).is_file():
            continue
        te_geo = (d / GEOMETRIES_FITXER).is_file()
        if not (d / AGRUPACIONS_FITXER).is_file() and not te_geo:
            continue
        sel = d / SELECCIO_REL
        motius: List[str] = []
        estat = resum = None
        try:
            y = _yaml(d.name, "campanya.yaml")
            estat, resum = y.get("estat"), y.get("resum")
        except Esp3Error as exc:
            motius.append(str(exc))
        if not sel.is_file():
            motius.append(f"encara no hi ha {SELECCIO_REL}: la selecció §7.1 no s'ha executat")
        out.append({"id": d.name, "demanda_rel": CAMP_REL + d.name + "/" + DEMANDA_FITXER,
                    "estat": estat, "resum": resum, "te_seleccio": sel.is_file(),
                    "te_geometries": te_geo,
                    "geometries_rel": CAMP_REL + d.name + "/" + GEOMETRIES_FITXER if te_geo else None,
                    "seleccio_rel": SELECCIO_REL if sel.is_file() else None, "motius": motius})
    return {"rel": CAMP_REL, "campanyes": out}


def demanda(id_: str) -> Dict[str, Any]:
    """La demanda de la campanya, tal com l'escriu neudet (el mateix format que `esp3_ui.demanda`, per
    poder-la renderitzar amb la mateixa vista). La validació científica és de `neudet.esp3.demanda`."""
    d = _yaml(id_, DEMANDA_FITXER)
    ruta = _dir(id_) / DEMANDA_FITXER
    falta = [k for k in ("id", "rang", "finestres", "precisio", "confianca_sigma", "N") if k not in d]
    if falta:
        raise Esp3Error(f"esp3_campanya: la demanda {ruta} no porta {falta}: la validació completa és de "
                        f"`neudet.esp3.demanda`; la UI no inventa el que falta. {_on_buscar()}")
    return {"rel": str(ruta.relative_to(DES.neudet_root())), "id": str(d["id"]), "dades": d,
            "text": ruta.read_text(encoding="utf-8")}


def agrupacions(id_: str) -> Dict[str, Any]:
    """Les agrupacions congelades de la campanya: els ids reals dels tubs per canal, per lectura K.
    La UI no reagrupa res: llegeix `agrupacions.json` i representa el que hi ha."""
    ruta = _dir(id_) / AGRUPACIONS_FITXER
    if not ruta.is_file():
        raise Esp3Error(f"esp3_campanya: no hi ha {ruta}. {_on_buscar()}")
    d = _carrega_json(ruta, "les agrupacions")
    falta = [k for k in ("tubs", "agrupacions") if k not in d]
    if falta:
        raise Esp3Error(f"esp3_campanya: {ruta} no porta {falta}: les escriu "
                        f"`neudet.esp3.cref_grups`. {_on_buscar()}")
    d["_rel"] = str(ruta.relative_to(DES.neudet_root()))
    return d


def domini(id_: str) -> Dict[str, Any]:
    """El domini de la campanya tal com l'escriu `campanya.yaml` (bloc, font, motor). La UI el representa
    tal qual i no'n dedueix cap mida que el fitxer no dugui: si hi falta el bloc, es dibuixa sense marc."""
    y = _yaml(id_, "campanya.yaml")
    d = y.get("domini")
    if not isinstance(d, dict) or not d:
        raise Esp3Error(f"esp3_campanya: {CAMP_REL}{id_}/campanya.yaml no porta un mapa `domini`: la UI no "
                        f"inventa les mides del bloc. {_on_buscar()}")
    return d


def geometries(id_: str) -> Dict[str, Any]:
    """El banc de geometries d'una campanya que les llista en comptes de congelar ids per canal
    (`geometries.json`). La UI no reagrupa ni recalcula cap FOM: llegeix posicions, noms, el canal de
    lectura de cada tub i els avis que hi hagi escrits, i representa el que diu el fitxer.

    Els camps `proxy_*` porten el prefix que els posa neudet i viatgen etiquetats com a tal: no són
    resultats de transport i la vista els mostra com a estratificació prèvia, mai com a G medida.
    """
    ruta = _dir(id_) / GEOMETRIES_FITXER
    if not ruta.is_file():
        raise Esp3Error(f"esp3_campanya: no hi ha {ruta}. {_on_buscar()}")
    d = _carrega_json(ruta, "les geometries")
    falta = [k for k in GEOMETRIES_CLAUS if k not in d]
    if falta:
        raise Esp3Error(f"esp3_campanya: {ruta} no porta {falta}: qui l'escriu és neudet i la UI no "
                        f"inventa el que falta. {_on_buscar()}")
    gs = d["geometries"]
    if not isinstance(gs, list) or not gs:
        raise Esp3Error(f"esp3_campanya: {ruta}#geometries no és una llista amb geometries. {_on_buscar()}")
    ids = []
    for i, g in enumerate(gs):
        if not isinstance(g, dict):
            raise Esp3Error(f"esp3_campanya: {ruta}#geometries[{i}] no és un mapa. {_on_buscar()}")
        falta = [k for k in GEO_CLAUS if k not in g]
        if falta:
            raise Esp3Error(f"esp3_campanya: {ruta}#geometries[{i}] ({g.get('id', '?')}) no porta {falta}: "
                            f"la UI no'n dedueix cap. {_on_buscar()}")
        n = len(g["posicions"])
        if not (len(g["noms_tubs"]) == len(g["k4_geometric"]) == n):
            raise Esp3Error(f"esp3_campanya: {ruta}#geometries[{i}] ({g['id']}) no quadra el nombre de tubs: "
                            f"{n} posicions, {len(g['noms_tubs'])} noms, {len(g['k4_geometric'])} kanals. "
                            f"{_on_buscar()}")
        ids.append(g["id"])
    duplicats = sorted({x for x in ids if ids.count(x) > 1})
    if duplicats:
        raise Esp3Error(f"esp3_campanya: {ruta} té ids de geometria repetits {duplicats}. {_on_buscar()}")
    return {"rel": str(ruta.relative_to(DES.neudet_root())), "doc": d, "meta": meta_de(ruta),
            "esquema": d.get("schema"), "n_geometries": len(gs), "ids": ids,
            "avis": d.get("avis"), "G_fiable": d.get("G_fiable"),
            "proxy_prefix": [k for k in (gs[0] or {}) if str(k).startswith("proxy")]}


def resposta(id_: str) -> Dict[str, Any]:
    """La fitxa de resposta per tub de la campanya: què hi ha exportat i què falta.

    `R.json` (`resposta_tubs_v1`) porta la identitat de la R, els noms dels tubs, el nombre d'energies,
    la normalització i l'origen del transport — però **no** les corbes: aquestes viuen a `R.npz`, que
    neudet exclou de Git. La UI ho diu on buscar-ho; no reconstrueix cap corba a partir dels comptes
    cruds de `origen.comptes_per_tub` (calcular R és feina de `neudet.esp3.resposta`)."""
    dir_ = _dir(id_)
    arrel = dir_ / RESPONSES_REL
    if not arrel.is_dir():
        raise Esp3Error(f"esp3_campanya: no trobo {arrel}: la campanya {id_!r} no té resultats de "
                        f"resposta. {_on_buscar()}")
    out: List[Dict[str, Any]] = []
    excloses: List[Dict[str, str]] = []
    for d in sorted(p for p in arrel.iterdir() if p.is_dir()):
        ruta = d / "R.json"
        if not ruta.is_file():
            continue
        # Només les exportacions `R_<nom>_<via>` són resposta de campanya: els directoris de prova
        # (p. ex. una esfera Bonner de banc de proves) no es barregen amb els resultats de producció.
        if not d.name.startswith("R_"):
            excloses.append({"dir": d.name, "motiu": "no és una exportació R_<nom>_<via>: és prova, no producció"})
            continue
        r = _carrega_json(ruta, "la resposta per tub")
        esquema = r.get("schema")
        if esquema != RESPONSES_ESQUEMA:
            raise Esp3Error(f"esp3_campanya: {ruta} diu «schema: {esquema!r}» i aquesta vista només llegeix "
                            f"«{RESPONSES_ESQUEMA}». {_on_buscar()}")
        falta = [k for k in RESPONSES_CLAUS if k not in r]
        if falta:
            raise Esp3Error(f"esp3_campanya: {ruta} no és un {RESPONSES_ESQUEMA} complet: falten {falta}. "
                            f"{_on_buscar()}")
        npz = d / "R.npz"
        out.append({"dir": d.name, "rel": str(ruta.relative_to(DES.neudet_root())), "R": r,
                    "meta": meta_de(ruta), "npz": npz.is_file(),
                    "npz_rel": str(npz.relative_to(DES.neudet_root())) if npz.is_file() else None,
                    "comptes": bool((r.get("origen") or {}).get("comptes_per_tub"))})
    return {"rel": RESPONSES_REL, "respostes": out, "excloses": excloses}


def _peça(ruta: Path, claus, què: str) -> Dict[str, Any]:
    """Un artefacte de verificació: es llegeix, se'n comproven les claus **estructurals** i s'hi adjunta
    la provenance. La validació científica és de neudet; aquí només no es porta endavant un fitxer buit."""
    d = _carrega_json(ruta, què)
    falta = [k for k in claus if k not in d]
    if falta:
        raise Esp3Error(f"esp3_campanya: {ruta} no porta {falta} ({què}): qui l'escriu és neudet i la UI no "
                        f"inventa el que falta. {_on_buscar()}")
    return {"rel": str(ruta.relative_to(DES.neudet_root())), "doc": d, "meta": meta_de(ruta)}


def verificacio(id_: str) -> Dict[str, Any]:
    """La verificació **independent** de la campanya (G4), separada de la cerca: el canvi de G_sostre per
    finestra (cerca vs verificació), l'eficiència total (verificació vs cerca vs directe), l'empalmat amb
    les seves proporcions per canal, l'ε per canal de l'etapa directa i l'`esp3_v2` oficial de la
    verificació. Es busca per patró de fitxer: cap candidat ni cap campanya concreta està codificada aquí.

    Una peça que falta no bloqueja la resta: en va el motiu a `falten` amb el camí exacte (MAI INVENTIS).
    El reserval `diagnostics_v11` diu si ja hi ha cap diagnòstic anunciat per a la v1.1; no'n inventa cap.
    """
    dir_ = _dir(id_)
    if not dir_.is_dir():
        raise Esp3Error(f"esp3_campanya: no existeix la campanya {id_!r} ({dir_}). {_on_buscar()}")
    falten: List[str] = []
    # `.meta.json` és la provenance d'un altre fitxer, no un artefacte: mai no es llegeix com a tal.
    def fitsxers(glob_: str) -> List[Path]:
        return sorted(p for p in dir_.glob(glob_) if not p.name.endswith(".meta.json"))

    def lliura(glob_: str, claus, què: str) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for ruta in fitsxers(glob_):
            p, e = _tenta(_peça, ruta, claus, què)
            if e:
                falten.append(e)
            else:
                out.append(p)
        return out

    finestres = lliura("resultats/*/" + FINESTRES_FITXER, FINESTRES_CLAUS, "la comparació per finestra")
    eficiencia = lliura(EFICIENCIA_GLOB, EFICIENCIA_CLAUS, "la comparació d'eficiència total")
    empalmades = lliura(EMPALMAT_GLOB, EMPALMAT_CLAUS, "l'informe d'empalmat directe↔G4")

    # ε per canal: `canals.json` és un mapa `<id de la geometria> → {n, canals[]}`; la clau de dalt és
    # l'identificador que escriu el transport, no un nom de campanya, i per això es valida entrada per entrada.
    canals: List[Dict[str, Any]] = []
    for ruta in fitsxers(CANALS_GLOB):
        d = _carrega_json(ruta, "els canals de l'etapa directa")
        for geo, bloc in sorted(d.items()):
            cs = (bloc or {}).get("canals")
            if not isinstance(cs, list) or not cs or not all("eps" in c and "sig" in c for c in cs):
                raise Esp3Error(f"esp3_campanya: {ruta}#{geo} no porta una llista de canals amb `eps` i "
                                f"`sig`: qui els escriu és `neudet.esp3` i la UI no'n reconstrueix cap. "
                                f"{_on_buscar()}")
            canals.append({"rel": f"{ruta.relative_to(DES.neudet_root())}#{geo}", "geometria": geo,
                           "n_comptes": bloc.get("n"), "canals": cs, "meta": meta_de(ruta)})

    # L'`esp3_v2` de la verificació: el mateix esquema que el de la cerca. Es distingeix per **veïnat**
    # (compartit directori amb un artefacte de verificació), no per nom de carpeta: els directoris de
    # prova i els de la cerca es queden fora i es llisten amb el motiu, com a `resposta()`.
    sel_dir = (dir_ / SELECCIO_REL).parent
    veins = {p.parent for pat in ("resultats/*/" + FINESTRES_FITXER, EFICIENCIA_GLOB)
             for p in fitsxers(pat)}
    verifs: List[Dict[str, Any]] = []
    excloses: List[Dict[str, str]] = []
    for ruta in fitsxers("resultats/**/esp3_v2_*.json"):
        if sel_dir in ruta.parents:
            continue
        rel = str(ruta.relative_to(DES.neudet_root()))
        if ruta.parent not in veins:
            excloses.append({"rel": rel, "motiu": "no hi ha cap artefacte de verificació al costat: "
                                                  "és cerca o prova de banc, no verificació"})
            continue
        try:
            doc = valida_esp3_v2(_carrega_json(ruta, "l'esp3_v2 de la verificació"), ruta)
        except Esp3Error as exc:
            falten.append(str(exc))
            continue
        meta = meta_de(ruta)
        citables, avis = citable(doc, meta)
        verifs.append({"rel": rel, "doc": doc, "meta": meta, "citables": citables, "avis": avis})

    # Reserval v1.1: només es mira si el disc ja té fitxers amb el patró; es mostren els camí per camí,
    # perquè un camí que digui «prova» és prova de banc i no un diagnòstic de campanya.
    diagnostics: List[Dict[str, Any]] = []
    for familia, patró in DIAGNOSTICS_V11:
        trobats = sorted(str(p.relative_to(dir_)) for p in dir_.glob(patró)
                         if p.is_file() and not p.name.endswith(".meta.json"))
        diagnostics.append({"familia": familia, "patró": patró, "fitsxers": trobats})
    if not (finestres or eficiencia or empalmades or verifs):
        falten.append(f"la campanya {id_!r} no exporta cap peça de verificació: es busquen "
                      f"`resultats/*/{FINESTRES_FITXER}`, `{EFICIENCIA_GLOB}`, `{EMPALMAT_GLOB}` i un "
                      f"`esp3_v2_*.json` al costat d'un artefacte de verificació. {_on_buscar()}")
    return {"rel": CAMP_REL + id_ + "/resultats/", "finestres": finestres, "eficiencia": eficiencia,
            "empalmades": empalmades, "canals": canals, "esp3_v2_verif": verifs,
            "excloses": excloses, "diagnostics_v11": diagnostics, "falten": falten}


def comparacio(id_: str) -> Dict[str, Any]:
    """Tot el que la UI pinta d'una campanya d'ESP-3 d'una sola vegada: la campanya, la demanda, les
    agrupacions, la selecció §7.1 i l'`esp3_v2` de cada candidat (validat contra els seus propis
    `enums`). Les peces que falten no bloquegen la resta: es llisten a `falten` amb el camí exacte."""
    dir_ = _dir(id_)
    if not dir_.is_dir():
        raise Esp3Error(f"esp3_campanya: no existeix la campanya {id_!r} ({dir_}). {_on_buscar()}")
    campanya: Dict[str, Any] = {"id": id_}
    try:
        y = _yaml(id_, "campanya.yaml")
        conf = y.get("confirmacio") or {}
        campanya.update({"estat": y.get("estat"), "resum": y.get("resum"), "domini": y.get("domini"),
                         "confirmacio": {"data": conf.get("data"), "per": conf.get("per")} if conf else None})
    except Esp3Error as exc:
        campanya["error"] = str(exc)
    falten: List[str] = []

    sel = None
    dem, e = _tenta(demanda, id_); falten += [e] if e else []
    agr, e = _tenta(agrupacions, id_); falten += [e] if e else []
    # les dues estructures de detectores són alternatives: només és un forat si no n'hi ha cap de les dues
    geo, e = _tenta(geometries, id_)
    falten += [e] if e and not agr else []
    res, e = _tenta(resposta, id_); falten += [e] if e else []
    ver, e = _tenta(verificacio, id_); falten += [e] if e else []
    ruta_sel = dir_ / SELECCIO_REL
    if ruta_sel.is_file():
        sel = _carrega_json(ruta_sel, "la selecció")
        esquema = sel.get("schema")
        if esquema != SELECCIO_ESQUEMA:
            raise Esp3Error(f"esp3_campanya: {ruta_sel} diu «schema: {esquema!r}» i aquesta vista només "
                            f"llegeix «{SELECCIO_ESQUEMA}». {_on_buscar()}")
        falta = [k for k in SELECCIO_CLAUS if k not in sel]
        if falta:
            raise Esp3Error(f"esp3_campanya: {ruta_sel} no és un {SELECCIO_ESQUEMA} complet: falten {falta}. "
                            f"{_on_buscar()}")
    else:
        falten.append(f"no hi ha {ruta_sel}: la selecció §7.1 no s'ha executat")

    # L'esp3_v2 de cada candidat: el vocabari tancat (enums) el escriu el propi fitxer; la selecció es
    # valida contra ell, no contra una llista copiada aquí.
    comuns: Dict[str, Any] = {}
    candidats: Dict[str, Any] = {}
    for cand, ident in sorted((sel or {}).get("ident", {}).items()):
        ruta = dir_ / "resultats/seleccio" / f"esp3_v2_{cand}.json"
        if not ruta.is_file():
            falten.append(f"no hi ha {ruta}: l'avaluació {SCHEMA} de {cand} no s'ha exportat")
            continue
        p = valida_esp3_v2(_carrega_json(ruta, f"l'esp3_v2 de {cand}"), ruta)
        for k in ("enums", "definicions", "canvis_vs_v1", "nota", "provisional", "sintetic", "compatible_amb"):
            if k in p:
                comuns.setdefault(k, p[k])
        meta = meta_de(ruta)
        citables, avis = citable(p, meta)
        # `doc` és l'esp3_v2 sencer (no només el bloc «avaluacio»): les vistes de l'exemple i les d'una
        # campanya són les mateixes funcions i esperen el document sencer.
        candidats[cand] = {"ident": ident, "rel": str(ruta.relative_to(DES.neudet_root())),
                           "doc": p, "meta": meta, "citables": citables, "avis": avis}
    return {"id": id_, "rel": CAMP_REL + id_ + "/", "campanya": campanya, "demanda": dem,
            "agrupacions": agr, "geometries": geo, "seleccio": sel,
            "seleccio_rel": SELECCIO_REL if sel else None,
            "comuns": comuns, "candidats": candidats, "resposta": res, "verificacio": ver,
            "falten": falten}