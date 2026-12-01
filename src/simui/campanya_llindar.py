"""campanya_llindar.py — el llindar d'edep de cada ε d'un resultat (LLINDAR; neudet `docs/site/detector/llindar_edep.md`, 1-12).

La UI no calcula res: llegeix les claus additives que neudet escriu al `resultats_tub.json` d'un motor: a primer nivell `llindar_keV`
(el del resultat principal; 0 = sense llindar), `llindar_aplicat` (només Geant4 en aplica un) i `llindar_nominal_keV` (opcional); i
`llindars` = `{"<keV>": {"llindar_keV", "candidats": {hash: {"tubs": [{i, comptes, eps, sig}]}}}}` (el mateix truth a cada llindar).
Aquí només es retorna, per al `hash` demanat, el que hi ha tal com és. Un resultat sense `llindar_keV` (anterior a LLINDAR) **no es
suposa 0**: `llindar_keV` surt `None` i la pàgina diu «llindar no declarat». Un `llindars` mal format és un error en paraules, amb on
buscar-ho (mai s'estira ni es retalla res).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional, Union

PathLike = Union[str, Path]


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _fitxer(path: PathLike) -> Optional[Path]:
    p = Path(path)
    if p.is_dir():
        p = p / "resultats_tub.json"
    return p if p.is_file() else None


def _llegeix(path: PathLike, hash_: str) -> Dict[str, Any]:
    """`{llindar_keV, llindar_aplicat, llindar_nominal_keV, llindars: [{llindar_keV, tubs}]}` del `resultats_tub.json` de `path`
    (el fitxer o la carpeta del motor), per al candidat `hash_`. `llindars` va ordenat per keV i buit si neudet no n'escriu.
    Un error de format surt a `error` (en paraules), sense tombar la resta de la pàgina."""
    out: Dict[str, Any] = {"llindar_keV": None, "llindar_aplicat": None, "llindar_nominal_keV": None, "llindars": []}
    f = _fitxer(path)
    if f is None:
        return out
    try:
        doc = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        out["error"] = f"{f}: no es pot llegir el llindar: {e}"
        return out
    if not isinstance(doc, dict):
        return out
    for k in ("llindar_keV", "llindar_nominal_keV"):
        if doc.get(k) is not None:
            if not _num(doc[k]) or doc[k] < 0:
                out["error"] = f"{f}: {k} = {doc[k]!r}: cal un nombre ≥ 0 (keV; contracte neudet llindar_edep.md)"
                return out
            out[k] = float(doc[k])
    if doc.get("llindar_aplicat") is not None:
        out["llindar_aplicat"] = bool(doc["llindar_aplicat"])
    ll = doc.get("llindars")
    if ll is None:
        return out
    en = doc.get("energies_MeV")
    if not isinstance(ll, dict):
        out["error"] = f"{f}: `llindars` ha de ser un objecte {{\"<keV>\": …}} (neudet llindar_edep.md)"
        return out
    for clau, bloc in ll.items():
        if not isinstance(bloc, dict) or not _num(bloc.get("llindar_keV")) or abs(float(bloc["llindar_keV"]) - float(clau)) > 1e-9:
            out["error"] = f"{f}: llindars.{clau}.llindar_keV no coincideix amb la clau ({(bloc or {}).get('llindar_keV') if isinstance(bloc, dict) else bloc!r}): neudet ho ha d'escriure igual"
            return out
        cand = ((bloc.get("candidats") or {}).get(hash_)) if isinstance(bloc.get("candidats"), dict) else None
        if cand is None:
            continue
        tubs = cand.get("tubs") if isinstance(cand, dict) else None
        if not isinstance(tubs, list):
            out["error"] = f"{f}: llindars.{clau}.candidats.{hash_}.tubs ha de ser una llista (neudet llindar_edep.md)"
            return out
        for t in tubs:
            for k in ("eps", "sig"):
                if not isinstance(t.get(k), list) or (isinstance(en, list) and len(t[k]) != len(en)):
                    out["error"] = (f"{f}: llindars.{clau}.candidats.{hash_}.tubs[{t.get('i')}].{k} no s'alinea amb energies_MeV "
                                    f"({len(en) if isinstance(en, list) else '?'} energies): neudet ho ha d'escriure alineat")
                    return out
        d = bloc.get("definicio")
        if d is not None and not isinstance(d, str):
            out["error"] = f"{f}: llindars.{clau}.definicio ha de ser un text (neudet llindar_edep.md)"
            return out
        out["llindars"].append({"llindar_keV": float(bloc["llindar_keV"]), "tubs": tubs, "definicio": d})   # `definicio`: la de neudet, mai inventada
    out["llindars"].sort(key=lambda b: b["llindar_keV"])
    return out


#: Dues ε, cadascuna amb el seu nom (coordinador 1-12; contracte additiu): ε_capt = captures sense llindar (fitxa principal, porta §6);
#: ε_det(L) = esdeveniments amb edep al gas actiu > L, a la clau `llindars` (cada entrada porta la seva `definicio`).
NOM_CAPT = "ε_capt"


def nom_det(keV: float) -> str:
    return f"ε_det({keV:g} keV)"


def etiqueta(keV: Optional[float]) -> str:
    """El text que la pàgina posa a cada ε: «llindar 150 keV»; sense llindar declarat, «llindar no declarat» (mai un 0 inventat)."""
    return "llindar no declarat" if keV is None else f"llindar {keV:g} keV"


def de_entrada(path: PathLike, hash_: str) -> Dict[str, Any]:
    """Com `_llegeix`, amb l'`etiqueta` de la pàgina al resultat principal i a cada llindar de `llindars`."""
    out = _llegeix(path, hash_)
    out["etiqueta"] = etiqueta(out["llindar_keV"])
    out["nom"] = NOM_CAPT                                   # la fitxa principal són les captures, sense llindar (coordinador 1-12)
    for b in out["llindars"]:
        b["etiqueta"] = etiqueta(b["llindar_keV"])
        b["nom"] = nom_det(b["llindar_keV"])                # a `llindars` (0 inclòs): esdeveniments amb edep al gas actiu > L
    return out


#: Coordinador 1-12 (traçabilitat): una ε de la xarxa és «llindar 0 keV» (la xarxa no aplica cap llindar d'edep); no és una dada de neudet.
LLINDAR_XARXA_KEV = 0.0


def de_motor(doc: Any, motor: Optional[str]) -> Dict[str, Any]:
    """El llindar de les ε d'una etapa (taula de campanya), amb l'`etiqueta` de la pàgina i la `font`: `neudet` si el `resultats_tub.json` el
    declara (`llindar_keV`); si no, la xarxa és 0 keV (`xarxa`, regla del coordinador) i Geant4 és «llindar no declarat» (mai s'hi suposa 0)."""
    if isinstance(doc, dict) and _num(doc.get("llindar_keV")) and doc["llindar_keV"] >= 0:
        keV, font = float(doc["llindar_keV"]), "neudet"
    elif isinstance(motor, str) and ("geant4" in motor.lower() or motor.lower().endswith("_g4") or motor.lower() == "g4"):
        keV, font = None, "no declarat"
    elif motor:
        keV, font = LLINDAR_XARXA_KEV, "xarxa"
    else:
        keV, font = None, "no declarat"
    return {"llindar_keV": keV, "etiqueta": etiqueta(keV), "font": font}
