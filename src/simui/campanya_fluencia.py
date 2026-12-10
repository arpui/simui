"""campanya_fluencia.py — la fluència 3D de neutrons d'un candidat (FLUENCIA-3D; contracte de neudet
`simphy_ui.md` §37, v1.45).

La UI no calcula res i aquí **no es toquen les dades**: el `.npz` se'l porta el navegador (decisió
d'Albert, 9-12), que en fa el tall i la quantització. Aquest mòdul només fa dues coses: cridar el
lector de simphy (`results_tub.fluencia`, §37e) per saber si hi ha malla, si és citable i amb quina
regla, i dir on és el fitxer perquè el servidor el puga servir. Els límits del §37g es llegeixen del
contracte de neudet tal com són: no se'n copia cap aquí.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from simphy.mcgen import design as DES
from simphy.mcgen import results_tub as RES

from . import campanya_vista as CV

PathLike = Union[str, Path]

#: El contracte de neudet, font única dels límits del §37g (`NEUDET_ROOT`).
LIMITS_REL = "docs/site/contractes/simphy_ui.md"
SECCIÓ_LIMITS = "### 37g"          # el títol complet porta també «· Límits declarats (la UI els mostra)»


def _fluenta() -> Any:
    """El lector de simphy, o un error que diu on buscar-lo (MAI INVENTIS)."""
    fn = getattr(RES, "fluencia", None)
    if not callable(fn):
        raise CV.CampanyaError(
            "simphy no té el lector `fluencia()` del §37e del contracte simphy_ui.md (v1.45): "
            "mira ~/projects/simphy/src/simphy/mcgen/results_tub.py (cal que la branca de "
            "FLUENCIA-3D sigui a main de simphy)")
    return fn


def entrada(id_: str, hash_: str, motor: Optional[str] = None) -> Dict[str, Any]:
    """L'entrada de fluència del candidat `hash_` de la campanya `id_`, tal com la dona el lector de
    simphy, més el camí i la mida del `.npz` i els límits del §37g.

    Sense càlcul, `dades` és `False` (el servidor ho torna com a 404: §37e) i el motiu diu on ho ha
    buscat. Un artefacte no citable **no es bloqueja**: ve amb `citable = False` i els `motius`.
    Les claus (`id`, `hash`, `motor`) les valida el lector de simphy; aquí `id` es resol per clau amb
    `campanya_vista.dir_de`, mai es concatena a un camí tal com arriba.
    """
    d = CV.dir_de(id_)
    camp = d.name                                    # el segment de campanya del camí, resolt per clau
    e = _fluenta()(camp, hash_, motor)
    out: Dict[str, Any] = {"id": camp, "hash": hash_, "motor": e.get("motor"),
                           "status": e.get("status"), "motiu": e.get("motiu"),
                           "citable": e.get("citable"), "motius": e.get("motius") or [],
                           "regla": e.get("regla"), "meta": e.get("meta"),
                           "dades": bool(e.get("npz")), "límits": limits()}
    if e.get("npz"):
        f = Path(e["npz"])
        out["npz"] = f.name
        out["camí"] = str(f)
        out["mida"] = f.stat().st_size
        out["mtime"] = CV.mtime_iso(f)
    return out


def fitxer(id_: str, hash_: str, motor: Optional[str] = None) -> Optional[Path]:
    """El `.npz` del candidat, o `None` si no hi ha càlcul (§37e: sense dades, un 404)."""
    d = CV.dir_de(id_)
    e = _fluenta()(d.name, hash_, motor)
    return Path(e["npz"]) if e.get("npz") else None


def limits() -> List[str]:
    """Els límits declarats del §37g, tal com els escriu el contracte de neudet.

    No se'n copia cap text a simui: es llegeix la secció del contracte a cada petició, perquè el que
    la UI diu és el que diu el contracte. Si la secció no hi és, es peta dient on buscar-la.
    """
    p = Path(DES.neudet_root()) / LIMITS_REL
    if not p.is_file():
        raise CV.CampanyaError(f"no hi ha el contracte {LIMITS_REL} a neudet "
                               f"(NEUDET_ROOT={DES.neudet_root()}): els límits del §37g no es poden llegir")
    bullets: List[str] = []
    dins = False
    for linia in p.read_text(encoding="utf-8").splitlines():
        if linia.startswith("###"):
            dins = linia.startswith(SECCIÓ_LIMITS)
            continue
        if linia.startswith("## "):
            dins = False
        if dins and linia.startswith("- "):
            bullets.append(linia[2:].strip())
    if not bullets:
        raise CV.CampanyaError(f"{p}: no hi ha cap punt sota {SECCIÓ_LIMITS}: el contracte de neudet "
                               f"ha de declarar els límits que la UI mostra (simphy_ui.md §37g)")
    return bullets