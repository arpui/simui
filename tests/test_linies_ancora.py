"""test_linies_ancora.py — LINIES-ANCORA (coordinador 1-12): les referències `fitxer:línia` a neudet es troben soles, zero manteniment.

Abans, cada `*_LINIA` de `campanya_form.py` era un número escrit a mà i els tests es trencaven cada cop que neudet es movia. Ara cada
referència té una **àncora** (`ancores_neudet.py`: fitxer + cadena de regexs) i `campanya_form` en resol la línia llegint neudet.

Què es fixa (la mateixa garantia que abans, sense números a mà):
- **Cerca pròpia:** aquest test busca ell mateix cada àncora dins de neudet (implementació independent de la de la UI) i exigeix que
  existeixi i que la UI citi exactament aquesta línia.
- **Completesa:** tota constant `*_LINIA` de `campanya_form` (i el `linia` de `CERCA_CAMPS`/`AVALUACIO_CAMPS`) té àncora: no pot
  quedar cap número escrit a mà fora de la taula.
- **Zero manteniment:** en un neudet «fals» amb unes línies afegides a dalt de cada fitxer, totes les referències es desplacen
  exactament aquestes línies.
- **Sense inventar:** si el text ja no hi és, l'àncora no es resol (None); mai una línia inventada.
Sense neudet, els tests amb dades reals es salten.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from simphy.mcgen import design as DES

from simui import ancores_neudet as ANC
from simui import campanya_form as CF


def _root() -> Path:
    try:
        DES._neudet()
        return Path(DES.neudet_root())
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")


def _text(root: Path, dir_, fitxer) -> list:
    p = root.joinpath(*dir_, fitxer)
    if not p.is_file():
        pytest.skip(f"{p} no existeix")
    return p.read_text(encoding="utf-8").splitlines()


def _cerca(linies: list, cadena: list):
    """Cerca pròpia del test: cada regex a partir de la línia següent a l'anterior; la línia (1-based) de l'última."""
    pos, hit = 0, None
    for rx in cadena:
        for j in range(pos, len(linies)):
            if re.search(rx, linies[j]):
                hit, pos = j + 1, j + 1
                break
        else:
            return None
    return hit


def _esperades(root: Path) -> dict:
    """{identificador: línia} segons la cerca del test, a partir de la taula d'àncores (dades, no codi de cerca)."""
    out = {}
    for nom, (d, f, cad) in ANC.ANCORES.items():
        out[nom] = _cerca(_text(root, d, f), list(cad))
    claus = CF._claus_ancores()
    for nom, (d, f, cad) in ANC.ANCORES_CLAU.items():
        for k in claus[nom]:
            out[f"{nom}[{k}]"] = _cerca(_text(root, d, f), [c.replace("{k}", re.escape(k)) for c in cad])
    for t, camps in CF.CERCA_CAMPS.items():
        for c in camps:
            cad = [x.replace("{tipus}", re.escape(t)).replace("{clau}", re.escape(c["clau"])) for x in ANC.ANCORA_CERCA_CAMP]
            out[f"CERCA_CAMPS[{t}.{c['clau']}]"] = _cerca(_text(root, ANC.DIS, "cerca.py"), cad)
    d, f, cad = ANC.ANCORA_AVALUACIO_CAMP
    for k in CF.AVALUACIO_CAMPS:
        out[f"AVALUACIO_CAMPS[{k}]"] = _cerca(_text(root, d, f), [c.replace("{k}", re.escape(k)) for c in cad])
    return out


def test_totes_les_ancores_es_troben_a_neudet_i_la_ui_cita_la_linia_trobada():
    root = _root()
    esp = _esperades(root)
    perduts = sorted(k for k, v in esp.items() if v is None)
    assert not perduts, f"àncores que ja no es troben a neudet (neudet ha canviat el text; cal una àncora nova): {perduts}"
    ui = CF.ancores_valors()
    assert set(ui) == set(esp), f"la UI cita ids sense àncora o a l'inrevés: {sorted(set(ui) ^ set(esp))}"
    mal = {k: (ui[k], esp[k]) for k in esp if ui[k] != esp[k]}
    assert not mal, f"la UI no cita la línia que neudet té (cita, neudet): {mal}"


