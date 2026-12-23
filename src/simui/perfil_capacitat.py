"""perfil_capacitat.py — el perfil de capacitat espectromètrica d'un detector al Laboratori. Només lectura.

Font: `NEUDET_ROOT/disseny/finestres/representatius/representatius.json` (`schema: neudet_finestres_perfil_v1`,
procedència a `meta.json` de la mateixa carpeta). Encàrrec i estat de cada dada:
`docs/site/handoff/2026-12-23_simui_perfil_capacitat.md` (§3 «Quines dades hi ha», §4 «Paranys de lectura»).

**Aquí no es calcula res.** Es llegeix i es ordena: els grups són els valors de `motor` (cap rànquing entre grups),
els `null` es converteixen en un *estat* amb el seu motiu (mai una casella buida) i les claus de `comunes`
(`"3|1·3,5"`) es desglossen en W i talls. El que neudet encara no publica no hi és: ho completa `perfil_prova`,
sempre marcat «dades de prova». La conversió N → temps (N / taxa) es fa al front i és l'únic càlcul de SimUI.

σ (`sigma_pp`, `punts`), límit (`limit`, `limit_R`) i u (σ / tolerància) són magnituds diferents i es porten amb el
seu nom; aquest mòdul no en suma ni en barreja cap.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from simphy.mcgen import design as DES

from .esp3_ui import Esp3Error, citable

REL = "disseny/finestres/representatius/"
FITXER = "representatius.json"
META = "meta.json"
SCHEMA = "neudet_finestres_perfil_v1"
CONTRACTE = "docs/site/handoff/2026-12-23_simui_perfil_capacitat.md"
#: els estats que una dada pot tenir i que es veuen diferents (contracte §4, «Estats»).
ESTATS = ("valor", "pendent", "no aplicable", "inassolible", "no validat")
#: «Quines dades hi ha» (contracte §3) tal com s'ensenyen al panell d'estat de les dades. `estat` és el del contracte.
DADES = (
    ("Motor i condicions de font", "publicat", "motor"),
    ("Millor partició a cada N (talls, punts, u)", "publicat", "taula[…].perfil[]"),
    ("N necessària", "publicat", "taula[…].regla.N_estrella"),
    ("Partició fixa, quatre jocs de talls comuns (només tres N)", "publicat", "comunes[…].escenaris"),
    ("Correlacions de p i covariància de Q i N", "publicat", "comunes[…].escenaris[…].corr, cov_Q_N"),
    ("Límit de la geometria (R perfecta i incerta)", "publicat", "comunes[…].limit"),
    ("Tubs dels detectors", "publicat només si una campanya amb passos els porta", "lector de campanya"),
    ("Totes les particions a cada N (moure fronteres)", "pendent de neudet", "neudet_perfil_finestres_v1"),
    ("Corba contínua en N d'una partició fixa", "pendent de neudet", "neudet_perfil_finestres_v1"),
    ("Suma i diferència de finestres veïnes", "pendent de neudet", "neudet_perfil_finestres_v1"),
    ("Família i espectre limitants", "pendent de neudet", "neudet_perfil_finestres_v1"),
    ("Valor recuperat i de referència per espectre", "pendent de neudet", "neudet_perfil_finestres_v1"),
    ("Error d'interpolació de R", "no calculat", "—"),
    ("Interval conjunt del 95 %", "no validat (arriba amb la validació)", "—"),
)


def _on_buscar() -> str:
    neu = DES.neudet_root()
    return (f"NEUDET_ROOT={neu} apunta al repo de neudet; el perfil hi és a {neu / REL}{FITXER} "
            f"(contracte: {neu / CONTRACTE})")


def _doc() -> Dict[str, Any]:
    ruta = DES.neudet_root() / REL / FITXER
    if not ruta.is_file():
        raise Esp3Error(f"perfil: no hi ha {ruta}. {_on_buscar()}")
    try:
        d = json.loads(ruta.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise Esp3Error(f"perfil: {ruta} no és JSON vàlid ({exc})") from exc
    if not isinstance(d, dict) or not isinstance(d.get("detectors"), dict) or not d["detectors"]:
        raise Esp3Error(f"perfil: {ruta} no porta `detectors` com a objecte. {_on_buscar()}")
    return d


def existeix() -> bool:
    """`True` si neudet publica el perfil (el Laboratori només mostra la pestanya si hi és)."""
    try:
        return (DES.neudet_root() / REL / FITXER).is_file()
    except Exception:  # pragma: no cover — sense NEUDET_ROOT la pestanya simplement no hi és
        return False


# ── estats: un `null` mai és una casella buida ─────────────────────────────────────────────────────────────────

def _estat(estat: str, motiu: str) -> Dict[str, Any]:
    assert estat in ESTATS
    return {"estat": estat, "motiu": motiu}


def _punt(e: Any, motiu_null: str) -> Dict[str, Any]:
    """Una entrada de `perfil[]` o de `regla`: el valor tal com ve, o l'estat amb el motiu."""
    if e is None:
        return _estat("no aplicable", motiu_null)
    if not isinstance(e, dict):
        raise Esp3Error(f"perfil: una entrada de la taula no és un objecte ni `null`: {e!r}. {_on_buscar()}")
    out = {"estat": "valor"}
    out.update(e)
    return out


