"""«Tasques» (coordinador amb Albert, 2-12): **només lectura**. Res no es copia: es llegeix dels `TAULER.md` dels quatre repos
i del backlog de neudet (`docs/site/pla/backlog_millores.md`) a cada petició.

- El que espera Albert: les files de «Decisions pendents d'Albert» (neudet, simnet, simphy) i les línies amb `ALBERT:` fora d'elles
  (una fila ja ✅ no hi surt; una decisió que la fila diu «RESOLT…» hi surt marcada, perquè la fila encara hi és).
- El que bloqueja: les files amb estat ⛔.
- Files actives: estat ▶ o ⏳ (la llegenda és la del propi TAULER: ⏳ a punt · ▶ en curs · ⛔ aturat · ✅ fet · ⏸ espera).
- Backlog de neudet: `| id | què | on es va veure | qui | estat |`, estat 🔴 per demanar · ▶ demanat · ⏳ en espera · ✅ fet.

Res no s'interpreta més enllà de l'emoji d'estat i dels noms de repo que la cel·la «qui» diu literalment. Si una font no hi és,
es peta dient on buscar-la (MAI INVENTIS). Un id repetit al backlog es marca (`repetit`), no s'unifica.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from simphy.mcgen import design as DES
from simphy.mcgen import paths as SP

BACKLOG_REL = "docs/site/pla/backlog_millores.md"
REPOS = ("neudet", "simnet", "simphy", "simui")
ESTATS_TAULER = {"⏳": "a punt", "▶": "en curs", "⛔": "aturat", "✅": "fet", "⏸": "espera"}
ESTATS_BACKLOG = {"🔴": "per demanar", "▶": "demanat", "⏳": "en espera", "✅": "fet"}
# Una decisió es dona per resolta només si la fila ho diu amb aquestes paraules (la secció no es buida mai: moltes són històriques).
MARCA_RESOLTA = re.compile(r"✅|resolt|tancad|decidi|aplicad|aprovat per albert|\bfet\b|executad", re.I)
# Estat explícit (coordinador, 2-12): la fila o el punt comença per «⏳ obert» o «✅ resolt <data>: …».
ESTAT_EXPLICIT = re.compile(r"^\W*(⏳\s*obert|✅\s*resolt)", re.I)
SECCIO_PUNTS = "pendents que no són files"
QUIS = ("neudet", "simnet", "simphy", "simui", "Albert", "coordinador")


def arrel(repo: str) -> Path:
    """L'arrel d'un repo, pels mateixos camins que la resta de la UI (`NEUDET_ROOT`, `SIMNET_ROOT`, simphy instal·lat)."""
    if repo == "neudet":
        return Path(DES.neudet_root())
    if repo == "simphy":
        return Path(SP.repo_root())
    if repo == "simnet":
        env = os.environ.get("SIMNET_ROOT")
        if not env:
            raise RuntimeError("no es troba simnet: cal `SIMNET_ROOT` (p. ex. ~/projects/simnet) per llegir-ne el TAULER.md")
        return Path(env)
    if repo == "simui":
        return Path(__file__).resolve().parents[2]
    raise ValueError(f"repo desconegut: {repo}")


def _llegeix(p: Path, on: str) -> List[str]:
    if not p.is_file():
        raise RuntimeError(f"no hi ha {p} — {on}")
    return p.read_text(encoding="utf-8").splitlines()


def _cel_les(linia: str) -> List[str]:
    """Les cel·les d'una fila de taula markdown: `|` dins de `…` o amb `\\|` no separa."""
    s = linia.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    out: List[str] = []
    cur: List[str] = []
    en_codi = False
    i = 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            cur.append("|")
            i += 2
            continue
        if c == "`":
            en_codi = not en_codi
        if c == "|" and not en_codi:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    out.append("".join(cur).strip())
    return out


