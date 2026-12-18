# Laboratori d'espectrometria de neutrons a SimUI — inventari, arquitectura i pla

**Proposta, 2026-12-18.** Primera entrega: cap codi. El pla és la entrega; cap fase s'implementa sense el vistiplau d'Albert.

**Objectiu científic final:** dissenyar espectròmetres de neutrons amb geometries, materials i tubs configurables,
sotmesos a restriccions físiques, d'inventari i de cost, optimitzats per a una demanda espectromètrica definida per
l'usuari. Durant el desenvolupament, un entorn flexible d'experimentació, inspecció i comprensió del mètode.

**Principi rector (el del repo, sense canvis):** la UI no calcula res. El laboratori i les futures campanyes comparteixen
els mateixos models de dades (demanda, candidat, motor, avaluació `esp3_v2`/`esp3_v3`, resultats), els mateixos
avaluadors (neidet) i el mateix visor geomètric. **No es desenvolupa un segon sistema de campanyes.**

---

## 1 · Inventari del que és reutilitzable

### 1.1 SimUI (existent, aprofita-ho tot)

| peça | què ja fa | paper al laboratori |
|---|---|---|
| `src/simui/esp3_ui.py` | lector `esp3_v2` validat (`schema_versio`, claus arrel/avaluació, valors tancats contra `enums` del propi JSON), `citable()` (avís SINTÈTIC/provenance bruta), `metode()` (text de neudet, es renderitza), `porta_a()` | base de L3/L4/L6: tot valor tancat ja es valida sense codi propi |
| vistes ESP-3 (`static/index.html`, endpoint `GET /api/esp3`) | **Mètode** (6 passos + `ESP3_metode.md` renderitzat), **Avaluació** (G per finestra, veredicte `base_veredicte`, matriu E×E `diagnostics.discriminacio_mono`, nulls tipats), **Comparació** (ordre lexicogràfica escrita, «pendent» per ara), **Validació** (porta A, 10 controls; porta B «pendent») | pedra de toc de L4 i L6; s'amplien, no es reescriven |
| `campanya_geometria.py` | `geometria_de_candidat` (cossos + `detectors_gamma`, inventari de tubs, mides del catàleg) | L2: el visor geomètric del laboratori és el mateix que la fitxa de candidat |
| `campanya_vista.py`, `campanya_espectro.py`, `inventari.py`, `campanya_check.py` | vista de campanya, apartat «Espectrometria» (§30, `espectro.json`), pestanya d'inventari físic de tubs, objectius amb `finalitat: espectrometre` | L2 i L7: detecció de candidats, inventari i el pont amb campanyes ja existeixen |
| `ancores_neudet.py` | àncores `fitxer:línia` amb zero manteniment | qualsevol referència a neidet del laboratori passa per aquí |

### 1.2 Neudet (font de la física; `NEUDET_ROOT`)

- **`src/neidet/esp3/`** — el nucli reutilitzable: `demanda.py` (demanda YAML), `banc.py`/`banc2.py` (bancs de
  geometries sintètiques), `fom.py` (G_dir, G_rec, Z², N necessària), `sintetic.py`, `sistematics.py`,
  `residus.py` (estimador signat F0/F1/F2), `porta_b.py`, `export.py` (`esp3_v2`, `valida_esquema`).
