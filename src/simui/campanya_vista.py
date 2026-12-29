"""campanya_vista.py — una campanya de neudet com a conjunt (contracte simphy_ui.md §6, encàrrec CAMP-2).

simphy LLEGEIX el que neudet escriu a `disseny/campanyes/<id>/`; no calcula cap rànquing ni cap
robustesa (són els del `candidats.csv`), no escriu res i no llança cap simulació.

Què fa
------
- `manifest(dir)`: el `campanya_ui.json` de la campanya si hi és (l'índex que escriu neudet), validat
  mínimament i tal qual, amb els camps que no coneix. Si no hi és, `manifest_provisional(dir)`: la
  mateixa estructura, construïda del directori seguint §6 literalment, amb `provisional: true` i el motiu.
- `vista(dir)`: la campanya com a dades per a la pàgina. Per a cada etapa, el `candidats.csv` (totes
  les columnes) i el `resultats_tub.json` (via `results_tub.load`) units pel `hash`. Els eixos de
  Pareto són `objectius.pareto` de `campanya.yaml` (llegat) o, al cicle nou, els de `objectius.normalitza` de neudet. El `pareto_rang` i la `robusta` són els del csv.
  Cada candidat de la xarxa diu en quines etapes `_g4` ha estat verificat (`g4`).
- `fitxer(dir, rel)`: el fitxer que es pot servir de la campanya: dins del seu directori, o un report
  que el manifest llista. Qualsevol altra cosa és `Prohibit` (403).

Claus del manifest
------------------
CAMP-2 (§6) fixa els noms de camp de primer nivel: `definicio`, `certificacio`, `etapes`, `export`,
`judici`, `report`, `estat`. Els camps de dins NO els fixa el text. SUPOSATS, a confirmar amb neudet
quan arribi CAMP-2:

- `definicio`: `{"yaml": "campanya.yaml", "md": "DEFINICIO.md" | null}`
- `certificacio`: `"comprova.json"` | null
- `etapes`: llista de `{nom, dir, motor, candidats, resultats_tub, meta, figures, n_candidats, n_csv,
  citable, motius, verifica}`. UI-X06: `anterior` (boolean, `true` si neudet ha apartat l'etapa:
  la prova és el camp, mai el nom de la carpeta), `aturada` (objecte de neudet amb `text`, `motiu`,
  `geant4`, `citable`…) i `intents_anteriors` (llista de noms d'etapes apartades d'aquesta).
  Sense el camp, `anterior` és `null` (= no es pot saber), mai `false` per defecte. UI-MULTIMOTOR S7:
  `etapa_pla` és el pla del yaml a qui pertany l'etapa, tal com neudet l'escriu al manifest (l'usa la UI per
  plegar els apartats sota la seva etapa; sense manifest, `null`). `candidats`, `resultats_tub`, `meta` i `figures/*` són camins relatius a
  la carpeta de la campanya. `motor` és el de `resultats_tub.json`; sense ell, el de `meta.json`
  (`args.argv` amb `--xarxa X` → `xarxa X`; `script` = `verifica_g4.py` → `geant4`). `n_candidats` són
  els del `resultats_tub.json` (els que tenen tubs); `n_csv` són totes les files del csv (les descartades
  a la cribratge hi són). `verifica` és el nom de l'etapa de xarxa que verifica una `_g4` (el mateix
  nom sense `_g4`), o null.
- `etapes_no_declarades` (contracte **v1.27**, §13c; neudet `ec36a2d`): cens de nivell superior — directoris
  d'`etapes/` amb `candidats.csv` que no són ni l'etapa declarada al yaml, ni la seva germana `_g4`, ni un
  apartat d'aquestes (les corregudes a mà: `S0_v2`, `S1_draft`…). **Mai dins `etapes`.** Porta `nom`,
  `candidats` (traduït de `candidats_csv`, §6b), `dir`, `n_candidats` (files del csv), `anterior: null` i, si
  n'hi ha, `motiu_aturada` (el text de neudet). El criteri el decideix **neudet** (`_al_flux`, que la UI carrega
  de NEUDET_ROOT, no el reimplementa); la pàgina els retola «etapa no declarada al yaml» — cap número ni
  predecessor endevinat pel nom.
- `export`: `"export"` | null
- `etapes[].pla` (text de la secció de l'etapa del `PLA.md`) i `etapes[].resposta` (camí de
  `etapes/<e>/resposta.md`) són opcionals (RESP-E de neudet); sense `resposta`, es busca `<dir>/resposta.md`.
- `judici`: text de la secció «## Judici» de `PLA.md` | null
- `report`: llista de camins **relatius al repo de neudet** (el `.md` i el `.pdf` de
  `docs/site/report/` que contenen l'id de la campanya)
- `estat`: `"draft"` | `"definitiva"` (de `campanya.yaml`: `draft: true` → draft)

Els camins de la campanya no poden ser absoluts ni tenir `..`. Un manifest que no els compleix es
rebutja amb un `CampanyaError` que diu quin camp.

Errors
------
`CampanyaError` (ValueError): entrada que no es pot llegir o validar; el missatge diu què cal arreglar.
`Prohibit` (PermissionError): un fitxer que no es pot servir; la ruta HTTP respon 403.
"""
from __future__ import annotations

import csv
import datetime as DT
import json
import math
import re
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from simphy.mcgen import results_tub as RES
from simphy.mcgen.design import DesignError, neudet_root

from . import campanya_llindar as LL

PathLike = Union[str, Path]

MANIFEST = "campanya_ui.json"
MOTIU_PROVISIONAL = "campanya_ui.json encara no hi és (CAMP-2)"
CAMPS_MANIFEST = ("definicio", "certificacio", "etapes", "export", "judici", "report", "estat")
ESTATS = ("draft", "definitiva")
#: `estat:` del campanya.yaml (flux, _flux_campanya.md): informatiu; els altres valors es mostren tal com són
ESTAT_PROPOSTA = "proposta"
#: els estats d'una campanya que encara no ha corregut res: «Desa» la pot tornar a escriure (torna a `proposta`). Qualsevol altre
#: (`en_curs`, `executada`, `jutjada`…) té resultats o corre: només se'n pot fer una còpia («Desa com a nova…»). Font única:
#: `campanya_desa._pot_sobreescriure` i la UI (camp `modificable` de la llista) en llegeixen d'aquí.
ESTATS_MODIFICABLES = (ESTAT_PROPOSTA, "interpretada", "confirmada", "aturada")
#: Tipus de fitxer que la pàgina pot demanar de la campanya, amb el seu Content-Type.
TIPUS = {
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".pdf": "application/pdf",
    ".html": "text/html; charset=utf-8",
    ".md": "text/plain; charset=utf-8",
    ".yaml": "text/plain; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
}
#: Columnes del csv que són text (la resta es llegeixen com a números, si ho són).
_TEXT = ("nom", "hash", "ronda")


class CampanyaError(ValueError):
    """Una campanya o un manifest que no es pot llegir o validar. El missatge diu què cal fer."""


class Prohibit(PermissionError):
    """Un fitxer fora de la campanya (o un tipus que no es serveix). La ruta HTTP respon 403."""


# ── on són les campanyes ────────────────────────────────────────────────────

def campanyes_root() -> Path:
    """`disseny/campanyes` del repo de neudet (mai dins de simphy)."""
    return neudet_root() / "disseny" / "campanyes"


def dir_de(id_: str) -> Path:
    """La carpeta d'una campanya de neudet pel seu id (el nom de la carpeta, sense camins)."""
    if not isinstance(id_, str) or not id_ or Path(id_).name != id_ or id_ in (".", ".."):
        raise CampanyaError(f"id de campanya no vàlid: {id_!r}")
    root = campanyes_root()
    d = root / id_
    if not (d / "campanya.yaml").is_file():
        raise CampanyaError(f"no trobo la campanya «{id_}» a {root} (cal campanya.yaml)")
    return d


#: el grup de la llista de la pestanya: les que tenen manifest, són `proposta` o són del flux nou (`fitxa: 1`,
#: de c04 endavant; mentre no tinguin manifest es veuen amb el provisional) van a la vista principal;
#: la resta (c01–c03) són a «altres campanyes», plegades.
GRUP_PRINCIPAL, GRUP_ALTRES = "principal", "altres"


def llista(substituïdes: bool = False) -> List[Dict[str, Any]]:
    """Les campanyes de neudet (carpetes amb `campanya.yaml`). Per a cada una, DUES coses que no són el mateix:
    `estat_yaml` (el camp `estat:` del campanya.yaml, tal com és: `proposta`, `jutjada`, `S3`, `tancada (…)`…;
    un valor desconegut no és un error) i `estat_manifest` (`draft` o `definitiva`, de `draft:` del yaml, el que
    diu CAMP-2). Un yaml il·legible no fa caure la llista: surt amb `motiu`.

    Les declarades `substituïda_per` (CON-API del neudet, 24-11) no hi surten per defecte —l'Albert ho va
    decidir així el 24-11—; amb `substituïdes=True` sí, amb el seu camp `substituïda`. No és un estat: el cicle
    de neudet no en té (`confirmacio.py:42`) i l'`estat` del yaml no canvia."""
    out: List[Dict[str, Any]] = []
    root = campanyes_root()
    if not root.is_dir():
        raise CampanyaError(f"no trobo {root}: neudet no té disseny/campanyes/")
    from . import campanya_check as CC
    from . import campanya_git as CG
    git = CG.estats(root)                                    # None si neudet no és un repo git: no s'afirma res
    for d in sorted(p for p in root.iterdir() if p.is_dir() and (p / "campanya.yaml").is_file()):
        motiu = None
        y: Dict[str, Any] = {}
        try:
            y = _yaml(d / "campanya.yaml")
            estat_manifest = _estat(y)
        except CampanyaError as exc:
            estat_manifest, motiu = "desconegut", str(exc)
        e_yaml = y.get("estat")
        estat_yaml = None if e_yaml is None else str(e_yaml)
        te_manifest = (d / MANIFEST).is_file()
        proposta = estat_yaml == ESTAT_PROPOSTA
        grup = GRUP_PRINCIPAL if (te_manifest or proposta or y.get("fitxa") == 1) else GRUP_ALTRES
        subst = _substituida(y)
        if subst and not substituïdes:
            continue
        mena, mena_error = None, None
        if y:                                                # un yaml il·legible no té mena: no es dedueix del no-res
            try:
                mena = CC.mena(y)
            except ValueError as exc:                        # el motiu de neudet, a la fila: la llista no cau
                mena_error = str(exc)
        creada = y.get("creada")
        out.append({"id": d.name, "estat_yaml": estat_yaml, "estat_manifest": estat_manifest,
                    "substituïda": subst, "mena": None if mena is None else mena["id"], "mena_error": mena_error,
                    # DESA-NOVA: la data de creació (text ISO o None) per ordenar «les més noves abans», i l'estat git
                    "creada": None if creada is None else str(creada),
                    "modificable": estat_yaml in ESTATS_MODIFICABLES,
                    "estat_git": None if git is None else git.get(d.name, "comitada"),
                    "manifest": te_manifest, "provisional": not te_manifest, "proposta": proposta,
                    "grup": grup, "motiu": motiu,
                    # FITXERS-UI (encàrrec 2026-11-19): el motiu pel qual surt a «altres», escrit per la pàgina
                    # (són els criteris d'aquí dalt, no un criteri nou); i quins fitxers arrel hi ha, per als enllaços.
                    "motiu_altres": None if grup == GRUP_PRINCIPAL else motiu or (
                        "no hi ha `campanya_ui.json`, l'`estat` del yaml no és `proposta` i no porta `fitxa: 1`"),
                    "fitxers": {"pla": (d / "PLA.md").is_file(), "comprova": (d / "comprova.json").is_file()}})
    # DESA-NOVA (Albert 30-11): les més noves abans — `creada` descendent, les sense data al final, i a igualtat l'id descendent
    out.sort(key=lambda c: c["id"], reverse=True)
    out.sort(key=lambda c: c["creada"] or "", reverse=True)
    return out


