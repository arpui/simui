"""test_campanya_marc_ui.py — les campanyes del marc (detector, q, fonts_S, lector, decisio) al formulari.

L'error (Albert, 27-12): el recompte de candidats passava el yaml a `Campanya`, que valida el format de l'optimitzador, i deia
«fitxa incompleta» d'una campanya completa, amb un camí de /tmp. Ara les valida `neudet.disseny.marc.falten`.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from simui import api, campanya_check as CC, campanya_desa as CD, campanya_form as CF

_NEU = Path(os.environ.get("NEUDET_ROOT", Path.home() / "projects" / "neudet"))
CAMP = _NEU / "disseny" / "campanyes"
REALS = ("fin_58x50_01", "gas_caixa_01", "q_lectura_01")
BLOCS = ("detector", "q", "fonts_S", "lector", "decisio")
INDEX = (Path(CC.__file__).parent / "static/index.html").read_text(encoding="utf-8")
real = pytest.mark.skipif(not all((CAMP / i / "campanya.yaml").is_file() for i in REALS), reason="aquest neudet no té les campanyes del marc")
node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")

#: totes les funcions que passen el yaml a `Campanya` des d'un directori temporal
FUNCIONS = {
    "compta": lambda y, e=None: CC.compta(y, e),
    "comprova": lambda y, e=None: CC.comprova(y, e),
    "exemple": lambda y, e=None: CC.exemple(y, []),
    "objectius": lambda y, e=None: CC.objectius(y, e),
    "bases_c1": lambda y, e=None: CC.bases_c1(y, e),
    "escenari": lambda y, e=None: CC.escenari(y, e),
}


def _text(id_):
    return (CAMP / id_ / "campanya.yaml").read_text(encoding="utf-8")


def test_la_llista_de_funcions_es_completa():
    src = Path(CC.__file__).read_text(encoding="utf-8")
    assert src.count('prefix="simphy_campanya_"') == len(FUNCIONS)


@real
@pytest.mark.parametrize("nom", FUNCIONS)
@pytest.mark.parametrize("id_", REALS)
def test_bessó_les_tres_campanyes_reals_no_donen_cap_error(id_, nom):
    r = FUNCIONS[nom](_text(id_))
    assert r["marc"] and r["falten"] == [] and r["text"] == "Campanya del marc: fitxa completa"
    assert r["fitxer"] == f"disseny/campanyes/{id_}/campanya.yaml"
    assert r["passos"] == (CAMP / id_ / "passos" / "index.json").is_file()


@real
@pytest.mark.parametrize("id_", REALS)
def test_bessó_el_formulari_obert_diu_que_es_completa(id_):
    c = api.campanya_carrega(id_)
    form = c["form"]
    assert c["marc"] is True and api.campanya_carrega("c0_2t0611")["marc"] is False
    for etapa in form["etapes"]:
        assert api.campanya_compta({"form": form, "etapa": etapa})["falten"] == []


@real
@pytest.mark.parametrize("bloc,camp", [("q", "delta"), ("detector", "origen_errors"), ("decisio", "sortides")])
def test_un_camp_tret_es_diu_quin(bloc, camp):
    y = yaml.safe_load(_text("gas_caixa_01"))
    del y[bloc][camp]
    r = CC.compta(yaml.safe_dump(y, allow_unicode=True))
    assert r["falten"] == [f"{bloc}.{camp}"] and "completa" not in r["text"]


@real
def test_un_bloc_mal_format_dona_un_motiu_sense_cami_temporal():
    y = yaml.safe_load(_text("gas_caixa_01"))
    y["fonts_S"]["nivells"] = 3
    with pytest.raises(ValueError, match="Campanya del marc") as e:
        CC.compta(yaml.safe_dump(y))
    assert "simphy_campanya_" not in str(e.value) and "disseny/campanyes/gas_caixa_01/campanya.yaml" in str(e.value)


# ── les campanyes de sempre ────────────────────────────────────────────────

@pytest.fixture
def antiga():
    if not (CAMP / "c0_2t0611" / "campanya.yaml").is_file():
        pytest.skip("no hi ha c0_2t0611 a neudet")
    return yaml.safe_load(_text("c0_2t0611"))


def test_una_campanya_antiga_no_canvia(antiga):
    """El recompte continua sent el de `generadors.recompte_etapa` de neudet."""
    y = CF.to_yaml(CF.de_fitxer(CAMP / "c0_2t0611" / "campanya.yaml"))
    r = CC.compta(y)
    assert CC.marc_de(y) is None and set(r) == {"etapa", "n", "tongades"}
    assert r["n"] == sum(t["recompte"] for t in r["tongades"]) > 0


@pytest.mark.parametrize("nom", [n for n in FUNCIONS if n != "exemple"])
@pytest.mark.parametrize("id_,on", [("c0_2t0611", "disseny/campanyes/c0_2t0611/campanya.yaml"), ("nova_sense_desar", "el formulari, sense desar")])
def test_cap_error_no_ensenya_el_directori_temporal(antiga, nom, id_, on):
    antiga["id"] = id_
    antiga.pop("domini")
    with pytest.raises(ValueError) as e:
        FUNCIONS[nom](yaml.safe_dump(antiga, allow_unicode=True))
    assert "/tmp" not in str(e.value) and "simphy_" not in str(e.value) and on in str(e.value)


def test_certificar_tampoc_no_ensenya_el_directori_temporal(antiga):
    antiga["id"] = "nova_sense_desar"
    antiga.pop("domini")
    with pytest.raises(ValueError) as e:
        CC.certifica_proposta(yaml.safe_dump(antiga, allow_unicode=True), "nova_sense_desar")
    assert "simphy_certifica_" not in str(e.value)


# ── obrir i desar ──────────────────────────────────────────────────────────

@real
@pytest.mark.parametrize("id_", REALS)
def test_obrir_i_tornar_a_escriure_no_perd_cap_bloc(id_):
    y, form = yaml.safe_load(_text(id_)), api.campanya_carrega(id_)["form"]
    form["resum"] = "tocat"
    z = yaml.safe_load(CF.to_yaml(form))
    assert set(z) == set(y) and all(z[b] == y[b] for b in (*BLOCS, "etapes", "domini"))


@real
@pytest.mark.parametrize("id_", REALS)
@pytest.mark.parametrize("com", ["sense_tocar", "tocat", "sense_blocs"])
def test_desar_des_del_formulari_esta_bloquejat_i_el_fitxer_queda_intacte(tmp_path, id_, com):
    d = tmp_path / id_
    d.mkdir()
    abans = _text(id_).encode()
    (d / "campanya.yaml").write_bytes(abans)
    form = CF.de_fitxer(d / "campanya.yaml", marca=True)
    if com != "sense_tocar":
        form["resum"] = "tocat"
    if com == "sense_blocs":                                   # un formulari que els hagués perdut no pot trepitjar el fitxer
        for b in BLOCS:
            form.pop(b)
    # una del marc ja jutjada (fin_58x50_01, 27-12) es rebutja abans, per l'estat: el fitxer tampoc no es toca
    motiu = "campanyes del marc" if yaml.safe_load(abans).get("estat") in CD.CV.ESTATS_MODIFICABLES else "no es modifica mai"
    with pytest.raises(CD.DesaError, match=motiu):
        CD.desa_proposta(form, root=tmp_path, obert=id_)
    assert (d / "campanya.yaml").read_bytes() == abans and [f.name for f in d.iterdir()] == ["campanya.yaml"]
    if com != "sense_blocs":
        with pytest.raises(CD.DesaError, match="campanyes del marc"):
            CD.desa_com_a_nova(form, "copia_nova", id_, root=tmp_path)
        assert not (tmp_path / "copia_nova").exists()


@real
def test_tantejar_una_campanya_del_marc_diu_per_que_no():
    with pytest.raises(CD.DesaError, match="campanyes del marc"):
        CD.tanteig_de_campanya("gas_caixa_01")


# ── la pàgina ──────────────────────────────────────────────────────────────

@node
@pytest.mark.parametrize("r,hi,no", [
    ({"id": "gas_caixa_01", "text": "Campanya del marc: fitxa completa", "falten": [], "passos": True}, ["fitxa completa", 'data-nv="passos"'], ["<li>"]),
    ({"id": "x", "text": "hi falten", "falten": ["q.delta"], "passos": False, "fitxer": "el formulari, sense desar"}, ["<code>q.delta</code>", "Encara no té fitxes"], ["data-nv"]),
])
def test_la_pagina_diu_l_estat_i_enllaca_els_passos(tmp_path, r, hi, no):
    a = INDEX.index("function cMarcHtml(")
    f = tmp_path / "m.js"
    f.write_text("const escD = s => String(s ?? '');" + INDEX[a:INDEX.index("\n}\n", a) + 3] + f"console.log(cMarcHtml({json.dumps(r)}));", encoding="utf-8")
    h = subprocess.run(["node", str(f)], capture_output=True, text=True, check=True).stdout
    assert all(x in h for x in hi) and not any(x in h for x in no)


def test_el_pas_a_pas_es_veu_dins_de_l_espai_de_campanyes():
    """Albert, 27-12: un enllaç al Laboratori treia la persona de la campanya. Les fitxes s'obren allà mateix."""
    neudet = INDEX[INDEX.index('id="pg-neudet"'):INDEX.index('id="n-dis"')]
    assert 'id="n-vista"' in neudet and 'id="n-passos"' in neudet
    obre = INDEX.split("async function nzCampanya(id, def){")[1].split("\n}\n")[0]
    assert "if(te && !def && b === id)" in obre and "nzPassos(id)" in obre   # `<id>_resultats` obre la taula, no el pas a pas
    assert "div.innerHTML = psTot(NP.d, NP.i)" in INDEX          # la mateixa vista que al Laboratori, no una còpia
    assert "Veure-la a «Campanya pas a pas»" not in INDEX


def test_una_campanya_que_arriba_tard_no_trepitja_la_triada():
    """Amb el pas a pas, que carrega de pressa, un formulari encara en camí podia tornar a canviar la pantalla."""
    obre = INDEX.split("async function nzCampanya(id, def){")[1].split("\n}\n")[0]
    assert "const seq = ++NZ_SEQ;" in obre and obre.index("if(seq !== NZ_SEQ) return;\n    cCarrega") > 0
    assert "++NZ_SEQ" in INDEX.split("async function nzPassos(id){")[1].split("\n}\n")[0]
