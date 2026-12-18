"""esp3_ui.py — ESP-3 · vistes de l'espectrometria sobre l'esquema `esp3_v2` (PROVISIONAL).

Font: `main` de neudet (l'esquema i l'exemple hi són des de la fusió de la branca ESP-3, `0025acb1`
ancestre; v2 afegit a `main` el 17-12). L'esquema `esp3_v2` és un JSON additiu apart del §30
(`espectro.json`, intacte), definit a `src/neudet/esp3/export.py`; és **provisional**
(`provisional:true`) fins que tanqui la porta B de l'ESP-3. `esp3_v1` queda congelat a
`exemple/esp3_v1_sintetic.json` (referència de la revisió); les vistes migren a `esp3_v2`.

La UI no calcula res ni copia dades: llegeix els fitxers de neudet (l'exemple sintètic
`disseny/experiments/esp3/exemple/esp3_v2_sintetic.json` + el seu `.meta.json`, i la porta A
`disseny/experiments/esp3/resultats/porta_A/`) i els representa. El text del mètode
(`docs/site/espectrometria/ESP3_metode.md`) es renderitza, no es copia. MAI INVENTIS: una clau que
falta peta amb un missatge que diu on buscar-la; els valors tancats (`estat`, `N_tipus`,
`sostre_tipus`, `G_fiable.estat`, `base_veredicte`) es validen contra `enums` del propi JSON —
fora d'enum, error explícit, mai reinterpretació; un `null` es mostra amb el seu camp de tipus
(`sostre_tipus`, `N_tipus`, `motiu`), mai ambigu ni com a zero; les xifres no citables
(`sintetic:true`, sense `meta` o `meta` bruta) porten l'avís ben visible.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from simphy.mcgen import design as DES

#: selecció comuna del recorregut per entendre el mètode (`UI.md`): es manté en canviar de pas.
SELECCIO_COMUNA = ("demanda", "candidat", "motor", "finestra", "parella")

#: els 6 passos del recorregut per entendre el mètode (taula «Pas» de `UI.md`).
PASSOS = (
    ("demanda", "Demanda"),
    ("espectres", "Espectres"),
    ("resposta", "Resposta"),
    ("comptes", "Comptes"),
    ("discriminacio", "Discriminació"),
    ("diagnostic", "Diagnòstic"),
)

#: estats de finestra del recorregut per decidir (`UI.md`): un domini incomplet sense model de cues es
#: presenta com a «no avaluable» amb el tram que falta — mai se li assigna zero ni infinit.
ESTATS_FINESTRA = ("compleix", "cal més estadística", "limitat per sistemàtiques", "degeneració", "no avaluable")

#: text del mètode a neudet: una secció per pas; la UI el renderitza, no el copia (`docs/site/espectrometria/`).
METODE_REL = "docs/site/espectrometria/"

#: el fitxer del mètode dins `METODE_REL` (el text de les vistes; només a la branca ESP-3, per ara).
METODE_FITXER = "ESP3_metode.md"

#: directori de l'experiment a neudet (un cop fusionada la branca; ara només al worktree).
EXP_REL = "disseny/experiments/esp3/"

#: contracte que l'`esp3_v2` ha d'ampliar de manera additiva (PROVISIONAL fins que tanqui la porta B).
CONTRACTE_REL = "docs/site/contractes/simphy_ui.md"

#: l'esquema que llegeix aquesta vista: qualsevol altre valor és un error clar, mai una reinterpretació.
SCHEMA = "esp3_v2"

#: l'exemple sintètic de l'esquema (l'avaluació de referència per a les vistes i per al test bessó).
EXEMPLE_REL = EXP_REL + "exemple/esp3_v2_sintetic.json"

#: la porta A de 3.1b (controls literals): `porta_A.json` + `meta.json` + `informe.md`.
PORTA_A_REL = EXP_REL + "resultats/porta_A/"

#: les demandes de l'exemple (L1, només lectura): `exemple/demanda_*.yaml` de neidet.
DEMANDES_REL = EXP_REL + "exemple/"

#: les claus que tota demanda YAML ha de portar (les valida `neidet.esp3.demanda`; aquí es miren
#: estructuralment — la validació completa és de neidet, mai no la reimplementa la UI).
DEMANDA_CLAUS = ("id", "rang", "finestres", "precisio", "confianca_sigma", "N", "forma_dins")

#: les claus que tot payload `esp3_v1` ha de portar (les de `export.valida_esquema`, de neudet).
CLAUS_ARREL = ("schema_versio", "provisional", "sintetic", "demanda", "avaluacio", "definicions", "enums")
CLAUS_AVALUACIO = ("estat", "finestres", "cobertura_que_falta")

#: camps de valor tancat que la UI valida contra `enums` del propi JSON (sense codi propi, MAI INVENTIS):
#: (nom del camp, clau d'`enums`). Els de finestra es miren per cada finestra.
ENUMS_GLOBAL = (("estat", "estat_global"), ("base_veredicte", "base_veredicte"))
ENUMS_FINESTRA = (("estat", "estat_finestra"), ("N_tipus", "N_tipus"), ("sostre_tipus", "sostre_tipus"))


class Esp3Error(ValueError):
    """L'espectrometria ESP-3 demana una dada que no hi és: es diu on buscar-la, mai s'inventa."""


def _on_buscar() -> str:
    neu = DES.neudet_root()
    return (f"NEUDET_ROOT={neu} apunta al repo de neudet; l'esp3_v2 hi és a `main` "
            f"(exemple: {neu / EXP_REL}exemple/). Esquema: "
            f"{neu}/src/neudet/esp3/export.py · experiment: {neu / EXP_REL} · "
            f"contracte: {neu / CONTRACTE_REL} (§30 ESPECTRO-UI; l'esp3_v2 és additiu i PROVISIONAL) · "
            f"handoff de migració: {neu}/docs/site/handoff/2026-12-17_simui_esp3_v2.md")


def _carrega_json(ruta: Path, qui: str) -> Dict[str, Any]:
    if not ruta.is_file():
        raise Esp3Error(f"esp3_ui: no hi ha el fitxer de {qui}: {ruta}. {_on_buscar()}")
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise Esp3Error(f"esp3_ui: {ruta} no és JSON vàlid ({exc})") from exc


def meta_de(ruta: Path) -> Optional[Dict[str, Any]]:
    """El `.meta.json` (provenance) d'un fitxer, o `None` si no n'hi ha (→ la xifra no és citable)."""
    m = ruta.with_suffix(".meta.json")
    return json.loads(m.read_text(encoding="utf-8")) if m.is_file() else None


def citable(p: Dict[str, Any], meta: Optional[Dict[str, Any]]) -> tuple:
    """(citables, avis[]): la xifra és citable només amb `sintetic:false`, `meta` i un git net."""
    avis = []
    if p.get("sintetic"):
        avis.append("SINTÈTIC: respostes R inventades (exemple d'esquema); cap xifra és d'un detector real.")
    if meta is None:
        avis.append("Sense `.meta.json` (provenance): la xifra no és citable.")
    else:
        for repo, g in (meta.get("git") or {}).items():
            if isinstance(g, dict) and g.get("dirty"):
                avis.append(f"Provenance bruta: el repo {repo} tenia canvis sense commatar en generar-ho.")
        for w in meta.get("warnings") or []:
            avis.append(f"Avís de provenance: {w}")
    return (not avis, avis)


def carrega_avaluacio() -> Dict[str, Any]:
    """L'avaluació `esp3_v2` de l'exemple sintètic, validada d'estructura i contra `enums` del payload.
    Peta si l'esquema no és `esp3_v2` o si un valor tancat és fora d'enum."""
    neu = DES.neudet_root()
    ruta = neu / EXEMPLE_REL
    p = _carrega_json(ruta, "l'exemple esp3_v2")
    versio = p.get("schema_versio")
    if versio != SCHEMA:
        raise Esp3Error(
            f"esp3_ui: {ruta} diu «schema_versio: {versio!r}» i aquesta vista només llegeix «{SCHEMA}» "
            f"(l'esquema és PROVISIONAL i pot canviar fins que tanqui la porta B). {_on_buscar()}"
        )
    falta = [k for k in CLAUS_ARREL if k not in p]
    if falta:
        raise Esp3Error(f"esp3_ui: {ruta} no és un esp3_v2 complet: falten {falta}. {_on_buscar()}")
    a = p["avaluacio"]
    falta = [k for k in CLAUS_AVALUACIO if k not in a]
    if falta:
        raise Esp3Error(f"esp3_ui: {ruta} · avaluacio sense {falta}. {_on_buscar()}")
    en = p["enums"]
    for nom, clau in ENUMS_GLOBAL:
        v = a.get(nom)
        if v is not None and v not in en[clau]:
            raise Esp3Error(f"esp3_ui: {ruta} · avaluacio.{nom} «{v}» fora d'enums.{clau} {en[clau]}. {_on_buscar()}")
    gf = a.get("G_fiable")
    if gf is not None and (not isinstance(gf, dict) or gf.get("estat") not in en["G_fiable_estat"]):
        raise Esp3Error(f"esp3_ui: {ruta} · G_fiable ha de ser {{estat ∈ {en['G_fiable_estat']}, …}} "
                        f"(hi ha {gf!r}). {_on_buscar()}")
    for f in a.get("finestres", []):
        if f.get("G_min") is not None and "limitant" not in f:
            raise Esp3Error(f"esp3_ui: {ruta} · finestra {f.get('finestra')} numèrica sense «limitant». {_on_buscar()}")
        if f.get("G_min") is None and "motiu" not in f:
            raise Esp3Error(f"esp3_ui: {ruta} · finestra {f.get('finestra')} no numèrica sense «motiu». {_on_buscar()}")
        for nom, clau in ENUMS_FINESTRA:
            v = f.get(nom)
            if v is not None and v not in en[clau]:
                raise Esp3Error(f"esp3_ui: {ruta} · finestra {f.get('finestra')}.{nom} «{v}» "
                                f"fora d'enums.{clau} {en[clau]}. {_on_buscar()}")
    return p


def metode() -> Dict[str, Any]:
    """El text del mètode (`ESP3_metode.md`), per renderitzar — mai copiat ni reinterpretat."""
    neu = DES.neudet_root()
    ruta = neu / METODE_REL / METODE_FITXER
    if not ruta.is_file():
        raise Esp3Error(f"esp3_ui: no hi ha el text del mètode: {ruta}. {_on_buscar()}")
    return {"rel": METODE_REL + METODE_FITXER, "text": ruta.read_text(encoding="utf-8")}


def porta_a() -> Dict[str, Any]:
    """La porta A de 3.1b (controls literals). Si els fitxers no hi són, ho diu al lloc de `error`
    (la resta de la vista continua; el missatge es mostra tal com és)."""
    neu = DES.neudet_root()
    dir_ = neu / PORTA_A_REL
    out: Dict[str, Any] = {"dir_rel": PORTA_A_REL}
    try:
        out["dades"] = _carrega_json(dir_ / "porta_A.json", "la porta A")
        out["meta"] = meta_de(dir_ / "porta_A.json")
        inf = dir_ / "informe.md"
        out["informe"] = inf.read_text(encoding="utf-8") if inf.is_file() else None
    except Esp3Error as exc:
        out["error"] = str(exc)
    return out


def demandes_llista() -> list:
    """Les demandes de l'exemple de neidet (`exemple/demanda_*.yaml`), ordenades per nom."""
    neu = DES.neudet_root()
    dir_ = neu / DEMANDES_REL
    if not dir_.is_dir():
        raise Esp3Error(f"esp3_ui: no hi ha el directori de demandes: {dir_}. {_on_buscar()}")
    return sorted(p.name[: -len(".yaml")] for p in dir_.glob("demanda_*.yaml"))


