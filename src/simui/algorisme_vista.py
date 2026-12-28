"""v7 · S2-S4: el que neudet publica a `disseny/campanyes/<id>/algorisme/` (contracte: `disseny/exemples/README.md`,
«Quatre regles per ensenyar-ho»).

Només lectura: l'evidència és de cada xifra (`perfil` i `particions`: previst; `llegits`; `verificats`), el veredicte és el
de neudet (no es dedueix de l'error) i el comparador no ordena res que neudet no hagi ordenat.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

ALGORISME_DIR = "algorisme"
INDEX_FITXER = "index.json"
SCHEMA_INDEX = "neudet_algorisme_index_v1"
SCHEMA_CAPACITAT = "neudet_capacitat_v1"
CAPCALERA = ("demanda", "detector_id", "classes", "N_treball", "avis", "estats", "corba_N")
GEOMETRIA = ("nivell", "identitat", "cobertura", "llegits", "verificats", "origen_id", "origen", "hash", "caixa",
             "perfil", "particions")
IDENTITAT = ("geometria", "resposta", "lectura")


def _geometria(nom: str, g: Dict[str, Any], caixes: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {k: g.get(k) for k in GEOMETRIA}
    out["nom"] = nom
    out["passa"] = (g.get("lector") or {}).get("passa")           # va a l'etapa següent; no vol dir que compleixi
    out["bloc"] = (caixes.get(g.get("caixa")) or {}).get("bloc")
    return out


def _objecte(ruta: Path) -> Dict[str, Any]:
    dades = json.loads(ruta.read_text(encoding="utf-8"))
    if not isinstance(dades, dict):
        raise ValueError("no és un objecte JSON")
    return dades


def _demanda(arrel: Path, entrada: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {k: entrada.get(k) for k in ("nom", "id", "que", "estat")}
    out["capcalera"], out["geometries"], out["avisos"] = None, [], []
    rel = entrada.get("capacitat")
    if not rel:
        return out
    ruta = (arrel / str(rel)).resolve()
    if arrel.resolve() not in ruta.parents:
        out["avisos"].append(f"l'índex apunta fora d'algorisme/: {rel!r}")
        return out
    if not ruta.is_file():
        if entrada.get("estat") == "feta":
            out["avisos"].append(f"l'índex la dona per feta i no hi ha {ruta}")
        return out
    try:
        cap = _objecte(ruta)
    except (OSError, ValueError) as exc:
        out["avisos"].append(f"no es pot llegir {ruta}: {exc}")
        return out
    if cap.get("schema") != SCHEMA_CAPACITAT:
        out["avisos"].append(f"schema desconegut a {ruta}: {cap.get('schema')!r} (esperat {SCHEMA_CAPACITAT!r})")
    out["capcalera"] = {k: cap.get(k) for k in CAPCALERA}
    out["fitxer"] = str(ruta)
    geos = cap.get("geometries")
    if isinstance(geos, dict) and all(isinstance(g, dict) for g in geos.values()):
        out["geometries"] = [_geometria(n, g, cap.get("caixes") or {}) for n, g in geos.items()]   # l'ordre de neudet
    else:
        out["avisos"].append(f"{ruta} no porta `geometries`")
    return out


def algorisme(dir_: Path) -> Optional[Dict[str, Any]]:
    """El bloc `algorisme` de la campanya, o None si no publica índex (les d'abans de la v7: es veuen com sempre)."""
    arrel = Path(dir_) / ALGORISME_DIR
    ruta = arrel / INDEX_FITXER
    if not ruta.is_file():
        return None
    avisos: List[str] = []
    try:
        idx = _objecte(ruta)
        entrades = idx.get("demandes")
        if not isinstance(entrades, list) or not all(isinstance(e, dict) for e in entrades):
            raise ValueError("no porta `demandes[]`")
    except (OSError, ValueError) as exc:
        return {"demandes": [], "avisos": [f"no es pot llegir {ruta}: {exc}"]}
    if idx.get("schema") != SCHEMA_INDEX:
        avisos.append(f"schema desconegut a {ruta}: {idx.get('schema')!r} (esperat {SCHEMA_INDEX!r})")
    return {"versio_algorisme": idx.get("versio_algorisme"), "detector_id": idx.get("detector_id"),
            "demandes": [_demanda(arrel, e) for e in entrades], "avisos": avisos}


def estat_etapes(etapes: List[Dict[str, Any]], declarades: Dict[str, Any], alg: Dict[str, Any]) -> None:
    """Una etapa amb `demanda` al `campanya.yaml` (`transport: cap`: no corre res ni fa `comprova.json`) pren l'estat
    d'aquella demanda a `index.json`. Sense `demanda`, l'etapa queda com era."""
    demandes = {d.get("nom"): d for d in alg.get("demandes") or []}
    for e in etapes:
        nom = (declarades.get(e.get("nom")) or {}).get("demanda")
        if nom is None:
            continue
        estat = (demandes.get(nom) or {}).get("estat")
        e["demanda"] = {"nom": nom, "estat": estat}
        if not estat:
            alg.setdefault("avisos", []).append(
                f"l'etapa {e.get('nom')} és de la demanda {nom} i `algorisme/index.json` no en dona l'estat")


def compara(blocs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """S4. `blocs`: demandes de `algorisme()`, cadascuna amb `campanya`. Mateixa demanda (`id`): de prestacions. Demandes
    diferents amb el mateix detector: només descriptiva. Ni l'una ni l'altra: no es comparen. Cap rànquing: les files
    surten en l'ordre de neudet, i les que passen (els empats) surten totes."""
    if len(blocs) < 2:
        raise ValueError("per comparar calen dues demandes")
    sense = [f"{b['campanya']} · {b['nom']}" for b in blocs if not b.get("capcalera") or not b.get("id")]
    if sense:
        raise ValueError(f"sense `capacitat.json` o sense identificador, no es pot comparar: {', '.join(sense)}")
    detectors = [b["capcalera"].get("detector_id") for b in blocs]
    if len({b["id"] for b in blocs}) == 1:
        mode = "prestacions"
    elif all(detectors) and len(set(detectors)) == 1:
        mode = "descriptiva"
    else:
        raise ValueError("demandes diferents i detectors diferents: no es poden comparar")
    files: Dict[Any, Dict[str, Any]] = {}
    for i, b in enumerate(blocs):
        for g in b["geometries"]:
            ident = g.get("identitat") or {}
            clau: Any = tuple(ident.get(k) for k in IDENTITAT)
            if not all(clau):                                          # sense identitat completa no s'aparella
                clau = (i, g["nom"])
            fila = files.setdefault(clau, {"noms": [], "bloc": g.get("bloc"), "celes": [None] * len(blocs)})
            if g["nom"] not in fila["noms"]:
                fila["noms"].append(g["nom"])
            treball = b["capcalera"].get("N_treball")
            previst = next((p for p in g.get("perfil") or [] if p.get("N") == treball), None)
            fila["celes"][i] = {"previst": previst and {"N": previst.get("N"), "finestres": previst.get("finestres")},
                                "llegits": g.get("llegits") or [], "verificats": g.get("verificats") or [],
                                "passa": g.get("passa"), "cobertura": g.get("cobertura")}
    return {"mode": mode, "columnes": [{"campanya": b["campanya"], "nom": b["nom"], "id": b["id"], "que": b["que"],
                                        "detector_id": d} for b, d in zip(blocs, detectors)],
            "files": list(files.values())}