- **`disseny/experiments/esp3/`** — `PLA.md` (protocol v2.1, portes), `README.md` (mètode 3.1/3.2), `UI.md`
  (els dos recorreguts i els criteris d'acceptació), `REVISIO.md` (revisió independent), `PROPOSTA_F2.md` +
  `portes_F2.json` (portes congelades, `sha256 321b36b960674eaf…`).
- **`exemple/`** — matèria primera de L1: `demanda_a…d.yaml` (rang, finestres, precisió relativa, confiança σ, N,
  `forma_dins` amb famílies i cues) i `esp3_v2_sintetic.json` (+`.meta.json`) amb `esp3_v1_sintetic.json` congelat.
- **`resultats/`** — `porta_A/` (controls literals, ja a la vista), `residus_b1g/{base,nou}/` (amplituds, signats,
  confusió i validació LOGO de F), `inventari/`, `truth_g4/`, `100eV.npz`, `termic.npz`.
- **Finalitat `espectrometre` de campanyes** — `objectius.py:621` ja la defineix (objectius `eps_mitja`/`res_E`,
  amb grups `err_grups`; informatives `q_rang`, `q_monoton`, `n_ef`, `sE_N`, `cv`; `PARAMETRES_ESPECTRE` amb
  `comptes_ref`, `N_font`, `sE_obj`, `delta_q`, `grups_MeV`; `GRUPS_C03` i `C_DEFECTE`). Tot el pipeline és comú
  al `comptador` (generadors, avaluador B1/salts/openmc_gpu, Pareto, verificació Geant4, manifest, informes);
  `comprova_campanya.py:155` ja computa canals i grups Cd. **Comprovat: cap campanya existent declara
  `finalitat: espectrometre`** (totes les que porten la clau són `comptador`; les antigues d'espectrometria —
  `c02_cd_2grups`, `c03_3anells_grups` — són del format vell sense clau). L7 seria la primera.
- **Motors vàlids:** `B1` (xarxa GPU, «B1g» el braç corrent, límit 10 MeV a `esp3/demanda.py:15`), `salts`
  (B1+nucli) i `openmc_gpu`; **no hi ha motor 0D**. Comparació B1g/G4: `comparacio_motors.py` (`biaix_mitja`
  signada) i `esp3/residus.py` (residus per tub i energia, amplituds signades amb bootstrap).
- **HENSA, c03 i MBG, amb precisió:** HENSA no és un tipus de tub sinó detectors del grup (moderadors
  associats a `lnd_252303`/`lnd_252250`; `porta_b.py:14` els exclou del rànquing, són descriptius; banc propi a
  `scripts/espectro/E3_hensa.py`). **c03** és la campanya històrica d'on surten `GRUPS_C03` i els defectes de
  `err_grups`, no un detector. **MBG** és prefix de campanyes (`mbg_*`), no un mòdul de detectors. **No hi ha
  tubs sintètics al catàleg**: el que hi ha és `esp3/sintetic.py` (respostes R sintètiques per a les portes).
- **Inventari físic de tubs:** `disseny/inventari/inventari_tubs.json` (103 tubs, 8 tipus de catàleg), ja
  llegit per la pestanya d'inventari de simui.
- **Text del mètode** — `docs/site/espectrometria/` (`ESP1`, `E0…E4`, `E3_hensa`, `ESP2`, `ESP3_metode.md`):
  es renderitza, mai es copia.
- **Worktrees rellevants:** `neudet_ESP2` (eina de reconstrucció, L5), `neudet_ESP3-RES` (residus signats,
  branca `55313b96`), `neudet_ESP3-REV`, `neudet_ESPECTRO-E1B/E5B`, `neudet_BANC-GAMMA2`, `neudet_GAMMA-LaCl3`,
  `neudet_mbg_*` / `neudet_B1g*` (campanyes de Banc i B1g per a L2/L3).

### 1.3 Simphy

- `simphy.mcgen.design` (ja s'usa: `neudet_root`, violacions), `results_tub`/`results_simphy` (lector i escriptor
  del `resultats_tub.json` v1.1–v1.4), `escenari_geom`+`gdml` (truth GDML per a la verificació Geant4),
  catàleg de tubs `neudet/mc/geant4/detector/config/tubs.json` (27 tipus) i mides reals — ja llegits per la fitxa.
- **Comprovat que NO hi ha** (per no inventar): cap funció contínua ε(E) per tub ni matriu de resposta
  canal×energia a simphy — `results_tub.per_tube` dóna ε per tub sobre la graella discreta d'energies de la
  campanya; la més propera a una matriu és `esp3/fom.matriu_resposta` (canal×bin de la demanda, de neidet).
  Cap eina de «resolució» en E a simphy (viu a neidet com a mètriques `res_E`/`_res_E_canals`).

### 1.4 Estat científic actual (cal respectar-lo a la UI)

- **F (residus signats, ESP3-RES `55313b96`, 18-12):** covariància `identificat`; proporcions entre canals
  **`no_coherent`** → `escenari_extrem`; capacitat LOGO **`no_valida`** (V1 0,45–0,73 < 0,80); D4
  `sense_poder_discriminant`. **`G_fiable` no validat**; cap rànquing fins a la segona revisió independent.
- **F2:** PROPOSTA, portes congelades; demanda confirmatòria encara no escrita.
- **Terra tèrmic:** les 12 geometries comencen a 100 eV; `terra_termic: pendent`, no s'extrapola.
- **`esp3_v3` (proposat, additiu):** `validacio_fiable`, `G_fiable_validat`, `cobertura_energia`,
  `domini_correccio` + regla conjuntiva (handoff `2026-12-18_coordinador_general_esp3_v3.md`); pendent la
  conformitat del coordinador general. Fins tant, SimUI llegeix `esp3_v2` i ignora els camps nous.

---

## 2 · Arquitectura i navegació proposades

### 2.1 Un sol model de dades, tres fonts

```
demanda YAML ──► neidet.esp3.demanda ──► neidet.esp3.fom/sintetic ──► esp3_v2/v3 (JSON+meta)
candidat campanya / banc ──► geometria_de_candidat (visor) ◄── inventari tubs ──► L2
respostes (R, residus, porta A/B) ──► resultats/ de l'experiment ──► L3/L4/L5/L6
```

La UI només **representa**: un mòdul lector per font (`esp3_ui.py` ja n'és el patró: esquema versionat, enums del
propis JSON, `citable`, errors que diuen on buscar). Cap física, cap còpia de dades, cap segon format.

### 2.2 Navegació: la pestanya «Espectrometria ESP-3» evoluciona a «Laboratori»

Mateixa pàgina, mateixa barra de **selecció comuna** (`demanda · candidat · motor · finestra · parella`) que es
manté en canviar de pas (ja fixada a `esp3_ui.SELECCIO_COMUNA` i al `UI.md` de neidet):

```
Laboratori
├── Mètode            (existent: 6 passos + text de neidet)
├── Demanda      L1   (editor visual del YAML; finestres sobre eix log; cues; cobertures; desar/reutilitzar)
├── Detector     L2   (banc de detectors: visor geomètric compartit + inventari de tubs + materials)
├── Resposta     L3   (ε(E) per tub i agrupació; matriu canal×energia; selecció vinculada)
├── Avaluació     (existent, esp3_v2: veredicte, G per finestra, matriu E×E)
├── Diagnòstic   L4   (pas a pas del mètode: espectres, comptes, Fisher, nuisance — sobre la selecció comuna)
├── Comparació   L6   (Pareto qualitat/compte, finestres limitants; escala de l'ordre lexicogràfic existent)
├── Reconstrucció L5  (eina ESP-2 reorientada, quan sigui; dades desenvolupament vs validació cega separades)
├── Validació     (existent: portes A/B; ampliació amb `validacio_fiable` de v3)
└── Recerca            (estat de les investigacions: ESP3-RES/F/F2 — vegeu §4)
```

Cada sub-pestanya és només lectura de fitxers de neidet (GET), excepte «Demanda» (desar/reutilitzar demandes) i
l'obertura de candidats de campanya (L7), que passa pels endpoints de campanya existents. La pàgina és l'`index.html`
monolític actual (sense passos de build); els lectors nous viuen a `src/simui/` com `esp3_ui.py`.

### 2.3 Contracts (què demanar a neidet, per missatge, mai amb fitxers al seu arbre)

1. **`esp3_v3` additiu** ja proposat per neidet (handoff 18-12): el lector v2 l'ignora; quan es confirmi, el
   laboratori mostra `validacio_fiable`, `cobertura_energia` i `domini_correccio`, i la porta B passa de
   «pendent» a veredicte.
2. **R per canal i per tub exportada** (ara `bootstrap_R`/diagnòstics són agregats): necessària per a L3/L4.
3. **Espectres base/pertorbat i comptes esperats per canal** (pas 2 i 4 del recorregut): avui no hi ha a
   `esp3_v2`; cal un export additiu o un fitxer per pas dins `resultats/`.
4. **Demanda confirmatòria F2** quan neidet l'escrigui: L1 l'ha de poder mostrar i congelar.
5. **Conversió demanda+configuració → proposta de campanya** (L7): qui escriu el `campanya.yaml` (neidet, per
   les seves ordres — `desa_proposta`), amb quins camps.

---

## 3 · Recorregut vertical prioritzat (la primera implementació real)

**Principi:** un recorregut complet sobre l'exemple sintètic que **ja existeix**, de la demanda fins al grau de
compliment, abans d'ampliar cap detector real. Tot amb dades avui a `~/projects/neudet`.

```
demanda_c.yaml (o la `demanda` dins esp3_v2_sintetic.json)
  → L1 mini: la demanda sobre eix log amb finestres i cues declarades   [només lectura del YAML, v1]
  → Avaluació (existent): G per finestra, veredicte, limitant, N_necessaria, sostre
  → L4 mínim: per la finestra limitant — matriu E×E, Z2_ef vs Z2_demanda,
    control_hipotesi_b, G_dir vs G_rec (descriptiu), i el «per què limita» enllacat amb
    els camps de `definicions` del propi JSON (ja hi són)
  → Validació (existent): porta A + porta B «pendent» (motiu literal de neidet)
```

Criteri d'acceptació (el del `UI.md` de neidet, literal): *«Des de la pitjor finestra, una persona ha de poder
identificar la parella, els canals i la limitació sense llegir JSON»*, amb prova bessó de coincidència numèrica
informe↔UI com la de §30 i avís SINTÈTIC ben visible.

Què **no** entra en aquest recorregut (calen exports nous de neidet, §2.3): passos 2 i 4 (espectres i comptes),
R per canal (pas 3), matriu de resposta interactiva.

---

## 4 · Consultar els resultats reals de recerca (ESP3-RES, F, F2)

Sub-pestanya «Recerca» que llegeix, sense copiar res, de `disseny/experiments/esp3/`:

- **F / residus signats:** `REVISIO.md` (taula per observació, renderitzat) i `resultats/residus_b1g/`
  (`validacio_base/nou.json`: veredicte LOGO, V1, parells; `signats_*.json`; `confusio_*.json`).
- **F2:** `PROPOSTA_F2.md` + `portes_F2.json` (portes congelades, tal com són).
- **Portes i protocol:** `PLA.md` (seccions de resultats i judici, renderitzat).
- Cada xifra amb la seva provenance (`meta.json`) i el seu estat literal (`no_valida`, `no_coherent`,
  `escenari_extrem`): mai reinterpretats, mai presents com si fossen rànquings (neidet no n'ha generat cap).

---

## 5 · Pla per fases, dependències i criteris d'acceptació

Cap fase es comença sense el vistiplau d'Albert. Totes les fases respects §2.3: el que depén d'un export de
neidet no s'especula — peta dient on buscar-ho (MAI INVENTIS).

| fase | abast | depén de | criteris d'acceptació |
|---|---|---|---|
| **F0 · Contractes** | acordar amb neidet (per missatge) els camps §2.3; congela què és v2 i què és v3 | res | resposta escrita del planificador de neidet; cap canvi d'esquema sense `schema_versio` nou |
| **F1 · Recorregut vertical** (§3) | pestanya «Laboratori» amb selecció comuna + Demanda (lectura) + Diagnòstic mínim; reutilitza les vistes ESP-3 | F0 (resnou: dades avui) | bessó node de cada G_min i de cada camp mostrat sobre `esp3_v2_sintetic` real; avís SINTÈTIC; enums fora → petó; suite verda |
| **F2 · Recerca** (§4) | sub-pestanya Recerca (REVISIO, portes F2, residus_b1g) | res | texts i veredictes literals idèntics als fitxers de neidet; provenance per xifra; bessó |
| **F3 · L1 completa** | editor visual de demandes (finestres sobre eix log, cues, famílies), desar i reutilitzar; validació = `neidet.esp3.demanda` | F1; camps de demanda congelats per neidet | roundtrip byte a byte d'una demanda desada (patró DESA-NOVA); errors de validació verbatim de neidet |
| **F4 · L2 banc de detectors** | selector de detectors (sintètics del banc, HENSA, c03, candidats de campanya) amb el visor geomètric compartit i inventari de tubs | endpoints de geometria existents; banc 2 de neidet exporti les geometries | el visor del laboratori == el de la fitxa per al mateix candidat (test); recomptes de neidet, mai de la UI |
| **F5 · L3 resposta** | ε(E) per tub/agrupació, matriu canal×energia, selecció vinculada | **export de R de neidet (§2.3.2)** — bloquejant | matriu pinta bytes del JSON de neidet; canviar motor/tub refresca sense recalcular |
| **F6 · L4 completa** | passos 2 i 4 (espectres, comptes), Fisher/nuisance, significació vs N | **exports §2.3.3** | cada pas amb fórmula del text de neidet (renderitzat); nul·les tipats; bessó |
| **F7 · L6 comparació** | Pareto entre detectors sota una demanda; finestres limitants; portes de validació | F5+F6; `esp3_v3` si cal | ordre lexicogràfic (G_min, G_10, G_mitjà) amb tolerària = incertesa bootstrap (PLA); cap Pareto sobre dades no citables |
| **F8 · L5 reconstrucció** | eina ESP-2 reorientada (`wt/neudet_ESP2`), desenvolupament vs validació cega | que ESP-2 sigui reorientable (treball de neidet) | separació visual desenvolupament/cega; cap mescla de dades |
| **F9 · L7 campanyes** | demanda+config → proposta de campanya; obrir candidats de campanya al laboratori | **§2.3.5**; F3+F4 | la proposta es desa per les ordres de neidet (`desa_proposta`), mai des d'aquí; reutilitza manifest, Pareto, verificació i informes sense codi nou |

**Camí crític:** F0 → F1 → F3 → F4 → F5 → F6 → F7. F2 (Recerca) i F8 (ESP-2) són paral·leles i no bloquegen res.

---

## 6 · Pendents explícits

Resolt per l'exploració (18-12): simphy no té ε(E) contínua per tub ni matriu canal×energia (§1.3); cap
campanya existent declara `finalitat: espectrometre` (§1.2); HENSA/c03/MBG identificats (§1.2). L'exploració
d'ESP-3 també ha fixat: el contracte compartit vigent és `esp3_v2` (provisional, fora de
`docs/site/contractes/simphy_ui.md`, que només té el §30 per a la spectrometria de campanya E1–E5);
`esp3_v3` (calculat ≠ validat, cobertura energètica, demanda confirmatòria) està proposat i pendent de
conformitat del coordinador general, i els esborranys de codi (`export_v3.py`, DC1) només viuen a la branca
`agent/ESP3-RES` (6 commits per damunt de `main`); i la reconstrucció cega de l'ESP-2 v2 (porta B) encara
no existeix, tot i que la base (`src/neidet/esp2/`, mètodes de desplegament) hi és i és reutilitzable.

Queda:

- Què exporta exactament `neidet_ESP2` avui i què cal reorientar-hi per a L5 (abans de F8; nota: l'ESP-2 v2
  no existeix encara — F8 depèn de treball de neidet, no només de reorientació).
- La cita literal del §30 i dels handoffs v1/v2 de neidet (la lectura funcional ja en ha fet; caldrà a F0).
- La conformitat d'`esp3_v3` pel coordinador general (no bloqueja F0–F2; bloqueja la sub-pestanya Validació
  amb camps v3).