def demanda(id_: str) -> Dict[str, Any]:
    """Una demanda YAML de l'exemple (L1, només lectura): el JSON del YAML tal com l'escriu neidet, més el
    text cru. La validació completa és de `neidet.esp3.demanda`; aquí només es mira que les claus
    estructurals hi siguin (si en falta una, es diu on validar-la, mai s'inventa el valor que hi falta)."""
    if not id_ or "/" in id_ or "\\" in id_ or id_ in (".", ".."):
        raise Esp3Error(f"esp3_ui: id de demanda no vàlid: {id_!r} (només [a-z0-9_], p. ex. «demanda_c»). {_on_buscar()}")
    neu = DES.neudet_root()
    ruta = neu / DEMANDES_REL / f"{id_}.yaml"
    if not ruta.is_file():
        disponibles = ", ".join(demandes_llista()) or "cap"
        raise Esp3Error(f"esp3_ui: no hi ha la demanda {id_!r}: {ruta}. disponibles: {disponibles}. {_on_buscar()}")
    text = ruta.read_text(encoding="utf-8")
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover
        raise Esp3Error(f"esp3_ui: cal el paquet PyYAML per llegir {ruta}. {_on_buscar()}") from exc
    try:
        d = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise Esp3Error(f"esp3_ui: {ruta} no és YAML vàlid ({exc})") from exc
    if not isinstance(d, dict):
        raise Esp3Error(f"esp3_ui: {ruta} no és un mapa YAML (hi ha {type(d).__name__})")
    falta = [k for k in DEMANDA_CLAUS if k not in d]
    if falta:
        raise Esp3Error(f"esp3_ui: la demanda {ruta} no porta {falta}: la validació completa és de "
                        f"neidet (`src/neidet/esp3/demanda.py`); la UI no inventa el que falta. {_on_buscar()}")
    return {"rel": DEMANDES_REL + f"{id_}.yaml", "id": id_, "dades": d, "text": text}


def vista() -> Dict[str, Any]:
    """Tot el que llegeixen les quatre vistes (Mètode, Avaluació, Comparació, Validació) en una sola lectura.
    Només lectura de neudet; els errors de l'exemple i del mètode es propaguen, els de la porta A viatgen
    dins `porta_a.error` perquè la resta es pugui veure igualment."""
    p = carrega_avaluacio()
    meta = meta_de(DES.neudet_root() / EXEMPLE_REL)
    cit, avis = citable(p, meta)
    return {"avaluacio": p, "meta": meta, "citables": cit, "avis": avis,
            "porta_a": porta_a(), "metode": metode()}