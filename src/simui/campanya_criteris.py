"""REAVALUA-UI, pas 4: desar un criteri (VER-INC) i veure el pla de verificació a Geant4. La UI no calcula ni escriu res de neudet pel seu compte:

- `desa`: crida `neudet.disseny.criteris.desa_criteri` (neudet escriu `etapes/<e>/criteris.json`). Els errors (`ValueError`) van verbatim.
- `llista`: `criteris_de` + `guanyadors` de neudet, amb la marca de verificat/nou (`verificats`). Només lectura.
- `pla`: `pla_verificacio` (pura) amb els paràmetres que `verifica_g4.py --criteris` agafa (el meta de la verificació existent o 30/0 per als
  aleatoris, `verificacio.*` del campanya.yaml per a n, quants i hits, el `truth` a `data/geant4/detector/verificacio`). NO LLANÇA RES: torna
  el pla i l'ordre que executa Albert.
"""
from __future__ import annotations

import contextlib
import csv
import io
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import campanya_vista as CV
from simphy.mcgen import design as DES


def _neudet():
    try:
        DES._neudet()
    except DES.DesignError as exc:
        raise ValueError(str(exc)) from None
    from neudet.disseny.campanya import Campanya
    from neudet.disseny import criteris as CR
    return Campanya, CR


def _camp(Campanya, id_: str):
    d = CV.dir_de(id_)
    try:
        with contextlib.redirect_stdout(io.StringIO()):          # Campanya() escriu a stdout
            return Campanya(d)
    except SystemExit as exc:                                   # neudet diu els errors amb SystemExit
        raise ValueError(str(exc)) from None


def _etapa(C, etapa: str, motor: Optional[str] = None):
    """`(candidats.csv, motor, motors)`: d'un sol motor, el de l'arrel; multi-motor, el de `motors/<motor>/` (o el que digui el manifest de neudet)."""
    return CV.candidats_triats(Path(C.dir), etapa, motor)


def _llegeix(p: Path) -> List[dict]:
    with p.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _rows(p: Path) -> Dict[str, dict]:
    return {r["hash"]: r for r in _llegeix(p)}


def _metriques(criteri: Any) -> List[Tuple[str, str]]:
    """[(on, mètrica)] que el criteri fa servir a la tria (el mateix que valida `normalitza_criteri`: preferència amb `c`, i restriccions)."""
    if not isinstance(criteri, dict):
        return []
    pref = criteri.get("preferencia") or {}
    out: List[Tuple[str, str]] = []
    if pref.get("c") and isinstance(pref, dict):
        out += [(f"preferencia.{k}", pref[k]) for k in ("maxim", "sobre") if pref.get(k)]
    out += [("restriccions", r[0]) for r in (criteri.get("restriccions") or []) if isinstance(r, (list, tuple)) and r]
    return out


def _valida_columnes_motors(C, etapa: str, criteri: Any) -> None:
    """Etapa multi-motor: neudet (`desa_criteri`) mira les columnes només al `candidats.csv` de l'arrel, que no hi és, i deixaria desar un criteri
    que un motor no pot avaluar. Aquí es mira, a cada motor, el que neudet mira a l'arrel (mateix missatge; la UI no inventa cap regla)."""
    for motor, p in sorted(CV.candidats_de_etapa(Path(C.dir), etapa).items(), key=lambda kv: str(kv[0])):
        if motor is None:
            return                                          # d'un sol motor: ho valida neudet
        with p.open(newline="", encoding="utf-8") as fh:
            cols = set(next(csv.reader(fh), []))
        for on, m in _metriques(criteri):
            if m not in cols:
                raise ValueError(f"{on}: «{m}» no és a candidats.csv del motor {motor} de l'etapa {etapa} "
                                 f"({p.relative_to(Path(C.dir)).as_posix()}; un criteri només veu el que s'ha avaluat)")


