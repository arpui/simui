"""neudet_branques.py — quan falta un fitxer de neudet, dir en quina branca és. Només lectura (git).

La consola llegeix el directori de treball de `NEUDET_ROOT`. Si el fitxer és en una altra branca, «falta el
document» no ajuda: aquí es mira a quines branques ja baixades hi és i es dona l'ordre per veure-les en una
còpia a part, sense canviar la branca de ningú. No es llegeix el contingut d'una altra branca: es barrejarien versions.
"""
from __future__ import annotations

import shlex
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from simphy.mcgen import design as DES

MAX_BRANQUES = 200


def _git(root: Path, *args: str, entrada: str | None = None) -> str | None:
    try:
        p = subprocess.run(["git", "-C", str(root), *args], input=entrada, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout if p.returncode == 0 else None


def branca(root: Path) -> str:
    """La branca de `root`; el commit si no n'hi ha cap; «desconeguda» si git no respon."""
    b = (_git(root, "rev-parse", "--abbrev-ref", "HEAD") or "").strip()
    if b == "HEAD":
        b = "commit " + (_git(root, "rev-parse", "--short", "HEAD") or "?").strip()
    return b or "desconeguda"


def branques_amb(root: Path, rels: List[str]) -> List[str]:
    """Les branques (locals i remotes ja baixades, la més recent primer) que tenen TOTS els fitxers `rels`."""
    refs = (_git(root, "for-each-ref", "--sort=-committerdate", f"--count={MAX_BRANQUES}",
                 "--format=%(refname:short)", "refs/heads", "refs/remotes") or "").split()
    if not refs or not rels:
        return []
    out = _git(root, "cat-file", "--batch-check=%(objecttype)",
               entrada="".join(f"{b}:{r}\n" for b in refs for r in rels))
    if out is None:
        return []
    files, n = out.splitlines(), len(rels)
    return [b for i, b in enumerate(refs) if files[i * n:(i + 1) * n] == ["blob"] * n]


def on_es(rels: List[str]) -> Dict[str, Any]:
    """Què dir quan falten `rels`: d'on llegeix la consola, quines branques els tenen i com veure-les."""
    root = Path(DES.neudet_root())
    amb = branques_amb(root, rels)
    r: Dict[str, Any] = {"arrel": str(root), "branca": branca(root), "falten": rels, "branques": amb, "ordres": []}
    if amb:
        copia = str(root.parent / "neudet_lab")
        r["ordres"] = [f"git -C {shlex.quote(str(root))} worktree add --detach {shlex.quote(copia)} {shlex.quote(amb[0])}",
                       f"NEUDET_ROOT={shlex.quote(copia)} python scripts/serve.py --port 8766"]
    else:
        r["ordres"] = [f"git -C {shlex.quote(str(root))} fetch origin"]
    return r


def text(d: Dict[str, Any]) -> str:
    """`on_es` en frases, per als llocs que només ensenyen text."""
    t = [f"Aquest neudet no té {d['falten'][0]}" + (f" (ni {len(d['falten']) - 1} fitxers més)" if len(d["falten"]) > 1 else "") + ".",
         f"La consola llegeix {d['arrel']}, que és a la branca «{d['branca']}»."]
    if d["branques"]:
        t.append("Hi és a: " + ", ".join(d["branques"][:4]) + ". Per veure-ho sense canviar la teva branca:")
    else:
        t.append("Cap branca baixada no el té. Baixa les branques i torna-ho a provar:")
    return "\n".join(t + d["ordres"])
