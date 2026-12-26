"""marc.py — Laboratori · «Mètode i marc»: les fases, les peces, els esglaons i la decisió, llegits de neudet.

**Cap text ni cap xifra no s'escriu aquí.** Cada bloc és un tros d'un document de neudet, tallat pels seus títols.
Si neudet canvia un títol, el bloc diu quin tros no troba i on, i la resta es veu igual.

**Adoptat o proposta** tampoc no ho decideix la UI: cada bloc ensenya la frase de neudet que ho diu (`prova`).
Si la frase no hi és, el bloc surt com a `proposta` (si el tros ho diu) o `sense_dir`, mai com a adoptat.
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
METODE, TEORIA, MARC = DIR + "METODE_GENERAL.md", DIR + "teoria/README.md", DIR + "casos/MARC.md"
COSTAT = "disseny/campanyes/q_lectura_01/etapes/E0_q_lectura/costat.json"
COSTAT_SCHEMA = "neudet_costat_v1"
COSTAT_DALT = ("condicio", "lectura_amb", "interval_amb", "casos")      # sota quines suposicions val cada número: s'ensenya sempre
COSTAT_CLAUS = ("geometria", "talls", "finestra", "font", "veritat", "lectura", "mes_menys", "tolerancia", "interval")
CASOS = DIR + "casos/README.md"
FET = "fet"                                                    # un estat de coses: ni adoptat ni proposta
#: (id, títol, fitxer, comença amb, acaba abans de, prova d'adopció). «acaba» és el títol següent, sigui quin sigui.
_TEORIA_OK = (TEORIA, r"[Mm]arc adoptat per Albert[^.\n]*")
BLOCS = (
    ("pregunta", "La pregunta", TEORIA, "**La pregunta.**", "## ", _TEORIA_OK),
    ("fases", "Les dues fases, i quan es passa a la segona", METODE, "**Dues fases", "**Què volem saber",
     (METODE, r"\*\*Dues fases \(Albert, [^)]*\)\.\*\*")),
    ("peces", "Les cinc peces", TEORIA, "## Les cinc peces", "### ", _TEORIA_OK),
    ("esglaons", "Què se suposa de la font (S)", TEORIA, "### S", "### ", _TEORIA_OK),
    ("lector", "El lector (L), i d'on surt el seu ±", TEORIA, "### L", "### ", _TEORIA_OK),
    ("decisio", "La decisió: prou, falta detector, falta font o no se sap", TEORIA, "### Decisió", "## ", _TEORIA_OK),
    ("codi", "Què fa ja el codi, i què encara no", CASOS, "## Cada peça: què en sabem i què hi ha al codi", "**Un exemple.**", FET),
    ("calibrar", "Calibrar el detector abans de mesurar", METODE, "### 8. Calibrar el detector", "## ",
     (MARC, r"Adoptat fins ara:(?:(?!La resta és proposta).)*?\*\*el detector es calibra[^*]*\*\* \(pas 8\)")),
    ("recorregut", "Com es recorre, de la demanda a la resposta", TEORIA, "## Com es recorre", "## ", _TEORIA_OK),
    ("segona", "Què demanaria la segona fase", METODE, "- Decidir què demana la segona fase", "- ", None),
    ("promet", "El que no promet", TEORIA, "## El que no promet", "## ", _TEORIA_OK),
)
#: els documents sencers, per llegir-los a sota.
DOCS = (("Mètode general", METODE), ("Teoria", TEORIA), ("Casos: què s'ha provat", CASOS),
        ("Q, amb les demostracions", DIR + "casos/Q.md"), ("El lector", DIR + "casos/LECTOR.md"),
        ("Afirmacions, una a una", DIR + "casos/AFIRMACIONS.md"), ("La proposta que va portar a la teoria", MARC),
        ("Sense suposar res (x35)", "disseny/experiments/x35_sense_suposar/README.md"),
        ("La decisió de quatre sortides, provisional (x37)", "disseny/experiments/x37_diagnostic/README.md"),
        ("Calibrar el detector (x36)", "disseny/experiments/x36_calibratge/README.md"))
ESTATS = ("adoptat", "fet", "proposta", "sense_dir")


def _llegeix(root: Path, rel: str) -> Optional[str]:
    try:
        return (root / rel).read_text(encoding="utf-8")
    except OSError:
        return None


def tros(text: str, comenca: str, acaba: str) -> Optional[str]:
    """Les línies des de la que comença amb `comenca` fins abans de la que comença amb `acaba`, o d'un títol de més amunt."""
    ls = text.splitlines()
    i = next((k for k, l in enumerate(ls) if l == comenca or l.startswith(comenca + ("" if comenca[-1] in "*." else " "))
              or l.startswith(comenca) and not comenca.startswith("### ")), None)
    if i is None:
        return None
    nivell = len(acaba) - len(acaba.lstrip("#"))
    fins = tuple("#" * n + " " for n in range(1, (nivell or 3) + 1)) + (acaba,)
    j = next((k for k in range(i + 1, len(ls)) if ls[k].startswith(fins)), len(ls))
    if j < len(ls) and not nivell and not ls[j].startswith(acaba):
        return None                                            # el final que s'esperava no hi és: es diu, no s'endevina
    return "\n".join(ls[i + 1 if comenca.startswith("#") else i:j]).strip()


