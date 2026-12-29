"""Les respostes de la consola web: un formulari (o un prompt) → els quatre codis, i els dissenys.

**Què és i què no és.** És una capa PRIMA sobre el que ja fa `gen.py`: la pàgina
omple un `SimRequest`, el servidor el passa per `parse` → `validate` → `render` de
cada backend i en retorna el deck o el rebuig, i `lint_files` per a cada deck. No
executa cap simulació, no escriu cap fitxer i no carrega receptes generades.

El full de disseny de Neudet (`design_*`, `results`) és el mateix patró:
llegeixen els dissenys de neudet (`design_catalog`), els verifiquen i els visualitzen
(`design`, `design_view`), exporten el paquet (`design_export`) i llegeixen els resultats
per tub (`results_tub`). Cap d'aquestes funcions no escriu res fora d'un directori temporal.

**La regla que la manté prima.** Aquest mòdul IMPORTA, no implementa: les opcions
són les tuples de `core.py`, els materials `materials.available()`, els detectors
`detector_config.available()`, les receptes `factory.capabilities()`; el resultat
surt de `factory.retarget()` / `validate()` / `render()`, com a `gen.py`. Si algun
dia cal escriure aquí una línia de física o de format, aquella lògica va a `mcgen/` amb el seu test.
"""
from __future__ import annotations

import json
import tempfile
import warnings
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from simphy import mcgen as _mcgen
from simphy.mcgen import core, factory
from simphy.mcgen import detector_config as D
from simphy.mcgen import materials as M
from simphy.mcgen.backends.base import RenderError
from simphy.mcgen.core import SpecError
from simphy.mcgen.schema import parse
from simphy.mcgen import design as DES
from simphy.mcgen import design_catalog as CAT
from simphy.mcgen import design_export as EXP
from simphy.mcgen import design_view as VIEW
from simphy.mcgen import results_tub as RES
from . import campanya_form as CF
from . import campanya_check as CC
from . import campanya_geometria as GEO
from . import algorisme_vista as AV
from . import campanya_vista as CV
from . import simulacre as SM
from . import campanya_llindar as LL
from . import campanya_desa as CD
from . import inventari as INV
from . import motors as MOT
from . import tasques as TSQ

EXAMPLES = Path(_mcgen.__file__).resolve().parent / "examples"   # els exemples són del paquet simphy


# ── el que la pàgina necessita saber ─────────────────────────────────────────

def meta() -> Dict[str, Any]:
    """Vocabularis i catàlegs, llegits d'on ja són. Res escrit a mà aquí."""
    caps = factory.capabilities()
    return {
        "vocab": {
            "backends": list(core.BACKENDS),
            "particles": list(core.PARTICLES),
            "geometry_kinds": list(core.GEOMETRY_KINDS),
            "axes": list(core.AXES),
            "source_kinds": list(core.SOURCE_KINDS),
            "scoring_kinds": list(core.SCORING_KINDS),
            "tally_quantities": list(core.TALLY_QUANTITIES),
            # Els rols NO tenen tupla a `core.py`: el vocabulari que els backends
            # consumeixen és el de `detector_config.ROLE_OF`. Es fa servir com a
            # suggeriment (datalist), no com a llista tancada.
            "roles": sorted(set(D.ROLE_OF.values())),
            "tube_models": list(D.TUBE_MODELS),
        },
        "materials": M.available(),
        "configs": D.available(),
        "recipes": {b: {name: (r.get("description") or "")
                        for name, r in (c.get("recipes") or {}).items()}
                    for b, c in caps.items()},
        "examples": {p.stem: json.loads(p.read_text())
                     for p in sorted(EXAMPLES.glob("*.json"))},
    }


# ── generar: la mateixa seqüència que `gen.py --spec … --backend …` ──────────

def render_one(raw: Dict[str, Any], backend: str) -> Dict[str, Any]:
    """Un spec, un codi. Retorna el deck o el motiu del rebuig, mai una excepció.

    Estats: `ok` (deck escrit), `rejected` (el codi no pot fer aquest cas i ho
    diu), `invalid` (l'spec mateix és incorrecte), `error` (excepció no prevista:
    és un forat de simphy, no de l'spec, i es mostra com a tal).
    """
    out: Dict[str, Any] = {"backend": backend, "status": "", "recipe": None,
                           "note": "", "files": {}, "messages": [], "lint": [],
                           "here": None, "verdict": None}
    # La resposta d'aquest codi a la petició: fet / entorn / cal / límit / spec,
    # i què fer. És el que la pàgina ensenya primer (`agent/assess.py`).
    try:
        from simphy.mcgen.agent.assess import assess
        out["verdict"] = assess(raw, backend).as_dict()
    except Exception as exc:                                  # noqa: BLE001
        out["verdict"] = {"category": "spec", "what": f"{type(exc).__name__}: {exc}",
                          "action": "", "detail": ""}
    try:
        req = parse(json.dumps(raw))
    except SpecError as exc:
        out.update(status="invalid", messages=[str(exc)])
        return out

    try:
        out["note"] = factory.retarget(req, backend)
    except SpecError as exc:
        out.update(status="rejected", recipe=req.legacy_recipe, messages=[str(exc)])
        return out
    out["recipe"] = req.legacy_recipe

    errors = factory.validate(req)
    if errors:
        out.update(status="rejected", messages=list(errors))
        return out
    try:
        files = factory.render(req)
    # RenderError i els ValueError del paquet (SpecError, OpenmcError,
    # ConfigError) són rebuigs amb motiu escrit. KeyError ve de noms lògics
    # (`tallies[].where`) que la geometria no té, i també porta el seu motiu.
    except (RenderError, ValueError) as exc:
        out.update(status="rejected", messages=[str(exc)])
        return out
    except KeyError as exc:
        out.update(status="rejected", messages=[str(exc.args[0] if exc.args else exc)])
        return out
    except Exception as exc:                                  # noqa: BLE001
        out.update(status="error", messages=[f"{type(exc).__name__}: {exc}"])
        return out

    out.update(status="ok", files=files)
    # Tenir deck no vol dir poder-lo córrer: `readiness` munta el pla de
    # `gen.py --run` sense executar-lo i diu què falta en aquesta màquina.
    try:
        from simphy.mcgen import readiness
        out["here"] = readiness.check(req).as_dict()
    except Exception as exc:                                  # noqa: BLE001
        out["here"] = {"status": "blocked", "label": "no s'ha pogut comprovar",
                       "reasons": [f"{type(exc).__name__}: {exc}"], "steps": []}
    try:
        from simphy.mcgen.lint import lint_files
        out["lint"] = [{"level": f.level, "code": f.code, "message": f.message,
                        "line_no": f.line_no, "hint": f.hint}
                       for f in lint_files(files, backend)]
    except Exception as exc:                                  # noqa: BLE001
        out["lint"] = [{"level": "error", "code": "LINT-CRASH",
                        "message": f"{type(exc).__name__}: {exc}",
                        "line_no": None, "hint": ""}]
    return out


