"""OBJ (neudet `docs/site/encarrecs/2026-11-06_OBJ_finalitat_objectius.md`, contracte UI §14): el bloc «Objectius» del formulari és
1 Finalitat · 2 Què decideix · 3 Què s'informa · 4 Com es tria · 5 Com es pondera l'energia. Les frases i els valors per defecte són de
neudet (`taula_objectius`); què vol dir i els avisos (un sol canal…), també (`/api/campanya/objectius`)."""
import copy
import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

node = pytest.mark.skipif(shutil.which("node") is None, reason="cal node")

from simui import campanya_check as CC
from simui import campanya_form as CF
from simphy.mcgen import design as DES

INDEX = (Path(__file__).resolve().parents[1] / "src" / "simui" / "static" / "index.html").read_text()


def _neudet():
    try:
        root = DES.neudet_root()
    except DES.DesignError as e:
        pytest.skip(f"neudet no és present: {e}")
    DES._neudet()
    from neudet.disseny import objectius
    if not hasattr(objectius, "taula_objectius"):
        pytest.skip("aquest neudet encara no té OBJ (taula_objectius)")
    return root


def _form(objectius):
    f = copy.deepcopy(CF.defaults())
    f.pop(CF.CONVERSIO, None)
    f["objectius"] = objectius
    return f


#: FONT-B (neudet `campanya.py`, `Campanya.avis_font`): al cicle nou (`objectius.finalitat`) la font dins del bloc és un error, i la
#: plantilla (c04_draft) la té a [0, 0, 0]. Per als tests d'espectròmetre (que calculen candidats) es fa servir la font a fora del
#: fixture de neudet (`tests/test_font_b.py`, `FONT45`, mateix bloc 30×30×80). On va la font per defecte del formulari NO es decideix aquí.
FONT_FORA_NEUDET = {"tipus": "iso", "pos_cm": [0.0, 0.0, -45.0], "entre": "buit"}


def _form_espectre(objectius):
    f = _form(objectius)
    f["domini"]["font"] = copy.deepcopy(FONT_FORA_NEUDET)
    return f


# ── forma (to_yaml, sense neudet) ────────────────────────────────────────────
def test_cicle_nou_passa_la_forma_i_es_llegeix_igual():
    ob = {"finalitat": "comptador", "objectius": [["eps_mitja", "max"], ["cv", "min"]], "informatives": "auto",
          "preferencia": {"maxim": "eps_mitja", "sobre": "cv", "c": [0.1, 0.2]}, "restriccions": [["eps_min", ">=", 0.2]],
          "pesos": "letargia", "energies_MeV": "totes", "pareto_k_sigma": 2}
    y = yaml.safe_load(CF.to_yaml(_form(ob)))
    assert y["objectius"] == ob


@pytest.mark.parametrize("ob, frase", [
    ({"finalitat": "detector"}, "objectius.finalitat: cal comptador o espectrometre"),
    ({"finalitat": "comptador", "objectius": [["res_E", "min"]]}, "no és de la finalitat comptador"),
    ({"finalitat": "comptador", "metriques": ["cv"]}, "ja no es fan servir"),
    ({"finalitat": "comptador", "restriccions": [["eps_min", "=>", 0.2]]}, "l'operador és"),
    ({"finalitat": "comptador", "pesos": {"espectre": ""}}, "objectius.pesos.espectre"),
    ({"finalitat": "espectrometre", "grups_MeV": [[1, 0.1]]}, "objectius.grups_MeV"),
    ({"finalitat": "comptador", "preferencia": {"c": ["a"]}}, "objectius.preferencia.c"),
    ({"objectius": [["eps_mitja", "max"]]}, "objectius.finalitat"),
])
def test_errors_de_forma(ob, frase):
    with pytest.raises(CF.FormError, match=frase):
        CF.to_yaml(_form(ob))


def test_el_cicle_d_abans_es_valida_com_sempre():
    ob = {"metriques": ["eps_mitja", "cv"], "pareto": [["eps_mitja", "max"], ["cv", "min"]], "pesos": "letargia"}
    assert yaml.safe_load(CF.to_yaml(_form(ob)))["objectius"] == ob


