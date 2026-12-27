# La UI de simphy (consola web)

**Estat (2026-10-26):** dues pestanyes: **Simulació** (la de la demo) i **Neudet**. Neudet té tres
nivells dins la mateixa pantalla: campanyes (llista + formulari de proposta o vista), el full d'un
candidat (visor, resultats per tub, Tanteja, inputs dels quatre codis) i el disseny solt («Obre un
disseny»: fonts, editor d'anells, comparació). Els enllaços antics (`#campanya`, `#campanyes`,
`#disseny`, `#resultats`) obren el nivell que els tocava. Pendent: U6, la prova a railab amb el model local.

```bash
python scripts/ui/serve.py              # http://127.0.0.1:8765  (--host, --port)
# Agents: proveu sempre amb http://127.0.0.1:8765 (permès sense preguntar a .claude/settings.json); l'IP de la xarxa (192.168.…) és només per a Albert.
```

## D'on surt

Es va fer per a la demo del 2026-09-26 al checkout principal de railab i **no es va
pujar mai a git**. Es va recuperar tal com era en dos passos:

- `docs/site/proves/2026-10-26_recupera_ui.md`: `scripts/ui/serve.py`, copiat byte a byte.
- `docs/site/proves/2026-10-26_recupera_ui_2.md`: el que la UI necessitava i també era
  sense commit. Són 18 fitxers modificats i 15 de nous: `factory.retarget`,
  `agent/assess.py`, `readiness.py`, els seus tests i `tests/test_ui_serve.py`.

El pedaç s'aplica sense conflictes sobre la branca de desenvolupament. A railab, un test
de la UI fallava (`mcnp` rebutjava `un_perp_detector`); aquí passa. Si torna a fallar
a railab, el sospitós és l'entorn (biblioteques de MCNP), no la UI.

## Com està feta

| peça | què fa |
|---|---|
| `src/simphy/ui/api.py` | el que la pàgina demana: `meta`, `render_one`, `render_all`, `llm_status`, `ask` |
| `src/simphy/ui/server.py` | `http.server` de la stdlib; rutes `/`, `/api/meta`, `/api/llm`, `/api/render`, `/api/ask` |
| `src/simphy/ui/static/index.html` | la pàgina, sense passos de construcció |
| `scripts/ui/serve.py` | només l'arrenca |
| `tests/test_ui_serve.py` | la pàgina i `gen.py` donen el mateix, exemple per exemple i codi per codi |

**La regla que la manté prima:** la UI **importa, no implementa**. Les opcions, els
materials, els detectors i el resultat surten de `mcgen`. Si cal escriure una línia de
física, va a `src/simphy/mcgen/` amb el seu test. Sense dependències externes.
No executa simulacions ni escriu fitxers.

## Pestanyes

```
 ┌──────────────┬──────────────────────────────────────────────────────────┐
 │ Simulació    │ Neudet: campanyes · full del candidat · disseny solt     │
 └──────────────┴──────────────────────────────────────────────────────────┘
```

### 1 · Simulació (la consola actual)

Un formulari o un prompt genera un `SimRequest` i en surten els decks dels quatre codis,
amb el `lint` i, quan cal, el rebuig amb el motiu. No canvia.

### 2 · Disseny de detectors (F1)

Les tres entrades porten al mateix **JSON de disseny** (`src/simphy/mcgen/design.py`):

- **prompt** en paraules (`agent/design_prompt.py`, el que es va provar a P4);
- **per defecte o de campanya**: es carrega c03 o el `campanya.yaml` de neudet, i es pot
  editar amb el formulari dels anells (r, n, φ, tipus, z, Cd) o directament el JSON;
- **un `.dat` de neudet** (`design.from_neudet`).

A cada canvi:

1. es verifica (`design.violations`, que crida `neudet.disseny`) i es veuen els errors;
2. es redibuixa el visor XY/XZ (`design_view`);
3. es poden baixar el `.dat` i el `.json` de neudet (bit a bit) i els decks dels 4 codis.

**«Tantejar»** vol dir partir d'un disseny, retocar-lo (moure un anell, canviar un tub)
i veure'l al costat de l'original: les dues geometries i les violacions de cadascun.

Rutes previstes: `/api/design/meta` (campanyes i tipus de tub del catàleg),
`/api/design/check`, `/api/design/view`, `/api/design/export`, `/api/design/ask`.

**Abans cal un pas:** la lògica de decks del disseny és a `scripts/mcgen/design.py`. Ha
de passar a `src/simphy/mcgen/` perquè la UI la pugui importar.

### 3 · Resultats (F2)

Es llegeixen els resultats d'un disseny, **sense calcular-los ni copiar-los**:

- de **neudet**: comptes i ε per tub, Pareto de la campanya, fitxes de referència;
- de **simphy**: les tirades dels quatre codis, quan n'hi hagi, en el format comú de F2.

Al visor, cada tub es pinta pel seu valor (ε o comptes). Al costat hi ha la taula per
tub i per codi, amb la provenance de cada xifra. **Una xifra sense provenance no es mostra.**

Dependència: **F2 és el format comú de resultats per tub**, i l'ha de fixar neudet. Fins
llavors, aquesta pestanya només pot llegir el que neudet ja publica.