def render_all(raw: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [render_one(raw, b) for b in core.BACKENDS]


# ── el prompt: el mateix `generate()` que `gen.py --ask` ─────────────────────

def llm_status(timeout: float = 2.0) -> Dict[str, Any]:
    from simphy.mcgen.agent.llm import LLMError, LocalLLM
    from simphy.mcgen.schema import HAVE_PYDANTIC
    llm = LocalLLM(timeout=timeout)
    try:
        info = llm.ping()
    except LLMError as exc:
        return {"ok": False, "base_url": llm.base_url, "reason": str(exc)}
    return {"ok": True, "base_url": info["base_url"], "models": info["models"],
            "model": info["configurat"], "guided": HAVE_PYDANTIC}


def ask(prompt: str, backend: Optional[str] = None) -> Dict[str, Any]:
    from simphy.mcgen.agent.llm import LLMError, LocalLLM
    from simphy.mcgen.agent.run import generate
    llm = LocalLLM()
    try:
        res = generate(prompt, llm=llm, max_attempts=3,
                       backend_hint=backend or None, render=False)
    except LLMError as exc:
        return {"ok": False, "reason": str(exc), "attempts": 0, "errors": []}
    body: Dict[str, Any] = {"ok": res.ok, "attempts": len(res.attempts),
                            "errors": list(res.errors), "mode": llm.last_mode,
                            "grammar": bool(llm.had_grammar)}
    if res.ok and res.request is not None:
        body["spec"] = json.loads(res.request.to_json())
    elif res.attempts:
        body["raw"] = res.attempts[-1].raw
    return body


# ── disseny (F1) i resultats (F2): la UI IMPORTA de mcgen, no hi calcula res ─────────────
#
# Cada cos porta `design` (el JSON de disseny) i, si ve d'un disseny de neudet, `editat`
# (false = sense tocar: el `.dat`/`.json` originals es donen tal com són), `id` (un
# `design_catalog.defaults()`) o `dat_text`/`json_text` (un parell pujat).

def _cos_original(body: Dict[str, Any], workdir: Path):
    """(dat, json) de l'original si el disseny ve de neudet i no s'ha editat; si no, None."""
    if body.get("editat") is not False:
        return None
    return CAT.original_files(workdir, id_=body.get("id"), dat_text=body.get("dat_text"),
                              json_text=body.get("json_text"))


def design_meta() -> Dict[str, Any]:
    """Els dissenys per defecte, les campanyes i el catàleg de tubs, de neudet i de simphy."""
    out: Dict[str, Any] = {"dissenys": [], "campanyes": [], "tipus_tub": [], "error": None}
    try:
        out["neudet"] = str(DES.neudet_root())
        out["dissenys"] = CAT.defaults()
        out["campanyes"] = CAT.campanyes()
    except DES.DesignError as exc:
        out["error"] = str(exc)
    out["tipus_tub"] = [{"nom": e.get("nom"), "alies": e.get("alies")} for e in D.read_catalog()]
    try:
        out["llm"] = llm_status()
    except Exception as exc:                                  # noqa: BLE001
        out["llm"] = {"ok": False, "reason": f"{type(exc).__name__}: {exc}"}
    return out


def inventari_tubs() -> Dict[str, Any]:
    """L'inventari de tubs d'He-3 de neudet (INVENTARI-UI): llegit, no copiat — vegeu `inventari.py`."""
    return INV.inventari()


def tasques() -> Dict[str, Any]:
    """Els TAULER dels quatre repos i el backlog de neudet (només lectura): vegeu `tasques.py`."""
    return TSQ.tasques()


def motors() -> Dict[str, Any]:
    """`limits_motors.md` i `discrepancies.yaml` de neudet (només lectura): vegeu `motors.py`."""
    return MOT.motors()


def design_load(body: Dict[str, Any]) -> Dict[str, Any]:
    """Un disseny per defecte (`id`) o un parell pujat (`dat_text`, `json_text`), sense editar."""
    if body.get("id"):
        d, e, notes = CAT.carrega(str(body["id"]))
        origen = {"id": e["id"], "nom": e["nom"], "origen": e["origen"], "hash": e["hash"]}
    elif body.get("dat_text"):
        d, notes = CAT.carrega_text(str(body["dat_text"]), body.get("json_text"))
        origen = {"id": None, "nom": d.nom, "origen": "pujat", "hash": None}
    else:
        raise ValueError("cal un `id` de disseny per defecte o un `dat_text`")
    return {"design": d.to_dict(), "editat": False, "origen": origen, "notes": notes}


def design_check(body: Dict[str, Any]) -> Dict[str, Any]:
    """Les violacions del disseny (les de neudet, amb les restriccions de la campanya), i el
    nom i el hash que tindria. Si no hi ha restriccions, ho diu: no es mostra com a vàlid."""
    d = DES.load(body["design"])
    orig = body.get("editat") is False
    with warnings.catch_warnings():
        # un disseny de neudet sense editar té el nom de neudet al .json; el regenerat el
        # reanomena (r4_t0 → 1x4). Aquí es mostra el de l'original, no cal el avís.
        warnings.simplefilter("ignore", UserWarning)
        if orig and (body.get("id") or body.get("dat_text")):
            nom, hash_ = CAT.identitat(body.get("id"), body.get("json_text"))
        else:
            c = DES.to_candidat(d)
            nom, hash_ = c.nom, c.hash()
        try:
            viol, motiu, verificat = DES.violations(d), "", True
        except DES.DesignError as exc:
            viol, motiu, verificat = [], str(exc), False
    return {"verificat": verificat, "violations": viol, "motiu": motiu,
            "nom": nom, "hash": hash_, "editat": not orig}


def design_view(body: Dict[str, Any]) -> Dict[str, Any]:
    """El visor (XY i XZ, taula, notes) com a dades. L'original de neudet es llegeix tal com és."""
    d = DES.load(body["design"])
    with tempfile.TemporaryDirectory() as tmp, warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        return EXP.preview(d, original=_cos_original(body, Path(tmp) / "original"))


def design_export(body: Dict[str, Any]):
    """El paquet zip d'un disseny: visor, config, decks i README. Retorna (bytes, nom)."""
    d = DES.load(body["design"])
    energia = body.get("energia_mev")
    campanya = body.get("campanya") or None
    with tempfile.TemporaryDirectory() as tmp, warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        orig = _cos_original(body, Path(tmp) / "original")
        return EXP.bundle(d, Path(tmp), energia_mev=None if energia in (None, "") else energia,
                          campanya=campanya, original=orig)


def design_ask(body: Dict[str, Any]) -> Dict[str, Any]:
    """Un disseny a partir de text, amb el model local (`design_prompt.generate`, verificat)."""
    from simphy.mcgen.agent import design_prompt as P
    from simphy.mcgen.agent.llm import LLMError, LocalLLM
    text = str(body.get("prompt") or "").strip()
    if not text:
        raise ValueError("el prompt és buit")
    try:
        res = P.generate(text, LocalLLM(), campanya=body.get("campanya") or None, max_attempts=3)
    except LLMError as exc:
        return {"ok": False, "reason": str(exc), "attempts": 0, "errors": []}
    out: Dict[str, Any] = {"ok": res.ok, "attempts": len(res.attempts), "errors": list(res.errors)}
    if res.ok and res.design is not None:
        out["design"] = res.design.to_dict()
    return out


def results(hash_: str, stage: Optional[str] = None, energia: Optional[str] = None,
            campanya: Optional[str] = None) -> Dict[str, Any]:
    """Les etapes de neudet amb aquest hash i el seu resultat per tub (totes les energies).

    Amb `energia` (MeV), a més, el visor XY de l'etapa (`stage`, o la primera amb dades) pintat
    per ε a aquella energia, i la `comparativa` per tub entre els motors de l'etapa triada
    (`results_tub.comparativa`): una columna per motor, no per etapa.
    Un hash sense cap etapa dona `entries: []`: no és un error.

    Amb `campanya` (UI-MULTIMOTOR S9), primer els resultats de cada motor de la campanya amb les
    rutes del manifest (`etapes[].motors[]`): `for_design` només coneix l'`etapes/<E>/resultats_tub.json`
    d'un sol motor i en una etapa multi-motor no en troba cap. De la mateixa etapa, mana el manifest:
    l'entrada top-level de `for_design` no es repeteix.
    """
    entries = RES.for_design(hash_)
    al_manifest: set = set()
    if campanya:
        extra = CV.resultats_per_motor(campanya, hash_)
        al_manifest = {x["path"] for x in extra}
        vistes = {(x["campanya"], x["etapa"]) for x in extra}
        entries = extra + [x for x in entries if (x["campanya"], x["etapa"]) not in vistes]
    for x in entries:
        # CAND-POS: els altres candidats de l'etapa (o del motor), per al gràfic ε(E) i el Pareto de la pàgina d'un candidat
        x["germans"] = CV.germans_de_etapa(x["path"], x["energies_MeV"]) if x["status"] == RES.OK and x.get("energies_MeV") else None
        # d'on ve cada entrada: del manifest de la campanya que mirem, o de `for_design`. La pàgina fa servir
        # el mateix camp per aplicar-hi la mateixa regla d'abast que aquí a sota.
        x["al_manifest"] = x["path"] in al_manifest
        # LLINDAR: el llindar d'edep de cada ε (neudet llindar_edep.md), tal com el declara el resultats_tub.json del motor
        x["llindar"] = LL.de_entrada(x["path"], hash_) if x["status"] == RES.OK else None
    out: Dict[str, Any] = {"hash": hash_, "entries": entries, "vista": None, "comparativa": None}
    if energia not in (None, ""):
        e = next((x for x in entries if x["status"] == RES.OK
                  and (stage is None or x["path"] == stage)), None)

        def de_l_etapa_triada(x: Dict[str, Any]) -> bool:
            # la taula per tub és entre motors d'UNA etapa: la triada (per defecte la primera amb dades). Les
            # altres etapes que tenen aquest hash (intents apartats, proves) no hi comparen. Les de simphy
            # porten `etapa: "simphy"` —no són una etapa de la campanya, són un motor més— i es queden.
            if x.get("font") == "simphy":
                return True
            if e is None:
                return False
            # amb campanya, «de la seva etapa» és per on és l'artefacte (el manifest), no per la clau
            # `campanya` que porta a dins: l'`openmc_gpu` d'mb10b_cd ve de la campanya antiga i diu
            # `mb10b_cd_openmc` (divergència escrita amb test) i segueix sent un motor d'aquesta `S1`.
            if x["al_manifest"]:
                return x["etapa"] == e["etapa"]
            return (x["campanya"], x["etapa"]) == (e["campanya"], e["etapa"])

        comparats = [x for x in entries if de_l_etapa_triada(x)]
        # lectura i quocient, sense física
        out["comparativa"] = RES.comparativa(comparats, float(energia))
        dat = CAT.per_hash(hash_)
        if e is not None and dat is not None:
            k = RES.index_of_energy(e["energies_MeV"], float(energia))
            out["vista"] = VIEW.preview(dat, valors_tubs=e["tubs"], camp="eps", k=k, unitat="ε")
            out["vista"]["stage"] = e["path"]
    return out


# ── HTTP ─────────────────────────────────────────────────────────────────────


# ── Definició de campanya (C1, C2): el formulari i la comprovació de neudet ──

def campanya_schema() -> Dict[str, Any]:
    """Els tipus de generador, els camps i els tubs (de neudet) per al formulari."""
    return CF.schema()


def campanya_defaults() -> Dict[str, Any]:
    """El `campanya.yaml` de c04_draft, tal com és a neudet. Una campanya nova des d'aquí és de disseny, i si neudet
    distingeix les menes ho declara."""
    d = CF.defaults()
    if CC.amb_menes():
        d["mena"] = {"id": "disseny", "versio": 1}
    return d


def campanya_escenari(nom: str) -> Dict[str, Any]:
    """Un escenari que **simphy** ja té com a dada (`data/mcgen/escenarios/*.json`) per omplir la taula de cossos.
    Només lectura: la llista i els errors que donaria ja són a `/api/campanya/schema` (`escenaris`)."""
    return CF.escenari_cossos(nom)


def campanya_yaml(body: Dict[str, Any]) -> Dict[str, Any]:
    """El yaml del formulari, en viu i per a «Descarrega»: no escriu res. Desar és `campanya_desa` (a neudet)."""
    if body.get("desa"):
        raise ValueError("desar una proposta és POST /api/campanya/desa (es desa a neudet, amb la certificació)")
    text, retirats = CF.to_yaml_i_avisos(body.get("form"))
    return {"yaml": text, "pendents_retirats": retirats}


def campanya_desa(body: Dict[str, Any]) -> Dict[str, Any]:
    """«Desa la proposta»: `campanya.yaml` (estat: proposta) i `comprova.json` a `disseny/campanyes/<id>/` de neudet.
    Vegeu `campanya_desa.desa_proposta`: només aquests dos fitxers, i mai una campanya que no sigui proposta."""
    if "id_obert" in body:                                   # DESA-NOVA: l'id d'on ve el formulari (null = proposta nova)
        return CD.desa_proposta(body.get("form"), obert=body.get("id_obert"))
    return CD.desa_proposta(body.get("form"))


def campanya_desa_nova(body: Dict[str, Any]) -> Dict[str, Any]:
    """«Desa com a campanya nova» (FORM-COPIA-UI): `form`, `id` (nou, editable) i `de` (l'obert). Escriu només
    `disseny/campanyes/<id>/`, amb `deriva_de: <de>` al yaml; l'original no es toca mai, i si l'id ja existeix no
    escriu res. Vegeu `campanya_desa.desa_com_a_nova`."""
    return CD.desa_com_a_nova(body.get("form"), body.get("id"), body.get("de"))


def campanya_confirma(body: Dict[str, Any]) -> Dict[str, Any]:
    """«Confirmar i congelar» una campanya `interpretada` (neudet escriu la confirmació; vegeu `campanya_desa.confirma_campanya`)."""
    return CD.confirma_campanya(body.get("id"), body.get("per"))


def campanya_tanteig(body: Dict[str, Any]) -> Dict[str, Any]:
    """«Tanteja»: el formulari d'una campanya (`de`) amb un id derivat lliure; o, amb `hash`, el candidat d'aquella
    campanya com a etapa `llista` (`etapa` opcional). No escriu res."""
    de = str(body.get("de") or "")
    if not de:
        raise ValueError("cal `de`: l'id de la campanya a tantejar")
    if body.get("hash"):
        return CD.tanteig_de_candidat(de, str(body["hash"]), body.get("etapa") or None)
    if body.get("partida"):
        return CD.partida_de_campanya(de)
    return CD.tanteig_de_campanya(de)


def campanya_comprova(body: Dict[str, Any]) -> Dict[str, Any]:
    """La comprovació de neudet del yaml (`yaml_text`, i `etapa` opcional). Vegeu `campanya_check`."""
    return CC.comprova(str(body.get("yaml_text") or ""), body.get("etapa") or None)


def campanya_compta(body: Dict[str, Any]) -> Dict[str, Any]:
    """Quants candidats genera la regla d'una etapa del formulari (`form`, `etapa`), abans de les
    restriccions. La forma la valida `to_yaml` (400 amb el motiu); el recompte i els errors són de neudet."""
    text = CF.to_yaml(body.get("form"))
    return CC.compta(text, body.get("etapa") or None)


def campanya_escenari(body: Dict[str, Any]) -> Dict[str, Any]:
    """DOMINI-PECES UI: l'escenari expandit (`Campanya.escenari_expandit` de neudet) del candidat triat, amb la geometria per dibuixar."""
    return CC.escenari(CF.to_yaml(body.get("form")), body.get("etapa") or None, body.get("candidat"), body.get("tongada") or None,
                       body.get("valors"), body.get("patrons"))


def campanya_yaml_bloc(body: Dict[str, Any]) -> Dict[str, Any]:
    """DOMINI-PECES UI: l'edició directa del yaml d'un bloc (`domini.peces`). Només serialitza: `objecte` → `text`, o `text` → `objecte`
    (un yaml que no és un diccionari, o que no es pot llegir, arriba en paraules). Cap validació: la fa neudet quan el formulari es comprova."""
    import yaml as _y
    if "text" in body:
        try:
            o = _y.safe_load(body["text"]) if str(body["text"]).strip() else {}
        except _y.YAMLError as exc:
            raise ValueError(f"yaml il·legible: {exc}") from None
        if not isinstance(o, dict):
            raise ValueError("el bloc ha de ser un diccionari (claus: valor)")
        return {"objecte": o}
    o = body.get("objecte")
    if not isinstance(o, dict):
        raise ValueError("falta `objecte` (un diccionari) o `text`")
    return {"text": _y.safe_dump(o, allow_unicode=True, sort_keys=False, default_flow_style=None)}


def campanya_bases_c1(body: Dict[str, Any]) -> Dict[str, Any]:
    """MB10A-C1 (D): el detector de cada base de `domini.c1.bases` (`form`, `etapa`), de neudet, per dibuixar-lo com un candidat."""
    return CC.bases_c1(CF.to_yaml(body.get("form")), body.get("etapa") or None)


def campanya_formules(id_: str, etapa: str, hash_: str = "") -> Dict[str, Any]:
    """FORM-UI: les fórmules d'una etapa i els valors d'un candidat d'aquella tanda, de neudet (només lectura)."""
    return CV.formules_etapa(CV.dir_de(id_), etapa, hash_ or None)


def campanya_reselecciona(body: Dict[str, Any]) -> Dict[str, Any]:
    """REAVALUA-UI: els candidats d'una etapa (`id`, `etapa`) tornats a presentar amb altres `criteris` (opcionals: el que falta és el de
    la campanya). Només lectura: no simula ni escriu res; la selecció és de neudet (`campanya_reselecciona`)."""
    from . import campanya_reselecciona as RES
    return RES.reselecciona(str(body.get("id") or ""), str(body.get("etapa") or ""), body.get("criteris") or None, body.get("motor") or None)


def campanya_desa_criteri(body: Dict[str, Any]) -> Dict[str, Any]:
    """REAVALUA-UI pas 4: «Desa aquest criteri» (`id`, `etapa`, `criteri`): ho desa `desa_criteri` de neudet a `etapes/<e>/criteris.json`."""
    from . import campanya_criteris as CRI
    return CRI.desa(str(body.get("id") or ""), str(body.get("etapa") or ""), body.get("criteri"), body.get("motor") or None)


def campanya_criteris(body: Dict[str, Any]) -> Dict[str, Any]:
    """Els criteris de l'etapa (`id`, `etapa`) amb els seus guanyadors. Només lectura."""
    from . import campanya_criteris as CRI
    return CRI.llista(str(body.get("id") or ""), str(body.get("etapa") or ""), body.get("motor") or None)


def campanya_entre(q: Dict[str, Any]) -> Dict[str, Any]:
    """§17b i §23 (UI-ENTRE-FRAC): la fracció d'H₂O, la densitat i la fórmula que dona neudet per a l'`entre` triat,
    abans de desar. Només lectura: no desa res i no calcula cap número (la funció és de neudet)."""
    def _num(v):
        s = str(v if v is not None else "").strip()
        return float(s) if s else None
    return CF.entre_propietats(str(q.get("entre") or ""), _num(q.get("hr")), _num(q.get("t")))


def campanya_pla_verificacio(body: Dict[str, Any]) -> Dict[str, Any]:
    """El pla de verificació a Geant4 (`pla_verificacio` de neudet) i l'ordre que executa Albert. Només lectura: no llança res."""
    from . import campanya_criteris as CRI
    return CRI.pla(str(body.get("id") or ""), str(body.get("etapa") or ""), body.get("motor") or None)


def campanya_exemple(body: Dict[str, Any]) -> Dict[str, Any]:
    """UI-DIB2: els tubs del dibuix d'exemple (`tubs`) davant les restriccions de la campanya (`form`), amb `violacions` de neudet."""
    text = CF.to_yaml(body.get("form"))
    return CC.exemple(text, body.get("tubs") or [])


def campanya_geometria(body: Dict[str, Any]) -> Dict[str, Any]:
    """DIBUIX: els cossos de neudet (`domini.cossos` o `domini.bloc`), per dibuixar-los. No escriu res."""
    if isinstance(body, dict) and ("domini" in body or "cossos" in body):
        return GEO.geometria_cossos(body.get("domini") if "domini" in body else body)
    return GEO.geometria_10a(body.get("bloc") if isinstance(body, dict) else body)


def campanya_objectius(body: Dict[str, Any]) -> Dict[str, Any]:
    """OBJ (contracte §14): el bloc «Objectius» del formulari (`form`, `etapa`) tal com l'entén neudet: en paraules i amb
    els avisos (un sol canal a l'espectròmetre, grups que falten…). La forma la valida `to_yaml` (400 amb el motiu)."""
    text = CF.to_yaml(body.get("form"))
    return CC.objectius(text, body.get("etapa") or None)


# ── Campanyes (contracte §6, CAMP-2): la campanya com a conjunt, des de neudet ──

def campanyes(substituïdes: bool = False) -> Dict[str, Any]:
    """Les campanyes de neudet (`disseny/campanyes/*/campanya.yaml`), amb estat i si tenen manifest.
    Les declarades `substituïda_per` no hi surten si no és demanant `substituïdes` (Albert, 24-11)."""
    return {"campanyes": CV.llista(bool(substituïdes)), "menes": CC.amb_menes()}


def campanya_vista(id_: str) -> Dict[str, Any]:
    """La campanya com a dades: etapes, candidats, Pareto, certificació, judici i report (`campanya_vista.vista`).
    Sense `campanya_ui.json` és provisional, i ho diu."""
    d = CV.dir_de(id_)
    v = CV.vista(d)
    alg = AV.algorisme(d)              # v7 S2: només les campanyes amb `algorisme/index.json`
    if alg is not None:
        v["algorisme"] = alg
        AV.estat_etapes(v.get("etapes") or [], CV._yaml(d / "campanya.yaml").get("etapes") or {}, alg)
    return v


def campanya_simulacre(id_: str, candidat: str) -> Dict[str, Any]:
    """«Prova amb un espectre»: el `simulacre/<candidat>.json` de neudet (`simulacre.simulacre`)."""
    return SM.simulacre(id_, candidat)


def _blocs_algorisme() -> Dict[str, Dict[str, Any]]:
    """«campanya:demanda» → el bloc de cada demanda publicada a `algorisme/index.json`."""
    out: Dict[str, Dict[str, Any]] = {}
    root = CV.campanyes_root()
    for d in sorted(p for p in root.iterdir() if (p / AV.ALGORISME_DIR / AV.INDEX_FITXER).is_file()):
        for b in AV.algorisme(d)["demandes"]:
            out[f"{d.name}:{b['nom']}"] = dict(b, campanya=d.name)
    return out


def algorisme_demandes() -> Dict[str, Any]:
    """v7 S4: les demandes que es poden triar al comparador."""
    return {"demandes": [{"sel": k, "campanya": b["campanya"], "nom": b["nom"], "que": b["que"], "estat": b["estat"]}
                         for k, b in _blocs_algorisme().items() if b["capcalera"]]}


def algorisme_compara(sel: str) -> Dict[str, Any]:
    """v7 S4: `sel` = «campanya:demanda,campanya:demanda»."""
    blocs = _blocs_algorisme()
    triats = [x for x in str(sel).split(",") if x]
    falten = [x for x in triats if x not in blocs]
    if falten:
        raise ValueError(f"no hi ha cap demanda {', '.join(falten)} a disseny/campanyes/<id>/algorisme/index.json")
    return AV.compara([blocs[x] for x in triats])


def campanya_carrega(id_: str) -> Dict[str, Any]:
    """El `campanya.yaml` de neudet com a formulari, per obrir-lo a la pestanya Campanya. No escriu res."""
    d = CV.dir_de(id_)
    cert = CV._certificacio(d, "comprova.json" if (d / "comprova.json").is_file() else None)
    form = CF.de_fitxer(d / "campanya.yaml", marca=True)
    return {"id": id_, "form": form, "marc": CC.te_marc(form),                                # campanya del marc: no es desa des del formulari
            "mena": CC.mena(form),
            "resum_text": cert.get("resum_text"), "confirmacio": cert.get("confirmacio"),     # CONF-P: el que neudet entén que farà
            "opcions_cost": cert.get("opcions_cost"),
            "avisos_en_paraules": cert.get("avisos_en_paraules"),   # MOTORS-UI (§26): els límits que neudet va escriure a `comprova.json`, tal com són
            "certificacio": cert}      # A-PUNT i PORTES-NEUDET també a la proposta: el comprova.json tal com és


def campanya_candidat(id_: str, hash_: str, etapa: Optional[str] = None) -> Dict[str, Any]:
    """El `.dat`/`.json` d'un candidat de la campanya `id_` (generat per neudet, `Candidat.to_dat`), perquè el
    full del disseny en mostri el visor i els inputs dels quatre codis. No escriu res."""
    return CC.dat_de_candidat(CV.dir_de(id_), hash_, etapa)


def campanya_candidat_escenari(id_: str, hash_: str, etapa: Optional[str] = None) -> Dict[str, Any]:
    """RESULTATS-ESCENARI: l'escenari expandit de neudet del candidat `hash_` de la campanya `id_` (el mateix component que el formulari),
    perquè la fitxa de resultats el dibuixi sense codi propi des de `params`. No escriu res."""
    return CC.escenari_de_candidat(CV.dir_de(id_), hash_, etapa)


def campanya_espectro(id_: str, hash_: str) -> Dict[str, Any]:
    """ESPECTRO-UI (contracte §30): l'espectrometria del candidat `hash_` de la campanya `id_` (`etapes/<E>/espectro/<hash>/`, de neudet).
    Sense la clau `espectro` al manifest, `entrades` és buida i no hi ha error. Només lectura."""
    from . import campanya_espectro as ESP
    return ESP.de_candidat(CV.dir_de(id_), hash_)


def esp3() -> Dict[str, Any]:
    """ESP-3 (branca agent/ESP3 de neudet): l'exemple `esp3_v2` (PROVISIONAL), la seva provenance, la porta A i
    el text del mètode, per a les quatre vistes d'experiment. Només lectura; vegeu `esp3_ui.py`."""
    from . import esp3_ui as E3
    return E3.vista()


def esp3_demandes() -> Dict[str, Any]:
    """LABORATORI F1: les demandes YAML de l'exemple esp3 de neudet (només lectura). Vegeu `esp3_ui.demandes_llista`."""
    from . import esp3_ui as E3
    return {"demandes": E3.demandes_llista()}


def esp3_demanda(id_: str) -> Dict[str, Any]:
    """LABORATORI F1: una demanda de l'exemple (YAML de neudet, tal com és). Només lectura."""
    from . import esp3_ui as E3
    return E3.demanda(id_)


def esp3_recerca() -> Dict[str, Any]:
    """LABORATORI F2: l'estat de les investigacions ESP3-RES/F/F2 (REVISIO, portes F2, residus b1g), de neudet.
    Només lectura; els veredictes viatgen literals. Vegeu `esp3_ui.recerca`."""
    from . import esp3_ui as E3
    return E3.recerca()


def esp3_funcionals() -> Dict[str, Any]:
    """Exemple sintètic de campanya ESP-3F, només lectura."""
    from . import esp3_ui as E3
    return E3.funcionals()


def esp3_laboratori() -> Dict[str, Any]:
    """LABORATORI prova L3/L4 (18-12): l'exemple autònom i provisional 64550e de neudet (resposta tub×E i
    passos amb canvis de signe). L'esquema que el fitxer declara viatja tal com és. Vegeu `esp3_ui.laboratori`."""
    from . import esp3_ui as E3
    return E3.laboratori()


def esp3_campanyes() -> Dict[str, Any]:
    """LAB-CREF: les campanyes REALS d'ESP-3 de neudet (`disseny/campanyes/*/` amb demanda i estructura de
    detectores: `agrupacions.json` o `geometries.json`). Només lectura; la detecció és genèrica, cap
    campanya concreta hi és codificada. Vegeu `esp3_campanya.py`."""
    from . import esp3_campanya as EC
    return EC.campanyes()


def labcp() -> Dict[str, Any]:
    """Laboratori · Lab CP: el menú de documents de neudet (CP.0 a QSL.6) i, si en falten, on són. Vegeu `atles_cp.menu`."""
    from . import atles_cp
    return atles_cp.menu()


def marc() -> Dict[str, Any]:
    """Laboratori · «Mètode i marc»: els trossos dels documents de neudet, amb què és adoptat i què és proposta.
    Només lectura. Vegeu `marc.marc`."""
    from . import marc as MA
    return MA.marc()


def passos_llista() -> Dict[str, Any]:
    """Laboratori · campanya pas a pas: les campanyes de neudet amb `passos/index.json` (contracte
    `neudet_passos_v1`). Només lectura; les altres campanyes no hi surten i no canvien. Vegeu `passos_campanya.py`."""
    from . import passos_campanya as PC
    return PC.llista()


def passos(id_: str) -> Dict[str, Any]:
    """Laboratori · campanya pas a pas: l'índex i les fitxes d'una campanya, amb la procedència i els avisos.
    Només lectura; la UI no calcula res. Vegeu `passos_campanya.passos`."""
    from . import passos_campanya as PC
    return PC.passos(id_)


def perfil_llista() -> Dict[str, Any]:
    """Laboratori · perfil de capacitat: els sis detectors representatius en els seus grups (un per `motor`, sense
    rànquing), amb la regla de cada W. Només lectura de `disseny/finestres/representatius/`; vegeu `perfil_capacitat.py`."""
    from . import perfil_capacitat as PF
    return PF.llista()


def perfil(detector: str) -> Dict[str, Any]:
    """Laboratori · perfil de capacitat d'un detector: taules, jocs de talls comuns i tubs (si una campanya els porta).
    Només lectura; la UI no calcula res."""
    from . import perfil_capacitat as PF
    return PF.detector(detector)


def perfil_finestres_llista() -> Dict[str, Any]:
    """Laboratori · perfil de capacitat: els detectors dels perfils reals de neudet (`perfils/`) i la previsió d'A i I, en
    tres grups (Geant4, xarxa, previsió del mapa) sense rànquing. Només lectura; vegeu `perfil_finestres.py`."""
    from . import perfil_finestres as PFN
    return PFN.llista()


def perfil_finestres(detector: str) -> Dict[str, Any]:
    """Laboratori · perfil de capacitat: un fitxer `neudet_perfil_finestres_v1` sencer, validat, amb l'origen
    (`geant4`, `xarxa` o `previsio`). Només lectura; la UI no calcula res."""
    from . import perfil_finestres as PFN
    return PFN.detector(detector)


def perfil_comparador() -> Dict[str, Any]:
    """Laboratori · comparador C1 · A · I: geometria, lectures K3/K4/K5/K18, R a l'1, 2 i 3 %, models de correlació,
    dimensionament i judici, cada xifra amb el seu origen; el pendent de Geant4 surt com a pendent."""
    from . import perfil_finestres as PFN
    return PFN.comparador()


def esp3_galeria(id_: str) -> Dict[str, Any]:
    """LAB-D3C: el banc de geometries d'una campanya d'ESP-3 que llista geometries (`geometries.json`),
    l'inventari de les seves exportacions `R_*` i els artefactes agregats de `resultats/`. Només lectura:
    la UI no calcula la FOM ni els rànquings. Vegeu `esp3_galeria.py`."""
    from . import esp3_galeria as EG
    return EG.galeria(id_)


def esp3_matriu(id_: str, dir_: str) -> Dict[str, Any]:
    """LAB-D3C: `E`, `R` i `sig` de `resultats/<dir>/R.npz`, llegits amb `numpy` i exportats com a
    llistes. És lectura del fitxer, no càlcul: si l'npz no porta les tres claus, s'atura i ho diu."""
    from . import esp3_galeria as EG
    return EG.matriu(id_, dir_)


def esp3_campanya(id_: str) -> Dict[str, Any]:
    """LAB-CREF: tot el que el Laboratori pinta d'una campanya d'ESP-3 (demanda, agrupacions, selecció §7.1,
    l'`esp3_v2` de cada candidat i la fitxa de resposta). Només lectura; les peces que falten es llisten."""
    from . import esp3_campanya as EC
    return EC.comparacio(id_)


#: les vistes grosses del Laboratori C-FAST, que es demanen soles (una per crida, amb la selecció de la UI)
def _cfast_greus() -> Tuple[str, ...]:
    """Els noms que `/api/cfast/vista` admet: **els de `cfast.VISTES_GREUS`**, sense llista duplicada aquí.

    Una còpia d'aquesta llista s'obliga a tocar-la cada vegada que el laboratori guanya una vista, i entre
    mentides la resposta diu «no és una vista del laboratori» d'una que sí que hi és.
    """
    from . import cfast as CFA
    return tuple(nom for nom, _ in CFA.VISTES_GREUS)


def cfast(index_R: str = "") -> Dict[str, Any]:
    """LAB-CFAST: el resum del Laboratori d'espectrometria C-FAST (les vistes lleugeres enteres i les grans
    comptades). Només lectura de `NEUDET_ROOT/disseny/cfast/`; vegeu `cfast.tota`."""
    from . import cfast as CFA
    return CFA.tota(CFA.sel_de(index_R))


def cfast_vista(nom: str, index_R: str = "", forma: str = "", id_espectre: str = "",
                corbes: str = "") -> Dict[str, Any]:
    """LAB-CFAST: una vista concreta del laboratori, amb la selecció de la UI. Només lectura; els noms
    admissibles són els de `cfast.VISTES_GREUS` i cap identificador de campanya no hi és codificat."""
    from . import cfast as CFA
    from .esp3_ui import Esp3Error
    if nom not in _cfast_greus():
        raise Esp3Error(f"cfast: {nom!r} no és una vista del laboratori; en surten {list(_cfast_greus())}.")
    kwargs: Dict[str, Any] = {"index_R": CFA.sel_de(index_R)}
    # `forma` només arriba a comptatge i suma_ponderacio. A cf4a la columna `forma` de neidet és la
    # **font** (C_AmBe, S_U235_Al27, …), no la forma del detector que tria la pàgina: mandar-li-la buidaria
    # les dues taules en silenci. El filtre que les vistes de la font accepten és `index_R`.
    if nom in ("comptatge", "suma_ponderacio"):
        kwargs["forma"] = forma or None
    if nom == "l2b":
        kwargs["id_espectre"] = id_espectre or None
    if nom == "galeria":
        kwargs["corbes"] = corbes.strip().lower() in ("1", "true", "sí", "si")
    return getattr(CFA, nom)(**kwargs)


def campanya_informes(id_: str, hash_: str = "") -> Dict[str, Any]:
    """INFORMES-UI (contracte §34): els informes per etapa (`etapes[].informes`) i les conclusions (`conclusions`) de la campanya `id_`;
    amb `hash_`, només els informes que en parlen. Sense les claus al manifest, res i cap error. Només lectura."""
    from . import campanya_informes as INF
    return INF.de_campanya(CV.dir_de(id_), hash_ or None)


def campanya_dieaway(id_: str, hash_: str) -> Dict[str, Any]:
    """DIEAWAY (contracte §33, v1.37): el temps de detecció del candidat `hash_` de la campanya `id_` (clau `dieaway` dels
    `etapes/<E>/motors/<motor>_g4/resultats_tub.json`, de neudet). Sense la clau, `entrades` és buida i no hi ha error. Només lectura."""
    from . import campanya_dieaway as DIE
    return DIE.de_candidat(CV.dir_de(id_), hash_)


def campanya_fluencia(id_: str, hash_: str, motor: Optional[str] = None) -> Dict[str, Any]:
    """FLUENCIA-3D (contracte §37, v1.45): l'entrada de fluència 3D del candidat `hash_` de la campanya
    `id_`, tal com la dona el lector de simphy (`results_tub.fluencia`), amb els límits del §37g llegits
    del contracte de neudet. Sense càlcul, `dades` és fals i el motiu diu on s'ha buscat. Només lectura."""
    from . import campanya_fluencia as FLU
    return FLU.entrada(id_, hash_, motor or None)


def campanya_fluencia_fitxer(id_: str, hash_: str, motor: Optional[str] = None) -> Optional[Path]:
    """El `.npz` de fluència del candidat, o `None` si no hi ha càlcul (§37e). El navegador el llegeix
    (Albert, 9-12): simui no en talla ni en quantitza res. Només lectura."""
    from . import campanya_fluencia as FLU
    return FLU.fitxer(id_, hash_, motor or None)


def campanya_fitxer(id_: str, rel: str) -> Path:
    """El fitxer `rel` de la campanya `id_` (o un report que llista el manifest). Un id que no és cap campanya és
    un 403: no hi ha res a servir fora de `disseny/campanyes/`."""
    try:
        d = CV.dir_de(id_)
    except CV.CampanyaError as exc:
        raise CV.Prohibit(str(exc)) from exc
    return CV.fitxer(d, rel)