# ── lectors petits ──────────────────────────────────────────────────────────

def _yaml(f: Path) -> Dict[str, Any]:
    import yaml
    try:
        data = yaml.safe_load(f.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise CampanyaError(f"{f}: YAML no vàlid ({exc})") from exc
    if not isinstance(data, dict):
        raise CampanyaError(f"{f}: l'arrel ha de ser un diccionari")
    return data


def _substituida(y: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """CON-API del neudet (24-11, `91aaf7c5`): `substituïda_per`/`_data`/`_motiu` són claus additives del
    `campanya.yaml`; el cicle neudet no les mira i l'`estat` no canvia. Lectura amb `get` i res més: només
    alguna campanya les porta (1 de 17 mesurat 24-11).

    Divergència escrita (30-11): `mb10a_barres_amb/sense` són substituïdes (coordinador) però neudet no les marca
    (cap `substituïda_per`); porten `domini.bloc.reflectors/barres`, claus retirades per UNIF-XARXA que ni la UI
    ni neudet no accepten. Aquestes es tracten com a substituïdes **per la seva dada** (sense `per`: no
    s'inventa a quina), amb el motiu dit; si neudet les marca o les migra, aquest camí no hi toca res."""
    per = y.get("substituïda_per")
    if per is not None:
        return {"per": str(per), "data": y.get("substituïda_data"), "motiu": y.get("substituïda_motiu")}
    from simui.campanya_form import CLAUS_BLOC_RETIRADES
    bloc = (y.get("domini") or {}).get("bloc") if isinstance(y.get("domini"), dict) else None
    if isinstance(bloc, dict):
        ret = [k for k in CLAUS_BLOC_RETIRADES if k in bloc]
        if ret:
            return {"per": None, "data": None,
                    "motiu": f"porta claus retirades (UNIF-XARXA) a domini.bloc: {', '.join(ret)}; substituïda "
                             "(coordinador, 30-11), no es migra i neudet no la marca amb `substituïda_per`"}
    return None


def _estat(y: Dict[str, Any]) -> str:
    """`draft: true` → draft; `draft: false` → definitiva; si no hi és, no s'endevina."""
    d = y.get("draft")
    if d is True:
        return "draft"
    if d is False:
        return "definitiva"
    return "desconegut"


def _json(f: Path) -> Dict[str, Any]:
    try:
        doc = json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CampanyaError(f"{f}: JSON no vàlid ({exc})") from exc
    if not isinstance(doc, dict):
        raise CampanyaError(f"{f}: l'arrel ha de ser un objecte JSON")
    return doc


def _num(v: Any) -> Any:
    """Un valor de csv com a número si ho és (finit); si no, el text tal com és; buit → None."""
    if v is None:
        return None
    s = str(v).strip()
    if s == "":
        return None
    try:
        x = float(s)
    except ValueError:
        return s
    if not math.isfinite(x):
        return None
    if x.is_integer() and re.fullmatch(r"[+-]?\d+", s):
        return int(x)
    return x


def _csv(f: Path) -> Tuple[List[str], List[Dict[str, str]]]:
    with open(f, newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        rows = list(rd)
        return list(rd.fieldnames or []), rows


def _rel(d: Path, p: Path) -> str:
    return p.relative_to(d).as_posix()


def _dins(d: Path, rel: Any, camp: str) -> Path:
    """Un camí del manifest, relatiu a la campanya. Absolut o amb `..` és un error."""
    if not isinstance(rel, str) or not rel or Path(rel).is_absolute() or ".." in PurePosixPath(rel).parts:
        raise CampanyaError(f"{camp}: el camí {rel!r} ha de ser relatiu a la campanya, sense ..")
    return d / rel


def _iguals(a: Any, b: Any) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return float(a) == float(b)


def _motor(doc: Optional[Dict[str, Any]], meta: Optional[Dict[str, Any]]) -> Optional[str]:
    """El `motor` de `resultats_tub.json`; sense ell, el que diu `meta.json` (vegeu la docstring)."""
    if doc is not None:
        return doc.get("motor")
    if meta is None:
        return None
    argv = (meta.get("args") or {}).get("argv") or []
    if "--xarxa" in argv and argv.index("--xarxa") + 1 < len(argv):
        return f"xarxa {argv[argv.index('--xarxa') + 1]}"
    if meta.get("script") == "verifica_g4.py":
        return "geant4"
    return None


def _figures(d: Path, e: Path) -> List[str]:
    fd = e / "figures"
    if not fd.is_dir():
        return []
    return sorted(_rel(d, f) for f in fd.iterdir() if f.is_file() and f.suffix.lower() in (".png", ".svg"))


def _judici(pla: Path) -> Optional[str]:
    """El text de la secció «## Judici» de `PLA.md` (sense el títol), fins al següent «## »."""
    lines = pla.read_text(encoding="utf-8").splitlines()
    start = next((i for i, ln in enumerate(lines) if re.match(r"^##\s+Judici\b", ln)), None)
    if start is None:
        return None
    end = next((j for j in range(start + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    return "\n".join(lines[start + 1:end]).strip() or None


def _report(campanya_id: str) -> List[str]:
    """El `.md` i el `.pdf` de `docs/site/report/` (repo de neudet) que contenen l'id de la campanya."""
    try:
        root = neudet_root()
    except DesignError:
        return []
    base = root / "docs" / "site" / "report"
    if not base.is_dir():
        return []
    fs = [f for f in base.iterdir() if f.is_file() and campanya_id in f.name and f.suffix in (".md", ".pdf")]
    fs.sort(key=lambda f: (f.suffix != ".md", f.name))
    return [f.relative_to(root).as_posix() for f in fs]


# ── manifest ────────────────────────────────────────────────────────────────

_MAN_NEUDET: List[Any] = []


def _manifest_neudet():
    """El `scripts/disseny/manifest_campanya.py` de neudet (el qui escriu `campanya_ui.json`), carregat de
    NEUDET_ROOT per ruta com fan els seus propis tests (`neudet/tests/test_v127_no_decl.py:15`). De aquí surt
    el **criteri** de què va a `etapes[]` i què al cens `etapes_no_declarades` (`_al_flux`, contracte **v1.27**,
    §13c; neudet `ec36a2d`) i el que afegeix una etapa declarada sense execució (CONF-PLA): la UI **no
    reimplementa cap dels dos**. Un neudet que no hi sigui o que no hi tingui `_al_flux` peta dient on buscar-lo."""
    if not _MAN_NEUDET:
        f = neudet_root() / "scripts" / "disseny" / "manifest_campanya.py"
        if not f.is_file():
            raise CampanyaError(f"no hi ha el criteri d'etapes no declarades (contracte v1.27): neudet no té {f}")
        import importlib.util
        esp = importlib.util.spec_from_file_location("neudet_manifest_campanya", f)
        mod = importlib.util.module_from_spec(esp)
        esp.loader.exec_module(mod)             # només imports i sys.path: main() queda sota __main__
        if not hasattr(mod, "_al_flux"):
            raise CampanyaError(f"{f}: no hi ha `_al_flux` — cal un `pull` de neudet a ≥ `ec36a2d` (contracte v1.27)")
        if not hasattr(mod, "_es_execucio"):
            raise CampanyaError(f"{f}: no hi ha `_es_execucio` — cal un `pull` de neudet a ≥ `6d06c41b` "
                                "(MAN-FORAT: les campanyes multi-motor no deixen `candidats.csv` a l'arrel d'etapa)")
        _MAN_NEUDET.append(mod)
    return _MAN_NEUDET[0]


def _declarada_sense_execucio(mn, d: Path, etapes_dir: Path, nom: str, pla_text: Optional[str]) -> Dict[str, Any]:
    """CONF-PLA com el fa neudet (`manifest_campanya.py:258-269`): una etapa declarada al yaml **sense execució
    pròpia** surt a `etapes` amb `executada: false` i els camins a null. Cal des que v1.27 exclou les variants del
    flux: si no, la pàgina d'una campanya com `c04_draft` es quedaria sense dir res de l'etapa declarada. El text
    del PLA, l'`aturada` i els intents apartats són els d'ells (cridats aquí), no res calculat per la UI."""
    from neudet.disseny.revisio import seccio_pla
    return {"nom": nom, "motor": "xarxa", "etapa_pla": nom, "executada": False,
            "pla": seccio_pla(pla_text, nom) if pla_text else None, "resposta": None,
            "candidats": None, "resultats_tub": None, "meta": None, "figures": [],
            "n_candidats": 0, "n_csv": 0, "citable": False, "verifica": None,
            "anterior": False, "aturada": mn._json_aturada(etapes_dir / nom),
            "intents_anteriors": mn._apartats(etapes_dir, nom)}


def _etapa_provisional(d: Path, e: Path) -> Dict[str, Any]:
    """Una etapa de `etapes/*`, com la faria neudet (CAMP-2 §6). Amb `candidats.csv` a l'arrel, o sense —
    una coral multi-motor (MAN-FORAT, neudet `6d06c41b`) no hi deixa res: l'execució és a `motors/<motor>/`
    i `candidats` queda `None` (mai un camí inventat)."""
    motius: List[str] = []
    csvf = e / "candidats.csv"
    rt = e / "resultats_tub.json"
    mp = e / "meta.json"
    doc = None
    if rt.is_file():
        try:
            doc = RES.load(rt)
        except RES.ResultsError as exc:
            motius.append(str(exc))
    meta = None
    if mp.is_file():
        try:
            meta = _json(mp)
        except CampanyaError as exc:
            motius.append(str(exc))
    n_csv = len(_csv(csvf)[1]) if csvf.is_file() else 0
    mot = _manifest_neudet()._motors(e, d)         # l'índex de motors és d'ells (MAN-FORAT): buit en una etapa normal
    cmp_rel = None
    if not csvf.is_file() and mot:                 # coral multi-motor: com fan a ells (`manifest_campanya.py:196-199`)
        citable = all(m["citable"] for m in mot)   # sense meta d'arrel: citable si ho són tots els motors
        n = n_csv
        cmp_p = e / "comparacio_motors.json"
        if cmp_p.is_file():
            u = _json(cmp_p).get("nomes_candidats")
            n = len(u) if u else max(m["n_candidats"] for m in mot)   # la unió avaluada; si no n'hi ha comparació, el d'un motor
            cmp_rel = _rel(d, cmp_p)
    else:
        n = len(doc["candidats"]) if doc is not None else n_csv
        if not rt.is_file():
            citable, motius = False, motius + ["no hi ha resultats_tub.json"]
        elif doc is None:
            citable = False
        else:
            pr = RES.provenance(rt)
            citable, motius = pr.citable, motius + list(pr.motius)
    verifica = e.name[:-3] if e.name.endswith("_g4") and (e.parent / e.name[:-3] / "candidats.csv").is_file() else None
    return {"nom": e.name, "dir": _rel(d, e), "motor": _motor(doc, meta),
            "candidats": _rel(d, csvf) if csvf.is_file() else None,
            "resultats_tub": _rel(d, rt) if rt.is_file() else None,
            "meta": _rel(d, mp) if mp.is_file() else None,
            "figures": _figures(d, e),
            "n_candidats": n,
            "n_csv": n_csv, "citable": citable, "motius": motius, "verifica": verifica,
            "motors": mot, "comparacio_motors": cmp_rel}


def manifest_provisional(dir_: PathLike) -> Dict[str, Any]:
    """La mateixa estructura que `campanya_ui.json`, construïda del directori (CAMP-2 §6), amb `provisional`."""
    d = Path(dir_)
    y = _yaml(d / "campanya.yaml")
    etapes_dir = d / "etapes"
    declarades = y.get("etapes") or {}
    mn = _manifest_neudet()                         # el criteri (v1.27) i CONF-PLA són d'ells: no se'n copia cap regla
    etapes: List[Dict[str, Any]] = []
    no_decl: List[Dict[str, Any]] = []
    if etapes_dir.is_dir():
        for e in sorted(etapes_dir.iterdir()):
            if not (e.is_dir() and mn._es_execucio(e)):     # el criteri de què és execució també és d'ells (MAN-FORAT: una coral multi-motor no deixa csv a l'arrel)
                continue
            if mn._al_flux(e.name, declarades):
                etapes.append(_etapa_provisional(d, e))
            else:
                c = _etapa_provisional(d, e)            # les dades són les mateixes; el que canvia és on va
                c["anterior"] = None                    # v1.27: mai `false`, i cap predecessor endevinat pel nom
                no_decl.append(c)
    # CONF-PLA com a neudet: els apartats no compten com a execució (`APARTAT` i `_base` són els d'ells)
    from neudet.disseny.confirmacio import APARTAT
    pla = (d / "PLA.md").read_text(encoding="utf-8") if (d / "PLA.md").is_file() else None
    corregides = {mn._base(e["nom"], declarades) for e in etapes if not APARTAT.search(e["nom"])}
    for nom in (declarades if pla else {}):      # com a ells (`manifest_campanya.py:258`): CONF-PLA necessita PLA.md
        if nom not in corregides:
            etapes.append(_declarada_sense_execucio(mn, d, etapes_dir, nom, pla))
    return {
        "provisional": True,
        "motiu": MOTIU_PROVISIONAL,
        "definicio": {"yaml": "campanya.yaml", "md": "DEFINICIO.md" if (d / "DEFINICIO.md").is_file() else None},
        "certificacio": "comprova.json" if (d / "comprova.json").is_file() else None,
        "etapes": etapes,
        "etapes_no_declarades": no_decl,            # v1.27: mai dins `etapes`
        "export": "export" if (d / "export").is_dir() else None,
        "judici": _judici(d / "PLA.md") if (d / "PLA.md").is_file() else None,
        "report": _report(d.name),
        "estat": _estat(y),
    }


def _valida_manifest(doc: Dict[str, Any], f: Path) -> None:
    for k in CAMPS_MANIFEST:
        if k not in doc:
            raise CampanyaError(f"{f}: falta el camp «{k}» (CAMP-2 §6)")
    if not isinstance(doc["etapes"], list):
        raise CampanyaError(f"{f}: «etapes» ha de ser una llista")
    for i, e in enumerate(doc["etapes"]):
        if not isinstance(e, dict):
            raise CampanyaError(f"{f}: etapes[{i}] ha de ser un objecte")
        for k in ("nom", "candidats"):
            if k not in e:
                raise CampanyaError(f"{f}: etapes[{i}] no té «{k}»")
    if not isinstance(doc["report"], list) or not all(isinstance(r, str) for r in doc["report"]):
        raise CampanyaError(f"{f}: «report» ha de ser una llista de camins")
    for k in ("certificacio", "export", "judici"):
        if doc[k] is not None and not isinstance(doc[k], str):
            raise CampanyaError(f"{f}: «{k}» ha de ser un text o null")
    if doc["estat"] not in ESTATS:
        raise CampanyaError(f"{f}: «estat» ha de ser {' o '.join(ESTATS)}, no {doc['estat']!r}")


def manifest(dir_: PathLike) -> Dict[str, Any]:
    """El `campanya_ui.json` si hi és (el que escriu neudet, validat i tal qual); si no, el provisional."""
    d = Path(dir_)
    f = d / MANIFEST
    if not f.is_file():
        return manifest_provisional(d)
    doc = _de_6b(_json(f), f)
    _valida_manifest(doc, f)
    return doc


def candidats_de_etapa(camp: PathLike, etapa: str) -> Dict[Optional[str], Path]:
    """On són els `candidats.csv` d'una etapa: `{None: etapes/<e>/candidats.csv}` si és d'un sol motor, o `{motor: camí}` si és multi-motor
    (l'arrel no té csv). El camí del motor el diu el manifest de neudet (`etapes[].motors[].candidats_csv`); sense manifest o sense
    aquesta clau, `comparacio_motors.json` (els motors amb `aplicable != false`) i `motors/<motor>/candidats.csv`. Només els que existeixen.
    Buit = l'etapa no té candidats enlloc (qui crida ho diu amb el seu missatge). Mai s'inventa un camí."""
    camp = Path(camp)
    base = camp / "etapes" / etapa
    if (base / "candidats.csv").is_file():
        return {None: base / "candidats.csv"}
    out: Dict[Optional[str], Path] = {}
    if (camp / MANIFEST).is_file():
        for e in (manifest(camp).get("etapes") or []):
            if isinstance(e, dict) and e.get("nom") == etapa:
                for m in (e.get("motors") or []):
                    rel = m.get("candidats_csv") if isinstance(m, dict) else None
                    if m and m.get("nom") and rel and _dins(camp, rel, etapa).is_file():
                        out[m["nom"]] = _dins(camp, rel, etapa)
    cm = base / "comparacio_motors.json"
    if not out and cm.is_file():
        for m in (_json(cm).get("motors") or []):
            nom = m.get("nom") if isinstance(m, dict) else None
            if nom and m.get("aplicable") is not False and (base / "motors" / nom / "candidats.csv").is_file():
                out[nom] = base / "motors" / nom / "candidats.csv"
    return out


def candidats_triats(camp: PathLike, etapa: str, motor: Optional[str] = None) -> Tuple[Path, Optional[str], List[str]]:
    """`(candidats.csv, motor, motors)` d'una etapa per als criteris. D'un sol motor: `motor` és `None` i se n'ignora el que es doni.
    Multi-motor: cal dir el `motor` (si no, error amb la llista) i ha de ser un dels que tenen csv. Sense cap csv: error que diu on buscar."""
    camp = Path(camp)
    if not etapa or "/" in etapa or "\\" in etapa or etapa.startswith("."):
        raise ValueError(f"etapa {etapa!r}: cal el nom d'una carpeta de `etapes/`")
    c = candidats_de_etapa(camp, etapa)
    if not c:
        have = sorted(p.parent.name for p in (camp / "etapes").glob("*/candidats.csv")) if (camp / "etapes").is_dir() else []
        raise ValueError(f"l'etapa {etapa!r} no té candidats.csv a {camp.name}/etapes/{etapa}/ ni per motor (etapes/{etapa}/motors/<motor>/candidats.csv, "
                         f"o el que digui `motors[].candidats_csv` del manifest) (d'un sol motor n'hi ha: {', '.join(have) or 'cap'})")
    if None in c:
        return c[None], None, []
    motors = sorted(c)
    if motor is None:
        raise ValueError(f"l'etapa {etapa!r} és multi-motor ({', '.join(motors)}): cal dir de quin motor són els candidats")
    if motor not in c:
        raise ValueError(f"l'etapa {etapa!r} no té el motor {motor!r} amb candidats.csv (n'hi ha: {', '.join(motors)})")
    return c[motor], motor, motors


def _de_6b_entrada(e: Dict[str, Any], f: Path) -> Dict[str, Any]:
    """Una entrada `_etapa` de neudet → la de la vista. Des del decret `7585843` el cens i el flux tenen la
    **mateixa forma** (ells construeixen l'entrada del cens amb la mateixa `_etapa()`:
    `scripts/disseny/manifest_campanya.py:249,:255`), per això les dues passen per aquí."""
    e = dict(e)
    if "candidats_csv" in e:
        csv = e.pop("candidats_csv")
        e["candidats"] = csv
        if csv:
            e.setdefault("dir", str(PurePosixPath(csv).parent))
        elif e.get("comparacio_motors"):      # MAN-FORAT (neudet `6d06c41b`): coral multi-motor — l'arrel no té csv; el directori és el de la comparació
            e.setdefault("dir", str(PurePosixPath(e["comparacio_motors"]).parent))
        else:
            e.setdefault("dir", None)
    if "verificada_per" in e:
        e["verifica"] = e.pop("verificada_per")
    fig = e.get("figures")
    if isinstance(fig, str):                          # §6b: la carpeta; la vista vol els fitxers
        fd = f.parent / fig
        e["figures"] = sorted(str(PurePosixPath(fig) / p.name) for p in fd.iterdir()
                              if p.is_file() and p.suffix.lower() in (".png", ".svg", ".jpg", ".jpeg")) \
            if fd.is_dir() else []
    return e


def _de_6b(doc: Dict[str, Any], f: Path) -> Dict[str, Any]:
    """Les claus definitives del manifest (contracte §6b, neudet 711addf) → les de la vista. El fitxer de
    neudet mana; aquí només es tradueix (correspondència escrita al §6b):
    `candidats_csv` → `candidats`, `verificada_per` → `verifica`, `dir` = la carpeta de `candidats_csv`,
    `definicio.{campanya_yaml, definicio}` → `definicio.{yaml, md}`, `report.{md, pdf}` → llista, `flux` es manté.
    La traducció s'aplica igual a `etapes[]` i a `etapes_no_declarades` (v1.27 + decret `7585843`)."""
    if not isinstance(doc, dict):
        raise CampanyaError(f"{f}: l'arrel ha de ser un objecte")
    out = dict(doc)
    out.setdefault("provisional", False)
    etapes = []
    for i, e in enumerate(doc.get("etapes") or []):
        if not isinstance(e, dict):
            raise CampanyaError(f"{f}: etapes[{i}] ha de ser un objecte")
        etapes.append(_de_6b_entrada(e, f))
    out["etapes"] = etapes
    cens = []
    for i, c in enumerate(doc.get("etapes_no_declarades") or []):       # v1.27: la mateixa traducció dins del cens
        if not isinstance(c, dict):
            raise CampanyaError(f"{f}: etapes_no_declarades[{i}] ha de ser un objecte")
        cens.append(_de_6b_entrada(c, f))
    if "etapes_no_declarades" in doc:
        out["etapes_no_declarades"] = cens
    dfn = doc.get("definicio")
    if isinstance(dfn, dict) and "campanya_yaml" in dfn:
        out["definicio"] = {"yaml": dfn.get("campanya_yaml"), "md": dfn.get("definicio")}
    rep = doc.get("report")
    if isinstance(rep, dict):
        out["report"] = [r for r in (rep.get("md"), rep.get("pdf")) if r]
    return out


# ── la vista ────────────────────────────────────────────────────────────────

def _candidats(nom: str, rows: Sequence[Dict[str, str]], doc: Optional[Dict[str, Any]]):
    """Les files del csv (totes les columnes) unides amb el `resultats_tub.json` pel hash."""
    tubs = doc["candidats"] if doc is not None else {}
    avisos: List[str] = []
    out: List[Dict[str, Any]] = []
    vistos = set()
    for r in rows:
        h = (r.get("hash") or "").strip()
        c: Dict[str, Any] = {k: (v if k in _TEXT or k.startswith(("tria_", "talls_")) else _num(v)) for k, v in r.items() if k is not None}   # tria i talls: text de neudet
        c["hash"] = h
        jc = tubs.get(h)
        c["amb_tubs"] = jc is not None
        if jc is not None:
            vistos.add(h)
            c["tubs_n"] = len(jc["tubs"])
            for camp in ("pareto_rang", "robusta"):
                if not _iguals(jc[camp], c.get(camp)):
                    avisos.append(f"{nom} · {c.get('nom')}: {camp} del csv ({c.get(camp)}) i del json "
                                  f"({jc[camp]}) no coincideixen; es mostra el del csv")
        out.append(c)
    for h, jc in tubs.items():
        if h in vistos:
            continue
        avisos.append(f"{nom} · {jc['nom']}: al resultats_tub.json però no al candidats.csv")
        out.append({"nom": jc["nom"], "hash": h, "ronda": jc["ronda"], "n": jc["n"],
                    "pareto_rang": jc["pareto_rang"], "robusta": jc["robusta"],
                    "amb_tubs": True, "tubs_n": len(jc["tubs"])})
    return out, avisos


def _certificacio(d: Path, rel: Optional[str]) -> Dict[str, Any]:
    """`comprova.json` com el que `cPintaCert` espera (la forma de `campanya_check`), sense recalcular res."""
    if not rel:
        return {"disponible": False, "motiu": "no hi ha comprova.json a la campanya", "fitxer": None}
    doc = _json(_dins(d, rel, "certificacio"))
    # PORTES-NEUDET (29-11) + UNIF-XARXA v2: el que neudet afegeix al comprova.json (prova de fum, porta de coherència
    # dels motors, cota quantitativa de l'aire, avisos per motor i `avisos_*` per tema) passa tal com ve; absent ⇒ no hi és.
    portes = {k: doc[k] for k in ("fum", "coherencia_motors", "diferencies_declarades", "motors", "cota_aire", "limits_motors_taula") if k in doc}
    portes["avisos_tema"] = {k: v for k, v in doc.items() if k.startswith("avisos_") and k != "avisos_en_paraules"}
    return {**portes, "disponible": True, "motiu": "", "fitxer": rel, "atura": doc.get("atura"),
            "draft": doc.get("draft"), "elements": doc.get("elements") or [],
            "resum_text": doc.get("resum_text"), "confirmacio": doc.get("confirmacio"),   # CONF-P: text i estat de neudet, tal qual
            "avisos_en_paraules": doc.get("avisos_en_paraules"),
            "opcions_cost": doc.get("opcions_cost"),             # AFINA-N: si el cost passa del límit, neudet porta les opcions
            "camps_falten": doc.get("camps_falten"), "etapes": doc.get("etapes") or {},
            # A-PUNT (contracte v1.28 §27): el bloc tal com ve — absent ⇒ None, que la UI diu «encara sense bloc».
            "a_punt": doc.get("a_punt")}


def mtime_iso(f: Path) -> str:
    """La data de modificació com la veu la gent. Un sol formatador: `_fitxers_veure` i les capçaleres
    `X-Mtime` del servidor (que el visor també fa servir pels enllaços del llistat) l'han de coincidir."""
    return DT.datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")


def _fitxers_veure(d: Path, etapes: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """FITXERS-UI (encàrrec 2026-11-19): què es pot «veure» d'una campanya — només el que hi és, cadascun amb
    el camí absolut i la data de modificació, perquè el visor no n'hagi d'endevinar res. Els camins dels
    documents (`resposta`/`meta` de cada etapa) ja han passat pel filtre `..` del manifest; aquí es torna a
    filtrar, per si un manifest ho incompleix: un rel brut o amb `..` simplement no surt."""
    files = [("campanya.yaml", "campanya.yaml"), ("PLA.md", "PLA.md"),
             ("comprova.json", "comprova.json"), ("campanya_ui.json", MANIFEST)]
    for e in etapes:
        for rel, nom in (((e.get("resposta") or {}).get("md"), f"{e.get('nom')} · resposta.md"),
                         ((e.get("fitxers") or {}).get("meta"), f"{e.get('nom')} · meta.json")):
            if isinstance(rel, str) and rel:
                files.append((nom, rel))
    out: List[Dict[str, Any]] = []
    for nom, rel in files:
        p = PurePosixPath(rel)
        f = d / p.as_posix()
        if p.is_absolute() or ".." in p.parts or not f.is_file():
            continue
        out.append({"rel": p.as_posix(), "nom": nom, "camí": str(f), "mtime": mtime_iso(f)})
    return out


def _objectiu_de_neudet(y: Dict[str, Any]) -> Optional[Tuple[List[List[str]], List[str]]]:
    """Cicle nou (`objectius.finalitat`): els objectius i les mètriques que `objectius.normalitza` de neudet en treu
    (`objectius.objectius` → `pareto`; objectius + informatives + restriccions → `metriques`). Sense `finalitat`, `None`
    (cicle llegat: les claus `pareto` i `metriques` del yaml, tal qual). Un error de neudet es mostra tal com és."""
    ob = (y.get("objectius") or {})
    if not isinstance(ob, dict) or "finalitat" not in ob:
        return None
    try:
        from simphy.mcgen import design as DES
        DES._neudet()
        from neudet.disseny import objectius as OBJ
        cfg, _info = OBJ.normalitza(dict(ob))
    except SystemExit as exc:
        raise CampanyaError(f"campanya.yaml: {exc}") from None
    return [list(p) for p in cfg["pareto"]], [str(m) for m in cfg["metriques"]]


def _eixos(y: Dict[str, Any], columnes: Sequence[str]) -> Tuple[Optional[List[Dict[str, str]]], Optional[str]]:
    """Els dos eixos de Pareto: `objectius.pareto` (`[[metrica, max|min], …]`) al cicle llegat; al nou, el primer i l'últim
    objectiu de `objectius.objectius` (com fa neudet als gràfics: `ob.pareto[0]` i `[-1]`). Si no, el motiu que no n'hi ha."""
    nou = _objectiu_de_neudet(y)
    if nou is not None:
        objs = nou[0]
        if len(objs) < 2:
            return None, "objectius.objectius té un sol objectiu: no hi ha pla de Pareto"
        par = [objs[0], objs[-1]]
    else:
        par = (y.get("objectius") or {}).get("pareto")
    if par is None:
        return None, "campanya.yaml no té objectius.pareto"
    if nou is None and par == [] and (y.get("objectius") or {}).get("regla_de_seleccio"):
        #: L'objectiu és una regla de selecció (p. ex. `finestres_v1` de fin_caixa_01), no un pla de Pareto: llista buida AMB
        #: regla és vàlida; sense regla, `pareto: []` continua sent un error.
        return None, "l'objectiu és la regla de selecció: no hi ha pla de Pareto"
    if nou is None and isinstance(par, list) and len(par) == 1:
        #: Cicle llegat amb un sol objectiu: no és un format dolent, és una campanya sense pla de Pareto (com al nou).
        p = par[0]
        if not (isinstance(p, list) and len(p) == 2 and isinstance(p[0], str)):
            raise CampanyaError("campanya.yaml: objectius.pareto ha de ser dos parells [metrica, max|min]")
        if p[1] not in ("max", "min"):
            raise CampanyaError(f"campanya.yaml: el sentit «{p[1]}» de objectius.pareto no és max ni min")
        return None, "objectius.pareto té un sol objectiu: no hi ha pla de Pareto"
    if not (isinstance(par, list) and len(par) == 2 and all(isinstance(p, list) and len(p) == 2 for p in par)):
        raise CampanyaError("campanya.yaml: objectius.pareto ha de ser dos parells [metrica, max|min]")
    eixos = []
    for m, s in par:
        if s not in ("max", "min"):
            raise CampanyaError(f"campanya.yaml: el sentit «{s}» de objectius.pareto no és max ni min")
        if columnes and m not in columnes:
            raise CampanyaError(f"campanya.yaml: la mètrica «{m}» de objectius.pareto no és a cap candidats.csv")
        eixos.append({"metrica": m, "sentit": s})
    if not columnes:       # una proposta sense etapes executades: no hi ha candidats.csv on comprovar-les
        return eixos, "encara no hi ha cap candidats.csv: les mètriques del Pareto no es poden comprovar"
    return eixos, None


def _encaixa_g4(etapes: List[Dict[str, Any]], avisos: List[str]) -> None:
    """Per a cada candidat de la xarxa: les etapes `_g4` que l'han verificat (i el seu ε mitjà)."""
    per_nom = {e["nom"]: e for e in etapes}
    for e in etapes:
        for c in e["candidats"]:
            c["g4"] = []
    for g in etapes:
        t = g.get("verifica")
        if not t:
            continue
        tgt = per_nom.get(t)
        if tgt is None:
            avisos.append(f"{g['nom']} diu que verifica {t}, que no és a la campanya")
            continue
        idx = {c["hash"]: c for c in tgt["candidats"]}
        for cg in g["candidats"]:
            c = idx.get(cg["hash"])
            if c is None:
                avisos.append(f"{g['nom']} · {cg.get('nom')}: verificat a Geant4 però no és a {t}")
                continue
            c["g4"].append({"etapa": g["nom"], "eps_mitja": cg.get("eps_mitja"), "llindar": g.get("llindar")})


def _verificacio_g4(d: Path, etapes: List[Dict[str, Any]], avisos: List[str]) -> None:
    """VERIF-UI (encàrrec 2026-11-23): per etapa, els bessons `_g4` que la verifiquen —amb l'ε mitjà dels dos
    costats, mirats pel hash, com fa `_encaixa_g4`— i la selecció que en diu els motius
    (`<E>_verificacio/seleccio.csv`, de neudet: `nom,hash,etapes,motius,params`). Aquí no se'n calcula res:
    es llegeix el que hi és; el que no hi és (cel·les fora, biaix mitjà, pitjor cel·la per candidat) no surt
    i la pàgina diu on hauria d'estar escrit."""
    for e in etapes:
        e["verificacions"] = []
        e["seleccio"] = None
        sel = PurePosixPath("etapes") / f"{e['nom']}_verificacio" / "seleccio.csv"
        if (d / sel).is_file():
            try:
                _h, rows = _csv(d / sel)
                e["seleccio"] = {"csv": sel.as_posix(), "files": rows}
            except (OSError, ValueError, CampanyaError) as exc:
                avisos.append(f"{e['nom']}: no s'ha pogut llegir {sel}: {exc}")
    per_nom = {e["nom"]: e for e in etapes}
    per_hash = {n: {c["hash"]: c for c in e["candidats"]} for n, e in per_nom.items()}
    for g in etapes:
        t = g.get("verifica")
        if not t:
            continue                                # l'avís de «verifica una cosa que no hi és» ja el dona _encaixa_g4
        if t not in per_nom:
            continue
        cs = [{"nom": c["nom"], "hash": c["hash"], "eps_xarxa": c.get("eps_mitja"), "eps_g4": cg.get("eps_mitja")}
              for cg in g["candidats"] if (c := per_hash[t].get(cg["hash"])) is not None]
        per_nom[t]["verificacions"].append({"etapa": g["nom"], "n_candidats": len(g["candidats"]),
                                            "fitxers": g["fitxers"], "candidats": cs})


def _md(d: Path, rel: str, què: str) -> Dict[str, Any]:
    """Un `.md` que el manifest indica, amb el text tal com neudet l'escriu (UI-MULTIMOTOR S5:
    `judici_<etapa>.md`, `portes_*.md`, `resum.md` per motor). Si el manifest diu un fitxer que no
    hi és, peta dient on mirar — mai un text inventat. `base` és la carpeta del `.md`."""
    f = _dins(d, rel, què)
    if not f.is_file():
        raise CampanyaError(f"{què}: el manifest diu {rel} i no hi és")
    return {"md": rel, "base": str(PurePosixPath(rel).parent), "text": f.read_text(encoding="utf-8")}


def _resposta(d: Path, e: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """La resposta d'etapa (contracte UI §12): `resposta` del manifest, o `<dir de l'etapa>/resposta.md` si hi és.
    La UI en mostra el text tal com és (neudet l'escriu; aquí no se'n calcula res). `base` és la carpeta del
    `.md`, perquè les figures relatives (`resposta/x.png`) es resolguin. Sense fitxer, `None`."""
    rel = e.get("resposta")
    if not rel and e.get("dir"):
        cand = PurePosixPath(e["dir"]) / "resposta.md"
        rel = cand.as_posix() if (d / cand).is_file() else None
    if not rel:
        return None
    f = _dins(d, rel, e["nom"])
    if not f.is_file():
        raise CampanyaError(f"{e['nom']}: el manifest diu resposta {rel} i no hi és")
    return {"md": rel, "base": str(PurePosixPath(rel).parent), "text": f.read_text(encoding="utf-8")}


def _dates_i_judici(d: Path, e: Dict[str, Any]) -> Dict[str, Any]:
    """UI-MULTIMOTOR S7 + S5: les dates N5 i el `judici`/les `portes` de l'etapa. Són camins que escriu
    neudet; aquí només se'n serveix el text, tal com és. `durada_cerca_s` només ve quan hi ha una sola
    `meta`: en multi-motor neudet hi escriu `null` i aquí no se'n suma ni se'n calcula res."""
    out = {"data_inici": e.get("data_inici"), "data_fi": e.get("data_fi"),
           "durada_cerca_s": e.get("durada_cerca_s")}
    out["judici"] = _md(d, e["judici"], e["nom"]) if e.get("judici") else None
    out["portes"] = [_md(d, p, e["nom"]) for p in (e.get("portes") or [])]
    return out


def _etapa_vista(d: Path, e: Dict[str, Any], avisos: List[str]) -> Tuple[Dict[str, Any], List[str]]:
    if not e.get("candidats") and (e.get("motors") or                                  # MAN-FORAT (neudet `6d06c41b`): el manifest declara motors, o
                                   (e.get("dir") and (d / PurePosixPath(e["dir"])       # al provisional, ho diu el fitxer de comparació al seu directori —
                                                      / "comparacio_motors.json").is_file())):   # en cap cas no s'endevina pel nom
        # Coral multi-motor: l'arrel de l'etapa no deixa `candidats.csv`; neudet escriu l'execució a `motors/<motor>/`,
        # la unió avaluada a `n_candidats` i la comparació (amb el Geant4 per motor) a `comparacio_motors.json`.
        # La taula d'arrel queda buida i `candidats` a null —mai un camí inventat—; `_motors` fa la resta tal com és.
        return ({"nom": e["nom"], "motor": e.get("motor"), "verifica": e.get("verifica"),
                 "n_candidats": e.get("n_candidats"), "n_csv": None, "citable": bool(e.get("citable")),
                 "motius": [], "figures": list(e.get("figures") or []),
                 "fitxers": {"dir": e.get("dir"), "candidats": None,
                             "resultats_tub": e.get("resultats_tub"), "meta": e.get("meta")},
                 "columnes": [], "energies_MeV": None, "candidats": [],
                 "anterior": e.get("anterior"), "etapa_pla": e.get("etapa_pla"),   # UI-MULTIMOTOR S7: neudet diu a quin pla pertany un apartat
                 **_dates_i_judici(d, e),                                          # S7 dates + S5 judici/portes, tal com les escriu neudet
                 "aturada": e.get("aturada"),
                 "motiu_aturada": e.get("motiu_aturada"),
                 "intents_anteriors": e.get("intents_anteriors"),
                 "pla": e["pla"] if isinstance(e.get("pla"), str) and e["pla"].strip() else None,
                 "resposta": _resposta(d, e)}, [])
    if not e.get("candidats"):                    # CONF-PLA: etapa declarada al yaml que encara no ha corregut (`executada: false`)
        return ({"nom": e["nom"], "motor": e.get("motor"), "verifica": None, "n_candidats": 0, "n_csv": 0, "citable": False,
                 "motius": [], "figures": [], "fitxers": {"dir": None, "candidats": None, "resultats_tub": None, "meta": None},
                 "columnes": [], "energies_MeV": None, "candidats": [], "executada": False,
                 "anterior": e.get("anterior"), "etapa_pla": e.get("etapa_pla"),
                 **_dates_i_judici(d, e),
                 "aturada": e.get("aturada"),
                 "intents_anteriors": e.get("intents_anteriors"),
                 "pla": e["pla"] if isinstance(e.get("pla"), str) and e["pla"].strip() else None,
                 "resposta": _resposta(d, e)}, [])      # CONF-PLA: neudet diu null; si en dona una, se'n serveix el text
    csvp = _dins(d, e["candidats"], e["nom"])
    if not csvp.is_file():
        raise CampanyaError(f"{e['nom']}: el manifest diu {e['candidats']} i no hi és")
    header, rows = _csv(csvp)
    doc = None
    if e.get("resultats_tub"):
        try:
            doc = RES.load(_dins(d, e["resultats_tub"], e["nom"]))
        except RES.ResultsError as exc:
            avisos.append(f"{e['nom']}: {exc}")
    cands, avs = _candidats(e["nom"], rows, doc)
    avisos.extend(avs)
    fit = {"dir": e.get("dir"), "candidats": e["candidats"], "resultats_tub": e.get("resultats_tub"),
           "meta": e.get("meta")}
    return ({"nom": e["nom"], "motor": e.get("motor"), "verifica": e.get("verifica"),
             "n_candidats": e.get("n_candidats"), "n_csv": e.get("n_csv"), "citable": bool(e.get("citable")),
             "motius": list(e.get("motius") or []), "figures": list(e.get("figures") or []),
             "fitxers": fit, "columnes": header, "llindar": LL.de_motor(doc, e.get("motor")),     # LLINDAR: el de cada ε de la taula
             "anterior": e.get("anterior"), "etapa_pla": e.get("etapa_pla"),
             **_dates_i_judici(d, e),
             "aturada": e.get("aturada"),
             "motiu_aturada": e.get("motiu_aturada"),            # v1.27: el text de neudet per a una no declarada
             "intents_anteriors": e.get("intents_anteriors"),
             "pla": e["pla"] if isinstance(e.get("pla"), str) and e["pla"].strip() else None,
             "resposta": _resposta(d, e),
             "energies_MeV": list(doc["energies_MeV"]) if doc is not None else None,
             "candidats": cands}, header)


def _motors(d: Path, ev: Dict[str, Any], avisos: List[str], ment: Optional[Dict[str, Any]] = None) -> None:
    """MOTORS-UI (contracte §26): si neudet ha escrit `etapes/<E>/comparacio_motors.json`, es serveix tal com és
    (aquí no se'n calcula res) i s'hi afegeix la vista normal de cada `motors/<motor>/` amb `candidats.csv`.
    Sense el fitxer, l'etapa queda com la vista d'avui (encàrrec MOTORS-UI, punt 3).

    UI-MULTIMOTOR (S4/S5/S6): cada variant rep a més el que neudet declara per aquell motor al manifest
    (`motors[]`, unit pel `nom`): `per_candidat[]` (params i metrices), `resum.md`, `g4_resum` i les seves
    figures. Tal com venen: un manifest vell que no hi tingui aquelles claus dona `None` i la UI ho tolera."""
    ev["comparacio"] = None
    ev["motors"] = []
    base = ev["fitxers"].get("dir")
    rel = PurePosixPath(base) / "comparacio_motors.json" if base else None
    if rel is None or not (d / rel).is_file():
        # Sense comparació (mb10a_C03d: un sol motor `B1` a `etapes/S1/motors/B1/`, el manifest sense `dir`): les variants són les que
        # el manifest de neudet declara amb `candidats_csv` (`etapes[].motors[]`); mai un camí endevinat. Sense això, la taula no hi era.
        decl = [(x["nom"], PurePosixPath(x["candidats_csv"]).parent) for x in ((ment or {}).get("motors") or [])
                if isinstance(x, dict) and x.get("nom") and isinstance(x.get("candidats_csv"), str)]
    else:
        try:
            cm = _json(_dins(d, rel.as_posix(), ev["nom"]))
        except (ValueError, OSError, CampanyaError) as exc:
            avisos.append(f"{ev['nom']}: no s'ha pogut llegir comparacio_motors.json: {exc}")
            return
        ev["comparacio"] = cm
        decl = [(m["nom"], PurePosixPath(base) / "motors" / m["nom"]) for m in (cm.get("motors") or [])
                if isinstance(m, dict) and m.get("nom") and m.get("aplicable") is not False]   # «no aplicable»: el motiu és a la columna de la comparació
    for nom, vdir in decl:
        csv_rel = (vdir / "candidats.csv").as_posix()
        if not (d / csv_rel).is_file():
            avisos.append(f"{ev['nom']}: el motor {nom} (comparacio_motors.json o manifest de neudet) i {csv_rel} no hi és")
            continue
        e2: Dict[str, Any] = {"nom": f"{ev['nom']} · {nom}", "motor": nom, "dir": vdir.as_posix(), "candidats": csv_rel}
        for clau, arxiu in (("resultats_tub", "resultats_tub.json"), ("meta", "meta.json")):
            if (d / vdir / arxiu).is_file():
                e2[clau] = (vdir / arxiu).as_posix()
        vv, _h = _etapa_vista(d, e2, avisos)
        mm = next((x for x in ((ment or {}).get("motors") or [])
                   if isinstance(x, dict) and x.get("nom") == nom), None)
        vv["figures"] = _figures(d, d / vdir)                        # les figures reals del motor, no res inventat
        vv["resum"] = _md(d, mm["resum"], f"{ev['nom']} · {nom}") if mm and mm.get("resum") else None
        vv["per_candidat"] = mm.get("per_candidat") if mm else None
        vv["g4_resum"] = mm.get("g4_resum") if mm else None
        ev["motors"].append(vv)


def formules_metriques() -> Dict[str, str]:
    """FORM-UI (contracte §15): la fórmula de cada mètrica, tal com la dona neudet (`objectius.taula_objectius`). La UI no en escriu cap.
    Sense neudet, buit (les pàgines continuen funcionant sense les fórmules)."""
    try:
        from simphy.mcgen import design as DES
        DES._neudet()
        from neudet.disseny import objectius as OBJ
        return {n: m["formula"] for n, m in OBJ.taula_objectius()["metriques"].items() if m.get("formula")}
    except Exception:                                   # noqa: BLE001 — sense neudet no hi ha fórmules, i prou
        return {}


_FORMULES_CACHE: Dict[Any, Dict[str, Any]] = {}


def formules_etapa(dir_: PathLike, etapa: str, hash_: Optional[str] = None) -> Dict[str, Any]:
    """FORM-UI (contracte §15b): `formules_etapa` de neudet (`neudet.disseny.formules`): les fórmules generals i, d'un candidat (`hash_`, o el
    primer), els valors d'aquella tanda per energia en text («ε = C/N = 116 / 50000 = 0,00232»). És el mateix que neudet escriu al camp `formules`
    del manifest; es crida aquí perquè val també per a les etapes que encara no el porten. Només lectura; un error és un `ValueError`."""
    d = Path(dir_)
    if not etapa or "/" in etapa or "\\" in etapa or etapa.startswith("."):
        raise ValueError(f"etapa {etapa!r}: cal el nom d'una carpeta de `etapes/`")
    ed = d / "etapes" / etapa
    if not ed.is_dir():
        raise ValueError(f"{d.name} no té l'etapa {etapa!r}")
    from simphy.mcgen import design as DES
    try:
        DES._neudet()
        from neudet.disseny.formules import formules_etapa as FE
    except Exception as exc:                            # noqa: BLE001
        raise ValueError(f"neudet no pot donar les fórmules: {exc}") from None
    rt = ed / "resultats_tub.json"
    clau = (str(ed), rt.stat().st_mtime if rt.is_file() else 0)
    if clau not in _FORMULES_CACHE:
        try:
            _FORMULES_CACHE.clear()
            _FORMULES_CACHE[clau] = FE(ed, tubs=False)
        except (SystemExit, Exception) as exc:          # noqa: BLE001 — el missatge de neudet, verbatim
            raise ValueError(str(exc)) from None
    f = _FORMULES_CACHE[clau]
    if not f:
        return {"disponible": False, "motiu": "l'etapa no té resultats_tub.json o no ha corregut", "etapa": etapa}
    cands = [{"hash": h, "nom": c.get("nom"), "ronda": c.get("ronda")} for h, c in f["candidats"].items()]
    h = hash_ if hash_ in f["candidats"] else (cands[0]["hash"] if cands else None)
    return {"disponible": True, "etapa": etapa, "motor": f.get("motor"), "generals": f.get("generals") or {},
            "convergencia": f.get("convergencia"), "font_fora": f.get("font_fora"), "candidats": cands,
            "candidat": dict(hash=h, **{k: v for k, v in f["candidats"][h].items()}) if h else None}


def _diagnostic(d: Path, m: Dict[str, Any], y: Dict[str, Any]) -> Dict[str, Any]:
    """DIAG-UI (contracte §18): la campanya és de diagnòstic si ho diu el yaml (`domini.diagnostic`) o el manifest/`comprova.json`
    de neudet (`diagnostic`). El text és el de neudet quan el porta; si no, el del contracte. No recalcula res."""
    doc: Dict[str, Any] = {}
    if m.get("certificacio"):
        try:
            doc = _json(_dins(d, m["certificacio"], "certificacio"))
        except Exception:                                          # noqa: BLE001
            doc = {}
    actiu = bool((y.get("domini") or {}).get("diagnostic")) or bool(m.get("diagnostic")) or bool(doc.get("diagnostic"))
    ck = (y.get("avaluacio") or {}).get("ckpts")
    return {"actiu": actiu,
            "text": str(doc.get("diagnostic_text") or m.get("diagnostic_text") or "diagnòstic, no citable"),
            "ckpts": ck if isinstance(ck, dict) else {}}


# ── COMPOSICIO (neudet 27-11, contracte §30): etapes de composició ───────────────────────────────
COMPOSICIO_SUBDIR = "composicio"


def _composicions(d: Path, y: Dict[str, Any], etapes: List[Dict[str, Any]], avisos: List[str]) -> List[Dict[str, Any]]:
    """Les etapes declarades amb `composicio` i el que neudet n'ha escrit a `etapes/<nom>/composicio/` (`composicio.json`: la
    predicció per força bruta, **informativa**, amb el seu `avis`; `seleccio.json`: els `k` que es simulen). Es passa tal com és
    (`informatiu` i `avis` són de neudet) i no se'n calcula res. El resultat citable és el pas final amb Cd real: l'etapa
    sencera, que és a `etapes` amb `composicio_final`."""
    out: List[Dict[str, Any]] = []
    per_nom = {e["nom"]: e for e in etapes}
    for nom, decl in (y.get("etapes") or {}).items():
        cfg = decl.get("composicio") if isinstance(decl, dict) else None
        if cfg is None:
            continue
        sub = d / "etapes" / str(nom) / COMPOSICIO_SUBDIR
        pred = None
        if (sub / "composicio.json").is_file():
            try:
                doc = _json(sub / "composicio.json")
                sel = _json(sub / "seleccio.json") if (sub / "seleccio.json").is_file() else {}
                selec = {(x.get("candidat"), tuple(x.get("n_filtres") or ())) for x in (sel.get("seleccio") or [])}
                pred = {"informatiu": doc.get("informatiu"), "avis": doc.get("avis"), "avisos": doc.get("avisos") or [],
                        "estat": doc.get("estat"), "versio": doc.get("versio"), "base": doc.get("base"),
                        "filtre_cm": doc.get("filtre_cm"), "metriques": doc.get("mètriques"),
                        "combinacions_total": doc.get("combinacions_total"), "n_front": doc.get("n_front"),
                        "k": doc.get("k"), "n_seleccionats": doc.get("n_seleccionats"),
                        "posicions_seleccionades": doc.get("seleccio_posicions_front"),
                        "candidats_base": [{k: c.get(k) for k in ("hash", "nom", "n_combinacions", "anells", "sense_cd")}
                                           for c in (doc.get("candidats") or [])],
                        # la frontera, sense la ε per energia (pesa i no es mostra): la resta, tal com la dona neudet
                        "front": [{k: v for k, v in r.items() if k != "eps_E"} for r in (doc.get("front") or [])],
                        "seleccionat": [(r.get("candidat"), tuple(r.get("n_filtres") or ())) in selec for r in (doc.get("front") or [])],
                        "dir": _rel(d, sub)}
            except CampanyaError as exc:
                avisos.append(f"etapa {nom}: la predicció de composició no es llegeix: {exc}")
        fin = per_nom.get(str(nom))
        if fin is not None:
            fin["composicio_final"] = True
        out.append({"nom": str(nom), "config": cfg, "prediccio": pred,
                    "final": {"etapa": fin["nom"], "n_candidats": fin.get("n_candidats"), "citable": fin.get("citable")} if fin else None})
    return out


def vista(dir_: PathLike) -> Dict[str, Any]:
    """La campanya com a dades: etapes i candidats (csv ⋈ json pel hash), Pareto, certificació, judici, report."""
    d = Path(dir_)
    m = manifest(d)
    y = _yaml(d / "campanya.yaml")
    avisos: List[str] = []
    avisos.extend(RES.warnings({"campanya": d.name}))
    etapes: List[Dict[str, Any]] = []
    columnes: List[str] = []
    for e in m["etapes"]:
        ev, header = _etapa_vista(d, e, avisos)
        _motors(d, ev, avisos, e)                   # MOTORS-UI (§26): comparació i variants, si neudet les ha escrites; `e` porta la riquesa per motor
        etapes.append(ev)
        columnes.extend(c for c in header if c not in columnes)
        for mv in ev.get("motors") or []:           # etapa per motor: les columnes són les del candidats.csv de cada motor
            columnes.extend(c for c in (mv.get("columnes") or []) if c not in columnes)
    #: El cens de no declarades (v1.27) es tracta com una etapa —les dades són les mateixes—; el que diu la
    #: pàgina és que no són l'execució de res declarat al yaml. No entren a les columnes de Pareto.
    no_decl: List[Dict[str, Any]] = []
    for c in (m.get("etapes_no_declarades") or []):
        cv, _h = _etapa_vista(d, c, avisos)
        no_decl.append(cv)
    _encaixa_g4(etapes + no_decl, avisos)      # els bessons `_g4` s'encaixen encara que siguin al cens
    _verificacio_g4(d, etapes + no_decl, avisos)    # VERIF-UI: qui verifica cada etapa i per què (seleccio.csv de neudet)
    composicions = _composicions(d, y, etapes, avisos)
    eixos, motiu_p = _eixos(y, columnes)
    nou = _objectiu_de_neudet(y)
    metriques = nou[1] if nou is not None else \
        [x for x in ((y.get("objectius") or {}).get("metriques") or []) if isinstance(x, str)]
    return {
        "id": d.name,
        "diagnostic": _diagnostic(d, m, y),                           # DIAG-UI (§18)
        "provisional": bool(m.get("provisional")),
        "motiu": m.get("motiu"),
        "estat": m["estat"],
        "estat_yaml": None if y.get("estat") is None else str(y.get("estat")),
        "substituïda": _substituida(y),        # CON-API 24-11: a qui ha passat, amb data i motiu de neudet
        "definicio": m["definicio"],
        # Una campanya amb `demandes` no corre res ni fa mai `comprova.json`: no hi ha certificació a ensenyar (`None`, i la pàgina no en pinta res).
        "certificacio": None if y.get("demandes") and not m["certificacio"] else _certificacio(d, m["certificacio"]),
        # FITXERS-UI (encàrrec 2026-11-19): els fitxers que es poden «veure», només els que hi són.
        "fitxers_veure": _fitxers_veure(d, etapes + no_decl),
        "pareto": {"eixos": eixos, "motiu": motiu_p},
        "metriques": metriques,
        "formules_metriques": formules_metriques(),                  # FORM-UI: la fórmula de cada mètrica, de neudet
        "etapes": etapes,
        "composicions": composicions,          # COMPOSICIO (§30): predicció informativa + qui és el pas final (citable)
        #: v1.27 (§13c): el cens d'etapes no declarades (de neudet o del provisional), amb les seves dades.
        #: La pàgina els retola «etapa no declarada al yaml»; aquí no se'n calcula ni se'n reordena res.
        "etapes_no_declarades": no_decl,
        "judici": m["judici"],
        "entre": m.get("entre") if isinstance(m.get("entre"), dict) else None,    # ENTRE-UI (§17): tal com ho dona neudet (campanya_ui.json)
        "interpretacio": m.get("interpretacio") if isinstance(m.get("interpretacio"), str) else None,   # CONF-PLA: PLA.md des d'«interpretada»
        "report": list(m["report"]),
        "export": m["export"],
        "avisos": avisos,
    }


# ── fitxers que es serveixen ────────────────────────────────────────────────

def _reports(d: Path) -> List[str]:
    return [PurePosixPath(r).as_posix() for r in manifest(d)["report"]]


def fitxer(dir_: PathLike, rel: str) -> Path:
    """El fitxer de la campanya `rel` (relatiu a la carpeta), o un report que el manifest llista (relatiu
    al repo de neudet). Qualsevol altre camí, absolut, amb `..`, fora de la carpeta o d'un tipus no
    servible, és `Prohibit`. No comprova que el fitxer existeixi: això ho diu la ruta (404)."""
    if not isinstance(rel, str) or not rel or "\x00" in rel or "\\" in rel:
        raise Prohibit(f"camí no vàlid: {rel!r}")
    p = PurePosixPath(rel)
    if p.is_absolute() or ".." in p.parts:
        raise Prohibit(f"camí no permès: {rel!r}")
    if p.suffix.lower() not in TIPUS:
        raise Prohibit(f"tipus de fitxer no servible: {rel!r}")
    d = Path(dir_).resolve()
    if p.as_posix() in _reports(d):                  # primer els reports que el manifest llista
        root = neudet_root().resolve()
        rep = (root / p.as_posix()).resolve()
        if rep.is_relative_to(root / "docs" / "site" / "report"):
            return rep
        raise Prohibit(f"el report {rel!r} és fora de docs/site/report de neudet")
    f = (d / p).resolve()                            # després, un fitxer de la carpeta (sense enllaços fora)
    if f.is_relative_to(d) and f.is_file():
        return f
    raise Prohibit(f"fora de la campanya i no és un report que el manifest llisti: {rel!r}")


def tipus_de(f: Path) -> str:
    """El Content-Type d'un fitxer servible (vegeu `TIPUS`)."""
    return TIPUS.get(Path(f).suffix.lower(), "application/octet-stream")


# ── UI-MULTIMOTOR S9/S11 (encàrrec 2026-11-24): els resultats per tub de cada motor ──────────────
# `simphy.mcgen.results_tub.for_design` busca `etapes/*/resultats_tub.json` (arrel d'etapa, un motor);
# en una etapa multi-motor els fitxers són a `etapes/<E>/motors/<m>/` i no els troba: el full surt buit.
# Aquí les rutes les dona el manifest (`etapes[].motors[]`, neudet N3/N4): `resultats_tub`, el `g4` de
# cada motor (carpeta `<m>_g4`) i el `g4_comparacio.csv`. Cap xifra no es calcula: `candidats.csv` ja
# porta els totals per energia (`eps_<E>MeV`, `sig_<E>MeV`, `eps_mitja`, `planor_f`) i
# `g4_comparacio.csv` ja porta el biaix (`eps_motor/eps_g4 − 1`) i l'estat (`concloent`, `dins_tol`)
# de cada cel·la. Les entrades tenen la mateixa forma que les de `for_design` (el full les pinta
# igual), amb quatre extre: `retol` («S1 · B1», «S1 · Geant4 (B1)»), `motor_clau`, `eps_totals` i
# `g4_comparacio`.


def _fila_candidat(csvp: Path, hash_: str) -> Optional[Dict[str, str]]:
    """La fila de `candidats.csv` amb aquell hash (com `RES.metrics`, però la necessitem crua pels
    totals per energia, que `metrics` ja retorna numéricos igualment)."""
    if not csvp.is_file():
        return None
    with open(csvp, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("hash") == hash_:
                return row
    return None


def _num(v: Any) -> Optional[float]:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _totals_per_energia(row: Optional[Dict[str, str]], energies: List[float]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """`eps_totals`: [{E, eps, sig}] llegides de la fila del candidat a `candidats.csv`. El nom del
    camp és el que escriu neudet amb `%g`: `eps_0.0001MeV`, `eps_1MeV`, `eps_1.5MeV`. El que no hi és
    no s'inventa: surt a `avisos` amb la columna que falta."""
    if not row:
        return [], []
    out: List[Dict[str, Any]] = []
    que_falten: List[str] = []
    for E in energies:
        col = f"eps_{E:g}MeV"
        if col not in row:
            que_falten.append(col)
            continue
        out.append({"E": E, "eps": _num(row.get(col)), "sig": _num(row.get(f"sig_{E:g}MeV"))})
    return out, que_falten


_PER_ENERGIA = re.compile(r"^(eps|sig|eps0|eps1|sig0|sig1)_[0-9.eE+-]+MeV$")
_NO_METRICA = {"nom", "hash", "ronda", "n", "params", "pareto_rang", "robusta"}


def germans_de_etapa(etapa_dir: Union[str, Path], energies: Sequence[float]) -> Optional[Dict[str, Any]]:
    """CAND-POS: tots els candidats del `candidats.csv` de l'etapa (o del motor) amb la seva ε(E), tal com són al csv, per
    dibuixar a la pàgina d'un candidat els altres en gris. Només lectura: res no es recalcula ni es reordena (`pareto_rang` i
    `robusta` són els de neudet). `eps`/`sig` van en l'ordre de `energies_MeV` del `resultats_tub.json` (None si la
    columna o el valor hi falten, i el que falta surt a `avisos`); `metr` porta les columnes numèriques que no són per
    energia (`eps_av_5`, `F_5`…), per si l'eix del Pareto és una d'elles. Sense csv: None."""
    csvp = Path(etapa_dir) / "candidats.csv"
    if not csvp.is_file():
        return None
    with open(csvp, newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        cols = list(rd.fieldnames or [])
        rows = list(rd)
    falten = [f"eps_{E:g}MeV" for E in energies if f"eps_{E:g}MeV" not in cols]
    metr_cols = [c for c in cols if c not in _NO_METRICA and not _PER_ENERGIA.match(c)]
    out: List[Dict[str, Any]] = []
    for r in rows:
        rang = _num(r.get("pareto_rang"))
        out.append({"hash": r.get("hash"), "nom": r.get("nom"),
                    "pareto_rang": int(rang) if rang is not None else None,
                    "robusta": (r.get("robusta") or "").strip().lower() in ("1", "true"),
                    "eps": [_num(r.get(f"eps_{E:g}MeV")) for E in energies],
                    "sig": [_num(r.get(f"sig_{E:g}MeV")) for E in energies],
                    "metr": {c: v for c in metr_cols if (v := _num(r.get(c))) is not None}})
    avisos = [f"{csvp.parent.name}/candidats.csv no té les columnes {', '.join(falten)}: "
              "els altres candidats surten sense aquelles energies"] if falten else []
    return {"energies_MeV": [float(E) for E in energies], "candidats": out, "avisos": avisos}


def _files_g4_comparacio(f: Path, nom: str) -> List[Dict[str, Any]]:
    """Les files del `g4_comparacio.csv` del candidat (columna `id` = nom). Neudet ja hi escriu el
    biaix i l'estat: aquí es llegeixen, no es recomponen (S11)."""
    out: List[Dict[str, Any]] = []
    with open(f, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("id") != nom:
                continue
            out.append({"tub": int(row["tub"]), "E": _num(row["E_MeV"]),
                        "eps_motor": _num(row["eps_motor"]), "sig_motor": _num(row["sig_motor"]),
                        "eps_g4": _num(row["eps_g4"]), "sig_g4": _num(row["sig_g4"]),
                        "biaix": _num(row["biaix"]), "err_rel": _num(row["err_rel"]),
                        "concloent": row["concloent"] == "True", "dins_tol": row["dins_tol"] == "True"})
    return out


def _entrada_un_motor(d: Path, etapa: str, m: Dict[str, Any], hash_: str, *,
                      g4: bool = False, germa: str = "") -> Optional[Dict[str, Any]]:
    """Una entrada del full per al resultat d'un motor (o del seu Geant4). None si el candidat no hi
    és (no és un error: el motor no el va simular, o Geant4 no el va verificar)."""
    rel = m.get("resultats_tub")
    if not rel:
        return None
    rt = _dins(d, rel, etapa)
    campanya = d.name
    retol = f"{etapa} · Geant4 ({m.get('nom')})" if g4 else f"{etapa} · {m.get('nom')}"
    base = {"path": str(rt.parent), "etapa": etapa, "etapa_json": None, "campanya": campanya,
            "motor": None, "motiu": "", "nom": None, "ronda": None, "n": None,
            "pareto_rang": None, "robusta": None, "energies_MeV": [], "provenance": None,
            "warnings": [], "metrics": None, "diagnostic": None, "tubs": [], "font": "neudet",
            "deteccio": None, "sig_tipus": None, "retol": retol, "motor_clau": m.get("nom"),
            "es_g4": g4, "germa": germa, "eps_totals": [], "g4_comparacio": [], "avisos": []}
    try:
        doc = RES.load(rt)
    except RES.ResultsError as exc:
        return {**base, "status": RES.ERROR_LECTURA, "motiu": str(exc)}
    c = doc["candidats"].get(hash_)
    if c is None:
        return None
    try:
        prov = RES.provenance(rt).as_dict()
    except RES.ResultsError as exc:
        prov = {"citable": False, "motius": [str(exc)], "meta": None}
    csvp = rt.parent / "candidats.csv"
    met = RES.metrics(rt.parent, hash_)
    totals, que_falten = _totals_per_energia(_fila_candidat(csvp, hash_), doc["energies_MeV"])
    g4files: List[Dict[str, Any]] = []
    if not g4 and m.get("g4_comparacio"):
        cf = _dins(d, m["g4_comparacio"], etapa)
        if cf.is_file():
            g4files = _files_g4_comparacio(cf, c["nom"])
        else:
            base["avisos"].append(f"el manifest diu {m['g4_comparacio']} i no hi és")
    if que_falten:
        base["avisos"].append(f"{csvp.relative_to(d)} no té les columnes {', '.join(que_falten)}: "
                              "la ε total per energia surt incompleta")
    return {**base, "status": RES.OK, "etapa_json": doc.get("etapa"),
            "campanya": doc.get("campanya", campanya), "motor": doc.get("motor"),
            "nom": c["nom"], "ronda": c.get("ronda"), "n": c.get("n"),
            "pareto_rang": c.get("pareto_rang"), "robusta": c.get("robusta"),
            "energies_MeV": list(doc["energies_MeV"]), "provenance": prov,
            "warnings": RES.warnings(doc), "metrics": met,
            "tubs": [{"i": t["i"], "x": t["x"], "y": t["y"], "z": t["z"], "tipus": t["tipus"],
                      "comptes": list(t["comptes"]), "eps": list(t["eps"]), "sig": list(t["sig"]),
                      # MB01-PARELLES: neudet escriu `sentit` (si no és +1), `forat` (nom compartit) i `eix` només quan hi són; es passen tal com són
                      **{k: t[k] for k in ("sentit", "forat", "eix") if k in t},
                      **pa}
                     for t, pa in zip(c["tubs"], _parella_de_tubs(c["tubs"]))],
            "deteccio": doc.get("deteccio"), "sig_tipus": doc.get("sig_tipus"),
            "eps_totals": totals, "g4_comparacio": g4files}



def _parella_de_tubs(tubs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Per a cada tub, `{"parella": k, "costat": "+z"|"−z"}` DERIVAT de les posicions de neudet, o `{}`.

    neudet no escriu (encara) quin tub és de quin forat als resultats per tub de les parelles; la UI no l'inventa:
    només el dedueix quan les posicions ho diuen sense ambigüitat. Un forat és el parell de tubs amb el mateix
    (x, y) (a 1e-4 cm) i z oposada; el costat és el signe de z. Si algun tub no encaixa (un sol tub en aquell
    (x, y), tres, z no oposades, z=0), no s'hi posa res per a cap tub: millor sense etiqueta que amb una de falsa.
    Si neudet ja escriu `forat`, no es deriva res."""
    if not tubs or any("forat" in t for t in tubs):
        return [{} for _ in tubs]
    grups: Dict[Tuple[float, float], List[int]] = {}
    for j, t in enumerate(tubs):
        grups.setdefault((round(float(t["x"]), 4) + 0.0, round(float(t["y"]), 4) + 0.0), []).append(j)
    if any(len(g) != 2 for g in grups.values()):
        return [{} for _ in tubs]
    out: List[Dict[str, Any]] = [{} for _ in tubs]
    for k, g in enumerate(grups.values(), start=1):
        za, zb = float(tubs[g[0]]["z"]), float(tubs[g[1]]["z"])
        if abs(za + zb) > 1e-6 or abs(za) < 1e-6:
            return [{} for _ in tubs]
        for j in g:
            out[j] = {"parella": k, "costat": "+z" if float(tubs[j]["z"]) > 0 else "−z"}
    return out


def resultats_per_motor(id_: str, hash_: str) -> List[Dict[str, Any]]:
    """Els resultats per tub de cada motor (i del Geant4 de cada motor) de la campanya, per a aquell
    hash, amb les rutes del manifest. Una etapa sense `motors[]` no hi surt (el full ja la troba per
    `for_design`). El manifest no hi és? Llista buida: no s'endevina cap carpeta."""
    d = dir_de(id_)
    f = d / MANIFEST
    if not f.is_file():
        return []
    man = _json(f)
    out: List[Dict[str, Any]] = []
    for e in man.get("etapes") or []:
        ms = e.get("motors")
        if not isinstance(ms, list):
            continue
        for m in ms:
            if not isinstance(m, dict):
                continue
            ent = _entrada_un_motor(d, e.get("nom") or "?", m, hash_)
            if ent is None:
                continue
            out.append(ent)
            g4 = m.get("g4")
            if isinstance(g4, dict):
                gent = _entrada_un_motor(d, e.get("nom") or "?", {**g4, "nom": m.get("nom")}, hash_,
                                         g4=True, germa=ent["path"])
                if gent is not None:
                    ent["germa_g4"] = gent["path"]
                    out.append(gent)
    return out
