"""DIBUIX (coordinador, 29-11): la geometria de la caixa 10A (reflectors i barres) com a cossos, per DIBUIXAR-la.

La UI no calcula res: els cossos (posició, mides, ordre i noms) surten de `neudet.disseny.caixa_10a`
(`cossos_reflectors`, `cossos_barres`) — els mateixos que neudet munta a Geant4 i OpenMC. Aquí només es crida neudet i
es passa el resultat a la pàgina. Si una dada no hi és o neudet la refusa, el motiu de neudet surt tal com és (mai
s'inventa una barra, un reflector ni una mida de bloc).

`simphy` no pot dibuixar-ho: el `.dat` no porta ni reflectors ni barres, i `Candidat.to_dat` es nega a escriure'n
un amb forat quadrat o extres 10A («usa el camí GDML»). Per això el dibuix és d'aquí, amb els cossos de neudet.
"""
from __future__ import annotations

import importlib
from typing import Any, Dict, List, Optional

from simphy.mcgen import design as DES


def _caixa():
    """El mòdul `caixa_10a` de neudet (de `NEUDET_ROOT`). Si no es pot importar, el motiu de neudet."""
    DES._neudet()                                           # comprova que neudet és el que corre
    return importlib.import_module("neudet.disseny.caixa_10a")


def _mides_cub(bloc: Dict[str, Any]) -> Optional[List[float]]:
    m = bloc.get("mides_cm") if isinstance(bloc, dict) else None
    if (isinstance(m, (list, tuple)) and len(m) == 3
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 for v in m)):
        return [float(v) for v in m]
    return None


def _info_reflectors(r) -> Dict[str, Any]:
    return {"material": r.material, "densitat_gcm3": r.densitat_gcm3, "gruix_cm": r.gruix_cm, "llarg_cm": r.llarg_cm,
            "descobert_davant_cm": r.descobert_davant_cm, "davant": r.davant, "cares": list(r.cares), "font": r.font}


def _info_barres(b) -> Dict[str, Any]:
    return {"material": b.material, "densitat_gcm3": b.densitat_gcm3, "radi_cm": b.radi_cm, "alzada_cm": b.alzada_cm,
            "n": len(b.posicions_cm), "font": b.font}


def _de_objectes(c, refl, barres, mides: Optional[List[float]], forma: str = "cub") -> Dict[str, Any]:
    """Els cossos de neudet per a uns reflectors i unes barres ja validats (objectes `Reflectors`/`Barres`)."""
    out: Dict[str, Any] = {"reflectors": [], "barres": [], "reflectors_info": None, "barres_info": None, "errors": []}
    if refl is None and barres is None:
        return out
    if forma != "cub":
        out["errors"].append(f"domini.bloc: reflectors/barres només amb bloc cub (forma {forma}) — neudet, caixa_10a.py")
        return out
    if mides is None:
        out["errors"].append("domini.bloc.mides_cm: calen les tres mides del bloc (> 0) per situar reflectors i barres; "
                             "no tenen valor per defecte (§22)")
        return out
    if refl is not None:
        out["reflectors"] = c.cossos_reflectors(refl, mides)
        out["reflectors_info"] = _info_reflectors(refl)
    if barres is not None:
        out["barres"] = c.cossos_barres(barres)
        out["barres_info"] = _info_barres(barres)
    return out


def geometria_10a(bloc: Dict[str, Any]) -> Dict[str, Any]:
    """Els cossos dels reflectors i de les barres de `domini.bloc` (el dict del formulari), tal com els dona neudet.

    Retorna `{reflectors: [cos], barres: [cos], reflectors_info, barres_info, errors: [motiu]}`; cada cos és el de
    neudet (`nom`, `material`, `forma`, `pos_cm` = centre, `mides_cm` | `radi_cm` + `alzada_cm`). Amb una part invàlida,
    surt el motiu de neudet a `errors` (sense dibuix d'aquesta part) i l'altra part es dibuixa igualment."""
    if not isinstance(bloc, dict):
        raise ValueError("geometria: cal el bloc (domini.bloc)")
    refl_y, barr_y = bloc.get("reflectors"), bloc.get("barres")
    out: Dict[str, Any] = {"reflectors": [], "barres": [], "reflectors_info": None, "barres_info": None, "errors": []}
    if refl_y is None and barr_y is None:
        return out
    try:
        c = _caixa()
    except DES.DesignError as exc:
        raise ValueError(str(exc)) from None
    refl = barres = None
    if refl_y is not None:
        try:
            refl = c.reflectors_del_yaml(refl_y)
        except ValueError as exc:
            out["errors"].append(str(exc))
    if barr_y is not None:
        try:
            barres = c.barres_del_yaml(barr_y)
        except ValueError as exc:
            out["errors"].append(str(exc))
    if refl is None and barres is None:
        return out
    r = _de_objectes(c, refl, barres, _mides_cub(bloc), str(bloc.get("forma") or "cub"))
    r["errors"] = out["errors"] + r["errors"]
    return r


