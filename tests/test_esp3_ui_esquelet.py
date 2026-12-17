"""test_esp3_ui_esquelet.py — ESP-3 · esquelet de la integració amb SimUI (primera pasada, 17-12-2026; cap vista encara).

Font: `UI.md` de la branca ESP-3 de neudet (worktree `~/projects/wt/neudet_ESP3`, encara fora de main), que
amplia additivament el §30 de `docs/site/contractes/simphy_ui.md`.

Què es fixa
-----------
- Cada pas de `esp3_ui.PASSOS` surt, títol literal, a la taula «Recorregut per entendre el mètode» del `UI.md`;
  la selecció comuna i els estats de finestra també (ordre i paraules exactes).
- `avaluacio()` peta amb `Esp3Error` dient on buscar l'`esp3_v1` (MAI INVENTIS): la UI no s'inventa la forma
  de les dades ni renderitza cap vista sense l'esquema i l'exemple sintètic.
- El text del mètode viu a `docs/site/espectrometria/` de neudet (s'ha de renderitzar, no copiar).
- Cap vista ni endpoint encara: «esp3» no apareix a `api.py`, `server.py` ni a `index.html` (quan es
  construeixin les vistes, aquest test esdevé el bessó de cadascuna).
Sense el worktree de la branca ESP-3, els tests que llegeixen el `UI.md` es salten.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / "src"))

from simui import esp3_ui as E3  # noqa: E402

_ESP3 = Path(os.environ.get("NEUDET_ESP3_ROOT", Path.home() / "projects" / "wt" / "neudet_ESP3"))
_UI_MD = _ESP3 / "disseny" / "experiments" / "esp3" / "UI.md"
worktree = pytest.mark.skipif(not _UI_MD.is_file(), reason="no hi ha el worktree de la branca ESP-3 de neudet")

_TEXT = _UI_MD.read_text(encoding="utf-8") if _UI_MD.is_file() else ""


@worktree
def test_cada_pas_i_el_seu_titol_surtan_a_la_taula_de_ui_md():
    assert len(E3.PASSOS) == 6
    for i, (slug, titol) in enumerate(E3.PASSOS, start=1):
        assert slug and titol
        assert f"| {i}. {titol} |" in _TEXT, f"pas {i}: «{titol}» no surt a la taula del UI.md"


@worktree
def test_la_seleccio_comuna_es_la_de_ui_md_i_en_l_ordre():
    fi = _TEXT.index("Una selecció comuna de ")
    frase = _TEXT[fi:_TEXT.index(" es manté", fi)]
    lload = frase.replace("Una selecció comuna de ", "").replace(" i ", ", ").split(", ")
    assert tuple(lload) == E3.SELECCIO_COMUNA


@worktree
def test_els_estats_de_finestra_surtan_entre_cometes_al_ui_md():
    for estat in E3.ESTATS_FINESTRA:
        assert f"«{estat}»" in _TEXT, estat


@worktree
def test_el_text_del_metode_viu_a_neudet_i_no_es_copia_aqui():
    neu = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
    assert (neu / E3.METODE_REL).is_dir(), f"cal {neu / E3.METODE_REL} (el text del mètode, per renderitzar)"
    src = (ROOT / "src" / "simui" / "esp3_ui.py").read_text(encoding="utf-8")
    assert "Q_{0.10}(s)" not in src and "multinomial" not in src  # cap física ni fórmula copiada al mòdul


def test_l_avaluacio_peta_dient_on_buscar_l_esp3_v1():
    with pytest.raises(E3.Esp3Error) as e:
        E3.avaluacio()
    miss = str(e.value)
    assert "esp3_v1" in miss and "3.1b" in miss
    assert E3.CONTRACTE_REL in miss and E3.EXP_REL.rstrip("/") in miss


def test_cap_vista_i_cap_endpoint_encara():
    for rel in ("src/simui/api.py", "src/simui/server.py", "src/simui/static/index.html"):
        assert "esp3" not in (ROOT / rel).read_text(encoding="utf-8").lower(), rel