def _es_separador(linia: str) -> bool:
    return bool(re.fullmatch(r"\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?", linia.strip()))


def taules(linies: List[str]) -> List[Dict[str, Any]]:
    """Les taules d'un markdown: `{seccio, cap (capçalera), files:[{n (línia, des d'1), cel:[...]}]}`."""
    out: List[Dict[str, Any]] = []
    seccio = ""
    i = 0
    while i < len(linies):
        l = linies[i]
        m = re.match(r"^#{1,6}\s+(.*)", l)
        if m:
            seccio = m.group(1).strip()
        if l.lstrip().startswith("|") and i + 1 < len(linies) and _es_separador(linies[i + 1]):
            t = {"seccio": seccio, "cap": [c.strip("* ") for c in _cel_les(l)], "files": []}
            j = i + 2
            while j < len(linies) and linies[j].lstrip().startswith("|"):
                t["files"].append({"n": j + 1, "cel": _cel_les(linies[j])})
                j += 1
            out.append(t)
            i = j
            continue
        i += 1
    return out


def _emoji(cel: str, valids: Dict[str, str]) -> Optional[str]:
    """L'emoji d'estat: el primer dels coneguts que surt a la cel·la (l'estat sol obrir-la)."""
    best: Tuple[int, Optional[str]] = (10 ** 9, None)
    for e in valids:
        k = cel.find(e)
        if 0 <= k < best[0]:
            best = (k, e)
    return best[1]


def estat_explicit(text: str) -> Optional[str]:
    """«obert» / «resolt» si el text comença amb l'estat explícit; None si no (llavors val la marca heurística)."""
    m = ESTAT_EXPLICIT.match(text.strip().lstrip("-* ").strip())
    if not m:
        return None
    return "obert" if "obert" in m.group(1).lower() else "resolt"


def _net(t: str) -> str:
    return t.replace("**", "").strip()


def _fila(repo: str, t: Dict[str, Any], f: Dict[str, Any], ie: int) -> Dict[str, Any]:
    cap, cel = t["cap"], f["cel"]
    g = lambda nom: next((cel[k] for k, c in enumerate(cap) if c == nom and k < len(cel)), "")  # noqa: E731
    return {"repo": repo, "id": _net(cel[0]) if cel else "", "que": g("què"), "qui": g("qui"),
            "estat_text": cel[ie] if ie < len(cel) else "", "seccio": t["seccio"], "linia": f["n"]}


