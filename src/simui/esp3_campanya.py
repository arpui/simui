"""esp3_campanya.py — les campanyes REALS d'ESP-3 al Laboratori (LAB-CREF). Només lectura.

Font: `NEUDET_ROOT/disseny/campanyes/<id>/`. Una campanya és «d'ESP-3» si té la seva demanda
(`demanda.yaml`) i les agrupacions congelades (`agrupacions.json`); la detecció és genèrica — cap
campanya concreta està codificada aquí, qualsevol campanya futura amb aquestes dues peces surt a la
llista i es llegeix amb els mateixos lectors.

La UI no calcula res: la demanda i les agrupacions viatgen literals; la selecció (`seleccio.json`,
esquema `seleccio_v1`) i l'`esp3_v2` de cada candidat es llegeixen tal com neudet els escriu i es
validen contra els `enums` del propi JSON (com a `esp3_ui.carrega_avaluacio`). Els `R.npz` (les
corbes de resposta per tub) estan exclosos de Git a neudet: la fitxa de resposta diu on són i no
inventa cap corba a partir dels comptes cruds. MAI INVENTIS.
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
#: les dues peces que fan d'una campanya una campanya d'ESP-3 (detectores, no cap id concret).
DEMANDA_FITXER = "demanda.yaml"
AGRUPACIONS_FITXER = "agrupacions.json"
#: la selecció §7.1 de la campanya: el veredicte finalista i les lectures per candidat.
SELECCIO_REL = "resultats/seleccio/seleccio.json"
SELECCIO_ESQUEMA = "seleccio_v1"
#: claus estructurals de `seleccio.json` (les escriu `neudet.esp3.seleccio`; aquí només es mira que hi siguin).
SELECCIO_CLAUS = ("schema", "ident", "finalista", "avis")
#: la resposta per tub: `resposta_tubs_v1`, un directori per geometria i motor.
RESPONSES_REL = "resultats/"
RESPONSES_ESQUEMA = "resposta_tubs_v1"
RESPONSES_CLAUS = ("schema", "id_R", "geometria_id", "noms_tubs", "n_tubs", "nE", "normalitzacio")


def _arrel() -> Path:
    return DES.neudet_root() / CAMP_REL


def _on_buscar() -> str:
    neu = DES.neudet_root()
    return (f"NEUDET_ROOT={neu} apunta al repo de neudet; les campanyes d'ESP-3 hi són a "
            f"{neu / CAMP_REL} (una n'hi ha si té {DEMANDA_FITXER} + {AGRUPACIONS_FITXER}). "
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
        falta = [f for f in (DEMANDA_FITXER, AGRUPACIONS_FITXER) if not (d / f).is_file()]
        if falta:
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
    res, e = _tenta(resposta, id_); falten += [e] if e else []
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
            "agrupacions": agr, "seleccio": sel, "seleccio_rel": SELECCIO_REL if sel else None,
            "comuns": comuns, "candidats": candidats, "resposta": res, "falten": falten}