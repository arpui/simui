"""perfil_finestres.py — els perfils reals de finestres d'energia, la previsió d'A i I i el comparador C1 · A · I.
Només lectura. Substitueix el que abans era «dades de prova»: ara neudet ho publica.

Fonts (totes sota `NEUDET_ROOT/disseny/finestres/`; contracte `docs/site/handoff/2026-12-23_simui_perfil_capacitat.md`
§3.1 i §3.2):

- `perfils/` (`neudet_perfils_finestres_v1`): un fitxer `neudet_perfil_finestres_v1` per detector. **Geant4** (font al
  centre) per a B3, cleanA, C1 caixa i PORTA_0; **xarxa** (font externa a 70 cm) per a c_d3c G01 i G02.
- `perfils_previsio_fin_caixa_01/`: A i I, `condicions: previsio_mapa`. **Són previsió, no Geant4.**
- `lectures_W3/lectures.json`: agrupacions de 3, 4, 5 i 18 canals i models de correlació de l'error de R.
- `dimensionament_fin_caixa_01/dimensionament.json`: quocient amb el C1, R a l'1, 2 i 3 %, soroll MC i lots.
- `judici_prova/judici.json`: previsió, transferència directa, recalibratge i capacitat reoptimitzada.

**Aquí no es calcula res i no s'omple res.** Cada xifra porta el seu origen. El que és pendent de Geant4 surt com a
pendent, mai omplert amb el mapa: els 18 canals d'A i I (el mapa fa iguals tots els tubs d'una corona) i les quatre
lectures del judici d'A i I (no simulats) es converteixen en un *estat* amb el seu motiu. Dues preguntes, dos
indicadors que no es combinen: «compleix la demanda» (u ≤ 1) i «millora el C1» (quocient ≤ 0,95).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from simphy.mcgen import design as DES

from .esp3_ui import Esp3Error

BASE = "disseny/finestres/"
PERFILS = BASE + "perfils/"
PREVISIO = BASE + "perfils_previsio_fin_caixa_01/"
LECTURES = BASE + "lectures_W3/lectures.json"
DIMENSIONAMENT = BASE + "dimensionament_fin_caixa_01/dimensionament.json"
JUDICI = BASE + "judici_prova/judici.json"
SCHEMA_INDEX = "neudet_perfils_finestres_v1"
SCHEMA_DET = "neudet_perfil_finestres_v1"
SCHEMA_LECT = "neudet_finestres_lectures_v1"
SCHEMA_DIM = "neudet_finestres_dimensionament_v1"
SCHEMA_JUDICI = "neudet_finestres_judici_v1"
CONTRACTE = "docs/site/handoff/2026-12-23_simui_perfil_capacitat.md"
#: els quatre orígens d'un resultat del judici (contracte §3.2) i la clau de `judici.json` de cadascun.
JUDICI_CATEGORIES = (("previst", "previsio", "Previsió del mapa"),
                     ("congelat", "transferencia", "Transferència directa"),
                     ("recalibrat", "recalibratge", "Recalibratge amb Geant4"),
                     ("reajustat", "reoptimitzada", "Capacitat reoptimitzada amb Geant4"))
DETECTORS_PREVISIO = ("A", "I")
CLAUS_PART = ("talls", "contingut_mitja_pp", "tolerancia_mitjana_pp", "estat", "u", "sigma_pp", "ambiguitat_pp",
              "comptes_pp", "error_R_pp", "corr", "suma_veines_pp", "diferencia_veines_pp", "u_familia",
              "pitjor_espectre", "u_pitjor_espectre", "infinit_R_perfecta")
#: només hi són on hi ha particions: amb 4 finestres no n'hi ha cap que compleixi les regles (talls = []).
CLAUS_PART_OPC = ("recuperat_pp",)
CLAUS_DET = ("detector", "motor", "condicions", "canals", "disposicio", "talls_MeV", "N", "error_R", "tolerancia",
             "estats", "families", "espectres", "acumulada_pp", "limit_geometria_pp", "particions")
#: «Quines dades hi ha» (contracte §3 i §3.2): cada fila, l'estat i on és.
DADES = (
    ("Perfil del C1 (Geant4)", "publicat", "perfils/C1_caixa.json"),
    ("Perfils de B3, cleanA, PORTA_0 (Geant4) i c_d3c G01 i G02 (xarxa)", "publicat", "perfils/"),
    ("Totes les particions a cada N, corba contínua en N, suma i diferència, família i espectre limitants, recuperat",
     "publicat", "perfils/*.json, particions[W]"),
    ("Perfils d'A i I", "previsió del mapa, no Geant4", "perfils_previsio_fin_caixa_01/"),
    ("Agrupacions de 3, 4, 5 canals; C1", "publicat (Geant4)", "lectures_W3/lectures.json, casos[]"),
    ("Agrupacions de 3, 4, 5 canals; A i I", "previsió del mapa", "lectures_W3/lectures.json, casos[]"),
    ("18 canals d'A i I", "pendent de Geant4 (el mapa fa iguals tots els tubs d'una corona)", "—"),
    ("Models de correlació de l'error de R (radi, corona, tub)", "publicat", "lectures_W3/lectures.json, error_R"),
    ("Quocient amb el C1 amb R a l'1, 2 i 3 %", "previsió del mapa", "dimensionament.json, escenari_R"),
    ("Soroll MC i lots", "calculat", "dimensionament.json, detectors i quocients"),
    ("Previsió, transferència directa, recalibratge i capacitat: sis detectors ja simulats",
     "publicat (prova de l'eina)", "judici_prova/judici.json, detectors.<nom>.lectures"),
    ("Previsió, transferència directa, recalibratge i capacitat: A i I", "pendent de Geant4", "—"),
    ("Error d'interpolació de R", "no calculat", "—"),
    ("Interval conjunt del 95 %", "no validat (arriba amb la validació)", "—"),
)


def _on_buscar(rel: str = BASE) -> str:
    neu = DES.neudet_root()
    return (f"NEUDET_ROOT={neu} apunta al repo de neudet; la dada hi és a {neu / rel} "
            f"(contracte: {neu / CONTRACTE})")


def _json(rel: str, qui: str) -> Any:
    ruta = DES.neudet_root() / rel
    if not ruta.is_file():
        raise Esp3Error(f"{qui}: no hi ha {ruta}. {_on_buscar(rel)}")
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise Esp3Error(f"{qui}: {ruta} no és JSON vàlid ({exc})") from exc


def existeix() -> bool:
    """`True` si neudet publica els perfils (el Laboratori només mostra la pestanya si hi són)."""
    try:
        return (DES.neudet_root() / PERFILS / "index.json").is_file()
    except Exception:  # pragma: no cover — sense NEUDET_ROOT la pestanya simplement no hi és
        return False


# ── índexs: els detectors, amb l'origen de cada un ───────────────────────────────────────────────────────────────

def _origen(condicions: str) -> str:
    """`geant4` | `xarxa` | `previsio`. Una `condicions` que no es coneix peta: no s'inventa a quin grup va."""
    o = {"font_interna_geant4": "geant4", "font_externa_xarxa": "xarxa", "previsio_mapa": "previsio"}.get(condicions)
    if o is None:
        raise Esp3Error(f"perfils: les `condicions` {condicions!r} no són cap de font_interna_geant4, "
                        f"font_externa_xarxa ni previsio_mapa. {_on_buscar(PERFILS)}")
    return o


