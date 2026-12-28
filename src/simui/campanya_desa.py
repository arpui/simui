"""campanya_desa.py — «Desa la proposta» i «Tanteja» (contracte simphy_ui.md §7; flux runbooks/_flux_campanya.md).

Què escriu, i què no
--------------------
- `desa_proposta(form)` escriu NOMÉS dos fitxers, a `<NEUDET_ROOT>/disseny/campanyes/<id>/`:
  `campanya.yaml` (amb `estat: proposta`, que hi posa simphy) i `comprova.json` (la certificació de neudet
  d'aquell mateix yaml). Si neudet no pot certificar, no desa res i diu per què.
- Una campanya existent només es torna a escriure si és una proposta (`estat: proposta`): una proposta pròpia.
  Desar-la sense tocar res deixa el yaml i l'estat tal com són (byte a byte); en modificar-la, torna a `proposta`.
  Una campanya amb un altre estat no es modifica mai: el tanteig és una campanya nova amb un id derivat.
- `tanteig_de_campanya` i `tanteig_de_candidat` NO escriuen res: porten el formulari amb el yaml d'una campanya
  (o amb un candidat seu, com a etapa `llista`) i un id lliure. L'original no es toca.

Atomicitat: els dos fitxers es escriuen primer en temporals de la mateixa carpeta, i després es reanomenen.
"""
from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re
import string
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import yaml

from . import campanya_check as CC
from . import campanya_form as CF
from . import campanya_git as CG
from . import campanya_vista as CV

#: l'id d'una campanya: com a nom de carpeta, sense camins. Neudet no n'escriu cap regla (només el nom de carpeta; `fitxa.py` no el filtra) i
#: les seves campanyes porten majúscules (mb10a_C03d, mb10a_B01): s'accepta [A-Za-z0-9_] (coordinador, 3-12)
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_]{1,63}$")
ESTAT = CV.ESTAT_PROPOSTA
FITXERS = ("campanya.yaml", "comprova.json")
#: el text que Albert envia al planificador (flux, «Missatges»)
MISSATGE = "campanya `{id}` proposta"


NO_ES_DESA_MARC = ("les campanyes del marc no es desen des del formulari: neudet encara no les certifica i se'n perdrien els "
                   "comentaris. S'editen al campanya.yaml de neudet. No s'ha escrit res")


class DesaError(ValueError):
    """Una proposta que no es pot desar, o un tanteig que no es pot fer. El missatge diu per què."""


# ── ids ─────────────────────────────────────────────────────────────────────

def valida_id(id_: Any) -> str:
    if not isinstance(id_, str) or not ID_RE.match(id_):
        raise DesaError(f"id de campanya no vàlid: {id_!r} (cal ^[A-Za-z0-9][A-Za-z0-9_]{{1,63}}$, p. ex. c05_prova)")
    return id_


def id_derivat(id_: str, existents: Iterable[str] = ()) -> str:
    """El primer id lliure del tanteig de `id_`: s'insereix una lletra després del prefix abans del primer `_`.
    `c04_draft` → `c04b_draft` → `c04c_draft`… Si el prefix ja acaba en lletra (`c04b_draft`), la lletra es
    reemplaça: la família és sempre `c04*`. `existents` són els ids ja ocupats a `disseny/campanyes/`."""
    valida_id(id_)
    ocupats = set(existents)
    head, sep, tail = id_.partition("_")
    base = head[:-1] if re.fullmatch(r"[A-Za-z0-9]*\d[a-z]", head) else head
    for lletra in string.ascii_lowercase[1:]:               # b, c, d…; la «a» és la de l'original
        cand = f"{base}{lletra}{sep}{tail}"
        if cand not in ocupats and ID_RE.match(cand):
            return cand
    raise DesaError(f"no queda cap lletra lliure per derivar de «{id_}»")


def _ids_existents(root: Path) -> List[str]:
    return sorted(p.name for p in root.iterdir() if p.is_dir())


def _arrel(root: Optional[Path]) -> Path:
    r = CV.campanyes_root() if root is None else Path(root)
    if not r.is_dir():
        raise DesaError(f"no trobo {r}: neudet no té disseny/campanyes/")
    return r


def _dir_de_id(root: Path, id_: str) -> Path:
    """La carpeta `root/<id>`, i només si és un fill directe de `root` (sense camins ni enllaços fora)."""
    d = root / id_
    if d.resolve().parent != root.resolve():
        raise DesaError(f"«{id_}» no és una carpeta directa de disseny/campanyes")
    return d


# ── desar la proposta ───────────────────────────────────────────────────────

