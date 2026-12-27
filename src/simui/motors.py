"""«Motors: límits i discrepàncies» (coordinador amb Albert, 2-12): **només lectura**, res copiat.

- `docs/site/detector/limits_motors.md` (neudet, font única dels límits per energia): la taula entre `<!-- limits_motors:inici` i
  `<!-- limits_motors:fi -->`, columna per columna, com la llegeix `limits_motors.py` de neudet.
- `docs/site/detector/discrepancies.yaml` (neudet, registre de discrepàncies i deficiències dels motors): les entrades tal com són.

Els filtres (motor, material, energia, estat) són opcions que surten de les mateixes dades; el que no es pot classificar
(un motor o un material escrit en text lliure) es mostra tal com és. Si una font no hi és o no té la forma del contracte, es peta
dient on buscar-la (MAI INVENTIS); una entrada amb un `estat` fora del vocabulari o un `id` repetit també peta.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List

import yaml

from simphy.mcgen import design as DES
from simui import tasques as TQ

LIMITS_REL = "docs/site/detector/limits_motors.md"
DISCREP_REL = "docs/site/detector/discrepancies.yaml"
DOCS_MOTORS: Dict[str, str] = {
    "docs/site/detector/estat_materials_B1.md": "Estat dels materials i motors B1 (neutrons i gammes)",
}
CAP_LIMITS = ["motor", "fins a (MeV)", "avís a partir de (MeV)", "condició", "codi", "text de l'avís", "per què", "font"]
ESTATS = ("obert", "explicat", "corregit", "acceptat")
CAMPS_OBLIGATORIS = ("id", "data", "motors", "estat")


def versio(rel: str) -> Dict[str, Any]:
    """El darrer commit que ha tocat `rel` a `NEUDET_ROOT` (per veure si el registre queda abandonat) i si hi ha canvis sense commit.
    Si git no ho pot dir, `commit` és `None` i `motiu` diu per què: les dades es mostren igual."""
    root = str(DES.neudet_root())

    def git(*a: str) -> str:
        return subprocess.run(["git", "-C", root, *a, "--", rel], capture_output=True, text=True, timeout=10, check=True).stdout.strip()

    try:
        linia = git("log", "-1", "--format=%h %cs")
        brut = bool(git("status", "--porcelain"))
    except (OSError, subprocess.SubprocessError) as e:
        return {"commit": None, "data": None, "modificat": False, "motiu": (getattr(e, "stderr", None) or str(e)).strip()}
    if not linia:
        return {"commit": None, "data": None, "modificat": brut, "motiu": f"{rel} no té cap commit a {root}"}
    commit, data = linia.split()
    return {"commit": commit, "data": data, "modificat": brut, "motiu": None}


def limits() -> Dict[str, Any]:
    p = Path(DES.neudet_root()) / LIMITS_REL
    linies = TQ._llegeix(p, "la taula de límits dels motors de neudet (NEUDET_ROOT)")
    try:
        i = next(k for k, l in enumerate(linies) if "limits_motors:inici" in l)
        j = next(k for k, l in enumerate(linies) if "limits_motors:fi" in l and k > i)
    except StopIteration:
        raise ValueError(f"{p}: falten les marques `<!-- limits_motors:inici` / `<!-- limits_motors:fi -->` de la taula") from None
    t = TQ.taules(linies[i:j + 1])
    if len(t) != 1 or t[0]["cap"] != CAP_LIMITS:
        raise ValueError(f"{p}: la taula entre les marques ha de tenir les columnes {CAP_LIMITS} (en aquest ordre); "
                         f"hi ha {t[0]['cap'] if t else 'cap taula'}")
    files = []
    for f in t[0]["files"]:
        if len(f["cel"]) != len(CAP_LIMITS):
            raise ValueError(f"{p}:{i + f['n']}: la fila té {len(f['cel'])} cel·les i la taula en té {len(CAP_LIMITS)}")
        files.append({"linia": i + f["n"], **dict(zip(CAP_LIMITS, f["cel"]))})
    notes = [l for l in linies[j + 1:] if l.strip()]
    return {"font": str(p), "cap": CAP_LIMITS, "files": files, "notes": notes, "versio": versio(LIMITS_REL)}


def _tokens_motor(m: str) -> str:
    """El motor tal com el diu l'entrada, fins al primer espai (`B1 (ckpt …)` → `B1`); `Geant4` i `geant4` són el mateix."""
    w = str(m).split()[0] if str(m).split() else str(m)
    return "geant4" if w.lower() == "geant4" else w


