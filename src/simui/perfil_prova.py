"""perfil_prova.py — les «dades de prova» de la maqueta del perfil de capacitat (lliurament B).

**Res d'aquí no és resultat de neudet.** És el que el perfil encara no publica (contracte
`2026-12-23_simui_perfil_capacitat.md` §3, files «pendent de neudet») i que la maqueta necessita perquè es pugui fer
el recorregut sencer: totes les particions a cada N, la corba contínua en N d'una partició fixa, la suma i la
diferència de finestres veïnes, la família limitant, el valor recuperat i el de referència per espectre. Cada bloc
porta `prova: true` i la UI el pinta marcat «dades de prova» a la mateixa figura que les dades reals.

Les xifres són deterministes (mateix detector → mateixes xifres) i d'ordre de magnitud semblant al perfil real, però
**no es poden citar ni comparar entre detectors**: cada detector només canvia d'un factor reproduïble. Quan arribi
`neudet_perfil_finestres_v1` (lliurament C) aquest mòdul desapareix i la UI llegeix el fitxer.

L'únic càlcul que SimUI fa de veritat (temps = N / taxa) és al front i no és aquí.
"""
from __future__ import annotations

import math
import zlib
from itertools import combinations
from typing import Any, Dict, List

#: rang del primer perfil real: de 0 a 8 MeV, talls cada 0,5 MeV.
VORES = [0.5 * i for i in range(0, 17)]
TALLS_POSSIBLES = VORES[1:-1]
#: espectre de prova: forma genèrica d'una font (α,n) (un sol espectre, no és cap dels del banc de neudet).
_PHI = [0.05, 0.10, 0.14, 0.13, 0.12, 0.11, 0.09, 0.07, 0.06, 0.04, 0.03, 0.025, 0.02, 0.015, 0.01, 0.005]
FAMILIES = ("pic estret (prova)", "forma ampla (prova)", "mescla (prova)")
MOTIU = ("dades de prova de la maqueta: neudet encara no publica `neudet_perfil_finestres_v1`. "
         "No són cap resultat i no es poden citar.")


def _phi() -> List[float]:
    s = sum(_PHI)
    return [x / s for x in _PHI]


def _u01(*clau: Any) -> float:
    """Un nombre determinista a [0, 1) per a una clau (res d'atzar: la mateixa clau, la mateixa xifra)."""
    return (zlib.crc32("|".join(str(c) for c in clau).encode("utf-8")) % 100000) / 100000.0


def _p_finestres(talls: List[float]) -> List[float]:
    phi = _phi()
    vores = [0.0] + list(talls) + [8.0]
    out = []
    for a, b in zip(vores[:-1], vores[1:]):
        out.append(sum(f for i, f in enumerate(phi) if a <= 0.5 * i + 0.25 < b))
    return out


def _r(x: float, n: int = 3) -> float:
    return round(x, n)


def _particio(nom: str, talls: List[float], graella: List[float], deltes: List[float]) -> Dict[str, Any]:
    vores = [0.0] + list(talls) + [8.0]
    p = _p_finestres(talls)
    f = 0.8 + 0.5 * _u01(nom, "factor")
    sigma, recup = [], []
    for N in graella:
        fila = []
        for k, (a, b) in enumerate(zip(vores[:-1], vores[1:])):
            w = b - a
            A = 4.0e6 * f * f * (2.0 / w)
            B = 3.2 * f * math.sqrt(2.0 / w)
            fila.append(math.sqrt(A / N + B * B))
        sigma.append(fila)
        recup.append([100 * p[k] + (2 * _u01(nom, tuple(talls), N, k) - 1) * 0.6 * fila[k] for k in range(len(p))])
    tol, u, lim = {}, {}, {}
    for d in deltes:
        t = [max(10.0 * pk, 100.0 * d) for pk in p]  # max(0,10·p, δ₀) en fracció → punts
        tol[str(d)] = [_r(x, 2) for x in t]
        us = [[s / t[k] for k, s in enumerate(fila)] for fila in sigma]
        u[str(d)] = [_r(max(x), 3) for x in us]
        lim[str(d)] = [x.index(max(x)) for x in us]
    return {"talls": list(talls), "p": [_r(100 * x, 2) for x in p], "tol": tol,
            "sigma": [[_r(s, 2) for s in fila] for fila in sigma],
            "recuperat": [[_r(s, 2) for s in fila] for fila in recup], "u": u, "limitant": lim}


def _graella(det: Dict[str, Any]) -> List[float]:
    g = det.get("graella_N")
    if not g or any(x is None for x in g):
        raise ValueError("el detector no porta la graella de N")
    return list(g)


def _suma_dif(det: Dict[str, Any]) -> Dict[str, Any]:
    """Per als jocs de talls comuns (σ i correlacions reals): σ de la suma i de la diferència de dues finestres
    veïnes per propagació lineal. **És una aproximació de maqueta**, no el valor que publicarà neudet."""
    out: Dict[str, Any] = {}
    for c in det["comunes"]:
        per_esc = {}
        for e in c["escenaris"]:
            s, rho = e.get("sigma_pp"), e.get("corr")
            if not s or not rho:
                continue
            fila = []
            for k in range(len(s) - 1):
                a, b, r = s[k], s[k + 1], rho[k][k + 1]
                fila.append({"parella": [k, k + 1],
                             "sigma_suma": _r(math.sqrt(max(a * a + b * b + 2 * r * a * b, 0.0)), 2),
                             "sigma_diferencia": _r(math.sqrt(max(a * a + b * b - 2 * r * a * b, 0.0)), 2)})
            per_esc[e["nom"]] = {
                "parelles": fila,
                "familia_limitant": [FAMILIES[int(_u01(det["nom"], c["clau"], e["nom"], k) * 3)]
                                     for k in range(len(s))]}
        out[c["clau"]] = per_esc
    return out


def prova(det: Dict[str, Any]) -> Dict[str, Any]:
    graella = _graella(det)
    deltes = sorted({t["delta0"] for t in det["taula"]}, reverse=True)
    particions: Dict[str, List[Dict[str, Any]]] = {}
    for W in (2, 3):
        particions[str(W)] = [_particio(det["nom"], list(t), graella, deltes)
                              for t in combinations(TALLS_POSSIBLES, W - 1)]
    return {
        "prova": True, "motiu": MOTIU, "detector": det["nom"],
        "espectre": {"nom": "espectre de prova (forma genèrica; no és cap espectre de neudet)",
                     "vores": VORES, "phi": [_r(100 * x, 2) for x in _phi()], "unitat": "% dels neutrons per 0,5 MeV"},
        "talls_possibles": TALLS_POSSIBLES, "N": graella, "delta0": deltes,
        "particions": particions, "suma_diferencia": _suma_dif(det),
    }