# ── la taula és la de neudet ─────────────────────────────────────────────────
def test_schema_porta_la_taula_de_neudet():
    _neudet()
    from neudet.disseny.objectius import taula_objectius
    s = CF.schema()["objectius"]["cicle_nou"]
    t = taula_objectius()
    assert {k: v for k, v in s.items() if k not in ("fitxer", "linia")} == t
    # FORM-COPIA-UI (2026-11-19): simui no copia la llista — el que compta és que la taula de neudet sigui coherent:
    # tot el que declara cada finalitat ha d'existir a la seva llista de mètriques (com ho comprova `schema()`).
    from neudet.disseny import objectius as O
    noms = set(O.METRIQUES) | set(O.METRIQUES_GRUP) | set(O.METRIQUES_GRUP2) | set(O.METRIQUES_GRUP3)
    for fin, v in t["finalitats"].items():
        assert set(v["metriques"]) <= noms, fin
    assert s["fitxer"] == CF.OBJECTIUS_PY and "def taula_objectius()" in CF._linia(CF.OBJECTIUS_PY, s["linia"], "def taula_objectius()")


def test_les_linies_d_objectius_py_son_exactes():
    """Les línies citades contenen el que diuen (sense haver de buscar-les a prop)."""
    root = _neudet()
    L = (root / "src" / "neudet" / "disseny" / "objectius.py").read_text().splitlines()
    for nom, n in CF.METRIQUES_LINIA.items():
        assert f'"{nom}"' in L[n - 1], nom
    for n, tok in ((CF.AUTO_LINIA, "for n in [p[0] for p in self.pareto]"), (CF.SENTITS_LINIA, '"max"'),
                   (CF.PESOS_DEFECTE_LINIA, 'cfg.get("pesos", "uniforme")'), (CF.K_SIGMA_LINIA, "pareto_k_sigma"),
                   (CF.ENERGIES_LINIA, 'sel == "totes"'), (CF.RESTRICCIO_LINIA, 'cfg.get("restriccio")'),
                   (CF.FINALITATS_LINIA, "FINALITATS"), (CF.TAULA_LINIA, "def taula_objectius")):
        assert tok in L[n - 1], (n, tok)


# ── què n'entén neudet (en viu) ──────────────────────────────────────────────
def test_objectius_comptador_en_paraules():
    _neudet()
    r = CC.objectius(CF.to_yaml(_form({"finalitat": "comptador"})), "S1")
    assert r["cicle"] == "nou" and r["finalitat"] == "comptador" and r["avisos"] == []
    assert r["en_paraules"].startswith("Finalitat: comptador")
    assert r["objectius"] == [["eps_mitja", "max"], ["cv", "min"]]


def test_espectrometre_un_sol_anell_es_error_en_vermell():
    _neudet()
    f = _form_espectre({"finalitat": "espectrometre"})
    anells = f["etapes"]["S1"]["tongades"][0]["posicions"]["anells"]
    del anells[1:]
    r = CC.objectius(CF.to_yaml(f), "S1")
    e = [a for a in r["avisos"] if a["codi"] == "un_sol_canal"]
    assert e and e[0]["nivell"] == "error"
    assert "amb un sol canal no es pot dir l'energia: cal Cd en alguns tubs o tubs a radis diferents" in e[0]["text"]
    assert r["canals"]["S1"]["max"] == 1


def test_espectrometre_err_grups_sense_grups_proposa_els_de_c03():
    _neudet()
    r = CC.objectius(CF.to_yaml(_form_espectre({"finalitat": "espectrometre", "objectius": [["eps_mitja", "max"], ["err_grups", "min"]]})), "S1")
    a = next(x for x in r["avisos"] if x["codi"] == "err_grups_sense_grups")
    assert a["nivell"] == "error" and "els de c03" in a["text"]


def test_cicle_d_abans_sense_avisos():
    _neudet()
    r = CC.objectius(CF.to_yaml(_form({"metriques": ["eps_mitja", "cv"], "pareto": [["eps_mitja", "max"], ["cv", "min"]]})), "S1")
    assert r["cicle"] == "llegat" and r["finalitat"] is None and r["avisos"] == []