def _pot_sobreescriure(d: Path, id_: str) -> None:
    """Una carpeta existent només es toca si el seu campanya.yaml és una proposta."""
    yf = d / "campanya.yaml"
    if not yf.is_file():
        raise DesaError(f"la carpeta `{id_}` ja existeix i no té campanya.yaml: no es toca")
    try:
        y = yaml.safe_load(yf.read_text(encoding="utf-8"))
    except (yaml.YAMLError, OSError) as exc:
        raise DesaError(f"el campanya.yaml de `{id_}` no es llegeix ({exc}): no es toca") from None
    estat = y.get("estat") if isinstance(y, dict) else None
    # Sempre es pot tornar enrere mentre no ha corregut res (Albert, 2026-11-06): proposta, interpretada o confirmada → en
    # desar torna a `proposta` (la confirmació desapareix) i el planificador la reinterpreta. en_curs o després: tanteig amb un id nou.
    if estat not in CV.ESTATS_MODIFICABLES:
        raise DesaError(f"la campanya `{id_}` ja existeix (estat: {estat!r}): ja ha corregut o s'està corrent, "
                        "no es modifica mai una campanya existent: fes un tanteig amb un id nou")


def _tmp(dest: Path, text: str) -> Path:
    fd, nom = tempfile.mkstemp(dir=str(dest.parent), prefix="." + dest.name + ".", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.chmod(nom, 0o644)
    return Path(nom)


#: «obert» no donat: el client antic (sense `id_obert`); amb ell, `desa_proposta` no pot protegir l'id
_SENSE_OBERT: Any = object()


def _no_es_del_marc(form: Dict[str, Any], original: Path) -> None:
    """Una campanya del marc no es desa des del formulari (Albert, 27-12): neudet encara no les certifica
    (`comprova_campanya.py` és de l'optimitzador), i en tornar-la a escriure es perdrien els comentaris del yaml, que hi
    expliquen cada bloc. Es mira el formulari i també el fitxer: un formulari que n'hagi perdut els blocs no el pot trepitjar."""
    if CC.te_marc(form) or (original.is_file() and CC.te_marc(original.read_text(encoding="utf-8"))):
        raise DesaError(NO_ES_DESA_MARC)


def desa_proposta(form: Any, root: Optional[Path] = None, obert: Any = _SENSE_OBERT) -> Dict[str, Any]:
    """Desa el formulari com a proposta: `campanya.yaml` (estat: proposta) i `comprova.json` (certificació de
    neudet d'aquell yaml). Retorna els camins escrits i el missatge per a Albert. Llança `DesaError` (400) si:
    l'id no és vàlid, la carpeta és una campanya que no és proposta, la forma no és llegible per neudet, o neudet
    no pot certificar.

    `obert` (DESA-NOVA, Albert 30-11: va perdre una còpia de mb10a_02 canviant el nom al formulari): l'id de la campanya
    d'on ve el formulari, o `None` si és una proposta nova que encara no s'ha desat. «Desa» és *la mateixa campanya*:
    si l'id del formulari no és l'obert, o si una proposta nova xoca amb una campanya que ja existeix, no escriu res
    i diu que cal «Desa com a nova…». Canviar de nom és només una còpia nova."""
    if not isinstance(form, dict):
        raise DesaError("cal el formulari de la campanya (un diccionari)")
    id_ = valida_id(form.get("id"))
    if obert is not _SENSE_OBERT and obert is not None and obert != id_:
        raise DesaError(f"«Desa» desa la campanya oberta (`{obert}`), no una altra: l'id del formulari és `{id_}`. "
                        "Per canviar de nom, «Desa com a nova…» (l'original no es toca)")
    base = _arrel(root)
    d = _dir_de_id(base, id_)
    existia = d.exists()
    if existia and obert is None:
        raise DesaError(f"la campanya `{id_}` ja existeix i aquesta proposta és nova: no la sobreescric. "
                        f"Tria un altre id, o obre `{id_}` des de «Campanyes» per modificar-la")
    if existia:
        if not d.is_dir():
            raise DesaError(f"`{id_}` existeix i no és una carpeta: no es toca")
        _pot_sobreescriure(d, id_)
    _no_es_del_marc(form, d / FITXERS[0])
    f = copy.deepcopy(form)
    # Res tocat → el yaml no canvia, ni l'estat: tornar una `interpretada`/`confirmada` a `proposta` és per a qui la modifica
    # (Albert, 2026-11-06), no per a qui només desa; el `hash_yaml` i la interpretació continuen sent vàlids (arrel de 29-11:
    # mb_01 passa a `interpretada` a neudet i «desa sense canvis» el reescrivia amb `estat: proposta`).
    sense_canvis = existia and CF.text_original_si_igual(f, d / FITXERS[0]) is not None
    estat = f.get("estat") if sense_canvis else ESTAT
    f["estat"] = estat
    try:
        # desar sense tocar res deixa el `campanya.yaml` idèntic byte a byte (el hash de la certificació és el del fitxer)
        text, retirats = CF.to_yaml_i_avisos(f, original=d / FITXERS[0])
    except CF.FormError as exc:
        raise DesaError(f"no es desa: {exc}") from None
    try:
        cert = CC.certifica_proposta(text, id_)
    except ValueError as exc:
        raise DesaError(f"no es desa: neudet no certifica la proposta. {exc}") from None
    comprova = json.dumps(cert, ensure_ascii=False, indent=1) + "\n"
    if not existia:
        d.mkdir()
    tmps: List[Path] = []
    try:
        tmps.append(_tmp(d / FITXERS[0], text))
        tmps.append(_tmp(d / FITXERS[1], comprova))
        for t, nom in zip(tmps, FITXERS):
            os.replace(t, d / nom)
    except BaseException:
        for t in tmps:
            if t.exists():
                t.unlink()
        raise
    return {"id": id_, "estat": estat, "sobreescrita": existia, "sense_canvis": sense_canvis,
            "escrit": [str(d / nom) for nom in FITXERS],
            # DESA-NOVA: el camí relatiu a neudet i l'estat git, perquè la UI digui «desat a … · no comitat»
            "cami": f"disseny/campanyes/{id_}/{FITXERS[0]}", "estat_git": CG.estat_de(id_, base),
            "missatge": MISSATGE.format(id=id_) if estat == ESTAT else f"campanya `{id_}` sense canvis (segueix «{estat}»)",
            "atura": bool(cert.get("atura")), "draft": cert.get("draft"), "certificacio": cert,
            "pendents_retirats": retirats}


def desa_com_a_nova(form: Any, id_nou: Any, de: Any, root: Optional[Path] = None) -> Dict[str, Any]:
    """«Desa com a campanya nova» (FORM-COPIA-UI, 2026-11-19): el formulari obert de `de` es desa amb un id
    **nou** i `deriva_de: <de>` al `campanya.yaml`. L'original no es toca mai: només s'escriu la carpeta
    `<id_nou>/`. Si `id_nou` ja existeix, ho diu i no escriu res — a diferència de `desa_proposta`, que amb el
    mateix id modifica la proposta oberta."""
    valida_id(id_nou)
    valida_id(de)
    if id_nou == de:
        raise DesaError("l'id nou ha de ser diferent de l'original: per modificar la proposta oberta ja hi ha "
                        "«Modifica la proposta» (mateix id)")
    base = _arrel(root)
    if not _dir_de_id(base, de).is_dir():
        raise DesaError(f"l'original «{de}» no és a disseny/campanyes: no sé de què deriva la campanya nova")
    if _dir_de_id(base, id_nou).exists():
        raise DesaError(f"l'id «{id_nou}» ja existeix a disseny/campanyes: tria'n un altre (no s'ha escrit res)")
    f = copy.deepcopy(form)
    f["id"] = id_nou
    f["deriva_de"] = de
    # Una còpia és una campanya nova, no l'original amb un altre nom: no hereta la confirmació (el seu hash és el del
    # yaml de l'original), ni el «substituïda_*», i es crea avui (DESA-NOVA, Albert 30-11).
    for k in ("confirmacio", "substituïda_per", "substituïda_data", "substituïda_motiu"):
        f.pop(k, None)
    f["creada"] = _dt.date.today().isoformat()
    return desa_proposta(f, root=root, obert=None)


# ── confirmació (CONF-UI; contracte UI §13) ─────────────────────────────────

def confirma_campanya(id_: Any, per: Any) -> Dict[str, Any]:
    """«Confirmar i congelar»: escriu `confirmacio` i `estat: confirmada` al `campanya.yaml` de neudet, amb el codi de neudet
    (`confirmacio.confirma`: només des d'`interpretada`, amb `PLA.md`, i sempre amb el nom de qui confirma). La UI no calcula
    cap hash. El motiu d'un refús és el de neudet, tal com és."""
    valida_id(id_)
    if not isinstance(per, str) or not per.strip():
        raise DesaError("cal dir qui confirma: la confirmació no és automàtica")
    try:
        d = CV.dir_de(id_)
    except CV.CampanyaError as exc:
        raise DesaError(str(exc)) from None
    try:
        CC.DES._neudet()
        from neudet.disseny.confirmacio import confirma, estat_i_confirmacio     # neudet importat de NEUDET_ROOT/src
        c = confirma(d, per.strip())
        text = estat_i_confirmacio(d)["text"]
    except SystemExit as exc:                              # «⛔ …» de neudet: el motiu, verbatim
        raise DesaError(str(exc).replace("⛔", "").strip()) from None
    return {"id": id_, "estat": "confirmada",
            "confirmacio": {k: c[k] for k in ("data", "per", "hash_yaml", "hash_pla")}, "text": text}


# ── tanteig ─────────────────────────────────────────────────────────────────

def _form_tanteig(form: Dict[str, Any], nou: str) -> Dict[str, Any]:
    """El formulari de l'original, amb l'id nou i com a proposta nova (la data de creació és avui)."""
    f = copy.deepcopy(form)
    f["id"] = nou
    f["estat"] = ESTAT
    f["creada"] = _dt.date.today().isoformat()
    return f


def _ha_de_passar_el_formulari(f: Dict[str, Any], de: str) -> None:
    """Un tanteig que el formulari no pot escriure no s'ofereix: es diu per què, en lloc de deixar un formulari
    que no es pot desar."""
    if CC.te_marc(f):
        raise DesaError(f"no es pot tantejar «{de}» al formulari: {NO_ES_DESA_MARC}")
    try:
        CF.to_yaml(f)
    except CF.FormError as exc:
        raise DesaError(f"no es pot tantejar «{de}» al formulari: {exc}") from None


def tanteig_de_campanya(de: str) -> Dict[str, Any]:
    """El formulari de la campanya `de`, amb un id derivat lliure. No escriu res."""
    d = CV.dir_de(de)
    form = CF.de_fitxer(d / "campanya.yaml", marca=True)
    nou = id_derivat(de, _ids_existents(CV.campanyes_root()))
    f = _form_tanteig(form, nou)
    _ha_de_passar_el_formulari(f, de)
    return {"de": de, "id": nou, "form": f, "etapa": next(iter(f.get("etapes") or {}), None),
            "candidat": None}


def partida_de_campanya(de: str) -> Dict[str, Any]:
    """«Partir d'una altra»: el formulari de `de` com a campanya nova, sense id (el tria qui la crea) i amb
    `deriva_de`. No escriu res. Una campanya que el formulari no pot desar es refusa amb el motiu."""
    f = tanteig_de_campanya(de)["form"]
    f["deriva_de"] = de
    for k in ("confirmacio", "substituïda_per", "substituïda_data", "substituïda_motiu"):
        f.pop(k, None)
    m = CC.mena(f)
    if m is not None:
        f["mena"] = {"id": m["id"], "versio": m["versio"]}
    f["id"] = ""
    return {"de": de, "form": f}


def _tub_yaml(t: Any) -> Dict[str, Any]:
    """Un tub de neudet com a punt d'una tongada `punts`, amb tot explícit (la fitxa): x, y, z, eix, tipus i Cd."""
    cd = {"fraction": float(t.cd_fraction)}
    if t.cd_fraction:
        cd.update(arc=float(t.cd_arc_deg), centre=float(t.cd_arc_centre_deg))
    return {"x": float(t.x), "y": float(t.y), "z": float(t.z), "eix": getattr(t, "eix", "z"), "tipus": t.tipus, "cd": cd}


def tanteig_de_candidat(de: str, hash_: str, etapa: Optional[str] = None) -> Dict[str, Any]:
    """El formulari de la campanya `de` amb UNA etapa d'una tongada `punts` que porta el candidat `hash_` (els seus tubs, tal
    com els genera neudet). L'etapa és la de l'original que el conté (o `etapa`), i les seves altres claus
    (cerca, etc.) es mantenen. No escriu res."""
    d = CV.dir_de(de)
    form = CF.de_fitxer(d / "campanya.yaml")
    nom_etapa, cand = CC.candidat_de(d, hash_, etapa)
    nou = id_derivat(de, _ids_existents(CV.campanyes_root()))
    f = _form_tanteig(form, nou)
    orig = form["etapes"][nom_etapa]
    nova = {k: v for k, v in orig.items() if k not in ("generador", "tongades", "que")}
    nova = {"que": f"tanteig de {de}: candidat {cand.nom} (etapa {nom_etapa})", **nova}
    nova["tongades"] = [{"nom": cand.nom, "posicions": {"font": "punts", "punts": [_tub_yaml(t) for t in cand.tubs]},
                         "seleccio": "exhaustiu"}]
    f["etapes"] = {f"llista_{nom_etapa}": nova}
    f = CF.a_inventari(f)                     # INV: el candidat com a recursos (tipus i Cd de cada tub) i punts amb el seu recurs
    for k in CF.CLAUS_FORMULARI:              # és un candidat nou: ni conversió d'una campanya antiga ni claus a conservar
        f.pop(k, None)
    _ha_de_passar_el_formulari(f, de)
    return {"de": de, "id": nou, "form": f, "etapa": f"llista_{nom_etapa}",
            "candidat": {"nom": cand.nom, "hash": hash_, "etapa": nom_etapa, "tubs_n": len(cand.tubs)}}
