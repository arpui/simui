"""UI bloquejada (coordinador, 2-12): una àncora a neudet que ja no es troba **no** pot impedir obrir cap campanya.
Les comprovacions d'àncores són de TESTS (`ANCORES_ESTRICTES`); en execució `_troba` cita la línia que tenia i avisa d'una línia."""
from __future__ import annotations

from pathlib import Path

import pytest

from simphy.mcgen import design as DES
from simui import campanya_form as CF


def _neudet_o_skip():
    try:
        DES._neudet()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")


def test_en_execucio_una_ancora_perduda_no_peta_i_avisa_una_sola_vegada(monkeypatch, capsys):
    _neudet_o_skip()
    monkeypatch.setattr(CF, "ANCORES_ESTRICTES", False)
    monkeypatch.setattr(CF, "ANCORES_PERDUDES", {})
    assert CF._troba("fitxa.py", 512, "TOKEN_QUE_NEUDET_JA_NO_TE_XYZ") == 512
    assert CF._linia("fitxa.py", 512, "TOKEN_QUE_NEUDET_JA_NO_TE_XYZ") != ""
    CF._troba("fitxa.py", 512, "TOKEN_QUE_NEUDET_JA_NO_TE_XYZ")
    err = capsys.readouterr().err.strip().splitlines()
    assert len(err) == 1 and "neudet ha canviat" in err[0]
    assert len(CF.ANCORES_PERDUDES) == 1


def test_en_tests_una_ancora_perduda_peta_dient_on_buscar(monkeypatch):
    _neudet_o_skip()
    monkeypatch.setattr(CF, "ANCORES_ESTRICTES", True)
    with pytest.raises(DES.DesignError, match="neudet ha canviat"):
        CF._troba("fitxa.py", 512, "TOKEN_QUE_NEUDET_JA_NO_TE_XYZ")


def test_la_ui_obre_totes_les_campanyes_encara_que_falti_una_ancora(monkeypatch):
    """Totes les campanyes de neudet es carreguen i validen, amb el `schema()` sencer, quan TOTES les àncores són perdudes."""
    _neudet_o_skip()
    orig = CF._troba

    def perduda(fitxer, linia, token, dir_=CF._DIS):
        CF._neudet_path(fitxer, dir_)
        return linia                                                       # com si el token no fos enlloc (mode no estricte)
    monkeypatch.setattr(CF, "ANCORES_ESTRICTES", False)
    monkeypatch.setattr(CF, "_troba", perduda)
    sch = CF.schema()
    assert sch["parella"]["clau"] == CF.PARELLA_CLAU
    root = Path(DES.neudet_root()) / "disseny" / "campanyes"
    ps = sorted(root.glob("*/campanya.yaml"))
    assert ps
    for p in ps:
        form = CF.de_fitxer(p, marca=True)
        CF._errors(form)                                                   # no ha de rebentar (els errors del yaml són d'una altra cosa)
    assert orig is not perduda


def test_la_ui_obre_totes_les_campanyes_amb_una_ancora_real_trencada(monkeypatch):
    """El cas real del 2-12: el token de `fitxa.py` ja no hi és (la clau s'ha reanomenat)."""
    _neudet_o_skip()
    monkeypatch.setattr(CF, "ANCORES_ESTRICTES", False)
    monkeypatch.setattr(CF, "ANCORES_PERDUDES", {})
    CF._linia("fitxa.py", 512, 'a.get("parella") and a.get("buit_parella_cm") is None')
    assert CF.schema()
    assert CF.ANCORES_PERDUDES                                              # queda anotat, no silenciat
