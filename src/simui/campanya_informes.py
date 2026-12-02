"""campanya_informes.py — informes i conclusions d'una campanya (INFORMES-UI; contracte de neudet `simphy_ui.md` §34).

La UI no calcula res: llegeix el que neudet ha escrit i el manifest `campanya_ui.json` llista a `etapes[].informes` (un `.md` amb
capçalera YAML per informe) i a `conclusions` (pregunta del PLA → resposta de 1–3 línies → informe). Les dues claus són additives:
sense elles el manifest és el d'abans i aquí no hi ha res ni cap error. Si el manifest anomena un fitxer que no hi és, es diu on
buscar-lo (MAI INVENTIS). Un camí que no és dins la campanya (un script, un document de `docs/site/…`) es dona com a text, sense enllaç.
"""
from __future__ import annotations

from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional, Union

from . import campanya_vista as CV

PathLike = Union[str, Path]
CLAUS_INFORME = ("fitxer", "titol", "data", "tipus", "candidats", "dades")
CLAUS_CONCLUSIO = ("pregunta", "resposta", "informe")
TIPUS = ("judici", "analisi", "resum")


def _dins_campanya(d: Path, rel: Any) -> Optional[str]:
    """`rel` si és un fitxer servible de la campanya (existeix, dins la carpeta, tipus permès); si no, None (es dona com a text)."""
    if not isinstance(rel, str) or not rel:
        return None
    try:
        f = CV.fitxer(d, rel)
    except CV.Prohibit:
        return None
    return rel if f.is_file() else None


def _sense_capcalera(text: str) -> str:
    """El cos d'un informe sense la capçalera YAML (`---` … `---`): la capçalera ja és al manifest."""
    if text.startswith("---"):
        fi = text.find("\n---", 3)
        if fi != -1:
            return text[fi + 4:].lstrip("\n")
    return text


def _informe(d: Path, etapa: str, x: Dict[str, Any]) -> Dict[str, Any]:
    camp = d.name
    for k in CLAUS_INFORME:
        if k not in x:
            raise CV.CampanyaError(f"{camp}: etapes[{etapa}].informes: l'entrada {x.get('fitxer', '?')} no té «{k}» (contracte "
                                   f"simphy_ui.md §34a, neudet scripts/disseny/manifest_campanya.py)")
    if x["tipus"] not in TIPUS:
        raise CV.CampanyaError(f"{camp}: etapes[{etapa}].informes: el tipus {x['tipus']!r} de {x['fitxer']} no és cap de {list(TIPUS)} (§34a)")
    f = CV._dins(d, x["fitxer"], camp)
    if not f.is_file():
        raise CV.CampanyaError(f"{camp}: el manifest anomena l'informe {x['fitxer']} i no hi és (etapa {etapa}): "
                               f"regenera el manifest amb scripts/disseny/manifest_campanya.py de neudet")
    doc = x.get("document")
    pref = f"disseny/campanyes/{camp}/"                    # `document` és des de l'arrel del repo: dins la campanya, es pot enllaçar
    doc_c = doc[len(pref):] if isinstance(doc, str) and doc.startswith(pref) else doc
    return {**x, "etapa": etapa,
            "text": _sense_capcalera(f.read_text(encoding="utf-8")),
            "base": PurePosixPath(x["fitxer"]).parent.as_posix(),
            "dades": [{"rel": r, "enllac": _dins_campanya(d, r)} for r in x["dades"]],
            "document": {"rel": doc, "enllac": _dins_campanya(d, doc_c)} if doc else None}


def _etapes(d: Path, doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [(e.get("nom"), e) for e in list(doc.get("etapes") or []) + list(doc.get("etapes_no_declarades") or []) if e.get("informes")]


def de_campanya(dir_: PathLike, hash_: Optional[str] = None) -> Dict[str, Any]:
    """`{id, etapes:[{nom, informes:[...]}], conclusions:[...]}`. Amb `hash_`, només els informes que en parlen (`candidats`) i cap
    conclusió. Sense les claus al manifest, tot buit, sense error."""
    d = Path(dir_)
    doc = CV.manifest(d)
    etapes = []
    for nom, e in _etapes(d, doc):
        inf = [_informe(d, nom, x) for x in e["informes"] if hash_ is None or hash_ in (x.get("candidats") or [])]
        if inf:
            etapes.append({"nom": nom, "informes": inf})
    concl = []
    if hash_ is None:
        for c in doc.get("conclusions") or []:
            for k in CLAUS_CONCLUSIO:
                if k not in c:
                    raise CV.CampanyaError(f"{d.name}: conclusions: l'entrada {c.get('pregunta', '?')} no té «{k}» (§34b, conclusions.yaml)")
            f = CV._dins(d, c["informe"], d.name)
            if not f.is_file():
                raise CV.CampanyaError(f"{d.name}: la conclusió {c['pregunta']} anomena l'informe {c['informe']} i no hi és: "
                                       f"mira {d.name}/conclusions.yaml")
            concl.append({**c, "enllac": _dins_campanya(d, c["informe"])})
    return {"id": d.name, "hash": hash_, "etapes": etapes, "conclusions": concl}
