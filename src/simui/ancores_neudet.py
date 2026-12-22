"""ancores_neudet.py — LINIES-ANCORA (coordinador 1-12): les referències `fitxer:línia` a neudet es **troben soles**.

Abans, cada `*_LINIA` de `campanya_form.py` era un número escrit a mà: neudet es movia i la UI citava una línia que ja no era la
seva (i els tests es trencaven). Ara cada constant té una **àncora**: el fitxer de neudet i una (o una cadena de) expressió regular
que identifica la línia. Al carregar el mòdul, `campanya_form` en resol el número llegint neudet (`aplica`); el número escrit a
mà només és el valor de reserva quan neudet no és present (la UI no inventa res: sense neudet no hi ha res a citar, i els tests
que ho necessiten es salten).

Regles de l'àncora
------------------
- Una àncora és una tupla de regexs. La primera es busca des del principi del fitxer; cada següent, **a partir de la línia
  següent** a la trobada; la línia de l'àncora és la de l'última. Així «un sol `tipus` a la tongada» es distingeix entre el
  tPE i el C1 anclant-lo darrere del seu ⛔ de context.
- Una àncora **troba la primera línia que hi encaixa**; el test (`tests/test_linies_ancora.py`) a més exigeix que la UI citi
  exactament aquesta línia, que cada `*_LINIA` de la UI tingui àncora, i que si neudet s'enlaira unes línies totes les referències
  se'n vagin amb ell (zero manteniment).
- Si el text ja no hi és a neudet, l'àncora no es resol: `resol` la deixa a `None` i `campanya_form.schema()` peta dient on
  buscar (`neudet ha canviat: …`), com sempre. Mai s'inventa una línia.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

#: directoris de neudet (relatius a l'arrel), com `campanya_form._DIS`
DIS = ("src", "neudet", "disseny")
CONTRACTES = ("docs", "site", "contractes")
SCRIPTS = ("scripts", "disseny")
#: els documents del banc C-FAST (LAB-CFAST): aquí viuen els veredictes que la UI cita literals.
ESPECTRO = ("docs", "site", "espectrometria")

Anc = Tuple[Tuple[str, ...], str, Tuple[str, ...]]          # (directori, fitxer, cadena de regexs)

_CTX_TPE = r"demana `domini\.tpe` i `domini\.col_locacio`"
_CTX_C1 = r"demana `domini\.c1`"
_TIPUS = r"un sol `tipus` a la tongada"
_EIX_Z = r"només eix z"


def _d(fitxer: str, *patrons: str) -> Anc:
    return (DIS, fitxer, tuple(patrons))


def _e(fitxer: str, *patrons: str) -> Anc:
    """Una àncora dins de `docs/site/espectrometria/` (els documents del banc C-FAST)."""
    return (ESPECTRO, fitxer, tuple(patrons))


#: constants escalars `*_LINIA` de `campanya_form` → àncora
ANCORES: Dict[str, Anc] = {
    "FORAT_ALT_LINIA": _d("fitxa.py", r"^FORAT_ALTERNATIVA = \["),
    "FORAT_LINIA": _d("candidat.py", r"def violacions_forat"),
    "EXTRES_10A_REFLECTORS_LINIA": _d("fitxa.py", r'^\s*\("domini\.bloc\.reflectors", '),
    "EXTRES_10A_BARRES_LINIA": _d("fitxa.py", r'^\s*\("domini\.bloc\.barres", '),
    "FORMES_FORAT_LINIA": _d("candidat.py", r"^FORMES_FORAT = "),
    "PARELLA_LINIA": _d("generadors.py", r"def _parella_anell"),
    "TPE_CTX_LINIA": _d("generadors.py", _CTX_TPE),
    "TPE_MOSTRES_LINIA": _d("generadors.py", r"cal `seleccio: \{mostres: N\}`"),
    "TPE_LLAVOR_LINIA": _d("generadors.py", r"seleccio\.llavor %s"),
    "TPE_TIPUS_LINIA": _d("generadors.py", _CTX_TPE, _TIPUS),
    "TPE_EIX_LINIA": _d("generadors.py", _CTX_TPE, _EIX_Z),
    "TPE_FITXA_LINIA": _d("fitxa.py", r'font == "tpe_lliure"'),
    "C1_NZ_LINIA": _d("malla_peces.py", r"^NZ_C1 = "),
    "C1_CLAUS_LINIA": _d("malla_peces.py", r"^CLAUS_C1 = "),
    "C1_CLAUS_BASE_LINIA": _d("malla_peces.py", r"^CLAUS_BASE = "),
    "C1_VALIDA_LINIA": _d("malla_peces.py", r"def violacions_c1_yaml"),
    "C1_CTX_LINIA": _d("generadors.py", _CTX_C1),
    "C1_TIPUS_LINIA": _d("generadors.py", _CTX_C1, _TIPUS),
    "C1_EIX_LINIA": _d("generadors.py", _CTX_C1, _EIX_Z),
    "C1_FITXA_LINIA": _d("fitxa.py", r'font == "c1"'),
    "PECES_CLAUS_LINIA": _d("peces.py", r"^CLAUS_PECES = "),
    "PECES_VALIDA_LINIA": _d("peces.py", r"def violacions_peces_yaml"),
    "PECES_CTX_LINIA": _d("generadors.py", r"`posicions\.font: peces` demana `domini\.peces`"),
    "PECES_FITXA_LINIA": _d("fitxa.py", r'font == "peces"'),
    "PARELLA_FALTA_LINIA": _d("fitxa.py", r'a\.get\("parella"\) and a\.get\("espai_parella_cm"\) is None'),
    "PARETO_ARRELS_LINIA": _d("campanya.py", r"ob\.pareto\[-1\], ob\.pareto\[0\]"),
    "GRAELLA_PAPER_LINIA": _d("objectius.py", r"^GRAELLA_PAPER_MEV"),
    "PAPER_LINIA": _d("objectius.py", r"^PAPER = "),
    "MAI_AUTO_LINIA": _d("objectius.py", r"^MAI_AUTO = "),
    "PUNTS_PAPER_LINIA": _d("objectius.py", r"def _punts_paper"),
    "AUTO_LINIA": _d("objectius.py", r'\.pareto\] \+ \[r\.get\("maxim"\), r\.get\("sobre"\)\]:'),
    "SENTITS_LINIA": _d("objectius.py", r'1 if s == "max" else -1'),
    "PESOS_DEFECTE_LINIA": _d("objectius.py", r'cfg\.get\("pesos", "uniforme"\)'),
    "ENERGIES_LINIA": _d("objectius.py", r'sel == "totes"'),
    "GRAELLA_LINIA": _d("objectius.py", r"ha d'estar dins de la graella del domini"),
    "K_SIGMA_LINIA": _d("objectius.py", r'self\.k_sigma = float\(cfg\.get\("pareto_k_sigma"'),
    "ERR_GRUPS_CAL_LINIA": _d("objectius.py", r"err_grups: cal objectius\.grups_MeV"),
    "RESTRICCIO_LINIA": _d("objectius.py", r'cfg\.get\("restriccio"\)'),
    "DEFECTE_NOMS_LINIA": _d("objectius.py", r'cfg\.get\("metriques"'),
    "FINALITATS_LINIA": _d("objectius.py", r"^FINALITATS: Dict\[str, dict\] = \{"),
    "TAULA_LINIA": _d("objectius.py", r"def taula_objectius\(\)"),
    "CERCA_DEFECTE_LINIA": _d("cerca.py", r'spec\.get\("tipus", "exhaustiva"\)'),
    "CERCA_EXEC_DEFECTE_LINIA": _d("campanya.py", r'e\.get\("cerca", \{"tipus": "exhaustiva"\}\)'),
    "XARXA_DEFECTE_LINIA": _d("campanya.py", r'av_cfg\.get\("xarxa"'),
    "MODE_DEFECTE_LINIA": _d("campanya.py", r'av_cfg\.get\("mode"'),
    "CD_MODE_REGLA_LINIA": _d("campanya.py", r'\(mode != "continu" or xarxa != "B1"\)'),
    "GEOM_VECT_LINIA": _d("campanya.py", r'av_cfg\.get\("geom_vect"'),
    "ELASTIC_KIN_MODES_LINIA": _d("avaluador.py", r"^ELASTIC_KIN_MODES = "),
    "ELASTIC_KIN_YAML_LINIA": _d("campanya.py", r"def elastic_kin_yaml"),
    "XARXA_PER_ENERGIA_LINIA": _d("campanya.py", r"def xarxa_per_energia_cfg"),
    "CD_FRACCIO_LINIA": _d("candidat.py", r"cd_fraction fora de"),
    "CD_ARC_LINIA": _d("candidat.py", r"cd_arc_deg fora de"),
    "FONT_LINIA": _d("candidat.py", r"font: \{tipus: iso, pos_cm"),
    "EIX_DEFECTE_LINIA": _d("candidat.py", r'font\.get\("eix", "z"\) == t\.eix'),
    "NOTA_LINIA": _d("campanya.py", r'"\*\*Què:\*\* %s'),
    "SLOTS_PAS_LINIA": _d("generadors.py", r'pas = spec\.get\("pas", 1\)'),
    "COMPOSICIO_DE_LINIA": _d("campanya.py", r'"composicio" in b'),
    "TUB_SOL_LINIA": _d("campanya.py", r'self\.geometria == "tub_sol"'),
}

#: constants-diccionari `*_LINIA` {clau: línia}: la plantilla de l'àncora porta `{k}` (la clau, escapada)
ANCORES_CLAU: Dict[str, Anc] = {
    # el registre: «    "eps_mitja": (…» — exactament 4 espais: `PAPER` també obre una línia amb «"eps5_eps1": (…» (neudet
    # cceb0837, línia 36) i `\s+` agafava aquella, no el registre.
    "METRIQUES_LINIA": _d("objectius.py", r'^    "{k}":\s*\('),
    "PESOS_LINIA": _d("objectius.py", r'w == "{k}"'),
    "CERQUES_LINIA": _d("cerca.py", r'registra\("{k}"\)'),
    "XARXES_LINIA": _d("avaluador.py", r"if xarxa not in \("),
    "MODES_LINIA": _d("avaluador.py", r"if mode not in \("),
}

#: camps de la cerca: la clau llegida (`spec.get("n"…)` / `spec["mostres"]`) dins del seu `@registra("<tipus>")`
ANCORA_CERCA_CAMP: Tuple[str, str] = (r'registra\("{tipus}"\)', r'spec(?:\.get\(|\[)"{clau}"')
#: camps d'avaluació: `av_cfg.get("<clau>"…)` a campanya.py
ANCORA_AVALUACIO_CAMP: Anc = _d("campanya.py", r'av_cfg\.get\("{k}"')


#: Les àncores del annex C-FAST (LAB-CFAST, 21-12-2026): els veredictes que la Galeria i les vistes de
#: Fiabilitat i Espectrometria citen **literals**. Cadascuna és una frase real del document, no un número
#: escrit a mà: si neidet mou el paràgraf, `resol_cfast` en troba la línia nova sola (i si el text ja no hi
#: és, queda a `None` i la vista diu que la citació ja no es pot fer — mai se'n inventa una).
ANCORES_CFAST: Dict[str, Anc] = {
    "L1B_RETIRA": _e("ESP3_CFAST_L2b.md", r"^La correcció \[L1b\].*retira el 0/134"),
    "L1_0_134_TAUTOLOGIC": _e("ESP3_CFAST_L2b.md", r"El 0/134 és tautològic i no valida cap interpolació"),
    "L1_NO_INFORMA": _e("ESP3_CFAST_SIGINT.md", r"El \*\*0/134 de L1 no informa\*\*"),
    "CAMPS_RETIRATS": _e("ESP3_CFAST_SIGINT.md", r"Camps `sigint_domina` i `B_domini_amb_sigint`"),
    "BUIT_0_1_0_5": _e("ESP3_CFAST_L2b.md", r"^En uniforme D=4\. Al buit 0,1–0,5"),
    "TRAM_FEBLE": _e("ESP3_DISSENY_INVERS.md", r"Tram feble: 0,1–0,5 MeV"),
    "DISSENY_TALLS": _e("ESP3_DISSENY_INVERS.md", r"incorporar talls XY, XZ i YZ"),
    "DISSENY_CAPES": _e("ESP3_DISSENY_INVERS.md", r"Mapes de resposta absoluta, contrast espectral"),
    "DISSENY_CONTRACTE": _e("ESP3_DISSENY_INVERS.md", r"Neudet calcula; SimUI llegeix"),
    "DISSENY_PREVIST": _e("ESP3_DISSENY_INVERS.md", r"el guany previst i el mesurat"),
    "PRE_B2_EXTREMS": _e("ESP3_CFAST_PRE_B2.md", r"arriba a \*\*315,12 MeV\*\*"),
    # Les ordres que el propi document dona a SimUI per a la vista d'espectrometria: es citen literals perquè
    # la UI no assoleli «el coeficient de soroll és una σ d'una exposició» ni retalli els extrems.
    "PRE_B2_COEF": _e("ESP3_CFAST_PRE_B2.md", r"`coef_sigma` és el coeficient de soroll definit al protocol"),
    "PRE_B2_LIMIT_SEPARAT": _e("ESP3_CFAST_PRE_B2.md", r"Mostrar `limit_ajust` separat del coeficient observat"),
    # la frase va partida per el salt de línia del markdown: s'ancora a la meitat que no es parteix.
    "PRE_B2_AGGREGACIO": _e("ESP3_CFAST_PRE_B2.md", r"sobre plecs abans del resum"),
    "PRE_B2_LI_PENDENT": _e("ESP3_CFAST_PRE_B2.md", r"marcar Li pendent i la resta provisional"),
    "PRE_B2_JUDICI": _e("ESP3_CFAST_PRE_B2.md",
                        r"No es pot traslladar el judici del comptatge a l'espectrometria"),
    # El pas «Demo» del laboratori (ESP3-DISS-F01): les dues frases de la §9.3 que la taula cita literals —
    # què és O i què no demostra el demo. Es citen, mai no es copien a la UI.
    "DEMO_O_MEV": _e("ESP3_DISSENY_INVERS.md", r"^O en MeV; menys és millor"),
    "DEMO_QUENOC": _e("ESP3_DISSENY_INVERS.md", r"^\*\*Què no demostra\.\*\*"),
}


def resol_cfast(root: Union[str, Path]) -> Dict[str, Optional[int]]:
    """Les àncores del annex C-FAST resoltes contra l'arbre de neudet a `root`: {identificador: línia | None}."""
    root = Path(root)
    cache: Dict[Any, List[str]] = {}
    return {nom: linia_de(_llegeix(root, d, f, cache), pats) for nom, (d, f, pats) in ANCORES_CFAST.items()}