def desa(id_: str, etapa: str, criteri: Any, motor: Optional[str] = None) -> Dict[str, Any]:
    """«Desa aquest criteri»: `desa_criteri` de neudet tal qual; torna el seu `{path, criteri, avis}` i la llista refeta.
    El criteri és de l'etapa (`etapes/<e>/criteris.json`), no d'un motor: a una etapa multi-motor es comprova que cada motor en tingui les mètriques."""
    Campanya, CR = _neudet()
    C = _camp(Campanya, id_)
    _etapa(C, etapa, motor)
    _valida_columnes_motors(C, etapa, criteri)
    try:
        r = CR.desa_criteri(C, etapa, criteri)
    except SystemExit as exc:
        raise ValueError(str(exc)) from None
    return {"path": r["path"], "criteri": r["criteri"], "avis": r["avis"], "criteris": llista(id_, etapa, motor)["criteris"]}


def llista(id_: str, etapa: str, motor: Optional[str] = None) -> Dict[str, Any]:
    """Els criteris de l'etapa (`criteris_de`: l'inicial de campanya.yaml i els desats), cadascun amb els seus guanyadors.
    Els criteris són de l'etapa; els guanyadors, dels candidats d'un motor (`guanyadors_files` de neudet sobre `motors/<motor>/candidats.csv`)."""
    Campanya, CR = _neudet()
    C = _camp(Campanya, id_)
    csv_path, motor, motors = _etapa(C, etapa, motor)
    llegides = _llegeix(csv_path)
    rows = {r["hash"]: r for r in llegides}
    ja = CR.verificats(C, etapa) if (Path(C.dir) / "etapes" / f"{etapa}_g4" / "candidats.csv").is_file() else None
    out = []
    for cr in CR.criteris_de(C, etapa):
        g = CR.guanyadors_files(llegides, cr, C.objectiu)         # el mateix que `guanyadors`, sobre els candidats del motor
        pref = {**(C.objectiu.restriccio or {}), **{k: v for k, v in (cr.get("preferencia") or {}).items() if v is not None}}
        gs = []
        for h, motius in g.items():
            r = rows.get(h, {})
            gs.append({"hash": h, "nom": r.get("nom", h), "motius": motius, "g4": None if ja is None else h in ja,
                       "maxim": r.get(pref.get("maxim")), "sobre": r.get(pref.get("sobre"))})
        out.append({**cr, "inicial": cr["nom"] == CR.NOM_INICIAL, "preferencia": pref, "guanyadors": gs,
                    "avis": CR.avis_objectius(cr, C.objectiu.pareto)})
    return {"id": id_, "etapa": etapa, "motor": motor, "motors": motors, "etapa_g4": f"{etapa}_g4" if ja is not None else None, "criteris": out}


