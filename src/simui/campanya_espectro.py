"""campanya_espectro.py — l'espectrometria d'un candidat (ESPECTRO-UI; contracte de neudet `simphy_ui.md` §30, clau `espectro`).

La UI no calcula res: llegeix el que neudet ha escrit a `etapes/<E>/espectro/<hash>/` (`espectro.json`, `informe.md`, un PNG per
espectre) i que el manifest `campanya_ui.json` llista a `etapes[].espectro` (clau additiva: sense directoris, no hi és, i l'etapa és
bit a bit la d'abans). Aquí només es troba l'entrada del hash i es llegeix `espectro.json` tal com és. Mai s'inventa res: si el manifest
anomena un fitxer que no hi és, es diu on buscar-lo.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Union

from . import campanya_vista as CV

PathLike = Union[str, Path]
#: claus que l'entrada del manifest ha de portar (§30); si en falta alguna, el manifest no és el contracte i es diu
CLAUS = ("hash", "nom", "dir", "espectro_json", "informe", "figures")


def _entrades_manifest(doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    """(etapa, entrada d'`espectro`) de totes les etapes del manifest, també les del cens `etapes_no_declarades`."""
    out = []
    for e in list(doc.get("etapes") or []) + list(doc.get("etapes_no_declarades") or []):
        for x in e.get("espectro") or []:
            out.append((e.get("nom"), x))
    return out


def de_candidat(dir_: PathLike, hash_: str) -> Dict[str, Any]:
    """`{"entrades": [...]}`: per cada directori `espectro/<hash>/` del candidat `hash_`, l'entrada del manifest tal com és, l'`etapa`
    i l'`espectro.json` llegit (`dades`). Sense la clau `espectro` al manifest (o cap entrada d'aquest hash): `entrades` buit, sense error."""
    d = Path(dir_)
    camp = d.name
    if not hash_:
        raise CV.CampanyaError("espectro: falta el hash del candidat")
    out = []
    for etapa, x in _entrades_manifest(CV.manifest(d)):
        if x.get("hash") != hash_:
            continue
        for k in CLAUS:
            if k not in x:
                raise CV.CampanyaError(f"{camp}: etapes[{etapa}].espectro: l'entrada {hash_} no té «{k}» (contracte simphy_ui.md §30, "
                                       f"neudet scripts/disseny/manifest_campanya.py)")
        f = CV._dins(d, x["espectro_json"], camp)
        if not f.is_file():
            raise CV.CampanyaError(f"{camp}: el manifest anomena {x['espectro_json']} i no hi és: regenera-ho amb "
                                   f"scripts/espectro/espectro_candidat.py de neudet (etapa {etapa}, candidat {x.get('nom')})")
        for rel in [x["informe"], *x["figures"]]:
            if not CV._dins(d, rel, camp).is_file():
                raise CV.CampanyaError(f"{camp}: el manifest anomena {rel} i no hi és (etapa {etapa}, candidat {x.get('nom')}): "
                                       f"regenera-ho amb scripts/espectro/espectro_candidat.py de neudet")
        out.append({**x, "etapa": etapa, "dades": CV._json(f)})
    return {"id": camp, "hash": hash_, "entrades": out}