def empremtes_tpe(cand, tpe) -> List[Dict[str, Any]]:
    """MB10A-B: la petjada en planta (x, y) de cada tPE d'un candidat de `tpe_lliure`: `[{centre: [x, y], rot, w, h}]`.
    Els centres i la rotació són els que neudet porta al candidat (`cand.params["tpe"]`); l'amplada i l'alçada, `modular._empremta`
    sobre `domini.tpe` (10×7 amb rot 0, 7×10 amb rot 90). Un candidat sense `params.tpe` (cap font de tPE) no en té: `[]`."""
    ps = (getattr(cand, "params", None) or {}).get("tpe")
    if not ps:
        return []
    if tpe is None:
        raise ValueError("el candidat porta tPE (`params.tpe`) i la campanya no té `domini.tpe`: no es pot dibuixar la petjada "
                         "(neudet, modular.py `_empremta`)")
    from neudet.disseny import modular as M                      # neudet de NEUDET_ROOT (ja importat per `_caixa`)
    out = []
    for q in ps:
        w, h = M._empremta(tpe, q["rot"])
        out.append({"centre": [float(q["centre"][0]), float(q["centre"][1])], "rot": q["rot"], "w": float(w), "h": float(h)})
    return out


def geometria_cossos(domini: Dict[str, Any]) -> Dict[str, Any]:
    """UNIF-XARXA v2: valida i serialitza `domini.cossos` amb `neudet.disseny.cossos` (`violacions_cossos` + `de_dict`),
    en l'ordre declarat (el posterior mana). No inventa res; si hi ha errors de neudet, els torna a `errors`."""
    if not isinstance(domini, dict):
        raise ValueError("geometria: cal el domini (domini.cossos)")
    raw = domini.get("cossos")
    if raw is None:
        return {"cossos": [], "errors": []}
    try:
        DES._neudet()
        import importlib
        cm = importlib.import_module("neudet.disseny.cossos")
    except DES.DesignError as exc:
        raise ValueError(str(exc)) from None
    errs = list(cm.violacions_cossos(raw))
    if errs:
        return {"cossos": [], "errors": errs}
    cossos = [cm.a_dict(cm.de_dict(c)) for c in raw]
    return {"cossos": cossos, "errors": []}


def _params_json(cand) -> Dict[str, Any]:
    """`cand.params` de neudet com a dades JSON (només lectura; res no s'hi afegeix ni es calcula)."""
    import json
    return json.loads(json.dumps(getattr(cand, "params", None) or {}, default=str))


def geometria_de_candidat(cand, tpe=None, peces_dibuix=None) -> Dict[str, Any]:
    """Tot el que cal per dibuixar un candidat de neudet (amb cossos unificats, forat quadrat o tPE):
    el bloc, el forat, els tubs, els cossos (`cossos_efectius` en ordre de prioritat) i les petjades tPE."""
    b = cand.bloc
    DES._neudet()
    import importlib
    cm = importlib.import_module("neudet.disseny.cossos")
    eff = list(cm.cossos_efectius(cand))
    if (getattr(cand, "params", None) or {}).get("detectors_gamma") is not None:
        from neudet.disseny.detectors_gamma import cossos_gamma
        eff += cossos_gamma(cand)   # neudet motor.py:580: els cossos gamma van al final (manen)
    if b.forat_quadrat_cm is not None:
        forat = {"forma": "quadrat", "costat_cm": float(b.forat_quadrat_cm)}
    elif b.forat_cm and b.forat_cm > 0:
        forat = {"forma": "cilindre", "radi_cm": float(b.forat_cm)}
    else:
        forat = None
    return {
        "reflectors": [],
        "barres": [],
        "reflectors_info": None,
        "barres_info": None,
        "errors": [],
        "cossos": [cm.a_dict(cos) for cos in eff],
        "bloc": {"forma": b.forma, "mides_cm": [float(v) for v in b.mides_cm] if b.mides_cm else None,
                 "radi_cm": b.radi_cm, "alzada_cm": b.alzada_cm, "material": b.material, "forat": forat},
        "tubs": [{"x": t.x, "y": t.y, "z": t.z, "tipus": t.tipus, "eix": t.eix, "sentit": t.sentit} for t in cand.tubs],
        "tpe": empremtes_tpe(cand, tpe),                    # MB10A-B: petjades dels tPE (buit sense `tpe_lliure`)
        "peces_dibuix": peces_dibuix,                       # neudet c433934f: llista comuna de peces (centre, eix, mides girades); None = neudet antic
        "params": _params_json(cand),                       # CAND-POS: els params del candidat, tal com els porta neudet
    }