def pla(id_: str, etapa: str, motor: Optional[str] = None) -> Dict[str, Any]:
    """El pla de `verifica_g4.py --etapes <etapa> --criteris` (`pla_verificacio` de neudet, pura) i l'ordre per córrer-ho. No llança ni escriu res."""
    Campanya, CR = _neudet()
    from neudet.disseny.seleccio import ekey
    from neudet.disseny import resum_peticio as RP
    C = _camp(Campanya, id_)
    csv_path, motor, motors = _etapa(C, etapa, motor)
    ver = (C.cfg.get("verificacio") or {})
    # els mateixos orígens que verifica_g4.py: n i quants del campanya.yaml (n: 100000 per defecte), hits del campanya.yaml sense defecte
    n = int(ver.get("n_per_energia") if ver.get("n_per_energia") is not None else 100_000)
    quants = ver.get("quants")
    hits = ver.get("hits")
    if hits not in ("all", "detect"):
        raise ValueError("cal verificacio.hits (all | detect) al campanya.yaml de la campanya: el mode del bolcat no té defecte "
                         f"(ara: {hits!r}); verifica_g4.py ho demana igual")
    meta = CR.meta_g4(C, etapa)
    pa = ((meta or {}).get("args") or {})
    k_al = int(pa.get("aleatoris", 30))
    llavor = int(pa.get("llavor", 0))
    avisos_ui: List[str] = []
    if meta and CR.verificats(C, etapa) and (int(pa.get("n", n)) != n or pa.get("hits") not in (None, hits)):
        avisos_ui.append(f"⛔ {etapa}_g4 ja existeix amb n={pa.get('n')} hits={pa.get('hits')}; el campanya.yaml demana n={n} hits={hits}: "
                         "verifica_g4.py --criteris ho refusa (no es barregen)")
    truth = DES.neudet_root() / "data" / "geant4" / "detector" / "verificacio"
    cell_dir = lambda h, E: truth / h / ("E" + ekey(E))
    taxa = RP.taxa_g4(sorted(RP.CAMPANYES.glob("*/etapes/*/meta.json")))
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            p = CR.pla_verificacio(C, [etapa], k_al, llavor, (), quants, n, hits, cell_dir=cell_dir, taxa=taxa)
    except SystemExit as exc:
        raise ValueError(str(exc)) from None
    rows = _rows(csv_path)
    nom = lambda h: (p["sel"].get(h) or {}).get("nom") or rows.get(h, {}).get("nom") or h
    c = p["cost"]
    formules = None
    if c:
        nE = len(C.energies)
        formules = {"cel_les": f"cel·les = candidats × energies = {c['candidats']} × {nE}",
                    "disc_gb": (f"disc = cel·les × n × bytes/event ({c['bytes_event']}, {c['taula_disc']}) × {RP.MARGE_DISC} / 1e9 "
                                f"(n = {n}, hits = {hits})"),
                    "cpu_h": (f"CPU = cel·les × n / 1e6 × {taxa['core_h_per_cel_1e6']} core·h per cel·la de 1e6 (taxa de {c.get('taxa_de')})"
                              if taxa else "no hi ha cap verificació anterior amb temps (`t_truth_s`) per estimar la CPU: neudet no la dona"),
                    "durada_h": (f"durada = CPU / {taxa['jobs']} places" if taxa else "idem: sense taxa"),
                    "font": "neudet.disseny.resum_peticio.cost_g4"}
    gan = {k: [{"hash": h, "nom": nom(h), "motius": m, "nou": h in p["nous"]} for h, m in g.items()] for k, g in p["per_criteri"].items()}
    cmd = (f"cd ~/projects/neudet && python3 scripts/disseny/verifica_g4.py --etapes {etapa} "
           f"--campanya disseny/campanyes/{id_} --criteris")
    return {"id": id_, "etapa": etapa, "motor": motor, "motors": motors, "etapa_g4": f"{etapa}_g4" if CR.verificats(C, etapa) else None,
            "parametres": {"aleatoris": k_al, "llavor": llavor, "n": n, "hits": hits, "quants": quants,
                           "origen": "aleatoris i llavor: " + (f"el meta de {etapa}_g4" if meta else "per defecte de verifica_g4.py (30 i 0)")
                                     + "; n, quants i hits: verificacio.* del campanya.yaml"},
            "nous": [{"hash": h, "nom": nom(h)} for h in p["nous"]],
            "verificats_ja": [{"hash": h, "nom": nom(h)} for h in p["verificats_ja"]],
            "per_criteri": gan, "avisos": list(p["avisos"]) + avisos_ui, "cost": c, "formules_cost": formules,
            "sense_truth": [{"hash": h, "nom": nom(h)} for h in p["sense_truth"]], "cel_les_a_correr": p["cel_les_a_correr"],
            "n_energies": len(C.energies),
            "ordre": cmd,
            "frase": ("Això NO es llança des de la UI: ho executa Albert. L'ordre corre el que falta a Geant4 i reescriu "
                      f"{etapa}_g4 sencer (verificats + nous). Afegint --seleccion només mostra el pla i escriu seleccio.csv, sense Geant4.")}