# ── la pàgina ────────────────────────────────────────────────────────────────
def test_la_pagina_te_el_bloc_numerat_i_no_la_llista_plana():
    for t in ("1 · Finalitat", "2 · Què decideix", "3 · Què s'informa", "4 · Com es tria", "5 · Com es pondera l'energia"):
        assert t in INDEX, t
    assert 'data-p="objectius.metriques"' not in INDEX                 # fora la llista plana de 14
    assert "/api/campanya/objectius" in INDEX and "data-fin=" in INDEX and "cObjNou('comptador'" in INDEX


def test_espectrometre_sense_cd_diu_no_aplica_sense_bloquejar():
    """OBJ·espectre (b): dos anells sense Cd → q_rang, q_monoton i sE_N «no aplica» (info), cap error."""
    _neudet()
    from neudet.disseny import objectius
    if not hasattr(objectius, "NO_APLICA"):
        pytest.skip("aquest neudet encara no té OBJ·espectre")
    r = CC.objectius(CF.to_yaml(_form_espectre({"finalitat": "espectrometre"})), "S1")
    na = [a for a in r["avisos"] if a["codi"] == "no_aplica"]
    assert na and na[0]["nivell"] == "info" and objectius.NO_APLICA_TEXT in na[0]["text"]
    assert not [a for a in r["avisos"] if a["nivell"] == "error"]
    assert "data-objavis=\"no_aplica\"" in INDEX


def test_el_punt_5_diu_que_els_wi_de_les_formules_surten_d_aquella_eleccio():
    pagina = INDEX
    assert "Aquesta elecció dona els <b>wᵢ</b> de les fórmules de dalt" in pagina and "wᵢ = 1/N" in pagina
    assert "const cObjPes" in pagina and "SEMPRE els de letargia" in pagina


def test_la_nota_de_quins_wi_usa_cada_metrica_ve_de_la_descripcio_de_neudet():
    """Bessó: la pàgina llegeix «(amb pesos)» / «pesos de letargia» de la descripció de neudet; si neudet canvia el text, el test avisa."""
    _neudet()
    ds = {m["nom"]: m["descripcio"] for m in CF.schema()["objectius"]["metriques"]}
    assert "(amb pesos)" in ds["eps_mitja"] and "(amb pesos)" in ds["cv"]
    assert "pesos de letargia" in ds["res_E"] and "pesos de letargia" in ds["sE_N"]


@node
def test_eps_gamma_es_soroll_de_neudet_i_la_ui_no_la_deixa_decidir():
    """Bessó (contracte §21, família D «soroll», neudet 2026-11-11): `eps_gamma` és a les llistes de neudet
    (`METRIQUES` + les `metriques` de les dues finalitats) i la UI l'accepta, però la regla de qui pot decidir la dona
    neudet (`SOROLL` i `taula_objectius()["soroll"]`) — la UI no n'escriu cap de pròpia. Permet-la a `informatives`,
    mai a objectius, restriccions ni informatives automàtiques, i mai un 0."""
    _neudet()
    from neudet.disseny import objectius as O
    s = CF.schema()["objectius"]
    # el sentit i la família de CADA entrada són els de neudet (si no, `_metriques_neudet` barreja les famílies:
    # el 2026-11-11 `cd_cm2` (geomètrica) deixava la seva família a la següent entrada i `eps_gamma` sortia sense sentit)
    for m in s["metriques"]:
        assert m["sentit"] in CF.SENTITS, m["nom"]
    per_nom = {m["nom"]: m for m in s["metriques"]}
    assert per_nom["eps_gamma"]["familia"] == "soroll (x08)" and per_nom["eps_gamma"]["decideix"] is False
    assert per_nom["cd_cm2"]["familia"] == "geomètrica (x03)" and per_nom["cd_cm2"]["decideix"] is True
    assert [m["nom"] for m in s["metriques"] if m["decideix"] is False] == [n for n in CF.METRIQUES_LINIA if n in O.SOROLL]
    # la taula de neudet passa sencera (la UI no en copia res): `mai_decideix`, `mai_0` i el text «sense dades»
    sor = s["cicle_nou"]["soroll"]
    assert sor["mai_decideix"] == sorted(O.SOROLL) and sor["mai_0"] is True
    assert sor["sense_dades_text"] == O.SENSE_DADES_TEXT
    _pagina_filtra_soroll(s)


