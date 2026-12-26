"""marc.py — Laboratori · «Mètode i marc»: les tres peces, els esglaons i el diagnòstic, llegits de neudet.

**Cap text ni cap xifra no s'escriu aquí.** Cada bloc és un tros d'un document de neudet, tallat pels seus títols.
Si neudet canvia un títol, el bloc diu quin tros no troba i on, i la resta es veu igual.

**Adoptat o proposta** tampoc no ho decideix la UI: surt de les paraules del document.
- «adoptat/acceptat per Albert» al tros → `adoptat`;
- la capçalera de MARC.md l'anomena entre «Adoptat fins ara» i «La resta és proposta» → `adoptat`;
- «oberta a propostes» al tros → `obert`;
- el document es declara «Per discutir» → `proposta`.
Si no en diu res, `sense_dir`. El que MARC.md declara adoptat a la capçalera es mostra literal, a dalt dels seus blocs.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from simphy.mcgen import design as DES

from . import neudet_branques as NB
from .esp3_ui import citable

DIR = "docs/site/espectrometria/"
METODE, TEORIA, MARC = DIR + "METODE_GENERAL.md", DIR + "teoria/README.md", DIR + "teoria/MARC.md"
COSTAT = "disseny/experiments/x35_sense_suposar/resultat/costat/costat.json"
COSTAT_SCHEMA = "neudet_costat_v1"
COSTAT_CLAUS = ("geometria", "talls", "finestra", "font", "veritat", "lectura", "mes_menys", "tolerancia", "interval")
#: (id, títol, [(fitxer, comença amb, acaba abans de)]). «acaba» None = fins al següent títol `##`.
BLOCS = (
    ("fases", "Les dues fases, i quan es passa a la segona", ((METODE, "**Dues fases", "*Encara no és del tot així"),)),
    ("peces", "Les tres peces: geometria (Q), suposició (S) i lector (L)",
     ((METODE, "**Dues preguntes que convé separar", "**Dues fases"), (TEORIA, "## Tres peces", None))),
    ("esglaons", "Els tres esglaons", ((MARC, "## Els esglaons", None),)),
    ("diagnostic", "Què falta, quan no s'hi arriba", ((MARC, "## Què falta, quan no s'hi arriba", None),)),
    ("calibrar", "Calibrar el detector abans de mesurar", ((METODE, "### 8. Calibrar el detector", "## "),)),
    ("segona", "Què demanaria la segona fase", ((METODE, "- Decidir què demana la segona fase", "- Fonts descentrades"),)),
    ("decidir", "El que ha de decidir Albert", ((MARC, "## El que ha de decidir Albert", None),)),
)
#: blocs que s'adopten per nom a la capçalera de MARC.md («Adoptat fins ara: … (pas 8) … La resta és proposta»).
NOM_ADOPTAT = {"calibrar": "(pas 8)"}
#: els documents sencers, per llegir-los a sota.
DOCS = (("Mètode general", METODE), ("Marc general (proposta)", MARC), ("On som", TEORIA),
        ("Q: la geometria", DIR + "teoria/Q.md"), ("L: el lector", DIR + "teoria/LECTOR.md"),
        ("Afirmacions, una a una", DIR + "teoria/AFIRMACIONS.md"),
        ("Sense suposar res (x35)", "disseny/experiments/x35_sense_suposar/README.md"),
        ("Calibrar el detector (x36)", "disseny/experiments/x36_calibratge/README.md"))
ESTATS = ("adoptat", "obert", "proposta", "sense_dir")


def _llegeix(root: Path, rel: str) -> Optional[str]:
    try:
        return (root / rel).read_text(encoding="utf-8")
    except OSError:
        return None


def tros(text: str, comenca: str, acaba: Optional[str]) -> Optional[str]:
    """Les línies des de la que comença amb `comenca` fins abans de la que comença amb `acaba` (o del següent `## `)."""
    ls = text.splitlines()
    i = next((k for k, l in enumerate(ls) if l.startswith(comenca)), None)
    if i is None:
        return None
    fi = acaba or "## "
    j = next((k for k in range(i + 1, len(ls)) if ls[k].startswith(fi)), None)
    if j is None and acaba:
        return None                                            # sense el final no se sap què és del bloc: es diu, no s'endevina
    cos = ls[i + 1 if comenca.startswith("#") else i:j]
    return "\n".join(cos).strip()


def capcalera(text: str) -> str:
    """El primer paràgraf després del títol: on el document diu què és i què n'és adoptat."""
    return next((p.strip() for p in re.split(r"\n\s*\n", text) if p.strip() and not p.startswith("#")), "")


