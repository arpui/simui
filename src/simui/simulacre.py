"""«Prova amb un espectre»: llegeix `algorisme/<demanda>/simulacre/<candidat>.json` de neudet, tal com és (només lectura).

El contracte és `neudet_simulacre_candidat_v1` (neudet, `disseny/exemples/README.md`). Aquí no es calcula res: es passa el fitxer i la
seva procedència (`<candidat>.meta.json`)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from simui import campanya_vista as CV

ESQUEMA = "neudet_simulacre_candidat_v1"
PATRO = "algorisme/*/simulacre/*.json"


def _llegeix(f: Path) -> Dict[str, Any]:
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise CV.CampanyaError(f"no puc llegir {f}: {e}")


def _procedencia(f: Path) -> Dict[str, Any]:
    m = f.with_name(f.stem + ".meta.json")
    if not m.is_file():
        return {"falta": f"no hi ha {m.name} al costat: no se sap amb quin neudet s'ha fet"}
    d = _llegeix(m)
    g = (d.get("git") or {}).get("neudet") or {}
    return {"script": d.get("script"), "neudet": g.get("commit"), "brut": g.get("dirty")}


def simulacre(camp_id: str, candidat: str) -> Dict[str, Any]:
    """`te`: la campanya té algun simulacre. `demandes`: els d'aquest candidat (buit: pendent, amb l'ordre per generar-lo).
    `<id>_resultats` mira a `<id>`, que és on neudet els escriu."""
    if not candidat or Path(candidat).name != candidat or candidat in (".", ".."):
        raise CV.CampanyaError(f"nom de candidat no vàlid: {candidat!r}")
    base = camp_id[: -len("_resultats")] if camp_id.endswith("_resultats") else camp_id
    d = CV.dir_de(base)
    tots = [f for f in sorted(d.glob(PATRO)) if not f.name.endswith(".meta.json")]
    if not tots:
        return {"te": False, "campanya": base, "demandes": []}
    demandes: List[Dict[str, Any]] = []
    for f in (f for f in tots if f.stem == candidat):
        doc = _llegeix(f)
        if doc.get("schema") != ESQUEMA:
            raise CV.CampanyaError(f"{f}: schema {doc.get('schema')!r}; aquí només es llegeix {ESQUEMA}")
        if (doc.get("campanya"), doc.get("candidat")) != (base, candidat):
            raise CV.CampanyaError(f"{f}: diu campanya {doc.get('campanya')!r} i candidat {doc.get('candidat')!r}, "
                                   f"i és a {base} / {candidat}")
        demandes.append({"dades": doc, "fitxer": str(f.relative_to(d)), "procedencia": _procedencia(f)})
    r: Dict[str, Any] = {"te": True, "campanya": base, "demandes": demandes}
    if not demandes:
        r["ordre"] = f"python scripts/disseny/marc_simulacre.py {base} {candidat}"
    return r