def _regla(r: Any, w: int, perfil: List[Any]) -> Dict[str, Any]:
    """`regla` d'una taula `δ₀ x|W`: `N_estrella`, `infinit` i `comuna`, cadascun amb valor o estat."""
    if r is None:
        # `regla: null` (W=4 al primer perfil): contracte, `null` a `perfil` = cap partició vàlida.
        tot_null = all(e is None for e in perfil)
        motiu = ("neudet publica `regla: null` i cap partició vàlida a cap N del perfil" if tot_null
                 else "neudet publica `regla: null` encara que el perfil té particions vàlides")
        return {k: _estat("no aplicable", motiu) for k in ("N_estrella", "infinit", "comuna")}
    out: Dict[str, Any] = {}
    motius = {
        "N_estrella": ("inassolible", "`N_estrella: null` (contracte): cap N de la graella, ni infinita, "
                                       "porta la pitjor u a 1 o menys"),
        "infinit": ("pendent", "neudet publica `infinit: null` sense dir-ne el motiu (camp que falta al contracte)"),
        "comuna": ("pendent", "neudet publica `comuna: null` sense dir-ne el motiu (camp que falta al contracte)"),
    }
    for k in ("N_estrella", "infinit", "comuna"):
        v = r.get(k)
        if k not in r:
            out[k] = _estat("pendent", f"la regla no porta `{k}`")
        elif v is None:
            out[k] = _estat(*motius[k])
        else:
            out[k] = _punt(v, motius[k][1])
    return out


def _clau_taula(k: str) -> Dict[str, Any]:
    m = re.fullmatch(r"δ₀ ([0-9.]+)\|(\d+)", k)
    if not m:
        raise Esp3Error(f"perfil: la clau de taula {k!r} no és `δ₀ <x>|<W>`. {_on_buscar()}")
    return {"clau": k, "delta0": float(m.group(1)), "W": int(m.group(2))}


def _graella_N(t: Dict[str, Any]) -> List[Optional[float]]:
    """La graella de N del perfil (mateixa a totes les taules): la `N` de la primera entrada no nul·la de cada
    posició. Les entrades `null` no porten `N`, i aquí en prenen la de la graella (és la posició al perfil)."""
    llargs = {len(v.get("perfil") or []) for v in t.values()}
    if len(llargs) != 1:
        raise Esp3Error(f"perfil: les taules no tenen el mateix nombre de N al `perfil[]` ({sorted(llargs)}). "
                        f"{_on_buscar()}")
    n = llargs.pop()
    g: List[Optional[float]] = [None] * n
    for v in t.values():
        for i, e in enumerate(v["perfil"]):
            if isinstance(e, dict) and e.get("N") is not None:
                if g[i] is not None and abs(g[i] - e["N"]) > 1e-6 * g[i]:
                    raise Esp3Error(f"perfil: la N de la posició {i} del perfil no és la mateixa a totes les "
                                    f"taules ({g[i]} i {e['N']}). {_on_buscar()}")
                g[i] = e["N"]
    return g


