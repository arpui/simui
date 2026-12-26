# Espectrometria fora de main · 26 de desembre de 2026

> **Inventari d'abans de la fusió.** El gas, la cerca, l'arxiu Q i el QSL ja són a `main` i se serveixen al 8765 com sempre.
> Els ports 18796 i 18797 i els SHA de sota descriuen com era aquell matí. «Altres resultats que val la pena revisar» continua pendent.

[Obre l’evolució](http://192.168.192.66:18797/lab/q#cerca-gas-cp) ·
[Obre els sis repartiments](http://192.168.192.66:18797/lab/q#gas-familia-cp)

## Quin Lab estic veient?

- **8765**. SimUI de `~/projects/simui`, NEUDET_ROOT real `/home/albert/projects/wt/neudet_perfil` (ba9d7cda). HTTP 404 a /lab/q. Els dos main coincideixen amb origin, neudet e2c88135 i SimUI 67abaced. A main ja hi ha C-FAST i Funcionals ESP-3F.
- **18796**. Parella de l’agent de gas a `~/.codex/worktrees/esp3-gas-lliure/{simui,neudet}`. [Visor existent](http://127.0.0.1:18796/lab/q#gas-familia-cp). No s’ha reiniciat.
- **18797**. Parella pròpia accessible a `127.0.0.1` i `192.168.192.66` `codex/seguiment-lab`, neudet e3cde3dd sobre 7f87f8b7 i SimUI sobre 00bd8bb. El SHA actual de SimUI surt a la comanda de refresc. Laboratori → Q → Experiments → Gas lliure de ³He → Evolució de la cerca o Visor. Si s’atura, des del mateix ordinador es pot tornar a obrir així

```sh
cd ~/.codex/worktrees/seguiment-lab/simui
NEUDET_ROOT="$(realpath ../neudet)" ~/envs/simneu/bin/python scripts/serve.py --host 127.0.0.1,192.168.192.66 --port 18797
```

## Q, CP i gas

Cada fila emparella dues branques del mateix nom. L indica només local, R indica el mateix SHA a origin. Quan difereixen s’indica primer el local. Rutes relatives al servidor de la parella. Els documents són a `disseny/experiments/esp3f/cp0` de neudet. El recompte comprova que els noms de PAGES existeixen al commit de dades, sense avaluar-ne la física.

| Branca codex/ | neudet | SimUI | Dades, accés i integració pendent |
|---|---|---|---|
| esp3-gas-lliure | 07dc3aaa L | 00bd8bb L | 117/117. gas_familia.json i HTML, GAS_LLIURE, GAS_ROBUST, GAS_FAMILIA. /lab/q#gas-familia-cp. 07dc3aaa només afegeix PROTOCOL_GAS_BLOC.md. Pendent validar la cavitat. |
| q-lab-ui | dac2c929 L | 1892bc9 L | 112/112. Dossier, pèrdues, ambigüitat, rèpliques i mapa a /lab/q#finestres-lliures-cp. Ja disponible al Lab propi. |
| cp0-camp | 7507242b / origin 2eb59c5d | 799ee48 / origin 56e2f07c | 38/38 locals. Camps, malles i temps a /lab/cp0/cp8. Els remots són revisions diferents. Els locals ja són avantpassats de gas i QSL. |
| p3-radial | e2355338 R | 818d09ac L | 47/47. /lab/cp0/tria compara camp buit i radial. /lab/cp0/cp8bc i /lab/cp0/cp8def mostren interfícies i transferència. També al Lab propi. |
| qsl-0-3 | 80d0dbbe / origin 52cd9317 | 163787d5 R | 127/127. Atles → QSL o /lab/cp0/qsl, qsl4, qsl5, qsl6 a la seva parella. QSL6.md dona una reducció mediana del 2,30 % davant del 5 % exigit. PROTOCOL_QSL7.md local. El visor de QSL.7 el porta l’altre agent. |

## Què mostra la cerca?

Les 49, 49 i 33 mostres inclouen el pas inicial. Les malles de 2 i 1 cm en x i y s’ajusten independentment. Es transfereix el millor candidat a 0,5 cm mantenint 2 cm en z. Per al pitjor cas, els màxims són 0,48739, 0,48982 i 0,48982. El refinament conserva el pas inicial. Les corbes optimitzen criteris diferents, per això la comparació comuna és la taula inferior.

Amb 16 energies, protegir la família puja el mínim de 0,4343 a 0,4476 i la cobertura del 94,6 % al 97,2 % respecte als talls fixos. La mitjana baixa de 0,6349 a 0,6297. La cobertura compta parelles de talls, sense atribuir probabilitats a les fonts. El node de 3,875 MeV és sensible. Només hi ha dues rèpliques i cap certificat global. Són sondes en PE massís. El JSON conté traces escalars i respostes, el visor original mostra projeccions finals i el NPZ natiu és local.

## Altres resultats que val la pena revisar

Són branques de neudet. Per consultar un fitxer sense canviar de branca, des de neudet es pot fer `git show SHA:camí`. E designa `disseny/experiments` i C designa `disseny/campanyes`. S’han inspeccionat els fitxers versionats. Queda pendent provar les campanyes a la UI o preparar una vista quan només hi ha informes.

| Branca i SHA | Evidència i proper pas |
|---|---|
| claude/intelligent-mendeleev-b400c3 888dd5b8 R | E/esp3f/cp0/corroboracio/INFORME.md i resultats/existents.json. Ombres sense confirmar. Enllaçar el contrast d’A, C1 i I al dossier. |
| agent/x20_pas0 1c538214, agent/x28 cd53fa15, agent/x30 bec506c8 R | E/x20_generador_q, x28_lector_banc_nou i x30_lector_opcio. JSON de resultat consultables a bec506c8. Vincular auditories i comparació de lectors al mètode general. |
| agent/ESP3-DISS-F01 5165294b R | C/dis_caixa_gamma/campanya_ui.json i resultats. Provar l’obertura com a campanya exploratòria i separar els lots confirmats. |
| agent/ESP3-DISS-F4-PREP 5b765151 R | E/esp3_diss_f4/resultats/b3k4_per_que.json. Afegir l’explicació d’INV_B3_K4. El runbook de fase 4 és preparatori. |
| agent/ESP3-SENS-R 9c5d0688 R | C/sens_R_caixa/resultats/g4_contra_xarxa.md i JSON per variant. Falta comparar la sensibilitat per corona al Lab. |
| codex/esp3-f5 7265d339 L | E/esp3/F5_TRANSPORT.md, F5_GRAELLA.md i F5_SOROLL.md. Exposar el control de 95 keV sobre 12 geometries amb el llindar explícit. Prova disponible tests/test_verificacio_millors_F5.py. |
| codex/cfast-transfer c1f6f540 L | docs/site/espectrometria/ESP3_CFAST_CF4C.md i tests/test_esp3_cfast_cf4c.py. Protocol i codi. Cal confirmar resultats abans d’ampliar C-FAST. |
| agent/ESPECTRO-E1 4bba1c23 i E1B bbc4e82f R | C/e1_fina/etapes/E1/candidats_dryrun.csv és preparació. E1B té canvis d’E3 en fitxers ja presents a main. Revisar diferències abans de portar cap vista. |
| agent/ESP3-RES a93e3695 R i agent/ESP3-CFAST-B2-MAT-DENS 17b5d5cc L | Excepció de gitignore i nota de materials. Sense sèrie nova per visualitzar. |

## Refresc, proves i integració

Abans de respondre de nou, executar des de SimUI amb neudet al costat

```sh
python3 scripts/seguiment_lab.py
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8765/lab/q
PYTHONPATH=src NEUDET_ROOT="$(realpath ../neudet)" ~/envs/simneu/bin/python -m pytest -q tests/test_atles_cp.py
cd ../neudet/disseny/experiments/esp3f/cp0
~/envs/simneu/bin/python -m unittest prova_cerca_gas
```

El refresc usa ls-remote sense fetch, compara abast de main local, comprova els documents de les parelles locals i mostra els processos serve.py. Si main difereix d’origin, revisar tots dos abans d’actualitzar la taula. Una branca fora de main pot repetir contingut ja incorporat per altres commits.

Proves fetes el 26-12. Quatre de SimUI i una de neudet passen. Chrome sense errors als sis dissenys, projecció transversal i càlcul de Q als ports 18796 i 18797. A 18797 també els tres objectius, retorn al pas zero amb teclat i amplada de 390 px. No s’han executat les suites científiques de les altres branques.

Per integrar, conservar primer l’arxiu CP i la ruta /lab/q de la línia de gas. El canvi de neudet afegeix quatre fitxers independents i requereix gas_familia.json de 7f87f8b7. Si canvia l’arxiu, revisar el text i regenerar amb `python3 visor_cerca_gas.py`. A SimUI conservar les entrades de les dues línies a atles_cp.py, al selector d’index.html i al catàleg q.html. Comprovar les claus i els enllaços amb les dades conjuntes abans de canviar NEUDET_ROOT. No s’ha fet cap fusió ni publicació.
