"""campanya_git.py — l'estat git d'una campanya de neudet (només lectura).

«Desa» escriu a `<NEUDET_ROOT>/disseny/campanyes/<id>/` i no comita res: la UI ho diu («no comitada») perquè
Albert sàpiga que la còpia és local fins que algú la comiti. Aquí no es calcula res: es llegeix
`git status --porcelain` del repo de neudet. Cap escriptura (ni `add`, ni `commit`) des d'aquí.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Dict, Optional

from . import campanya_vista as CV

#: valors d'`estat_git`
NO_COMITADA, COMITADA = "no comitada", "comitada"


def _git_status(root: Path) -> Optional[Dict[str, str]]:
    """{id: línia git} de les campanyes amb canvis sense comitar. `None` si `root` no és dins d'un repo git
    (o git no respon): llavors l'estat és desconegut i la UI no n'afirma res."""
    try:
        p = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "-uall", "--", "."],
                           capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    if p.returncode != 0:
        return None
    top = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-prefix"],
                         capture_output=True, text=True, timeout=20)
    prefix = top.stdout.strip() if top.returncode == 0 else ""
    out: Dict[str, str] = {}
    for ln in p.stdout.splitlines():
        if len(ln) < 4:
            continue
        cami = ln[3:].strip().strip('"')
        if " -> " in cami:                                    # reanomenat: compta el destí
            cami = cami.split(" -> ", 1)[1].strip('"')
        if prefix and cami.startswith(prefix):
            cami = cami[len(prefix):]
        elif prefix:
            continue
        cap = cami.split("/", 1)[0]
        if cap and cap not in out:
            out[cap] = ln[:2]
    return out


def estats(root: Optional[Path] = None) -> Optional[Dict[str, str]]:
    """{id: «no comitada»} de les campanyes locals amb canvis o fitxers nous; les que no hi són, estan comitades.
    `None` si no es pot saber (neudet sense git)."""
    st = _git_status(CV.campanyes_root() if root is None else Path(root))
    if st is None:
        return None
    return {i: NO_COMITADA for i in st}


def estat_de(id_: str, root: Optional[Path] = None) -> Optional[str]:
    """`no comitada` / `comitada` / `None` (desconegut) per a una campanya."""
    st = estats(root)
    if st is None:
        return None
    return st.get(id_, COMITADA)