def del_tauler(repo: str) -> Dict[str, Any]:
    p = arrel(repo) / "TAULER.md"
    linies = _llegeix(p, f"el TAULER.md de {repo} (arrel del repo; per a simnet, `SIMNET_ROOT`)")
    actives: List[Dict[str, Any]] = []
    bloqueja: List[Dict[str, Any]] = []
    espera: List[Dict[str, Any]] = []
    en_taula = set()
    for t in taules(linies):
        cap = t["cap"]
        decisions = t["seccio"].lower().startswith("decisions pendents d'albert")
        ie = cap.index("estat") if "estat" in cap else None
        for f in t["files"]:
            en_taula.add(f["n"])
            if decisions and len(f["cel"]) >= 2:
                txt = f["cel"][1]
                ex = estat_explicit(f["cel"][0]) or estat_explicit(txt)
                resolt = (ex == "resolt") if ex else bool(MARCA_RESOLTA.search(f["cel"][0] + " " + txt[:400]))
                espera.append({"repo": repo, "id": _net(f["cel"][0]), "que": txt,
                               "opcions": f["cel"][2] if len(f["cel"]) > 2 else "", "origen": "decisions",
                               "resolt": resolt, "sense_estat": ex is None, "linia": f["n"]})
            elif ie is not None and cap[0] == "id":
                r = _fila(repo, t, f, ie)
                e = _emoji(r["estat_text"], ESTATS_TAULER)
                r["estat"] = e
                r["estat_nom"] = ESTATS_TAULER.get(e or "", "")
                if e in ("▶", "⏳"):
                    actives.append(r)
                elif e == "⛔":
                    bloqueja.append(r)
                if e != "✅" and "ALBERT:" in "|".join(f["cel"]):
                    cos = "|".join(f["cel"])
                    espera.append({"repo": repo, "id": r["id"], "que": cos[cos.index("ALBERT:"):][:600],
                                   "opcions": "", "origen": "ALBERT:", "resolt": False, "linia": f["n"]})
    seccio = ""
    for n, l in enumerate(linies, 1):                      # punts de «Pendents que no són files»: estat explícit
        m = re.match(r"^#{1,6}\s+(.*)", l)
        if m:
            seccio = m.group(1).strip().lower()
        elif seccio.startswith(SECCIO_PUNTS) and l.startswith("- "):
            ex = estat_explicit(l)
            espera.append({"repo": repo, "id": "", "que": l[2:], "opcions": "", "origen": "decisions",
                           "resolt": ex == "resolt", "sense_estat": ex is None, "linia": n})
    for n, l in enumerate(linies, 1):                      # `ALBERT:` fora de les taules (paràgrafs, blocs)
        if n not in en_taula and "ALBERT:" in l:
            espera.append({"repo": repo, "id": "", "que": l[l.index("ALBERT:"):][:600], "opcions": "",
                           "origen": "ALBERT:", "resolt": False, "linia": n})
    return {"font": str(p), "actives": actives, "bloqueja": bloqueja, "espera_albert": espera}


def _quis(cel: str) -> List[str]:
    return [q for q in QUIS if re.search(rf"\b{q}\b", cel, re.I)]


def backlog() -> Dict[str, Any]:
    p = Path(DES.neudet_root()) / BACKLOG_REL
    linies = _llegeix(p, "el backlog de millores de neudet (NEUDET_ROOT; es posa al coordinador de neudet)")
    files: List[Dict[str, Any]] = []
    for t in taules(linies):
        if t["cap"][:5] != ["id", "què", "on es va veure", "qui", "estat"]:
            continue
        for f in t["files"]:
            c = f["cel"]
            if len(c) < 5:
                raise ValueError(f"{p}:{f['n']}: la fila del backlog no té 5 cel·les (id | què | on es va veure | qui | estat)")
            e = _emoji(c[4], {**ESTATS_BACKLOG, "🟡": ""})
            files.append({"id": _net(c[0]), "que": c[1], "on": c[2], "qui": c[3], "quis": _quis(c[3]),
                          "estat": c[4], "estat_emoji": e, "estat_nom": ESTATS_BACKLOG.get(e or "", ""),
                          "linia": f["n"]})
    if not files:
        raise ValueError(f"{p} no té cap taula `| id | què | on es va veure | qui | estat |`")
    comptes: Dict[str, int] = {}
    for r in files:
        comptes[r["id"]] = comptes.get(r["id"], 0) + 1
    for r in files:
        r["repetit"] = comptes[r["id"]] > 1
    return {"font": str(p), "files": files,
            "quis": [q for q in QUIS if any(q in r["quis"] for r in files)],
            "estats": [e for e in dict.fromkeys(r["estat_emoji"] for r in files if r["estat_emoji"])],
            "llegenda": ESTATS_BACKLOG}


def tasques() -> Dict[str, Any]:
    per_repo = {r: del_tauler(r) for r in REPOS}
    return {
        "repos": list(REPOS),
        "fonts": {r: per_repo[r]["font"] for r in REPOS},
        "espera_albert": [x for r in REPOS for x in per_repo[r]["espera_albert"]],
        "bloqueja": [x for r in REPOS for x in per_repo[r]["bloqueja"]],
        "actives": [x for r in REPOS for x in per_repo[r]["actives"]],
        "llegenda": ESTATS_TAULER,
        "backlog": backlog(),
    }