def adopcio(textos: Dict[str, Optional[str]], on) -> Optional[Dict[str, str]]:
    """La frase literal de neudet que diu que és adoptat, i on és. `None` si no hi és."""
    if on is None:
        return None
    m = re.search(on[1], textos.get(on[0]) or "", re.S)
    return {"rel": on[0], "text": re.sub(r"\s*\n>?\s*", " ", m.group(0))} if m else None


def _costat(root: Path) -> Dict[str, Any]:
    """El ± del lector al costat d'un interval amb una S més ampla. Si neudet no l'ha escrit, es diu quin fitxer falta."""
    f = root / COSTAT
    if not f.is_file():
        return {"rel": COSTAT, "falta": True}
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        meta = json.loads(f.with_name("meta.json").read_text(encoding="utf-8"))
        if d.get("schema") != COSTAT_SCHEMA:
            raise ValueError(f"schema {d.get('schema')!r}, i s'esperava {COSTAT_SCHEMA!r}")
        if [k for k in COSTAT_DALT if not d.get(k)]:
            raise ValueError("no porta " + ", ".join(k for k in COSTAT_DALT if not d.get(k)))
        for i, x in enumerate(d["casos"]):
            falten = [k for k in COSTAT_CLAUS if k not in x]
            if falten:
                raise ValueError(f"casos[{i}] no porta {', '.join(falten)}")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return {"rel": COSTAT, "error": f"{COSTAT}: {exc}"}
    net, avisos = citable(d, meta)
    return {"rel": COSTAT, "dades": d, "citable": net, "avisos": avisos}


def marc() -> Dict[str, Any]:
    root = Path(DES.neudet_root())
    textos = {rel: _llegeix(root, rel) for rel in dict.fromkeys(
        [b[2] for b in BLOCS] + [b[5][0] for b in BLOCS if b[5] and b[5] != FET] + [r for _, r in DOCS])}
    blocs: List[Dict[str, Any]] = []
    for id_, titol, rel, a, z, on in BLOCS:
        cos = tros(textos[rel], a, z) if textos[rel] is not None else None
        error = None if cos else f"falta {rel}" if textos[rel] is None else f"{rel} no té el tros que comença amb «{a}»"
        prova = adopcio(textos, on) if cos and on != FET else None
        estat = None if not cos else FET if on == FET else "adoptat" if prova else "proposta" if re.search(r"\bProposta\b", cos) else "sense_dir"
        blocs.append({"id": id_, "titol": titol, "rel": rel, "text": cos, "error": error, "estat": estat, "prova": prova})
    falten = [r for r, t in textos.items() if t is None]
    return {"blocs": blocs, "costat": _costat(root),
            "docs": [{"nom": n, "rel": r, "text": textos[r]} for n, r in DOCS],
            "falta": NB.on_es(falten) if falten else None}