def _index(rel: str) -> List[Dict[str, Any]]:
    d = _json(rel + "index.json", "perfils")
    if not isinstance(d, dict) or d.get("schema") != SCHEMA_INDEX or not isinstance(d.get("detectors"), list):
        raise Esp3Error(f"perfils: {rel}index.json no és `{SCHEMA_INDEX}` amb `detectors[]` "
                        f"(schema {d.get('schema') if isinstance(d, dict) else type(d).__name__!r}). {_on_buscar(rel)}")
    out = []
    for e in d["detectors"]:
        falten = [k for k in ("detector", "condicions", "motor", "fitxer") if not isinstance(e, dict) or k not in e]
        if falten:
            raise Esp3Error(f"perfils: una entrada de {rel}index.json no porta {falten}. {_on_buscar(rel)}")
        out.append({"nom": e["detector"], "condicions": e["condicions"], "motor": e["motor"], "fitxer": e["fitxer"],
                    "origen": _origen(e["condicions"]), "rel": rel + e["fitxer"]})
    return out


def _entrades() -> List[Dict[str, Any]]:
    ents = _index(PERFILS)
    try:
        ents += _index(PREVISIO)
    except Esp3Error as exc:  # la previsió d'A i I pot faltar: la galeria ho diu, no s'amaga
        for n in DETECTORS_PREVISIO:
            ents.append({"nom": n, "origen": "previsio", "condicions": "previsio_mapa", "fitxer": None, "rel": None,
                         "motor": "previsió del mapa", "falta": str(exc)})
    noms = [e["nom"] for e in ents]
    if len(set(noms)) != len(noms):
        raise Esp3Error(f"perfils: un detector surt a dos índexs ({sorted(n for n in noms if noms.count(n) > 1)}). "
                        f"{_on_buscar(PERFILS)}")
    return ents


