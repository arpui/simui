"""passos_campanya.py — la campanya pas a pas al Laboratori (contracte `neudet_passos_v1`). Només lectura.

Font: `NEUDET_ROOT/disseny/campanyes/<id>/passos/index.json` (+ una fitxa `neudet_pas_v1` per pas i `meta.json`
amb la procedència). **La campanya fa la feina i deixa fitxes; aquí només s'ensenyen.** Aquest mòdul no calcula
res: ni estats, ni xifres, ni quin pas s'obre (això és una tria de presentació: el darrer que no és `pendent`,
i es diu a la resposta). Si una campanya no té `passos/index.json`, no té vista de passos i tota la resta
segueix igual (`llista()` no la porta).

Un `schema` o un `tipus` de vista desconeguts **no aturen res**: viatgen amb un avís amb el seu nom i la resta
de la fitxa es veu igual (contracte, «Com s'ha de veure»). El que sí atura és el que no es pot llegir: un
`index.json` que no és JSON, que no porta `passos[]` o un estat fora de `ESTATS`; MAI INVENTIS.

Del catàleg de tubs de neudet només es llegeix `Rcan` (radi del tub) per dibuixar les vistes `geometria` a
escala; si no hi és, la figura diu que els tubs van sense escala.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from simphy.mcgen import design as DES

from .esp3_ui import Esp3Error, citable

CAMP_REL = "disseny/campanyes/"
PASSOS_DIR = "passos"
INDEX_FITXER = "index.json"
META_FITXER = "meta.json"
SCHEMA_INDEX = "neudet_passos_v1"
SCHEMA_PAS = "neudet_pas_v1"
#: l'únic fitxer que serveix la ruta del visor (`/lab/campanya/<id>/visor`), relatiu a la carpeta de la campanya.
VISOR_REL = "visor/visor.html"
CATALEG_REL = "mc/geant4/detector/config/tubs.json"
ESTATS = ("fet", "en_curs", "pendent")
# `parametres` de l'índex (opcional): què és fix i què és lliure. Mai es dedueix del `campanya.yaml`.
PARAM_GRUPS = ("he3", "caixa", "finestres", "font")
PARAM_ESTATS = ("fix", "lliure")
CLAUS_PARAM = ("grup", "nom", "estat", "valor")
#: el text amb què es mostra l'estat (mai només color; contracte).
ESTAT_TEXT = {"fet": "fet", "en_curs": "en curs", "pendent": "pendent"}
CLAUS_INDEX_PAS = ("id", "ordre", "titol", "estat", "pregunta", "fitxer")
#: claus de la fitxa (contracte); les llistes que falten es tracten com a buides però es diu.
CLAUS_FITXA = ("campanya", "id", "ordre", "titol", "estat", "pregunta", "fet", "surt", "aprenem", "limits",
               "seguent", "vistes", "fonts")
#: per tipus de vista: les claus que necessita per dibuixar-se (a més de `titol` i `que_mires`).
VISTES = {
    "corbes": ("x", "y", "series"),
    "taula": ("columnes", "files"),
    "geometria": ("bloc", "forat", "font", "tubs"),
    "visor": ("fitxer",),
}


def _arrel() -> Path:
    return DES.neudet_root() / CAMP_REL


def _on_buscar() -> str:
    neu = DES.neudet_root()
    return (f"NEUDET_ROOT={neu} apunta al repo de neudet; la campanya pas a pas hi és a "
            f"{neu / CAMP_REL}<id>/{PASSOS_DIR}/{INDEX_FITXER} "
            f"(contracte: {neu}/docs/site/handoff/2026-12-23_simui_passos_campanya.md; exemple: fin_caixa_01)")


def _id_valid(id_: str) -> str:
    if not id_ or "/" in id_ or "\\" in id_ or id_ in (".", ".."):
        raise Esp3Error(f"passos: id de campanya no vàlid: {id_!r} (només un nom de directori sota {CAMP_REL}). "
                        f"{_on_buscar()}")
    return id_


def _json(ruta: Path, qui: str) -> Any:
    if not ruta.is_file():
        raise Esp3Error(f"passos: no hi ha {qui}: {ruta}. {_on_buscar()}")
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise Esp3Error(f"passos: {ruta} no és JSON vàlid ({exc})") from exc


def llista() -> Dict[str, Any]:
    """Les campanyes que tenen vista de passos (`passos/index.json`). Les altres no hi surten i no canvien."""
    arrel = _arrel()
    out: List[Dict[str, Any]] = []
    if arrel.is_dir():
        for d in sorted(p for p in arrel.iterdir() if p.is_dir()):
            idx = d / PASSOS_DIR / INDEX_FITXER
            if not idx.is_file():
                continue
            try:
                doc = json.loads(idx.read_text(encoding="utf-8"))
                out.append({"id": d.name, "titol": doc.get("titol"), "passos": len(doc.get("passos") or []),
                            "vigent": doc.get("vigent") is True})
            except (ValueError, AttributeError) as exc:
                out.append({"id": d.name, "titol": None, "passos": None, "error": f"{idx}: {exc}"})
    return {"rel": CAMP_REL, "campanyes": out}


def _cataleg(avisos: List[str]) -> Dict[str, Dict[str, Any]]:
    """`Rcan` (radi del tub, cm) per `nom` del catàleg de tubs de neudet. Només consulta."""
    ruta = DES.neudet_root() / CATALEG_REL
    if not ruta.is_file():
        avisos.append(f"no hi ha el catàleg de tubs {ruta}: els tubs es dibuixen sense escala.")
        return {}
    try:
        tubs = json.loads(ruta.read_text(encoding="utf-8")).get("tubs")
    except ValueError:
        tubs = None
    if not isinstance(tubs, list):
        avisos.append(f"{ruta} no porta `tubs` com a llista: els tubs es dibuixen sense escala.")
        return {}
    return {t["nom"]: {"Rcan": t.get("Rcan")} for t in tubs if isinstance(t, dict) and t.get("nom")}


def _fitxer_visor(id_: str) -> Optional[Path]:
    """El `visor/visor.html` de la campanya, o `None` si no hi és o és un enllaç cap a un altre lloc."""
    try:
        file = DES.neudet_root().resolve(strict=True) / CAMP_REL / _id_valid(id_) / VISOR_REL
        return file if file.resolve(strict=True) == file and file.is_file() else None
    except (OSError, RuntimeError, ValueError):
        return None


def _on_visor(id_: str) -> str:
    return (f"no hi ha {_arrel() / id_ / VISOR_REL}. El fa neudet amb `python scripts/disseny/marc_visor.py {id_}` "
            f"(encàrrec: {DES.neudet_root()}/docs/site/handoff/2026-12-28_simui_visor_campanya.md)")


def visor(id_: str):
    """La pàgina del visor d'una campanya, tal com neudet l'ha escrita (només lectura, mateixa política que el Lab CP)."""
    from .atles_cp import POLICY
    headers = {"Content-Security-Policy": POLICY, "X-Content-Type-Options": "nosniff"}
    plain = "text/plain; charset=utf-8"
    try:
        _id_valid(id_)
        file = _fitxer_visor(id_)
        if file is None:
            return 404, _on_visor(id_).encode(), plain, headers
    except Esp3Error as exc:
        return 404, str(exc).encode(), plain, headers
    return 200, file.read_bytes(), "text/html; charset=utf-8", headers


def _vista(v: Any, cataleg: Dict[str, Dict[str, Any]], campanya: str) -> Dict[str, Any]:
    """Una vista tal com ve, amb `avis` si no es pot dibuixar. Mai s'hi afegeix cap dada."""
    if not isinstance(v, dict):
        return {"tipus": None, "avis": f"vista que no és un objecte: {v!r}"}
    out = dict(v)
    tipus = v.get("tipus")
    if tipus not in VISTES:
        out["avis"] = (f"tipus de vista desconegut: {tipus!r}; en sé fer {list(VISTES)}. "
                       f"No es dibuixa; la resta de la fitxa es veu igual.")
        return out
    falten = [k for k in VISTES[tipus] if k not in v]
    if falten:
        out["avis"] = f"la vista {tipus!r} {v.get('titol')!r} no porta {falten}: no es pot dibuixar."
        return out
    if tipus == "visor":
        if v["fitxer"] != VISOR_REL:
            out["avis"] = f"la vista 'visor' demana {v['fitxer']!r}; simui només serveix {VISOR_REL!r}."
        elif _fitxer_visor(campanya) is None:
            out["avis"] = _on_visor(campanya)
        else:
            out["url"] = f"/lab/campanya/{campanya}/visor"
    if tipus == "geometria":
        # cotes de cada tipus de tub, del catàleg (consulta); un tipus que no hi és es diu, no s'inventa.
        cotes: Dict[str, Any] = {}
        for t in v.get("tubs") or []:
            nom = t.get("tipus") if isinstance(t, dict) else None
            if nom and nom not in cotes:
                cotes[nom] = cataleg.get(nom)
        out["cataleg"] = cotes
        sense = sorted(n for n, c in cotes.items() if not c or c.get("Rcan") is None)
        if sense:
            out["avis_escala"] = (f"els tipus {sense} no són al catàleg de tubs de neudet ({CATALEG_REL}): "
                                  f"es dibuixen com a punts, sense escala.")
    return out