def test_les_metriques_del_paper_son_de_neudet_poden_decidir_i_mai_s_afegeixen_soles():
    """Bessó (neudet MB01-PARELLES P4, `97d8461a`; + `eps5_eps1`, `cceb0837`): les mètriques del paper (`O.PAPER`:
    `eps_av_10`, `eps_av_5`, `F_5`, `F_8`, `F_10` i `eps5_eps1`) són a la taula de neudet amb el seu sentit, poden decidir
    (no són soroll), són a les `metriques` de la finalitat comptador i neudet no les afegeix mai soles (`MAI_AUTO`): la UI no
    les posa a `informatives: auto` ni als noms per defecte, i una restricció o `pareto` que les citi sense haver-les demanat a
    `metriques` rebota igual que qualsevol mètrica no calculada. La UI no en copia cap fórmula."""
    _neudet()
    from neudet.disseny import objectius as O
    if not hasattr(O, "PAPER"):
        pytest.skip("aquest neudet encara no té les mètriques del paper (MB01-PARELLES P4)")
    s = CF.schema()["objectius"]
    per_nom = {m["nom"]: m for m in s["metriques"]}
    for nom, (fam, _x) in O.PAPER.items():
        assert nom in CF.METRIQUES_LINIA and nom not in O.SOROLL and nom in O.MAI_AUTO, nom
        assert per_nom[nom]["decideix"] is True, nom
        assert nom in s["cicle_nou"]["finalitats"]["comptador"]["metriques"], nom
        assert nom not in CF.AUTO_NOMS and nom not in CF.DEFECTE_NOMS, nom
    assert {n: per_nom[n]["sentit"] for n in O.PAPER} == {"eps_av_10": "max", "eps_av_5": "max", "F_5": "min", "F_8": "min",
                                                           "F_10": "min", "eps5_eps1": "max"}
    # el cicle d'abans: sense demanar-la a `metriques`, una mètrica del paper al pareto rebota; demanada, passa
    ob = {"metriques": ["eps_mitja", "cv"], "pareto": [["eps_av_10", "max"], ["cv", "min"]]}
    assert any("eps_av_10" in e and "no és a objectius.metriques" in e for e in CF._errors_objectius(_form(ob)))
    ob["metriques"] = ["eps_mitja", "cv", "eps_av_10"]
    assert not any("eps_av_10" in e for e in CF._errors_objectius(_form(ob)))