def _graella_doc(doc: Dict[str, Any]) -> List[Optional[float]]:
    """La graella de N de tot el document: la d'un detector completa les posicions que a un altre són `null`
    (p. ex. la xarxa no publica cap partició vàlida a N < 10⁴: el seu `perfil[]` hi porta `null`, sense `N`).
    La posició al `perfil[]` és la mateixa per a tots (la graella és una); si dos detectors la contradiuen, peta."""
    g: List[Optional[float]] = []
    for nom, d in doc["detectors"].items():
        gd = _graella_N(d["taula"])
        if not g:
            g = list(gd)
            continue
        if len(gd) != len(g):
            raise Esp3Error(f"perfil: {nom!r} té {len(gd)} N al `perfil[]` i els anteriors {len(g)}. {_on_buscar()}")
        for i, x in enumerate(gd):
            if x is None:
                continue
            if g[i] is None:
                g[i] = x
            elif abs(g[i] - x) > 1e-6 * g[i]:
                raise Esp3Error(f"perfil: la N de la posició {i} del perfil és {g[i]} i a {nom!r} {x}. {_on_buscar()}")
    return g


def _taula(t: Dict[str, Any], graella_doc: Optional[List[Optional[float]]] = None) -> List[Dict[str, Any]]:
    out = []
    graella = [a if a is not None else (graella_doc[i] if graella_doc else None) for i, a in enumerate(_graella_N(t))]
    for k, v in t.items():
        meta = _clau_taula(k)
        perfil = v.get("perfil")
        if not isinstance(perfil, list):
            raise Esp3Error(f"perfil: {k!r} no porta `perfil[]`. {_on_buscar()}")
        meta["regla"] = _regla(v.get("regla"), meta["W"], perfil)
        meta["perfil"] = []
        for i, e in enumerate(perfil):
            pt = _punt(e, "`null` al perfil (contracte): cap partició vàlida amb aquest N")
            pt.setdefault("N", graella[i])
            meta["perfil"].append(pt)
        out.append(meta)
    return out


def _talls_clau(k: str) -> Dict[str, Any]:
    """`"3|1·3,5"` → W=3, talls [1.0, 3.5] (els talls es separen amb `·`, i la coma és el decimal)."""
    m = re.fullmatch(r"(\d+)\|(.+)", k)
    if not m:
        raise Esp3Error(f"perfil: la clau de `comunes` {k!r} no és `<W>|<talls>`. {_on_buscar()}")
    try:
        talls = [float(x.replace(",", ".")) for x in m.group(2).split("·")]
    except ValueError as exc:
        raise Esp3Error(f"perfil: no entenc els talls de {k!r}. {_on_buscar()}") from exc
    return {"clau": k, "W": int(m.group(1)), "talls": talls}


def _escenari(nom: str, e: Dict[str, Any]) -> Dict[str, Any]:
    r_coneguda = nom.endswith(" R coneguda")
    base = nom[: -len(" R coneguda")] if r_coneguda else nom
    if base == "infinit":
        n, inf = None, True
    else:
        try:
            n, inf = float(base), False
        except ValueError as exc:
            raise Esp3Error(f"perfil: no entenc l'escenari {nom!r} (esperat `1e5`, `1e6`, `infinit`, amb o sense "
                            f"` R coneguda`). {_on_buscar()}") from exc
    out = {"nom": nom, "N": n, "infinit": inf, "R_coneguda": r_coneguda}
    out.update({k: e.get(k) for k in ("sigma_pp", "corr", "cov_Q_N", "sigma_Q_N_pp")})
    return out