def _tokens_material(m: str) -> List[str]:
    net, n = str(m), 1
    while n:                                    # de dins cap enfora: «(canals (n,2n), …)» porta parèntesis niats
        net, n = re.subn(r"\([^()]*\)", "", net)
    return [x.strip() for x in net.split(",") if x.strip() and x.strip() not in ("—", "-")]


def discrepancies() -> Dict[str, Any]:
    p = Path(DES.neudet_root()) / DISCREP_REL
    if not p.is_file():
        raise RuntimeError(f"no hi ha {p} — el registre de discrepàncies és a neudet, `docs/site/detector/discrepancies.yaml` "
                           "(es demana al coordinador de neudet; la UI no el reconstrueix)")
    d = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not isinstance(d, list) or not d:
        raise ValueError(f"{p}: ha de ser una llista d'entrades (`- id: …`)")
    vistos: Dict[str, int] = {}
    out: List[Dict[str, Any]] = []
    for k, e in enumerate(d, 1):
        if not isinstance(e, dict):
            raise ValueError(f"{p}: l'entrada {k} no és un diccionari")
        falta = [c for c in CAMPS_OBLIGATORIS if c not in e]
        if falta:
            raise ValueError(f"{p}: l'entrada {k} ({e.get('id', '?')}) no té {', '.join(falta)}")
        if e["estat"] not in ESTATS:
            raise ValueError(f"{p}: l'entrada {e['id']} té estat «{e['estat']}»; ha de ser un de {', '.join(ESTATS)}")
        if e["id"] in vistos:
            raise ValueError(f"{p}: l'id {e['id']} surt dues vegades (entrades {vistos[e['id']]} i {k})")
        vistos[e["id"]] = k
        mots = e["motors"] if isinstance(e["motors"], list) else [e["motors"]]
        en = e.get("energia_MeV")
        if en is not None and not (isinstance(en, list) and len(en) == 2 and all(isinstance(x, (int, float)) for x in en)):
            raise ValueError(f"{p}: {e['id']}: `energia_MeV` ha de ser [de, a] (MeV)")
        out.append({**e, "data": str(e["data"]), "motors": [str(m) for m in mots],
                    "motors_norm": sorted({_tokens_motor(m) for m in mots}),
                    "materials_norm": _tokens_material(e.get("material", "")),
                    # [0, 0] = «sense energia» a neudet (p. ex. una deficiència de model): no es filtra com a energia 0
                    "sense_energia": en is None or list(en) == [0, 0]})
    return {"font": str(p), "entrades": out, "versio": versio(DISCREP_REL), "darrera_data": max((e["data"] for e in out), default=None),
            "motors": sorted({m for e in out for m in e["motors_norm"]}, key=str.lower),
            "materials": sorted({m for e in out for m in e["materials_norm"]}, key=str.lower),
            "estats": [s for s in ESTATS if any(e["estat"] == s for e in out)],
            "llegenda_estats": list(ESTATS)}


def doc_fitxer(rel: str) -> Path:
    """Camí segur d'un document de referència de motors dins neudet (només llista explícita)."""
    rel = (rel or "").strip()
    if rel not in DOCS_MOTORS:
        raise PermissionError(f"Document de motors no autoritzat: {rel!r}")
    f = Path(DES.neudet_root()) / rel
    if not f.is_file():
        raise FileNotFoundError(f"Falta {f} a neudet")
    return f


def motors() -> Dict[str, Any]:
    root = Path(DES.neudet_root())
    docs = [{"rel": rel, "titol": titol} for rel, titol in DOCS_MOTORS.items() if (root / rel).is_file()]
    return {"limits": limits(), "discrepancies": discrepancies(), "docs": docs}