def _pas(dir_: Path, entrada: Dict[str, Any], cataleg: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """La fitxa d'un pas, amb els seus avisos. Si la fitxa no es pot llegir, el pas surt amb l'avís i la
    resta de passos es veu igual."""
    avisos: List[str] = []
    ruta = dir_ / str(entrada["fitxer"])
    out: Dict[str, Any] = {k: entrada.get(k) for k in CLAUS_INDEX_PAS}
    out["estat_text"] = ESTAT_TEXT[entrada["estat"]]
    out["fitxa"] = None
    try:
        f = _json(ruta, f"la fitxa del pas {entrada['id']}")
    except Esp3Error as exc:
        out["avisos"] = [str(exc)]
        return out
    if not isinstance(f, dict):
        out["avisos"] = [f"{ruta} no és un objecte JSON"]
        return out
    if f.get("schema") != SCHEMA_PAS:
        avisos.append(f"schema desconegut a {ruta.name}: {f.get('schema')!r} (esperat {SCHEMA_PAS!r}); "
                      f"es mostra el que s'hi entén.")
    if f.get("estat") != entrada["estat"]:
        avisos.append(f"{ruta.name} diu estat {f.get('estat')!r} i l'índex {entrada['estat']!r}: "
                      f"mana l'índex (neudet ho ha d'alinear).")
    falten = [k for k in CLAUS_FITXA if k not in f]
    if falten:
        avisos.append(f"{ruta.name} no porta {falten}: es mostra sense.")
    vistes = f.get("vistes") or []
    if not isinstance(vistes, list):
        avisos.append(f"{ruta.name}: `vistes` no és una llista.")
        vistes = []
    out["fitxa"] = {
        "fet": f.get("fet") or [], "surt": f.get("surt") or [], "aprenem": f.get("aprenem"),
        "limits": f.get("limits") or [], "seguent": f.get("seguent"), "fonts": f.get("fonts") or [],
        "vistes": [_vista(v, cataleg, dir_.parent.name) for v in vistes],
        # opcional: sense `detector`, el pas no porta botó al perfil.
        "detector": f.get("detector"),
    }
    out["avisos"] = avisos
    return out


def _parametres(x: Any, avisos: List[str]) -> Any:
    """`parametres` tal com ve (`None` si l'índex no en porta); el que no s'entén es diu i no atura res."""
    if x is None:
        return None
    if not isinstance(x, list):
        avisos.append(f"`parametres` de {INDEX_FITXER} no és una llista: {x!r}")
        return None
    bons = []
    for i, p in enumerate(x):
        if not isinstance(p, dict):
            avisos.append(f"`parametres`[{i}] no és un objecte: {p!r}")
            continue
        qui = f"el paràmetre {p.get('nom', i)!r}"
        falten = [k for k in CLAUS_PARAM if k not in p]
        if falten:
            avisos.append(f"{qui} no porta {falten}.")
        for clau, valids in (("grup", PARAM_GRUPS), ("estat", PARAM_ESTATS)):
            if clau in p and p[clau] not in valids:
                avisos.append(f"{qui} té el {clau} desconegut {p[clau]!r} (els coneguts són {list(valids)}).")
        bons.append(p)
    return bons


def passos(id_: str) -> Dict[str, Any]:
    """Tot el que el Laboratori pinta d'una campanya pas a pas. Vegeu el docstring del mòdul."""
    dir_ = _arrel() / _id_valid(id_) / PASSOS_DIR
    if not (dir_ / INDEX_FITXER).is_file():
        raise Esp3Error(f"passos: la campanya {id_!r} no té vista de passos (no hi ha {dir_ / INDEX_FITXER}); "
                        f"les campanyes que en tenen són {[c['id'] for c in llista()['campanyes']]}. {_on_buscar()}")
    idx = _json(dir_ / INDEX_FITXER, "l'índex dels passos")
    if not isinstance(idx, dict) or not isinstance(idx.get("passos"), list) or not idx["passos"]:
        raise Esp3Error(f"passos: {dir_ / INDEX_FITXER} no porta `passos[]`. {_on_buscar()}")
    avisos: List[str] = []
    if idx.get("schema") != SCHEMA_INDEX:
        avisos.append(f"schema desconegut a {INDEX_FITXER}: {idx.get('schema')!r} (esperat {SCHEMA_INDEX!r}); "
                      f"es mostra el que s'hi entén.")
    for i, e in enumerate(idx["passos"]):
        falten = [k for k in CLAUS_INDEX_PAS if not isinstance(e, dict) or k not in e]
        if falten:
            raise Esp3Error(f"passos: el pas {i + 1} de {dir_ / INDEX_FITXER} no porta {falten}. {_on_buscar()}")
        if e["estat"] not in ESTATS:
            raise Esp3Error(f"passos: el pas {e['id']!r} té l'estat {e['estat']!r}; els vàlids són {list(ESTATS)}. "
                            f"{_on_buscar()}")
    cataleg = _cataleg(avisos)
    llista_passos = [_pas(dir_, e, cataleg) for e in sorted(idx["passos"], key=lambda e: e["ordre"])]
    # procedència: `meta.json` de la carpeta (no és un `<fitxer>.meta.json`). Sense meta, la xifra no és citable.
    ruta_meta = dir_ / META_FITXER
    meta = _json(ruta_meta, "la procedència (`meta.json`)") if ruta_meta.is_file() else None
    cit, avis_meta = citable({}, meta)
    # la presentació obre el darrer pas que no és `pendent`; si tots ho són, el primer.
    no_pend = [i for i, p in enumerate(llista_passos) if p["estat"] != "pendent"]
    return {
        "schema": idx.get("schema"), "campanya": idx.get("campanya") or id_, "titol": idx.get("titol"),
        "regla": idx.get("regla"), "passos": llista_passos,
        "parametres": _parametres(idx.get("parametres"), avisos),
        "obre": no_pend[-1] if no_pend else 0,
        "meta": meta, "citable": cit, "avisos_meta": avis_meta, "avisos": avisos,
        "rel": f"{CAMP_REL}{id_}/{PASSOS_DIR}/",
    }