def test_eps5_eps1_cita_el_registre_de_neudet_i_neu_es_sobre_la_graella_del_paper():
    """Bessó (neudet `cceb0837`, mbg_A02): `eps5_eps1` = ε(5 MeV)/ε(1 MeV) és al registre `METRIQUES` de neudet i a `PAPER`
    (tipus «q», E_max 5 MeV). Les dues línies comencen per «"eps5_eps1": (», i la UI n'ha de citar el **registre**
    (`METRIQUES_LINIA`), no el de `PAPER`. Sentit i frase són els de neudet (`PREGUNTES` / `METRIQUES`), pot decidir (no és
    soroll), és `MAI_AUTO`, i com les altres del paper es calcula sobre `GRAELLA_PAPER_MEV` ≤ 5 MeV: si al domini en falta un
    punt, la UI ho diu abans. Només per la finalitat comptador (l'espectrometre no en té). Cap fórmula còpia."""
    root = _neudet()
    from neudet.disseny import objectius as O
    linies = root.joinpath(*CF._DIS, CF.OBJECTIUS_PY).read_text(encoding="utf-8").splitlines()
    per_nom = {m["nom"]: m for m in CF.schema()["objectius"]["metriques"]}
    m = per_nom["eps5_eps1"]
    paper = next(i + 1 for i, l in enumerate(linies) if '"eps5_eps1": ("q"' in l)
    assert m["linia"] != paper, f"la UI cita {CF.OBJECTIUS_PY}:{m['linia']} (la de PAPER) i no el registre"
    assert linies[m["linia"] - 1].startswith('    "eps5_eps1": ('), f"{CF.OBJECTIUS_PY}:{m['linia']}: {linies[m['linia'] - 1]}"
    assert m["sentit"] == O.PREGUNTES["eps5_eps1"]["sentit"] == "max"
    assert m["descripcio"] == O.METRIQUES["eps5_eps1"][2]
    assert m["decideix"] is True and "eps5_eps1" in O.MAI_AUTO and "eps5_eps1" not in O.SOROLL
    assert "eps5_eps1" not in CF.AUTO_NOMS and "eps5_eps1" not in CF.DEFECTE_NOMS
    # sobre la graella del paper (≤ E_max): amb la graella sencera de neudet no hi ha error; si en falta un punt, sí
    graella = list(O.GRAELLA_PAPER_MEV)
    assert CF._errors_paper(["eps5_eps1"], graella) == []
    sense = [g for g in graella if g != graella[O.GRAELLA_PAPER_MEV.index(1.0)]]
    assert "eps5_eps1" in CF._errors_paper(["eps5_eps1"], sense)[0]
    assert CF._errors_paper(["eps_mitja"], sense) == []
    # només comptador
    f = CF.schema()["objectius"]["cicle_nou"]["finalitats"]
    assert "eps5_eps1" in f["comptador"]["metriques"] and "eps5_eps1" not in f["espectrometre"]["metriques"]


def _pagina_filtra_soroll(s):
    """Executa amb node el que fa la pàgina amb AQUESTA taula de neudet: el soroll no surt a les tries d'objectiu ni
    a les informatives automàtiques, i no s'amaga si ja és escrit al formulari."""
    cap = INDEX[INDEX.index("const cObjT = "):INDEX.index("// La preferència per defecte")]
    opt = next(l.strip() for l in INDEX.splitlines() if l.strip().startswith("const opt = cur =>"))
    js = ("const CP = {schema: %s}; const escD = s => String(s);\n%s\n"
          "const T = CP.schema.objectius.cicle_nou, F = T.finalitats['comptador'], sor = cSoroll();\n%s\n"
          "const val = s => (opt(s).match(/value=\"([^\"]+)\"/g) || []).map(x => x.slice(7, -1));\n"
          "console.log(JSON.stringify({sor: [...cSoroll()], opt: val(''), ja_escrit: val('eps_gamma').includes('eps_gamma'), "
          "auto: cObjInfAuto({finalitat: 'comptador', objectius: [['eps_mitja', 'max'], ['cv', 'min']]}), "
          "selectes: [...new Set([...F.objectius.flat(), ...F.informatives.flat()]).values()].filter(n => sor.has(n))}));"
          % (json.dumps({"objectius": s}, ensure_ascii=False), cap, opt))
    d = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert d["sor"] == ["eps_gamma"]
    assert "eps_gamma" not in d["opt"], d["opt"]                       # els selectors d'objectiu i de restricció
    assert d["ja_escrit"] is True                                      # la UI no amaga el que ja hi ha escrit
    assert "eps_gamma" not in d["auto"], d["auto"]                     # `informatives: auto` com `normalitza` de neudet
    assert d["selectes"] == []                                         # ni per defecte als objectius ni a les informatives


def test_la_plantilla_amb_finalitat_espectrometre_rep_l_error_de_font_de_neudet_tal_com_es():
    """Divergència fixada (FONT-B): la plantilla c04_draft té la font a dins i el cicle nou ho rebutja. La UI no ho resol: mostra el
    missatge de neudet verbatim. Quan neudet (o Albert) decideixi la font per defecte, aquest test ha de canviar."""
    _neudet()
    from neudet.disseny.candidat import TEXT_FONT_DINS
    with pytest.raises(ValueError, match="font dins del bloc") as e:
        CC.objectius(CF.to_yaml(_form({"finalitat": "espectrometre"})), "S1")
    assert TEXT_FONT_DINS in str(e.value)