def _regex(patro: str, **subst: str) -> str:
    for k, v in subst.items():
        patro = patro.replace("{" + k + "}", re.escape(v))
    return patro


def linia_de(lines: Sequence[str], patrons: Sequence[str]) -> Optional[int]:
    """La línia (1-based) de l'àncora dins `lines`, o None si el text ja no hi és (vegeu el docstring del mòdul)."""
    i = 0
    trobada = None
    for rx in patrons:
        c = re.compile(rx)
        for j in range(i, len(lines)):
            if c.search(lines[j]):
                trobada = j
                i = j + 1
                break
        else:
            return None
    return None if trobada is None else trobada + 1


def _llegeix(root: Path, dir_: Tuple[str, ...], fitxer: str, cache: Dict[Any, List[str]]) -> List[str]:
    k = (dir_, fitxer)
    if k not in cache:
        cache[k] = root.joinpath(*dir_, fitxer).read_text(encoding="utf-8").splitlines()
    return cache[k]


def resol(root: Union[str, Path], cerca_camps: Dict[str, List[Dict[str, Any]]],
          avaluacio_camps: Dict[str, Dict[str, Any]], claus: Dict[str, Sequence[str]]) -> Dict[str, Optional[int]]:
    """Totes les àncores resoltes contra l'arbre de neudet a `root`: {identificador: línia | None}.

    Identificadors: `NOM_LINIA`, `NOM_LINIA[clau]` (diccionaris), `CERCA_CAMPS[tipus.clau]`, `AVALUACIO_CAMPS[clau]`.
    `claus` dona les claus de cada diccionari (`{"METRIQUES_LINIA": [...], …}`)."""
    root = Path(root)
    cache: Dict[Any, List[str]] = {}
    out: Dict[str, Optional[int]] = {}
    for nom, (d, f, pats) in ANCORES.items():
        out[nom] = linia_de(_llegeix(root, d, f, cache), pats)
    for nom, (d, f, pats) in ANCORES_CLAU.items():
        for k in claus[nom]:
            out[f"{nom}[{k}]"] = linia_de(_llegeix(root, d, f, cache), [_regex(p, k=k) for p in pats])
    for tipus, camps in cerca_camps.items():
        for c in camps:
            out[f"CERCA_CAMPS[{tipus}.{c['clau']}]"] = linia_de(
                _llegeix(root, DIS, "cerca.py", cache),
                [_regex(p, tipus=tipus, clau=c["clau"]) for p in ANCORA_CERCA_CAMP])
    d, f, pats = ANCORA_AVALUACIO_CAMP
    for k in avaluacio_camps:
        out[f"AVALUACIO_CAMPS[{k}]"] = linia_de(_llegeix(root, d, f, cache), [_regex(p, k=k) for p in pats])
    return out