def estat(cos: str, cap: str) -> str:
    if re.search(r"\b(adoptat|adoptada|acceptat|acceptada) per Albert", cos):
        return "adoptat"
    if "oberta a propostes" in cos:
        return "obert"
    if "Per discutir" in cap or re.search(r"\bProposta\b", cos):
        return "proposta"
    return "sense_dir"


def adoptat_a_la_capcalera(id_: str, cap_marc: str) -> bool:
    m = re.search(r"Adoptat fins ara:(.*?)La resta és proposta", cap_marc, re.S)
    return bool(m and id_ in NOM_ADOPTAT and NOM_ADOPTAT[id_] in m.group(1))


def _costat(root: Path) -> Dict[str, Any]:
    """L'interval sense suposar res al costat del ± del lector. Si neudet no l'ha escrit, es diu quin fitxer falta."""
    f = root / COSTAT
    if not f.is_file():
        return {"rel": COSTAT, "falta": True}
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        meta = json.loads(f.with_name("meta.json").read_text(encoding="utf-8"))
        if d.get("schema") != COSTAT_SCHEMA:
            raise ValueError(f"schema {d.get('schema')!r}, i s'esperava {COSTAT_SCHEMA!r}")
        for i, x in enumerate(d["files"]):
            falten = [k for k in COSTAT_CLAUS if k not in x]
            if falten:
                raise ValueError(f"files[{i}] no porta {', '.join(falten)}")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return {"rel": COSTAT, "error": f"{COSTAT}: {exc}"}
    net, avisos = citable(d, meta)
    return {"rel": COSTAT, "dades": d, "citable": net, "avisos": avisos}


def marc() -> Dict[str, Any]:
    root = Path(DES.neudet_root())
    textos = {rel: _llegeix(root, rel) for rel in dict.fromkeys(
        [r for _, _, ts in BLOCS for r, _, _ in ts] + [r for _, r in DOCS])}
    blocs: List[Dict[str, Any]] = []
    cap_marc = capcalera(textos[MARC] or "")
    for id_, titol, ts in BLOCS:
        parts, errors = [], []
        for rel, a, b in ts:
            if textos[rel] is None:
                errors.append(f"falta {rel}")
                continue
            t = tros(textos[rel], a, b)
            if t is None:
                errors.append(f"{rel} no té el tros que comença amb «{a}»" + (f" i acaba abans de «{b}»" if b else ""))
                continue
            parts.append({"rel": rel, "text": t})
        cap = capcalera(textos[ts[0][0]] or "")
        cos = "\n".join(p["text"] for p in parts)
        blocs.append({"id": id_, "titol": titol, "parts": parts, "errors": errors,
                      "estat": None if not parts else "adoptat" if adoptat_a_la_capcalera(id_, cap_marc) else estat(cos, cap),
                      "capcalera": cap_marc if parts and (ts[0][0] == MARC or id_ in NOM_ADOPTAT) else None})
    falten = [r for r, t in textos.items() if t is None]
    return {"blocs": blocs, "costat": _costat(root),
            "docs": [{"nom": n, "rel": r, "text": textos[r]} for n, r in DOCS],
            "falta": NB.on_es(falten) if falten else None}
