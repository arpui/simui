"""campanya_dieaway.py — el temps de detecció d'un candidat (DIEAWAY; contracte de neudet `simphy_ui.md` §33, v1.37).

La UI no calcula res: llegeix la clau additiva `dieaway` que neudet escriu als `etapes/<E>/motors/<motor>_g4/resultats_tub.json`
(només Geant4 té el temps): a primer nivell les definicions i els paràmetres (W, tram de τ), i a `candidats[<hash>].dieaway` una llista
per mètrica **alineada amb `energies_MeV`** (`null` = no concloent: menys de `n_min` captures; no és 0). Aquí només es troben els fitxers
`_g4` de cada etapa, i es retorna el que hi ha tal com és. Etapa o candidat sense la clau = encara no calculat: `entrades` buit, sense
error. Mai s'inventa res: una llista que no s'alinea amb les energies és un error en paraules, amb on buscar-ho.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Union

from . import campanya_llindar as LL
from . import campanya_vista as CV

PathLike = Union[str, Path]
#: mètriques del §33b; la UI pinta les que hi són (les σ són opcionals) i no n'exigeix cap altra
METRIQUES = ("n_det", "n_events", "tau_us", "tau_sig_us", "tau_n_tram", "t50_us", "t50_sig_us", "t90_us", "t90_sig_us",
             "frac_W", "frac_W_sig", "eps_W", "n_multi_hit")


def _etapes(doc: Dict[str, Any]) -> List[str]:
    """Els noms de totes les etapes del manifest, també les del cens `etapes_no_declarades`."""
    return [e["nom"] for e in list(doc.get("etapes") or []) + list(doc.get("etapes_no_declarades") or []) if e.get("nom")]


def de_candidat(dir_: PathLike, hash_: str) -> Dict[str, Any]:
    """`{"entrades": [...]}`: per cada `etapes/<E>/motors/<motor>_g4/resultats_tub.json` on el candidat `hash_` porta `dieaway`, l'`etapa`, el
    `motor` (carpeta), el `fitxer` (relatiu a la campanya), les `energies_MeV`, el bloc de primer nivell (`global`) i el del candidat
    (`dades`), tal com són. Sense la clau (o sense cap `_g4`): `entrades` buit, sense error."""
    d = Path(dir_)
    camp = d.name
    if not hash_:
        raise CV.CampanyaError("dieaway: falta el hash del candidat")
    out: List[Dict[str, Any]] = []
    for etapa in _etapes(CV.manifest(d)):
        motors = d / "etapes" / etapa / "motors"
        if not motors.is_dir():
            continue
        for g4 in sorted(p for p in motors.iterdir() if p.is_dir() and p.name.endswith("_g4")):
            rt = g4 / "resultats_tub.json"
            if not rt.is_file():
                continue
            rel = f"etapes/{etapa}/motors/{g4.name}/resultats_tub.json"
            doc = CV._json(CV._dins(d, rel, camp))
            cand = (doc.get("candidats") or {}).get(hash_)
            if not isinstance(cand, dict) or cand.get("dieaway") is None:
                continue
            en = doc.get("energies_MeV")
            if not isinstance(en, list) or not en:
                raise CV.CampanyaError(f"{camp}: {rel} no té energies_MeV: no es poden alinear les mètriques de temps de detecció")
            dades = cand["dieaway"]
            if not isinstance(dades, dict):
                raise CV.CampanyaError(f"{camp}: {rel}: candidats.{hash_}.dieaway ha de ser un objecte (contracte simphy_ui.md §33b)")
            for k, v in dades.items():
                if not isinstance(v, list) or len(v) != len(en):
                    raise CV.CampanyaError(f"{camp}: {rel}: candidats.{hash_}.dieaway.{k} no s'alinea amb energies_MeV "
                                           f"({len(en)} energies; contracte simphy_ui.md §33b): neudet ho ha d'escriure alineat")
            out.append({"etapa": etapa, "motor": g4.name, "fitxer": rel, "energies_MeV": en,
                        "global": doc.get("dieaway"), "dades": dades,
                        "llindar": LL.de_motor(doc, doc.get("motor") or "geant4")})      # `ε dins W` també porta llindar
    return {"id": camp, "hash": hash_, "entrades": out}
