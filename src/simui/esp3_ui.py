"""esp3_ui.py — ESP-3 · esquelet de la integració amb SimUI (primera pasada, 17-12-2026; **cap vista encara**).

Font: la branca ESP-3 de neudet (`disseny/experiments/esp3/UI.md`; worktree `~/projects/wt/neudet_ESP3`,
encara fora de main de neudet), que amplia de manera **additiva** la vista ESPECTRO-UI del §30
(`simphy_ui.md` v1.33, clau `etapes[].espectro`, a `campanya_espectro.py`).

El 17-12-2026 l'esquema `esp3_v1` i l'avaluació sintètica d'exemple **no existeixen** a neudet; les vistes
es construeiran quan arribin (final de la fase 3.1b), construïdes contra l'avaluació d'exemple amb test
bessó. Aquest mòdul només guarda l'estructura que descriu el propi `UI.md` (passos, selecció comuna,
estats de finestra) — **no s'inventa cap forma de les dades de `esp3_v1`**: `avaluacio()` peta dient on
buscar-la (MAI INVENTIS). La UI no calcula res: neudet escriu, simui mostra; cap dada es copia aquí.
"""
from __future__ import annotations

from typing import Any, Dict

from simphy.mcgen import design as DES

#: selecció comuna del recorregut per entendre el mètode (`UI.md`): es manté en canviar de pas.
SELECCIO_COMUNA = ("demanda", "candidat", "motor", "finestra", "parella")

#: els 6 passos del recorregut per entendre el mètode (taula «Pas» de `UI.md`); el que s'hi inspecciona
#: es llegeix del propi `UI.md` en construir la vista, no es copia aquí.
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

#: directori de l'experiment a neudet (un cop fusionada la branca; ara només al worktree).
EXP_REL = "disseny/experiments/esp3/"

#: contracte que l'`esp3_v1` ha d'ampliar de manera additiva (PROVISIONAL fins que el coordinador el revisi).
CONTRACTE_REL = "docs/site/contractes/simphy_ui.md"


class Esp3Error(ValueError):
    """L'espectrometria ESP-3 demana una dada que no hi és: es diu on buscar-la, mai s'inventa."""


def avaluacio() -> Dict[str, Any]:
    """L'avaluació `esp3_v1` (l'exemple sintètic de neudet). Encara no hi és: peta dient on buscar-la."""
    neu = DES.neudet_root()
    raise Esp3Error(
        "esp3_ui: l'esquema esp3_v1 i l'avaluació sintètica d'exemple encara no existeixen a neudet; les vistes "
        "es construeiran quan arribin (final de la fase 3.1b de la branca ESP-3). Buscar a "
        f"{neu / CONTRACTE_REL} (§30 ESPECTRO-UI; l'esp3_v1 l'amplia de manera additiva i és PROVISIONAL fins que "
        f"el coordinador el revisi) i al directori de l'experiment {neu / EXP_REL} (UI.md, PLA.md, resultats/; "
        "ara només a la branca ESP-3, worktree ~/projects/wt/neudet_ESP3). La UI no s'inventa la forma de les "
        "dades de l'esp3_v1."
    )