### 4 · Estructura de l'etapa: tongades (GEN-U-UI, contracte v1.3 §10)
Una etapa és una o més **tongades**; cada una és **on són els tubs × què són els tubs → quins candidats es proven**.
- **On són els tubs** (font): `punts` (posicions fixes x, y, z), `malla` (quadrada, hexagonal o polar; `k` tubs per candidat, k = 1 és un tub a cada punt),
  `anells` (r, n, φ: valor, llista o rang) o `dat` (un candidat fix). Un punt o un anell pot tenir «atributs propis» que sobreescriuen els de la tongada.
- **Què són** (tipus, Cd, eix): un valor o un ventall; amb ventall, el `lligam` (global, grup o tub) diu com varia dins del candidat. La UI posa «global» quan un
  atribut passa a tenir diversos valors (la fitxa l'exigeix explícit).
- **Quins es proven:** exhaustiu, o `mostres` a l'atzar amb llavor; `max_candidats` (0 = sense límit).
- Diverses tongades per etapa (p. ex. una malla i uns anells): se sumen. El recompte de cada una és el de neudet (`generadors.recompte_etapa`): la UI no
  expandeix ni compta. «Comprova» afegeix, per tongada, generats, repetits, vàlids i descartats.
- **Yaml antics:** un `generador` (c01–c04) s'obre com a `tongades`, traduït per neudet (`tradueix_antic`): mateixos candidats i hashes (proves a `tests/test_flex_ui.py`).
  El yaml que s'hi desa porta `tongades`, sense els camps interns de la traducció.
- **Vista dels tubs:** el bloc de PE amb la font i, per cada tongada (un color), una combinació dels tubs; a `punts` es poden arrossegar. Orientativa (mida dels
  tubs no a escala); no valida res: ho fa «Comprova».
- **Tubs girats** (`eix` x o y): el visor els dibuixa com a rectangle a XY i, al tall XZ, com a franja (eix x) o cercle (eix y); la taula afegeix la columna «Eix».
  MCNP, OpenMC i FLUKA de simphy **refusen** els tubs girats (`exigeix_tubs_drets`); els fan Geant4 (app `detector`) i el motor de neudet.
- Proves: `tests/test_flex_ui.py`.

## Fora d'abast, de moment

- **Llançar simulacions des de la UI.** Les tirades llargues passen per runbooks a
  railab. Una cua des de la UI és una decisió a part (cost, seguretat).
- **Accés compartit.** Per defecte només la màquina local (`--host 127.0.0.1`). Obrir-la
  a la xarxa demana autenticació, i no n'hi ha.

## Resposta d'etapa i formulari congelat (RESP-UI, contracte v1.4 §11b i §12)
A la pàgina d'una campanya que no és proposta, cada etapa mostra: el `pla` del manifest («Per què aquesta etapa»), la resposta
(`resposta` del manifest o, si no hi és, `etapes/<etapa>/resposta.md`) renderitzada amb figures i taules, i enllaços a
`candidats.csv`, `resultats_tub.json` i `meta.json`. Si l'etapa no té resposta, ho diu. «Veu el formulari (congelat)» obre
el `campanya.yaml` amb el mateix formulari de definició, sense editar ni desar (només es pot triar l'etapa), i la certificació
de neudet al costat. La UI no en calcula res. El resum de la petició (§11b) hi surt quan neudet l'afegeixi al `comprova.json`.

## Etapes no declarades al yaml (UI-ETIQ-NO-DECL, contracte v1.27 §13c)
Després d'«Etapes», la pàgina pinta una secció a part, **«Etapes no declarades al yaml»**, amb els directoris
d'`etapes/` que tenen `candidats.csv` i que neudet no compta com l'execució d'una etapa declarada (ni la germana `_g4`
d'una declarada, ni un intent apartat). Qui els llista és **neudet**: la clau additiva `etapes_no_declarades` del
`campanya_ui.json`, construïda amb la **mateixa** `_etapa()` que les entrades del flux (decret `7585843`) i aquí
traduïda pel mateix camí §6b (`campanya_vista._de_6b_entrada`). La UI no n'endevina cap pel nom de la carpeta; amb un
neudet sense `_al_flux` peta dient on buscar-lo.

Cada targeta del cens porta l'etiqueta «etapa no declarada al yaml» i **no pinta cap bloc de Pareto**: les columnes de
Pareto es comparen només contra els `candidats.csv` del flux, per decret — fer-hi entrar el cens seria canviar un criteri
(l'Albert). Per això `c04_draft`, on l'única execució de `S1` és al cens, queda amb `S1` «encara no ha corregut» i els
candidats a la seva secció: mai fusionats amb el flux.

## Inventari de tubs (INV-UI, contracte v1.6 §10b)
Cada tongada de punts, malla o anells tria «Quins tubs hi ha»: **cada anell o punt diu el seu tipus** (com fins ara) o **un inventari de
tubs disponibles** (`inventari: {tipus: quantitat}`; tots s'hi fan servir, el total és el nombre de tubs). Amb inventari, a cada anell
o punt hi ha «tipus permesos» (tots marcats = sense restricció), la malla té `k` = total i els anells no porten `n_total`. El comptador
«assignats / total» avisa quan no quadra. El recompte surt de neudet; a les tongades amb inventari porta també la simetria
(abans → després, en paraules) i l'`avis` de `max_candidats` si cal triar `mostres`. El formulari ja no escriu `domini.tipus_tub`
(neudet el deriva dels tipus de les tongades), excepte en un yaml antic on alguna tongada deixa el tipus al domini: treure'l canviaria
els hashes.

## Vista lateral i dimensions del tub (VISTA-UI)
El visor del formulari mostra **alhora** (VISTA-3, sense desplegable) **de dalt (x, y) · lateral (x, z) · lateral (y, z)**, una al costat de l'altra (en pantalla estreta, una sota l'altra). Les vistes laterals dibuixen el bloc, el forat,
la font i cada tub (llargada total, clar, i zona activa, fosc) a la seva z; un tub d'eix horitzontal és un rectangle si és al pla de la
vista i un cercle si el travessa. Al full d'un candidat, el selector tria entre el tall XZ (y = 0) i el YZ (x = 0), que genera el
servidor (`design_view._svg_xz(v, "yz")`, girant x↔y). Al costat de cada selector de tub surten les mides aproximades
(Ø, llargada activa / total, pressió, paret), llegides de `tubs.json` i `tubGeneric.cc` per `campanya_form._mides_tub`.

## Resum, interpretació i confirmació (CONF-UI, contracte §13)
- **Formulari:** «Què vull saber» per etapa (`etapes.<e>.pregunta`) i el botó «Desa la proposta» / «Modifica la proposta».
- **Després de desar, i a la pàgina de la campanya:** el `resum_text` de neudet (pregunta, candidats per tongada, cribratge, frontera, Geant4, cost, avisos), tal com és.
- **Pàgina de campanya:** l'estat que diu neudet (`comprova.json.confirmacio`: si es pot córrer o no), el resum, la interpretació del planificador
  (`interpretacio` del manifest, el `PLA.md`) i, per a cada etapa declarada que encara no ha corregut, el seu «Per què».
- **Confirmar i congelar:** només amb l'estat `interpretada`. `POST /api/campanya/confirma {id, per}` crida `neudet.disseny.confirmacio.confirma`
  (escriu `confirmacio` amb hash del yaml i del PLA i `estat: confirmada`); la UI no calcula cap hash. El motiu d'un refús és el de neudet.
  Si després es toca el yaml o el PLA, neudet exigeix reinterpretar i reconfirmar.

## Afinar el formulari (UI-AFINA)

- **Un sol dibuix, sempre visible.** Les tres vistes (XY · XZ · YZ) són a dalt del formulari i s'hi queden mentre es baixa (`position: sticky`); ja no n'hi ha un segon dins de l'etapa. Amb recursos, dibuixa una **configuració d'exemple a l'atzar** (llavor `CP.llavor`): primer els tubs **fixats** de cada anell, després els anells de n fix, i els que queden van a anells lliures respectant els **tipus permesos**; a «punts» un tub per punt, a la malla k llocs triats. El color és del **tipus** de tub (el mateix a les tres vistes i a la llegenda), hi ha el text «exemple, no és cap candidat» i el botó **una altra**. Es refà a cada canvi del formulari. Un lloc sense tub (els possibles d'una malla) es dibuixa tènue.
- **La font no es mou per accident:** només s'arrossega amb el botó **mou la font** (queda marcat en vermell mentre és actiu); la posició es veu sempre en números.
- **Després de desar:** el botó passa a «Modifica la proposta» a l'acte, surt l'avís **⏳ Esperant resposta de neudet…** i la llista es refresca sola cada 30 s; quan la campanya deixa de ser `proposta`, apareix «Veu la interpretació i confirma». També passa en obrir una proposta que encara no ha estat interpretada.
- **`verificacio.hits`** és editable (`all` / `detect`): és l'únic camp de verificació que neudet llegeix. `quants` i `n_per_energia` segueixen de lectura (veure AFINA-N de neudet).
- **`que:`** és una nota de l'usuari, no la pregunta: una proposta nova no hereta el `que:` de la plantilla (`cSenseQue`), i el camp es diu «nota teva (opcional; NO és la pregunta)».
- **Punts amb posició variable (PUNTS-V de neudet):** a cada punt, x, y i z són **un valor, una llista o un rang** (de–a amb pas); l'eix és per punt. El dibuix en tria una combinació; només s'arrossega un punt amb x, y, z fixos. El formulari valida amb `_errors_rang`, com els anells.
- **Cost gran (AFINA-N):** si `comprova.json` porta `opcions_cost`, es mostra en vermell «massa gran per a un tanteig» amb les opcions tal com les dona neudet. **Encara no n'hi ha cap a neudet** (el format no està escrit al contracte): la UI mostra el que arribi, sense inventar-ne les claus.

### Dibuix a escala i mides reals dels tubs
- **Mides reals:** la llargada total d'un tub és la que neudet fa servir per col·locar-lo (`candidat.DIMS`: radi exterior i extensió en z de TOT el tub; 68 cm el LND-252285), no la de la paret d'acer (63,72) ni la del gas actiu (60). El selector diu «TUB SENCER Ø × L cm (el que ha de cabre) · gas actiu · paret · pressió» i la llegenda del dibuix porta les mateixes mides.
- **Una escala:** XY, XZ i YZ es dibuixen amb els mateixos px per cm (`cVistaDims`: `D.k`), i cada una porta les cotes del bloc. El text sota els dibuixos diu «1 cm = X px». El full del candidat (dibuix del servidor, `design_view.py`) encara té l'escala de cada vista pel seu compte.

### Escala comuna al full del candidat i visor 3D (VISTA-3D)
- **Full del candidat:** XY, XZ i YZ surten amb els mateixos px per cm (`design_view.escala_comuna`, la mínima de les tres), amb el bloc escrit a cada vista («bloc 30 × 30 × 80 cm · 1 cm = 5,66 px») i les cotes de sempre (eixos amb marques i barra de 10 cm). La pàgina les encongeix TOTES amb un sol factor si no hi caben (`dEscalaComuna`).
- **Visor 3D isomètric** (formulari i full, el mateix codi `v3dSvg`, SVG pla sense llibreries): bloc, forat, font, eixos x/y/z i cada tub com a cilindre a mida real (clar: el volum que ocupa; fosc: el gas actiu), amb el seu eix. Es gira arrossegant i el doble clic restableix. L'escena és dades: `cEscena` al formulari i `design_view.escena` al servidor (`escena` al `preview`).
- **El dibuix enganxat a dalt** només s'enganxa en finestres grans (≥ 1000 × 760 px); en una de petita, les vistes apilades taparien el formulari.

## Objectius: finalitat primer (OBJ, contracte neudet §14, v1.8)
El bloc «Objectius» del formulari és numerat i surt de la taula de neudet (`neudet.disseny.objectius.taula_objectius`, a `schema.objectius.cicle_nou`):
**1 Finalitat** (comptador · espectròmetre, amb la frase de neudet) · **2 Què decideix** (1–3 objectius de la finalitat; el sentit i la pregunta
que responen, de la taula) · **3 Què s'informa** (plegat; automàtiques per defecte, o triades) · **4 Com es tria** (valors de c de l'ε-restricció
i restriccions dures opcionals) · **5 Com es pondera l'energia** (per dècada, uniforme o espectre de l'aplicació; energies de l'objectiu; a
l'espectròmetre, els paràmetres amb el valor per defecte visible). Fora la llista plana de 14 mètriques.
- Una proposta nova és del cicle nou (comptador per defecte). Una campanya d'abans (sense `finalitat`) mostra què fa en una frase i es pot passar al
  cicle nou triant una finalitat; si no, es desa tal com era.
- En viu, `/api/campanya/objectius` (`campanya_check.objectius`) diu com ho entén neudet i els seus avisos: un error (p. ex. espectròmetre amb un
  sol canal: «amb un sol canal no es pot dir l'energia…») en vermell, un avís en groc. En desar, els mateixos avisos surten del `comprova.json`.
- `to_yaml` en valida la forma amb `FINALITAT_METRIQUES` (la taula de neudet, comprovada a `schema()`); el que vol dir, ho diu neudet.


### El dibuix d'exemple diu si neudet el rebutja (UI-DIB2)
- **Les tres llargades,** amb el nom: al selector de tubs, «tub sencer (envolupant del catàleg: la que ha de cabre) Ø × L cm · gas actiu · paret» (`candidat.DIMS`, `DC.TUBE_TYPES`); el dibuix usa la primera (la mateixa que fa servir neudet per decidir si cap).
- **Validació per neudet:** els tubs de l'exemple (`/api/campanya/exemple`, `campanya_check.exemple`) passen per `candidat.violacions` amb el bloc, les restriccions i la font de la campanya; la UI no calcula res. Els tubs rebutjats surten **en vermell** a les tres vistes i al 3D, numerats, i sota el dibuix hi ha el motiu de neudet («tub 2 més llarg que el bloc», «tubs 1 i 2 se solapen»…). Si el formulari té errors, ho diu en lloc de validar. Cas de prova: c0_2t0611 amb el bloc a 30 × 40 × 80 i `lnd_2523` amb eix y.

### Criteris: tornar a presentar els candidats d'una etapa (REAVALUA-UI, passos 1 i 2)
- **Només lectura.** A cada etapa executada, el plegable «Criteris» torna a ordenar els candidats amb altres criteris, sense simular ni escriure res: els números ja són al `candidats.csv`. Edites què decideix la frontera (mètriques i sentit), la k·σ, l'ε-restricció (de més X amb Y ≤ c, i els valors de c) i les restriccions dures; la taula de guanyadors i la frontera es refan a l'instant. Un guanyador que canvia respecte als de la campanya porta l'etiqueta «canvia»; «torna als criteris de la campanya» ho restableix.
- **La selecció és de neudet** (`rang_pareto`, `frontera_robusta`, `epsilon_restriccio`, `Objectiu.compleix`); simphy només les crida (`campanya_reselecciona.py`, `POST /api/campanya/reselecciona`). Amb els criteris de la campanya surt exactament el que va escriure neudet al `resum.md` (test bessó a totes les etapes comparables).
- **Sempre visible:** els criteris aplicats i si són els de la campanya, i els avisos: només compten els candidats que la cerca va avaluar fins al final (els de cribratge descartats no hi són), i si falten les columnes `_sig` la frontera és la de Pareto sense soroll.
- **Pendent:** el gràfic ε̄–cv amb els c movibles (pas 3) i la marca de verificat/nou a Geant4 (quan neudet tingui SEL-PKG).

## Cada número amb la seva fórmula (FORM-UI, contracte §15)
- **Les fórmules són de neudet, la UI no n'escriu cap.** Les de les mètriques surten d'`objectius.taula_objectius()` (`formules_metriques` a la vista de la campanya); les dels resultats, de `neudet.disseny.formules.formules_etapa` (les mateixes que neudet escriu al camp `formules` del manifest; es criden aquí perquè valen també per a les etapes que encara no el porten, `GET /api/campanya/formules`).
- **Formulari:** cada mètrica (objectius, informatives, la preferència de l'ε-restricció i les restriccions dures) mostra la seva fórmula al costat.
- **Resultats, taula de l'etapa:** cada capçalera de mètrica porta la fórmula (en passar-hi per sobre) i hi ha el plegable «Fórmules de les columnes».
- **Resultats, «Com s'han calculat les xifres»:** per etapa, les fórmules generals (ε = C/N, σ = √(ε(1−ε)/N), per tub…) i, d'un candidat triat, una taula per energia amb els valors d'aquella tanda: «ε = C/N = 1253947 / 2000000 = 0,627». Amb la font a fora o amb convergència, hi surten també f, G, σ/ε i N necessària quan neudet els dona.
- **Panell Criteris:** les capçaleres de la taula de guanyadors i de la frontera, i el plegable «Fórmules d'aquestes mètriques».
- **Pendent:** el resum de la petició i `resposta.md` ja porten les fórmules que hi escriu neudet; als dibuixos de la fitxa del candidat no n'hi ha.


## Campanya de diagnòstic (DIAG-UI, contracte §18)

Una opció **permanent** del mètode: provar el que encara no està certificat sense barrejar-ho amb el certificat.

- **Formulari** (bloc «Energies i tubs»): casella **«Diagnòstic (fora del domini validat; no citable)»** → `domini.diagnostic: true`.
  Activada, les energies **per sobre del màxim** del domini deixen de ser error (en vermell discontinu); per sota del mínim continua
  sent «prohibit», com a `fitxa.py`. El límit el publica neudet: `validacions.json → domini.energies_MeV.max_diagnostic` (12 MeV, DIAG-UI2); per sobre, error en paraules. Sense aquest camp no es deixa passar res (no s'inventa cap límit).
- **Ckpts**: un selector per material, amb la llista que neudet resol: els directoris de `<simnet>/data/material/<M>/ckpt/neutro/*/ckpt_final.pt`
  (`campanya_form.ckpts_disponibles`; BASELINE primer). Els que es deixen a BASELINE no s'escriuen. S'escriuen a `avaluacio.ckpts`, només amb
  diagnòstic (si es desmarca la casella, desapareixen) i el formulari para un nom que neudet no trobaria.
- **Avís vermell fix** («diagnòstic, no citable», o el text de neudet si el porta `comprova.json`/manifest): a la pàgina de la campanya, al resum
  de què entén neudet, a cada taula de xifres (campanya i resultats) i com a etiqueta a les targetes. La vista (`campanya_vista._diagnostic`)
  i les entrades de resultats (`results_tub.diagnostic_de`) només LLEGEIXEN el yaml, el manifest i `meta.json` (`extra.diagnostic`).
- Tests: `tests/test_diag_ui.py` (inclou el bessó: la plantilla no porta `diagnostic` i continua passant).


## Pestanya «Inventari de tubs» (INVENTARI-UI, coordinador 2026-11-25)

No és l'«inventari» de l'apartat de dalt (INV-UI, contracte v1.6 §10b), que és quants tubs de cada tipus posar en una tongada:
aquesta és una **pestanya de dalt a part** per consultar l'inventari físic dels tubs d'He-3 del laboratori.

- **La font és neudet, i no se'n copia res**: `disseny/inventari/inventari_tubs.json` (per `NEUDET_ROOT`), que fa
  `scripts/inventari/extreu_tubs.py` a partir de l'Excel. Es torna a llegir a cada visita; `tubs` i `resum` surten **tal com són al
  JSON** — la UI no recompta, no reetiqueta i no interpreta res (`src/simui/inventari.py`). Si el mirall de neudet és vell i el JSON
  no hi és, la pàgina ho diu amb el camí i la comanda que el torna a fer (400), no una taula buida.
- **1 · Resum**: la taula `resum` de neudet (tub del catàleg × lloc × n), sencera. Prémer un tub del catàleg filtra la llista per
  aquell tub (els altres filtres, a zero; «treure el filtre» a sota de la xifra).
- **2 · Llista**: una fila per tub, amb les columnes de l'Excel (`fila_excel`, `model_excel`, `item`, `serial`, `lloc`, `propietari`,
  `comentari`, `cataleg`, `cataleg_via`) amb les etiquetes del mateix JSON. Filtres per **model** i per **lloc**, amb les opcions que
  surten de les dades (no una taula a part). A dalt de la taula, «N de M **files**»: mai «N tubs», perquè un serial pot estar repetit.
- **3 · Serial repetit**: la fila es pinta en vermell fluix (`tr.i-rep`) i la cel·la del catàleg porta l'etiqueta «serial repetit».
  Les files les marca neudet (`serial_repetit`); la UI no en detecta cap de nova.
- **4 · `cataleg_via` «interpretat…»**: surt el **text sencer**, tal com és al JSON, amb l'etiqueta «interpretat». No s'escurça ni se'n
  fa un resum.
- **5 · La fitxa de cada tub del catàleg** — la convenció és de neudet (`docs/site/detector/certificacio_tubs.md:51`: «la marca de
  validat es llegeix sola de `validacions.json`, i el `document` hi enllaça»). Per això la fitxa és
  `validacions.json → entrades["tub:<cataleg>"].document`, i només s'enllaça si el camí és **un fitxer dins de neudet** (el § de la
  secció, si el porta, es mostra; l'enllaç és al fitxer). Una carpeta o una llista de camins no és un fitxer: no hi ha enllaç i la
  pantalla diu per què, amb l'estat i la data de l'entrada quan els porta. S'hi obre al visor de només lectura (`#fx`), amb el camí
  absolut i la data a dalt.
- **Només lectura**: un sol GET per ruta (`/api/inventari/tubs`, `/api/inventari/fitxa`), cap POST i cap camp d'edició. `/api/inventari/fitxa`
  no accepta el camí que vulgui la pàgina: només els que `inventari.fitxes()` ha donat; qualsevol altre, 403.
- **Bessó**: `tests/test_inventari_tubs_ui.py`, amb el JSON real de neudet (files i textos `interpretat` idèntics, resum que quadra
  amb la llista, cada tub del catàleg amb la fitxa resolta o amb el motiu escrit, els 403, i els recomptes dels filtres i les marques calculats a Python i mirats
  amb node sobre les funcions de la pàgina, que és com es comprova també que cada tub amb fitxa enllaça i cada tub sense la té escrita).


## Malla 3D de peces: `domini.c1` i la font `c1` (MB10A-C1, coordinador 2026-11-30; neudet 55be2999)

La UI no calcula res: les claus, `nz`, els materials i els 16 patrons surten de `neudet.disseny.malla_peces` (`schema().c1`), i el que és
vàlid ho diu `violacions_c1_yaml`. Sense un neudet amb `malla_peces.py`, `schema().c1` és `None`, el formulari ho diu (cal 55be2999 o
posterior) i les campanyes sense `domini.c1` van com abans.

- **Model**: una columna de tPE té 7 llesques de 10 cm (`nz`, `dz_cm`); cada cel·la és peça (`PE`) o buida (`Air`). El patró és de
  **4 decisions** (centre, ±1, ±2, ±3) → **16 patrons z-simètrics** (`1101011`: 1 = peça, 0 = buit, centre k=3). **El mateix patró s'aplica a
  tota una òrbita D2**, de manera que les variants són 16^òrbites.
- **Formulari («Domini»)**: `domini.c1` editable: `font`, `nz`, `dz_cm`, `materials`, i per cada base `font`, `de`, `variant` (de
  `domini.tpe.variants`), `buit_parella_cm` i les òrbites (`tipus` g|x|y, `x`, `y`, `rot` 0|90). Afegeix/treu bases i òrbites; es mostra la
  graella dels 16 patrons (`data-c1-pat`) amb la llesca central marcada. Les claus que la UI no coneix es conserven i es marquen «clau no editable».
- **Tongada `c1`**: `posicions: {font: c1}`, un sol `tipus`, eix z, sense inventari (les posicions són les `bases`); demana `domini.tpe`,
  `domini.col_locacio`, `domini.c1` i `bloc.densitat_gcm3`. Cada missatge porta la línia de neudet (`generadors.py:1126/1136/1138`, `fitxa.py:528`).
- **Recompte**: `campanya_check.compta` passa `cossos` (filtrats com a `campanya.py:683-684`) i `c1` al context; el recompte és el de neudet (mb10a_03: 600 de 8448).
- **Fitxa del candidat**: a «Posicions» hi ha la **vista lateral** amb les 7 llesques de cada tPE (presents/buides, `data-estat="PE|buit"`) i el
  nombre de buits (`params.c1.n_buits`), abans de la vista de dalt.
- **Bessó**: `tests/test_c1_ui.py` amb `mb10a_03` (0 errors, desat idèntic, cada mutació rebutjada amb el missatge de neudet, línies reals,
  `n_buits` = zeros dels patrons, JS amb node). Es salta sense `malla_peces.py`.


## Desar campanyes: «Desa» i «Desa com a nova…» (DESA-NOVA, Albert 2026-11-30)

Albert va perdre una còpia de `mb10a_02` canviant el nom al formulari i prement «Desa»: l'id era editable i viu, i «Desa» escriu a la carpeta
que diu l'id. Ara:

- **L'id no s'edita** quan la campanya ja existeix (`CP.idOrig`): es mostra bloquejat («és el nom de la carpeta a neudet»). Només és un
  camp editable en una proposta nova que encara no s'ha desat. Canviar de nom = «Desa com a campanya nova…».
- **«Desa» és la mateixa campanya** i la UI envia `id_obert`: el servidor refusa (sense escriure res) un id diferent del de la campanya
  oberta, i una proposta nova (`id_obert: null`) que col·lideix amb una carpeta que ja existeix. Només es pot desar en estats que encara no
  han corregut (`campanya_vista.ESTATS_MODIFICABLES`: proposta, interpretada, confirmada, aturada; font única amb `_pot_sobreescriure`). Amb resultats
  (o en curs) el botó és desactivat amb «té resultats (estat: X): fes-ne una còpia». Les etiquetes es mantenen («Desa la proposta» / «Modifica la proposta»).
- **«Desa com a campanya nova…»** sempre visible (també en una campanya executada o congelada): demana un id nou, comprova que no existeixi, escriu
  la còpia (`deriva_de`, `estat: proposta`, `creada` = avui, **sense** `confirmacio`: el seu hash és el del yaml de l'original) i l'obre. L'original no es toca.
- **Després de desar**: «desat a `disseny/campanyes/<id>/campanya.yaml` · no comitat» (`campanya_git`: `git status --porcelain` de neudet, només
  lectura; «estat git desconegut» si neudet no és un repo). A la llista, les campanyes amb canvis sense comitar porten la pilota «local» (el títol duu el text complert).
- **Llista de campanyes**: filtre per estat (els valors literals del yaml, amb el recompte) i ordenada de més nova a més vella (`creada`; les sense data, al final; empat per id descendent).
- **Bessó**: `tests/test_desa_nova.py`: «Desa com a nova» des de la `mb10a_02` real no canvia cap byte de la seva carpeta; refusos de `id_obert`; estat git amb un repo temporal;
  ordre i `modificable` de la llista; el HTML (id bloquejat, `id_obert`, botó visible en congelar, filtre, etiqueta).


## Espectrometria a la fitxa del candidat (ESPECTRO-UI, coordinador 2026-11-30; contracte neudet `simphy_ui.md` §30)

La UI no calcula res: llegeix `etapes/<E>/espectro/<hash>/` (`espectro.json`, `informe.md`, un PNG per espectre) que el manifest `campanya_ui.json`
llista a `etapes[].espectro` (clau additiva). `campanya_espectro.de_candidat` troba l'entrada del hash i llegeix `espectro.json` tal com és;
endpoint `/api/campanya/espectro?id=&hash=`.

- **Sense la clau** (o sense cap entrada d'aquell hash): l'apartat no surt, sense error. Si el manifest anomena un fitxer que no hi és, error
  en paraules amb on regenerar-lo (`scripts/espectro/espectro_candidat.py` de neudet). Una entrada sense alguna de les claus de §30, també.
- **Apartat plegable «Espectrometria»**: per espectre i N, taula de grups (A real, desplegat, biaix, σ_rep, σ Fisher), figura, declaració de
  grups i els avisos/estat tal com els escriu neudet.
- **Bessó**: `tests/test_espectro_ui.py` amb mb10a_02 S1 `tpe8P_0100` (`49f0c63c8cd1`): cada fila de la taula de l'`informe.md` de neudet surt a la
  pàgina amb els mateixos valors (a 4 xifres significatives), hi ha la figura de cada espectre i la declaració de grups.

### «espai» i no «buit» (Albert, 2026-11-30)

L'espai entre els tubs d'una parella pot ser aire, He-3 o buit: dir-ne «buit» confon. Els textos de la UI diuen **«espai»** (p. ex. «espai
entre tubs de la parella (cm)»); la clau del yaml segueix sent `buit_parella_cm` fins que neudet la canviï a `espai_parella_cm` (rang continu
`{de, a}`; **en espera de l'avís de neudet**, no es toca la clau). `tests/test_espai_text.py` fixa que la UI i els missatges de Python no diuen «buit entre/de la parella».

## Les bases de C1 dibuixades (MB10A-C1 · D, coordinador 2026-11-30)

Al formulari, a «Malla de peces (C1)» → **«Les bases dibuixades»**: cada base de `domini.c1.bases` es dibuixa com un candidat (vistes xy/xz/yz i
3D, els tPE de les òrbites amb la simetria D2, tubs, barres, caixa i reflectors), amb un selector «Base 1 / 2 / 3» si n'hi ha més d'una.

- **Les posicions les calcula neudet**: `campanya_check.bases_c1` crida `generadors._c1_bases` (`base_c1` + `malla_de_candidat`, amb el bloc, el tPE i el
  tipus de tub i el Cd de la tongada `font: c1` de l'etapa) i passa cada base a `campanya_geometria.geometria_de_candidat`, igual que un candidat.
  La UI no recalcula res (endpoint `/api/campanya/bases_c1`; el JS comparteix `geoVistes` amb `dDibuixaGeometria`).
- **Detector «tot peça»**: la base tal com la construeix neudet (totes les llesques són peça); les variants amb buits són les 16^òrbites i es veuen a la fitxa del candidat.
- **Errors**: els de neudet, tal com són (p. ex. una `variant` que no és a `domini.tpe.variants`). Sense `domini.c1` o sense tongada `c1`: «No es pot dibuixar cap base» amb el motiu; res no s'inventa.
- **Hash de la base** (HASH-C1, neudet `946ac3e0`): és el `tot_peca_hash` de `Campanya.bases_c1(etapa)` = el del finalista de B (mb10a_03: `e44e51cb4216`, `49f0c63c8cd1`, `2490cb222bf8`).
  El `base_hash` (la base sense els cossos del bloc: forat i reflectors) és diagnosi interna de neudet i no es mostra mai. Un neudet sense `Campanya.bases_c1` peta dient on buscar-ho.
  La geometria continua sortint de `generadors._c1_bases` (privada; `bases_c1` no la porta): una entrada pública amb la geometria seria més neta.
- **Bessó**: `tests/test_bases_c1_ui.py` (mb10a_03: 3 bases × 8 tPE × 16 tubs, error verbatim, sense c1, JS amb node).

## DOMINI-PECES: un sol component d'escenari per a A, B i C (coordinador 2026-12-01; neudet `d9b34187` + ESCENARI-GEN `e0854c5c`, contracte v1.35 §31 / v1.36 §32)

Al formulari de campanya, secció **«Escenari»**: el mateix component dibuixa un candidat de qualsevol font (A: punts, B: malla/tpe_lliure, C: `peces`) i
la font `c1` (les bases de `domini.c1`, amb el selector base/candidat). **La UI no calcula res**: `POST /api/campanya/escenari` crida
`Campanya.escenari_expandit` de neudet (`campanya_check.escenari`) i dibuixa la geometria del mateix candidat amb `geometria_de_candidat`.
Un error de neudet (incloent «la xarxa no fa caixes girades (DOMINI-PECES F2)») arriba tal com és.

- **Fitxa**: nom, hash final i, a C, «N posicions → M peces → K tubs» (de neudet; passar de `limit_tubs_avis` només avisa, mai bloqueja); `avisos` i
  `violacions` de neudet. **Taula de cossos**: cada cos diu on s'edita (`camp_yaml`) o que és derivat (mirall, tub dins d'una peça) amb un títol que
  ho explica. L'edició per ratolí NO hi és (no prioritària); quan es faci serà la mateixa per a tots, neudet revalidarà i el hover dirà què no és editable.
- **Bloc `domini.peces`** (secció «Peces»): simetria/simetria_z/patrons_per_defecte, taula de posicions editable (x, y, z, `var_*`, eix, gir, patrons,
  espai_parella_cm, llarg_cm) amb l'ajuda de cada camp (`schema()["peces"]["ajuda"]`, de neudet), edició directa del yaml del bloc
  (`/api/campanya/yaml_bloc`: només serialitza) i `comprova.json` `peces`/`avisos_peces` a «portes».
- **Candidat de prova** (només C): un valor per camp i un patró per posició → geometria, nom i hash que torna neudet; no s'escriu res al yaml.
  **Divergència fixada**: neudet NO rebutja un patró inexistent (`zz` és vàlid i canvia el hash); la UI ho diu (`data-esc-patro-mal`) i no el corregeix.
- **Tongada `font: peces`**: un sol tipus, sense inventari; les posicions són `domini.peces`. PARELLA-ESPAI-C queda substituïda per això.
- **Línies de neudet**: àncores `PECES_*_LINIA` (vegeu LINIES-ANCORA).
- **Bessó**: `tests/test_peces_form.py` (plantilla `mb10a_03p` de `HEAD` de neudet: 2 posicions → 8 peces → 16 tubs, hash `e44e51cb4216` = el de B; A `mb10a_01`
  i B `mb10a_02` pel mateix endpoint; JS amb node). El `campanya.yaml` de treball de `mb10a_03p` a neudet té marcadors de conflicte: els tests el llegeixen de `HEAD`.

## Referències `fitxer:línia` a neudet: àncores, zero manteniment (LINIES-ANCORA, 2026-12-01)

Cap número de línia de neudet no s'escriu ja a mà com a veritat. Cada `*_LINIA` de `campanya_form.py` (i el `linia` de `CERCA_CAMPS` /
`AVALUACIO_CAMPS`) té una **àncora** a `src/simui/ancores_neudet.py`: el fitxer de neudet i una cadena de regexs (la primera des del
principi, cada següent des de la línia següent a la trobada). En importar `campanya_form`, `aplica_ancores()` llegeix neudet i posa a
cada constant la línia on el text és ara; el número escrit a mà només és el valor de reserva sense neudet. Si el text ja no hi és,
`schema()` peta amb «neudet ha canviat» (mai s'inventa una línia). `tests/test_linies_ancora.py` busca cada àncora pel seu compte,
exigeix que la UI citi aquella línia, que no quedi cap `*_LINIA` sense àncora i que, desplaçant neudet N línies, totes les
referències es desplacin N.


## Laboratori: «Mètode i marc» i «Lab CP» (2026-12-26)

- **Mètode i marc** (`marc.py`, `GET /api/marc`): trossos literals de `METODE_GENERAL.md` i `teoria/README.md` de
  neudet, tallats pels seus títols. Un bloc només surt «adoptat» si es troba la frase de neudet que ho diu, i s'ensenya.
  Els exemples amb el ± del lector al costat de l'interval es llegeixen de `q_lectura_01/etapes/E0_q_lectura/costat.json`
  (`neudet_costat_v1`), amb la suposició de cada número. L'interval és amb S0 «diversos grups», no «sense suposar res».
- **Lab CP** (`atles_cp.py`, `GET /api/labcp` i `/lab/cp0/<clau>`): els documents de `disseny/experiments/esp3f/cp0/`,
  per grup, tema i document. Els visors van en un `iframe` tancat; els informes els dona format la pàgina.
- **Si a neudet li falten fitxers** (`neudet_branques.py`): es diu d'on llegeix la consola, a quina branca ja baixada són i
  les ordres per veure-la en un worktree a part. Mai no es llegeix el contingut d'una altra branca.
- La pestanya «Mètode» d'abans es diu ara «Mètode ESP-3».

## Campanyes del marc al formulari (2026-12-27)

- Si `neudet.disseny.marc.te_marc(cfg)` és cert, cap funció de `campanya_check.py` no passa el yaml a `Campanya` (valida el format de
  l'optimitzador i hi veuria una fitxa incompleta). El recompte diu el que dona `marc.falten`, i enllaça `/?passos=<id>#esp3`.
- **No es desen ni es tantegen des del formulari** (`campanya_desa.NO_ES_DESA_MARC`): els blocs no es perden, però neudet encara no les
  certifica i se'n perdrien els comentaris del yaml.
- Cap missatge no ensenya el directori temporal: hi surt `disseny/campanyes/<id>/campanya.yaml` o «el formulari, sense desar».

- **Laboratori i campanyes (Albert, 27-12):** el Laboratori és per provar. El que ja forma part d'una campanya es veu a l'espai
  de la campanya, sense sortir-ne: si neudet en té `passos/`, s'obre pel «Pas a pas», i la definició o els resultats són a l'altre
  botó. Pendent: el perfil de capacitat encara s'obre al Laboratori.
