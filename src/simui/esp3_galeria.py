"""esp3_galeria.py — el banc de geometries d'una campanya d'ESP-3 (LAB-D3C). Només lectura.

Font: `NEUDET_ROOT/disseny/campanyes/<id>/` amb `geometries.json` (el banc), `resultats/R_<…>/R.npz`
(i la seva fitxa `R.json`), els artefactes de resultats agregats que hi hagi sota `resultats/` i, si la
campanya l'ha fet, l'export per a la UI de `export_simui/` (fila ESP3-D3C-EXPORT).

Aquesta campanya no congelava ids per canal (`agrupacions.json`): llista les geometries. Aquí es llegeix
el que neudet escriu i **no es calcula res**: ni la FOM, ni ràtios, ni posicions al rànquing, ni la
mitjana de cap corba. Si un valor no és al fitxer, no hi és: la vista diu on buscar-lo.

Les matrius `E`, `R` i `sig` viuen a `R.npz`. Aquest mòdul les llegeix amb `numpy` i les exporta com a
llistes JSON; és lectura del fitxer, no càlcul. La fitxa `R.json` (identitat, noms, normalització,
origen) viatja amb elles perquè la corba es pugui citar.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from simphy.mcgen import design as DES

from .esp3_campanya import (_dir, _tenta, domini, geometries, resposta)
from .esp3_ui import Esp3Error, _carrega_json, citable, meta_de

#: on viuen les exportacions de resposta (`R_<nom>_<via>/R.json`).
RESULTATS_REL = "resultats/"
#: claus que han d'estar a l'`npz` perquè es pugui pintar una corba tub×energia.
MATRIZ_CLAUS = ("E", "R", "sig")
#: els resultats agregats de la campanya: qualsevol JSON sota `resultats/<subdir>/`. Les fitxes
#: `R.json` queden fora perquè ja les lliura `resposta()` amb la seva provenance i el seu `R.npz`.
AGREGATS_GLOB = "resultats/*/*.json"
#: l'export que neudet escriu per a la UI (fila ESP3-D3C-EXPORT): un JSON per magnitud, amb la seva fitxa
#: `.meta.json` al costat. Viu **fora** de `resultats/`, per això té el seu propi patró.
EXPORT_REL = "export_simui/"
#: l'annex de procedència que descriu el «dirty» acceptat per Albert, si la campanya en té un.
PROCEDENCIA_REL = "PROCEDENCIA.md"


def _on_buscar() -> str:
    neu = DES.neudet_root()
    return (f"NEUDET_ROOT={neu} apunta al repo de neudet; el banc de geometries és a "
            f"{neu / 'disseny' / 'campanyes'} (una n'hi ha si té {RESULTATS_REL} i `geometries.json`). "
            f"Les matrius les escriu `neudet.esp3.resposta` a `resultats/<dir>/R.npz`.")


def _dir_valid(dir_: str) -> str:
    if not dir_ or "/" in dir_ or "\\" in dir_ or dir_ in (".", ".."):
        raise Esp3Error(f"esp3_galeria: nom de directori de resultat no vàlid: {dir_!r} (només un nom de "
                        f"directori sota {RESULTATS_REL}). {_on_buscar()}")
    return dir_


def galeria(id_: str) -> Dict[str, Any]:
    """El banc complet d'una campanya amb `geometries.json`: el banc de geometries, l'inventari de les
    exportacions `R_*` (fitxa i si tenen `R.npz`) i els artefactes agregats que hi hagi sota
    `resultats/`. Una peça que falta no bloqueja la resta: en va el motiu a `falten` amb el camí exacte.

    Els agregats es llisten per patró, no per nom: qualsevol JSON sota `resultats/<subdir>/` surt, i la
    vista el presenta amb el seu camí relatiu. No se'n filtra cap per «semblar» un resultat concret.
    """
    dir_ = _dir(id_)
    if not dir_.is_dir():
        raise Esp3Error(f"esp3_galeria: no existeix la campanya {id_!r} ({dir_}). {_on_buscar()}")
    falten: List[str] = []

    geo, e = _tenta(geometries, id_)
    falten += [e] if e else []
    res, e = _tenta(resposta, id_)
    falten += [e] if e else []
    dom, e = _tenta(domini, id_)
    falten += [e] if e else []

    agregats: List[Dict[str, Any]] = []
    arrel = dir_ / RESULTATS_REL
    if arrel.is_dir():
        for ruta in sorted(p for p in dir_.glob(AGREGATS_GLOB)
                           if not p.name.endswith(".meta.json") and not p.parent.name.startswith("R_")):
            try:
                d = _carrega_json(ruta, "l'artefacte agregat")
            except Esp3Error as exc:
                falten.append(str(exc))
                continue
            if not isinstance(d, dict) or not d:
                falten.append(f"{ruta} no és un mapa amb contingut: no es pot presentar com a resultat.")
                continue
            meta = meta_de(ruta)
            agregats.append({"rel": str(ruta.relative_to(DES.neudet_root())), "fitxer": ruta.name,
                             "doc": d, "meta": meta, "citables": citable(d, meta)})
    else:
        falten.append(f"no hi ha {arrel}: la campanya {id_!r} no té directori de resultats.")

    #: L'export per a la UI (ESP3-D3C-EXPORT). És opcional: una campanya que encara no l'ha fet dóna una
    #: llista buida i la vista continua dient on ha d'anar a buscar cada dada. No es filtra cap fitxer per
    #: nom: surt tot el que hi hagi sota {EXPORT_REL}, i la vista el presenta amb el seu `rel`.
    export: List[Dict[str, Any]] = []
    arrel_exp = dir_ / EXPORT_REL
    if arrel_exp.is_dir():
        for ruta in sorted(p for p in arrel_exp.glob("*.json") if not p.name.endswith(".meta.json")):
            try:
                d = _carrega_json(ruta, "l'artefacte de l'export per a la UI")
            except Esp3Error as exc:
                falten.append(str(exc))
                continue
            if not isinstance(d, dict) or not d:
                falten.append(f"{ruta} no és un mapa amb contingut: no es pot presentar com a resultat.")
                continue
            meta = meta_de(ruta)
            export.append({"rel": str(ruta.relative_to(DES.neudet_root())), "fitxer": ruta.name,
                           "doc": d, "meta": meta, "citables": citable(d, meta)})

    bn = banc(id_, (geo or {}).get("ids", []), res) if geo else None
    return {"id": id_, "rel": f"disseny/campanyes/{id_}/", "geometries": geo, "resposta": res,
            "domini": dom, "banc": bn, "agregats": agregats, "export": export, "falten": falten}


#: Decisió d'Albert (21-12) sobre unes exportacions **concretes**: les R generades amb l'arbre de neudet
#: brut al commit `494d359263eb` s'accepten com a citables. Ho comunica el coordinador i ho escriu al seu
#: tauler (`bf76ca62`); aquí només es **cita**, mai es deriva. El commit és la clau perquè la nota no se'n
#: vagi a parar a una campanya futura amb provenance bruta diferent. L'annex es busca al directori de la
#: pròpia campanya (`_annex`) i, si no hi és, queda `None` i la vista no inventa cap enllaç.
ACCEPTACIO_PROVENANCE = {"commit": "494d359263eb", "data": "21-12-2026",
                         "font": "tauler de neudet `bf76ca62`", "annex": None}


def _annex(id_: str) -> Optional[str]:
    """El camí relatiu de l'annex de procedència de la campanya, si neudet l'ha publicat. Es deriva del
    directori de la campanya: cap campanya concreta no hi apareix aquí per nom."""
    p = _dir(id_) / PROCEDENCIA_REL
    return str(p.relative_to(DES.neudet_root())) if p.is_file() else None


def _acceptacio(brutes: List[Dict[str, Any]], annex: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """L'acceptació només s'adjunta si **totes** les exportacions brutes són les que Albert va acceptar:
    si n'hi ha una d'altra provenance, la nota no cobreix el banc i no es mostra."""
    commits = {c for e in brutes for b in e["bruts"] if (c := b.get("commit"))}
    if not commits or not commits <= {ACCEPTACIO_PROVENANCE["commit"]}:
        return None
    a = dict(ACCEPTACIO_PROVENANCE)
    if annex:
        a["annex"] = annex
    return a


def _bruts(meta: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Els repos amb canvis sense commatar al `.meta.json`, tal com els escriu neudet (repo, commit i
    fitxers). La vista ho pinta perquè una exportació generada amb l'arbre brut no és citable, i aquí
    només es llegeix el que hi ha: no es decideix res."""
    out = []
    for repo, g in ((meta or {}).get("git") or {}).items():
        if isinstance(g, dict) and g.get("dirty"):
            out.append({"repo": repo, "commit": g.get("commit"), "fitxers": list(g.get("dirty_files") or [])})
    return out


