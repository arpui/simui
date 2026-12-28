"""v7 · S2: el que neudet publica a `disseny/campanyes/<id>/algorisme/` (contracte: `disseny/exemples/README.md`).

Només lectura. **Lector obert:** de `capacitat.json` només es passa la capçalera (la demanda, el detector, les classes i els
avisos). Els resultats de cada geometria esperen els camps que neudet hi està afegint (`llegits`, `verificats`, veredicte,
identitat, cobertura d'energia).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

ALGORISME_DIR = "algorisme"
INDEX_FITXER = "index.json"
SCHEMA_INDEX = "neudet_algorisme_index_v1"
SCHEMA_CAPACITAT = "neudet_capacitat_v1"
CAPCALERA = ("demanda", "detector_id", "classes", "N_treball", "avis")


def _objecte(ruta: Path) -> Dict[str, Any]:
    dades = json.loads(ruta.read_text(encoding="utf-8"))
    if not isinstance(dades, dict):
        raise ValueError("no és un objecte JSON")
    return dades


def _demanda(arrel: Path, entrada: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {k: entrada.get(k) for k in ("nom", "id", "que", "estat")}
    out["capcalera"], out["avisos"] = None, []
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