def test_cap_constant_linia_de_la_ui_queda_fora_de_la_taula_d_ancores():
    """Completesa: tot `*_LINIA` (escalar o diccionari) de `campanya_form` és a `ANCORES`/`ANCORES_CLAU`."""
    escalars = {n for n, v in vars(CF).items() if re.fullmatch(r"[A-Z0-9_]+_LINIA", n) and isinstance(v, int)}
    dicts = {n for n, v in vars(CF).items() if re.fullmatch(r"[A-Z0-9_]+_LINIA", n) and isinstance(v, dict)}
    assert escalars == set(ANC.ANCORES), (escalars ^ set(ANC.ANCORES))
    assert dicts == set(ANC.ANCORES_CLAU), (dicts ^ set(ANC.ANCORES_CLAU))
    for t, camps in CF.CERCA_CAMPS.items():
        for c in camps:
            assert isinstance(c.get("linia"), int), f"CERCA_CAMPS[{t}.{c['clau']}] sense `linia`"
    for k, c in CF.AVALUACIO_CAMPS.items():
        assert isinstance(c.get("linia"), int), f"AVALUACIO_CAMPS[{k}] sense `linia`"


def test_zero_manteniment_si_neudet_es_mou_totes_les_referencies_el_segueixen(tmp_path):
    """Un neudet fals amb N línies afegides a dalt de cada fitxer: cada referència = l'anterior + N (res escrit a mà)."""
    root = _root()
    N = 17
    fals = tmp_path / "neudet"
    for d in (ANC.DIS, ANC.SCRIPTS, ANC.CONTRACTES):
        src = root.joinpath(*d)
        if not src.is_dir():
            continue
        dst = fals.joinpath(*d)
        dst.mkdir(parents=True)
        for f in src.iterdir():
            if f.is_file() and f.suffix in (".py", ".md"):
                dst.joinpath(f.name).write_text("\n".join(f"# afegida {i}" for i in range(N)) + "\n" + f.read_text(encoding="utf-8"),
                                                encoding="utf-8")
    real, mogut = CF.ancores_resoltes(root), CF.ancores_resoltes(fals)
    assert not [k for k, v in real.items() if v is None]
    assert not [k for k, v in mogut.items() if v is None]
    mal = {k: (real[k], mogut[k]) for k in real if mogut[k] != real[k] + N}
    assert not mal, f"referències que no segueixen neudet (real, mogut): {mal}"


def test_si_el_text_ja_no_hi_es_l_ancora_no_es_resol_i_no_s_inventa_res(tmp_path):
    root = _root()
    fals = tmp_path / "neudet"
    for d in (ANC.DIS,):
        src = root.joinpath(*d)
        dst = fals.joinpath(*d)
        dst.mkdir(parents=True)
        for f in src.iterdir():
            if f.is_file() and f.suffix == ".py":
                dst.joinpath(f.name).write_text("# buit\n", encoding="utf-8")
    r = CF.ancores_resoltes(fals)
    assert r and all(v is None for v in r.values())


def test_linia_de_encadena_les_regexs_a_partir_de_la_linia_seguent():
    t = ["a", "x un", "b", "x dos", "c x"]
    assert ANC.linia_de(t, [r"^b$", r"x"]) == 4          # la 2a regex es busca després de la 1a
    assert ANC.linia_de(t, [r"x"]) == 2                  # la primera línia que encaixa
    assert ANC.linia_de(t, [r"c x", r"x"]) is None       # res després de l'última
    assert ANC.linia_de(t, [r"zzz"]) is None