def _grups(ents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Un grup per `condicions`, en l'ordre dels índexs. **Cap rànquing** dins ni entre grups."""
    grups: List[Dict[str, Any]] = []
    for e in ents:
        g = next((g for g in grups if g["condicions"] == e["condicions"]), None)
        if g is None:
            g = {"condicions": e["condicions"], "origen": e["origen"], "motor": e["motor"], "detectors": []}
            grups.append(g)
        g["detectors"].append(e["nom"])
    return grups


def llista() -> Dict[str, Any]:
    """La galeria: els detectors en tres grups (Geant4, xarxa, previsió del mapa), sense rànquing comú."""
    ents = _entrades()
    avisos = [e["falta"] for e in ents if e.get("falta")]
    return {"rel": PERFILS, "rel_previsio": PREVISIO, "detectors": [{k: v for k, v in e.items() if k != "falta"} for e in ents],
            "grups": _grups(ents), "avisos": avisos, "dades": [list(x) for x in DADES], "objectiu": objectiu()}


OBJECTIU_CAMPANYA = "fin_caixa_01"


def objectiu(campanya: str = OBJECTIU_CAMPANYA) -> Dict[str, Any]:
    """L'objectiu que s'ensenya: `regla.text` de `passos/index.json` de la campanya, tal com és (mai l'eficiència mitjana).

    Si neudet no el porta, surt com a `pendent` amb el motiu: no s'escriu cap objectiu des d'aquí.
    """
    from . import passos_campanya as PCP
    try:
        r = PCP.passos(campanya).get("regla")
    except Esp3Error as e:
        return {"estat": {"estat": "pendent", "motiu": str(e)}, "campanya": campanya}
    if not isinstance(r, dict) or not isinstance(r.get("text"), str) or not r["text"].strip():
        return {"estat": {"estat": "pendent", "motiu": f"{PCP.CAMP_REL}{campanya}/{PCP.PASSOS_DIR}/{PCP.INDEX_FITXER} no porta "
                          f"`regla.text`: l'objectiu no s'inventa. {_on_buscar()}"}, "campanya": campanya}
    return {"estat": {"estat": "valor"}, "text": r["text"], "campanya": campanya,
            "font": f"{PCP.CAMP_REL}{campanya}/{PCP.PASSOS_DIR}/{PCP.INDEX_FITXER}"}


# ── un detector sencer ──────────────────────────────────────────────────────────────────────────────────────────

def _valida(nom: str, d: Any, rel: str) -> None:
    if not isinstance(d, dict) or d.get("schema") != SCHEMA_DET:
        raise Esp3Error(f"perfils: {rel} no és `{SCHEMA_DET}` (schema {d.get('schema') if isinstance(d, dict) else '?'!r}). "
                        f"{_on_buscar(rel)}")
    falten = [k for k in CLAUS_DET if k not in d]
    if falten:
        raise Esp3Error(f"perfils: {rel} no porta {falten}. {_on_buscar(rel)}")
    nN, nT, nE = len(d["N"]), len(d["talls_MeV"]), len(d["espectres"])
    if d["N"][-1] is not None or any(x is None for x in d["N"][:-1]):
        raise Esp3Error(f"perfils: {rel}: `N` ha de ser nombres i acabar en `null` (N infinita). {_on_buscar(rel)}")
    if len(d["acumulada_pp"]) != nE or any(len(a) != nT for a in d["acumulada_pp"]):
        raise Esp3Error(f"perfils: {rel}: `acumulada_pp` no és espectres × talls_MeV ({nE} × {nT}). {_on_buscar(rel)}")
    for W, p in d["particions"].items():
        falt = [k for k in CLAUS_PART + (CLAUS_PART_OPC if p["talls"] else ()) if k not in p]
        if falt:
            raise Esp3Error(f"perfils: {rel}: particions[{W}] no porta {falt}. {_on_buscar(rel)}")
        if len(p["estat"]) != nN or any(len(f) != len(p["talls"]) for f in p["estat"]):
            raise Esp3Error(f"perfils: {rel}: particions[{W}].estat no és N × particions ({nN} × {len(p['talls'])}). "
                            f"{_on_buscar(rel)}")
        for c in ("u", "u_familia", "u_pitjor_espectre", "pitjor_espectre", "sigma_pp"):
            if len(p[c]) != nN:
                raise Esp3Error(f"perfils: {rel}: particions[{W}].{c} no té {nN} N. {_on_buscar(rel)}")


def detector(nom: str) -> Dict[str, Any]:
    """Un perfil sencer tal com el publica neudet, amb l'origen (`geant4`, `xarxa` o `previsio`) i la regla de lectura."""
    ents = {e["nom"]: e for e in _entrades()}
    if nom not in ents:
        raise Esp3Error(f"perfils: no hi ha el detector {nom!r}; n'hi ha {list(ents)}. {_on_buscar(PERFILS)}")
    e = ents[nom]
    if not e.get("rel"):
        raise Esp3Error(f"perfils: el perfil de {nom!r} (previsió) no és a {PREVISIO}. {_on_buscar(PREVISIO)}")
    d = _json(e["rel"], "perfils")
    _valida(nom, d, e["rel"])
    if d["detector"] != nom or d["condicions"] != e["condicions"]:
        raise Esp3Error(f"perfils: {e['rel']} diu detector {d['detector']!r} i condicions {d['condicions']!r}, "
                        f"i l'índex {nom!r} i {e['condicions']!r}. {_on_buscar(e['rel'])}")
    out = dict(d)
    out["origen"] = e["origen"]
    out["rel"] = e["rel"]
    out["grup"] = next(g for g in _grups(list(ents.values())) if nom in g["detectors"])
    return out


# ── lectures, dimensionament, judici ────────────────────────────────────────────────────────────────────────────

def _pendent(motiu: str) -> Dict[str, Any]:
    return {"estat": "pendent", "motiu": motiu}


MOTIU_K18 = ("pendent de Geant4: el mapa fa iguals tots els tubs d'una corona i no diu res dels 18 canals "
             "(el valor que `lectures.json` porta és el de la lectura per corones, no un resultat dels 18 canals)")


def _cas(c: Dict[str, Any]) -> Dict[str, Any]:
    for k in ("geometria", "resposta", "lectura", "canals", "error_R"):
        if k not in c:
            raise Esp3Error(f"lectures: un cas de {LECTURES} no porta `{k}`. {_on_buscar(LECTURES)}")
    if c["resposta"] not in ("Geant4", "mapa"):
        raise Esp3Error(f"lectures: `resposta` {c['resposta']!r} no és Geant4 ni mapa. {_on_buscar(LECTURES)}")
    out = {"geometria": c["geometria"], "lectura": c["lectura"], "canals": c["canals"], "resposta": c["resposta"],
           "origen": "geant4" if c["resposta"] == "Geant4" else "previsio"}
    if c["canals"] == 18 and c["resposta"] == "mapa":
        # divergència fixada: el fitxer porta xifres per als 18 canals de la previsió, però el contracte (§3.2) diu que
        # no diuen res. No es mostren, ni substituïdes pel valor de les corones.
        out["estat"] = _pendent(MOTIU_K18)
        out["u_R_perfecta"] = None
        out["error_R"] = None
        out["valor_fitxer_no_usat"] = c.get("u_R_perfecta")
        return out
    out["estat"] = {"estat": "valor"}
    out["u_R_perfecta"] = c.get("u_R_perfecta")
    out["error_R"] = c["error_R"]
    return out


def lectures() -> Dict[str, Any]:
    d = _json(LECTURES, "lectures")
    if not isinstance(d, dict) or d.get("schema") != SCHEMA_LECT or not isinstance(d.get("casos"), list):
        raise Esp3Error(f"lectures: {LECTURES} no és `{SCHEMA_LECT}` amb `casos[]`. {_on_buscar(LECTURES)}")
    out = {k: v for k, v in d.items() if k != "casos"}
    out["casos"] = [_cas(c) for c in d["casos"]]
    return out


def dimensionament() -> Dict[str, Any]:
    d = _json(DIMENSIONAMENT, "dimensionament")
    if not isinstance(d, dict) or d.get("schema") != SCHEMA_DIM:
        raise Esp3Error(f"dimensionament: {DIMENSIONAMENT} no és `{SCHEMA_DIM}`. {_on_buscar(DIMENSIONAMENT)}")
    falten = [k for k in ("llindar", "detectors", "quocients", "escenari_R") if k not in d]
    if falten:
        raise Esp3Error(f"dimensionament: {DIMENSIONAMENT} no porta {falten}. {_on_buscar(DIMENSIONAMENT)}")
    return d


def judici() -> Dict[str, Any]:
    """Les quatre lectures de cada detector simulat; A i I no hi són i surten com a pendents (mai del mapa)."""
    d = _json(JUDICI, "judici")
    if not isinstance(d, dict) or d.get("schema") != SCHEMA_JUDICI or not isinstance(d.get("detectors"), dict):
        raise Esp3Error(f"judici: {JUDICI} no és `{SCHEMA_JUDICI}` amb `detectors`. {_on_buscar(JUDICI)}")
    dets: Dict[str, Any] = {}
    for nom, x in d["detectors"].items():
        l = x.get("lectures")
        if not isinstance(l, dict) or any(k not in l for k, _, _ in JUDICI_CATEGORIES):
            raise Esp3Error(f"judici: {nom!r} de {JUDICI} no porta les quatre lectures "
                            f"{[k for k, _, _ in JUDICI_CATEGORIES]}. {_on_buscar(JUDICI)}")
        dets[nom] = {"corones": x.get("corones"), "lots": x.get("lots"), "u": x.get("u"),
                     "quocient_C1": x.get("quocient_C1"), "sd_quocient_MC": x.get("sd_quocient_MC"),
                     "veredicte": x.get("veredicte"),
                     "lectures": [{"clau": k, "categoria": c, "nom": n, "u": l[k], "estat": {"estat": "valor"}}
                                  for k, c, n in JUDICI_CATEGORIES],
                     "talls": l.get("talls"), "talls_reajustats": l.get("talls_reajustats"),
                     "finestra_limitant": l.get("finestra_limitant"),
                     "finestra_limitant_reajustada": l.get("finestra_limitant_reajustada")}
    pendents = {n: {"lectures": [{"clau": k, "categoria": c, "nom": nom, "u": None,
                                  "estat": _pendent(f"pendent de Geant4: {n} no és als detectors simulats de {JUDICI}"
                                                    + (" i la previsió del mapa és una altra categoria" if k != "previst" else ""))}
                                 for k, c, nom in JUDICI_CATEGORIES]} for n in DETECTORS_PREVISIO if n not in dets}
    return {"llindar": d.get("llindar"), "W": d.get("W"), "prova_eina": d.get("prova_eina"),
            "categories": [{"clau": k, "categoria": c, "nom": n} for k, c, n in JUDICI_CATEGORIES],
            "detectors": dets, "pendents": pendents}


def porta(campanya: str) -> Dict[str, Any]:
    """Què diu neudet de la porta (quocient ≤ llindar) al pas `05_geant4` dels passos de la campanya.

    No hi ha cap camp `invalidada` als fitxers de xifres (`dimensionament.json`, `judici.json`): l'única font és el
    text del pas 5 («Porta (invalidada)» i un `surt` que ho diu). Si el pas no ho diu, `invalidada` és fals; si ho
    diu a la taula però no al `surt`, peta: el motiu no s'inventa."""
    if "/" in campanya or ".." in campanya:
        raise Esp3Error(f"porta: la campanya {campanya!r} de {DIMENSIONAMENT} no és un nom de directori.")
    rel = f"disseny/campanyes/{campanya}/passos/05_geant4.json"
    d = _json(rel, "porta")
    if not isinstance(d, dict) or not isinstance(d.get("vistes"), list) or not isinstance(d.get("surt"), list):
        raise Esp3Error(f"porta: {rel} no porta `vistes[]` i `surt[]`. {_on_buscar(rel)}")
    a_taula = any("invalidada" in str(v.get("titol", "")).lower() for v in d["vistes"] if isinstance(v, dict))
    motius = [x for x in d["surt"] if isinstance(x, str) and "invalidada" in x.lower()]
    if a_taula and not motius:
        raise Esp3Error(f"porta: {rel} marca la porta com a invalidada a una taula però cap `surt` en diu el motiu. "
                        f"{_on_buscar(rel)}")
    return {"invalidada": bool(motius), "motiu": motius[0] if motius else None, "font": rel,
            "passos": [x for x in d["surt"] if isinstance(x, str)]}


def _radi(clau: str, rel: str) -> float:
    """`r9` → 9. El fitxer no diu la unitat del radi: no se n'inventa cap (la UI mostra `r 9`, tal com és)."""
    try:
        if clau.startswith("r"):
            return float(clau[1:])
    except ValueError:
        pass
    raise Esp3Error(f"perfils: la clau de corona {clau!r} de {rel} no és `r<número>`. {_on_buscar(rel)}")


def comparador() -> Dict[str, Any]:
    """C1 · A · I: geometria (disposició per corones), lectures, dimensionament i judici, cada xifra amb el seu origen."""
    ents = {e["nom"]: e for e in _entrades()}
    geom = []
    for nom, ori in (("C1 caixa", "geant4"), ("A", "previsio"), ("I", "previsio")):
        e = ents.get(nom)
        if not e or not e.get("rel"):
            geom.append({"nom": nom, "origen": ori, "estat": _pendent(f"no hi ha el perfil de {nom!r}")})
            continue
        d = _json(e["rel"], "perfils")
        _valida(nom, d, e["rel"])
        geom.append({"nom": nom, "origen": ori, "canals": d["canals"], "motor": d["motor"], "lectura": d.get("lectura"),
                     "disposicio": [{"clau": k, "r": _radi(k, e["rel"]), "tubs": v} for k, v in d["disposicio"].items()],
                     "estat": {"estat": "valor"}})
    dim = dimensionament()
    camp = dim.get("campanya")
    if not isinstance(camp, str) or not camp:
        raise Esp3Error(f"porta: {DIMENSIONAMENT} no diu la `campanya`. {_on_buscar(DIMENSIONAMENT)}")
    return {"geometries": geom, "lectures": lectures(), "dimensionament": dim, "judici": judici(),
            "porta": porta(camp), "dades": [list(x) for x in DADES]}