def banc(id_: str, geo_ids: List[str], res: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Quina exportació `R_*` és de quina geometria del banc, segons el `geometria_id` que escriu la
    pròpia fitxa (`"<geometria>_<realització>@<via>"`). La unió la fa el backend perquè la UI no hagi de
    reconstruir el nom del directori: el que no quadra amb cap geometria del banc es llista a
    `fora_del_banc` amb el motiu, i les realitzacions surten tal com els les ha posat neudet.

    Cada exportació porta la seva provenance (`citables` i `avis`, amb la regla de `citable`) i els repos
    bruts; `bruts` resumeix tot el banc perquè la vista ho pot dir d'una tacada sense recórrer les 40."""
    per_geo: Dict[str, List[Dict[str, Any]]] = {g: [] for g in geo_ids}
    fora: List[Dict[str, Any]] = []
    for it in (res or {}).get("respostes", []):
        gid = str((it.get("R") or {}).get("geometria_id") or "")
        base, _, via = gid.partition("@")
        geo, sep, tag = base.rpartition("_")
        if geo in per_geo:
            cit, avis = citable(it.get("R") or {}, it.get("meta"))
            per_geo[geo].append({"dir": it["dir"], "geometria_id": gid or None, "via": via or None,
                                 "etiqueta": tag or (None if sep else base), "npz": it["npz"],
                                 "comptes": it.get("comptes"),
                                 "citables": cit, "avis": avis, "bruts": _bruts(it.get("meta"))})
        else:
            fora.append({"dir": it["dir"], "geometria_id": gid or None,
                         "motiu": "el `geometria_id` de la fitxa no quadra amb cap geometria del banc"})
    tags = sorted({e["etiqueta"] for v in per_geo.values() for e in v if e["etiqueta"]})
    totes = [e for v in per_geo.values() for e in v]
    brutes = [e for e in totes if not e["citables"]]
    per_avi: Dict[str, List[str]] = {}
    for e in brutes:
        for a in e["avis"]:
            per_avi.setdefault(a, []).append(e["dir"])
    repos: Dict[str, Dict[str, Any]] = {}
    for e in brutes:
        for b in e["bruts"]:
            repos.setdefault(json.dumps(b, sort_keys=True), b)
    return {"per_geometria": per_geo, "fora_del_banc": fora, "realitzacions": tags,
            "bruts": {"n_exportacions": len(totes), "n_brutes": len(brutes),
                      "bruts": [e["dir"] for e in brutes],
                      "avis": [{"avis": a, "dirs": d} for a, d in per_avi.items()],
                      "repos": list(repos.values()), "acceptacio": _acceptacio(brutes, _annex(id_))}}


def matriu(id_: str, dir_: str) -> Dict[str, Any]:
    """`E`, `R` i `sig` d'una exportació `resultats/<dir>/R.npz`, llegits amb `numpy` i exportats com a
    llistes. Es llegeix el fitxer: no es reconstrueix cap corba a partir dels comptes de `R.json`.

    Si l'`npz` no porta alguna de les claus, s'atura amb el camí i què hi ha dins: la UI no dedueix una
    matriu de la forma de l'altra.
    """
    dir_ = _dir_valid(dir_)
    ruta = _dir(id_) / RESULTATS_REL / dir_ / "R.npz"
    if not ruta.is_file():
        raise Esp3Error(f"esp3_galeria: no hi ha {ruta}. {_on_buscar()}")
    try:
        import numpy as np
    except ImportError as exc:  # pragma: no cover
        raise Esp3Error(f"esp3_galeria: cal el paquet numpy per llegir {ruta} (les corbes viuen a l'npz, "
                        f"i aquí no es reconstrueixen dels comptes). {_on_buscar()}") from exc
    with np.load(ruta, allow_pickle=False) as z:
        claus = sorted(z.files)
        falta = [k for k in MATRIZ_CLAUS if k not in claus]
        if falta:
            raise Esp3Error(f"esp3_galeria: {ruta} no porta {falta} (hi ha {claus}): qui les escriu és "
                            f"`neudet.esp3.resposta` i la UI no'n dedueix cap. {_on_buscar()}")
        out = {k: np.asarray(z[k]).tolist() for k in MATRIZ_CLAUS}
    ruta_fitxa = ruta.with_name("R.json")
    fitxa = _carrega_json(ruta_fitxa, "la fitxa de resposta") if ruta_fitxa.is_file() else None
    meta = meta_de(ruta_fitxa) if fitxa else None
    return {"rel": str(ruta.relative_to(DES.neudet_root())), "dir": dir_, "claus_npz": claus,
            "E": out["E"], "R": out["R"], "sig": out["sig"],
            "n_tubs": len(out["R"]), "nE": len(out["E"]), "fitxa": fitxa, "meta": meta}