def _comunes(c: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    for k, v in c.items():
        d = _talls_clau(k)
        d["escenaris"] = [_escenari(n, e) for n, e in (v.get("escenaris") or {}).items()]
        d["limit"] = v.get("limit") or {}
        out.append(d)
    return out


def _grups(doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Els grups són els valors de `motor`, en l'ordre del fitxer. **Cap rànquing** dins ni entre grups."""
    grups: List[Dict[str, Any]] = []
    for nom, d in doc["detectors"].items():
        motor = d.get("motor")
        g = next((g for g in grups if g["motor"] == motor), None)
        if g is None:
            g = {"motor": motor, "detectors": []}
            grups.append(g)
        g["detectors"].append(nom)
    return grups


def _meta() -> Dict[str, Any]:
    ruta = DES.neudet_root() / REL / META
    meta = None
    if ruta.is_file():
        try:
            meta = json.loads(ruta.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise Esp3Error(f"perfil: {ruta} no és JSON vàlid ({exc})") from exc
    cit, avis = citable({}, meta)
    return {"meta": meta, "citable": cit, "avisos_meta": avis}


def _geometria(nom: str, avisos: List[str]) -> Optional[Dict[str, Any]]:
    """Els tubs del detector, **si una campanya amb passos els porta** (vista `geometria` el títol de la qual
    comença pel nom del detector). Sense això, `None`: no se'n dedueix cap posició des de `disposicio`."""
    from . import passos_campanya as PC
    try:
        camps = PC.llista()["campanyes"]
    except Esp3Error as exc:  # pragma: no cover
        avisos.append(str(exc))
        return None
    for c in camps:
        if c.get("error"):
            continue
        try:
            d = PC.passos(c["id"])
        except Esp3Error as exc:
            avisos.append(str(exc))
            continue
        for p in d["passos"]:
            for v in ((p.get("fitxa") or {}).get("vistes") or []):
                if v.get("tipus") == "geometria" and str(v.get("titol") or "").startswith(nom) and not v.get("avis"):
                    return {"campanya": c["id"], "pas": p["id"], "ordre": p["ordre"], "vista": v,
                            "rel": d["rel"]}
    return None


def _detector(nom: str, d: Dict[str, Any], avisos: List[str], amb_geometria: bool,
              graella_doc: Optional[List[Optional[float]]] = None) -> Dict[str, Any]:
    falten = [k for k in ("motor", "disposicio", "canals", "rang_canals", "taula", "comunes") if k not in d]
    if falten:
        raise Esp3Error(f"perfil: el detector {nom!r} no porta {falten}. {_on_buscar()}")
    out = {
        "nom": nom, "motor": d["motor"], "canals": d["canals"], "rang_canals": d["rang_canals"],
        "disposicio": [{"grup": k, "tubs": v} for k, v in (d["disposicio"] or {}).items()],
        "taula": _taula(d["taula"], graella_doc), "comunes": _comunes(d["comunes"]),
        "graella_N": graella_doc if graella_doc else _graella_N(d["taula"]),
    }
    if amb_geometria:
        out["geometria"] = _geometria(nom, avisos)
    return out


def llista() -> Dict[str, Any]:
    """La galeria: sis detectors en els seus grups (un per `motor`), amb la regla de cada W. Sense geometria
    (el visor de tubs és al detall)."""
    doc = _doc()
    avisos: List[str] = []
    if doc.get("schema") != SCHEMA:
        avisos.append(f"schema desconegut a {FITXER}: {doc.get('schema')!r} (esperat {SCHEMA!r}); "
                      f"es mostra el que s'hi entén.")
    out = {"schema": doc.get("schema"), "nivell_tolerancia": doc.get("nivell_tolerancia"), "rel": REL + FITXER,
           "grups": _grups(doc), "avisos": avisos, "dades": [list(x) for x in DADES]}
    gd = _graella_doc(doc)
    out["detectors"] = [_detector(n, d, avisos, False, gd) for n, d in doc["detectors"].items()]
    out.update(_meta())
    return out


def detector(nom: str) -> Dict[str, Any]:
    """Un detector sencer, amb els seus tubs si una campanya els porta."""
    doc = _doc()
    if nom not in doc["detectors"]:
        raise Esp3Error(f"perfil: no hi ha el detector {nom!r}; n'hi ha {list(doc['detectors'])}. {_on_buscar()}")
    avisos: List[str] = []
    out = _detector(nom, doc["detectors"][nom], avisos, True, _graella_doc(doc))
    out["grup"] = next(g for g in _grups(doc) if nom in g["detectors"])
    out["nivell_tolerancia"] = doc.get("nivell_tolerancia")
    out["avisos"] = avisos
    out["dades"] = [list(x) for x in DADES]
    out.update(_meta())
    return out


def prova(nom: str) -> Dict[str, Any]:
    """Les dades de prova d'un detector (vegeu `perfil_prova`): tot marcat `prova: true`."""
    from . import perfil_prova as PP
    det = detector(nom)
    return PP.prova(det)
