# Proposta §9.2 del banc C-FAST · SimUI → neidet

Traspàs de **simui** al planificador de **neidet**. SimUI **no escriu a neidet**: aquest fitxer es lliura per
missatge (coordinador del núvol, 21-12-2026) i el passa ell al planificador de neidet.

- Font a simui: branca `agent/LAB-CFAST`, commit `b275892` (fusionat a `main` el 21-12-2026).
- Lector que ja hi és i que consumo la proposta: `src/simui/cfast.py`; contracte visible a `cfast.FALTS`,
  `cfast.PENDENTS` i `cfast.DIVERGENCIES`.
- Referències de neidet citades: `disseny/cfast/ESP3_DISSENY_INVERS.md` (`:133`, `:280`, `:379`, `:393`) i
  `disseny/cfast/simui/index.json` (esquema `cfast_galeria_v1`, `n_R = 134`, `n_hash = 106`).

**Principi**: tot és **additiu**. Cap camp proposat trenca ni renombra cap camp existent, i la UI llegeix el que hi ha i
diu on buscar el que no hi és — no'n dedueix cap valor. Cap càlcul físic a la UI.

---

## §A · Esquema additiu per candidat

Avui cada registre de `disseny/cfast/simui/index.json#registres` porta: `campanya`, `etapa`, `hash`, `nom`,
`n_tubs`, `tipus_tubs[]`, `llindar_keV`, `index_R`, `fitxer`, `clau_L1b`, `mateix_hash[]`, `font{tipus,pos_cm}`,
`motor`. La §9.2 demana nou coses més. Proposta de noms (els mateixos per a tots els registre del banc):

| Camp proposat | Tipus | On sortiria | Què diu §9.2 | Nota |
|---|---|---|---|---|
| `id_geometria` | string | `registres[i]` | «id de geometria» | avui només hi ha `nom`, que no és un id estable |
| `hash_motor` | string | `registres[i]` | «hash del motor» | avui `motor` és `"geant4"`, un nom, no un hash; el hash de tres capes ja existeix a `identitat_motor_*.json` d'altres bancs |
| `tubs[]` | objecte | `registres[i]` | «tubs: x, y, z, tipus i diàmetre del catàleg» | avui `tipus_tubs[]` porta només els tipus; `x`, `y`, `z`, `eps[]` i `sig[]` són al `resultats_tub.json` d'origen (la UI ja hi salta) i **les cotes del tub es llegeixen del catàleg** de neidet (§D.1, **tancat** el 21-12) |
| `A` | string | `registres[i]` | «A i pesos» | clau d'agrupació; avui `pre_b2/pesos.json#detectors[i].estimadors` té `principal`/`secundari`/`suma`, no una clau `A` (§D.7) |
| `pesos[]` | float[] | `registres[i]` | «A i pesos» | avui viuen a `pre_b2/pesos.json#detectors[i].estimadors.*.w` i cal anar-hi a buscar-los |
| `id_demanda` | string | `registres[i]` | «id de la demanda» | cap artefacte de C-FAST no en porta cap (§D.2) |
| `ajust{}` / `validacio{}` | objectes separats | `registres[i]` | «mètriques amb ajust i validació separats» | avui `M1R/pareto.json` ja els separa; la proposta és que el registre també ho faci, perquè la UI **mai** els ajunta |
| `generador_disseny`, `metode` | string | `registres[i]` | «generador, mètode» | **decisió del coordinador (21-12)**: el camp del generador del disseny es diu `generador_disseny`, perquè **no** és `rng`; `cf4c/meta.json#extra.generador` = `"PCG64"` és el generador d'**aleatoris** (§D.3) |
| `llavor` | integer | `registres[i]` | «llavor» | avui només booleans: `M1R/replica.json#fonts[k].seed_hash_E` i `parells[k].seed_comuna` diuen si era comuna, no quina (§D.4) |
| `pressupost{}` | objecte | `registres[i]` | «pressupost consumit» | §9.2 el fixa en **segons de GPU**; avui `meta.json#runtime` porta `device` però cap durada (§D.5) |
| `previst` / `verificat` | objecte `{valor, metrica, motor}` | `registres[i]` | «previst vs verificat» | **decisió del coordinador (21-12)**: no són floats sinó objectes, perquè cada xifra diu amb què i amb quin motor s'ha mesurat; avui només hi ha la verificada (§D.6) |
| `procedencia{}` | objecte | `registres[i]` | «procedència» | `{fitxer, hash, commit}` del que ha generat el candidat, com ja fan els `.meta.json` dels altres bancs |

**Versió de l'esquema.** Cap camp de la taula de dalt treu ni renombra cap camp existent, així que
`cfast_galeria_v1` podria seguir dient-se igual amb tots opcionals. Si neidet prefereix declarar el canvi, la
ruta menys trencadora és **mantenir `schema: "cfast_galeria_v1"` i afegir `revisio: 2`**; la UI accepta les dues
coses i no codifica cap número de versió.

---

## §B · Esquelet del mapa I0 (avui no existeix)

Cap artefacte sota `disseny/cfast/` s'hi acosta. Proposta de camí i de camps, llegit per la UI sense recalcular:

```
disseny/cfast/i0/mapa.json
  schema        "cfast_i0_v1"
  eixos         { x: [...], y: [...], z: [...] }      # cm
  energies_MeV  [...]                                  # mateix eix d'energia que `index.json#E_MeV`
  capes[]       { nom: "...", mides: [[...]], normalitzacio: "..." }
  hash_motor    "..."                                  # el mateix de `registres[i].hash_motor`
  generador, metode, llavor                            # el que fa el mapa, no el que fa el candidat
```

Les **capes** són les **cinc** de `ESP3_DISSENY_INVERS.md:280` (resposta absoluta, contrast espectral,
complementarietat, incertesa, **factibilitat**), com va decidir el coordinador el 21-12-2026; els talls són
**XY, XZ i YZ**. Encara **no s'implementen**: la UI llegeix les capes que neidet escrigui, quantes que siguin.

La pestanya **I0** del Laboratori ja hi és, buida i marcada com a pendent, i l'estructura de pestanyes està
preparada per als **talls espacials** sense implementar-los.

---

## §C · Les dues divergències a tancar

Escrites i **no unificades** a la UI: es mostren les dues fonts tal com són, i ho fixa un test
(`tests/test_cfast_ui.py`). Cap de les dues es pot tancar des de simui.

**C.1 · El nom de l'esquema — decidit (coordinador, 21-12-2026).**
- `disseny/cfast/ESP3_DISSENY_INVERS.md:379` diu **`cfast_galeria_v1`** (forma curta) — i és el que diu de fet
  `disseny/cfast/simui/index.json#schema`.
- Al banc, **7** esquemes porten `neudet_cfast_<fase>_v1` i només **2** porten la curta `cfast_<fase>_v1`.
- **Decisió**: els esquemes són `neudet_cfast_<fase>_v<N>`. Els noms curts que ja existeixen **continuen**; el nom
  llarg s'adopta quan pugi la versió. **La UI accepta tots dos noms** (`cfast._esquema_admes`: la curta exacta, o
  `neudet_cfast_galeria_v` + número), i cap alias de cap altre nom.
- Queda: neidet ha d'exportar amb el nom que triï. **La divergència no es tanca des de simui**, i el test que la
  fixa hi queda fins que l'exportació arribi.

**C.2 · Les capes del mapa I0 — les cinc, encara sense implementar.**
- `ESP3_DISSENY_INVERS.md:393` (§9.2) en llista **quatre**: eficiència, contrast, complementarietat, incertesa.
- `ESP3_DISSENY_INVERS.md:280` en llista **cinc**: resposta absoluta, contrast espectral, complementarietat,
  incertesa i **factibilitat**.
- **Decisió (coordinador, 21-12-2026)**: **cinc capes** — `resposta_absoluta`, `contrast_espectral`,
  `complementarietat`, `incertesa`, `factibilitat` — i **talls XY, XZ i YZ**. Encara **no s'implementen**: la
  pestanya I0 queda buida i la vista només llegirà les capes que neidet escrigui, quantes que siguin.

*(La tercera divergència —dos talls espacials a l'encàrrec, tres a `ESP3_DISSENY_INVERS.md:133`— queda tancada
per la mateixa decisió: **XY, XZ i YZ**, reservats a `cfast.PENDENTS` i no implementats.)*

---

## §D · Els camps de `cfast.FALTS`, amb el fitxer i el camp on haurien de sortir

Aquesta és la **llista curta que se li retorna** perquè neidet els exporti. Sota `disseny/cfast/`, cap d'aquests
camp hi és avui; la UI mostra on buscar i no'n inventa cap valor. **Són nou**: la D.1 s'ha tancat el 21-12.

| # | Camp | On és avui (i per què no n'hi ha prou) | On hauria de sortir |
|---|---|---|---|
| D.1 | ~~`diàmetre` del tub~~ · **TANCAT** | **Decisió del coordinador (21-12)**: la UI el llegeix de `NEUDET_ROOT/mc/geant4/detector/config/tubs.json`, una **consulta, no un càlcul**. Surt de `cfast.FALTS` i ho fixa un test bessó amb el catàleg real | **Un avís**: el catàleg porta **radis i longituds** (`Rcan`, `Ractive`, `Lactive`, `L_total_cm`), **cap diàmetre**. La UI pinta els radis tal quals i **no els multiplica per 2**, perquè això ja seria calcular. Si neidet vol el diàmetre com a camp, l'escriu ell al catàleg |
| D.2 | `id` de la demanda | cap artefacte de C-FAST no en porta cap | `disseny/cfast/simui/index.json#registres[i].id_demanda`, i el fitxer de la demanda al costat |
| D.3 | `generador` i `metode` del dissenyador | `cf4c/meta.json#extra.generador` = `"PCG64"` és el generador d'**aleatoris**; `M1R/pareto.json` té `ajust`/`validacio` però no diu quin generador invers (I.2–I.4) ho va fer | `disseny/cfast/<fase>/meta.json#extra.generador_invers` i `#extra.metode`, o per candidat al registre (§A) |
| D.4 | `llavor` (el valor, no un booleà) | `cf4c/meta.json#extra.llavor` = `20261221` ja hi és, però només pels comptes aleatoris; `M1R/replica.json#fonts[k].seed_hash_E` i `parells[k].seed_comuna` segueixen sent **booleans** | afegir `seed` al costat del booleà (mantenir `seed_comuna`): el booleà diu si era comuna, no quina era, i no reprodueix res |
| D.5 | `pressupost` consumit (segons de GPU) | `<fase>/meta.json#runtime` = `{created_utc, host, python, argv, device, env}`; `device` és `"cpu"` però **no hi ha durada** | `<fase>/meta.json#budget.segons` (i `segons_gpu` si n'hi ha), per fase i per candidat |
| D.6 | `previst` vs `verificat` com a parella | `ESP3_DISSENY_INVERS.md:135` ho demana («el guany previst i el mesurat»); cap artefacte porta les dues xifres juntes | `<fase>/meta.json#guany = {previst, verificat}`, i el reflect al registre (§A) |
| D.7 | `A` (agrupació) com a clau de candidat | `pre_b2/pesos.json#detectors[i].estimadors` té `principal`/`secundari`/`suma`, no una clau `A` | `pre_b2/pesos.json#detectors[i].A` i `index.json#registres[i].A` |
| D.8 | L'esquelet sencer del **mapa I0** | cap artefacte sota `disseny/cfast/` s'hi acosta | §B sencer: `disseny/cfast/i0/mapa.json` |
| D.9 | Pressupost i demanda de **CF.4a** i **CF.4c** | `cf4a/meta.json` i `cf4c/meta.json` porten `git`, `inputs`, `runtime` i `warnings`: es poden datar i citar, però no dir quant van costar ni de quina demanda surten | `cf4a/meta.json#budget` i `#id_demanda`; idem `cf4c/` |
| D.10 | **CF.4a** dins de l'índex vivent — **APROVAT** | `disseny/cfast/cf4a/` hi és i és citable (commit neidet `7a937a89ce22`), però **no** hi és `disseny/cfast/simui/index.json` | **El coordinador ho ha aprovat (21-12) i neidet hi afegirà CF.4a.** La UI ja llegeix CF.4a pel seu camí (`cf4a()`); l'índex hi afegirà els registres amb `etapa: "CF.4a"` |

A més, l'**exportació pròpia de la UI** (`disseny/cfast/simui/{index.json, corbes.json.gz}`) **sí que hi és** com
a índex vivent, però CF.4a i CF.4c **no hi figuren**: la Galeria en cau als fitxers de `disseny/cfast/` i ho diu.
No és una mancança de camp, sinó de cobertura de l'índex (D.10).

---

## §E · Què fa la UI quan neidet exporti

Res de càlcul. En arribar els camps:

- **§A**: el registre passa a portar el que la vista ja demana; la UI deixa de dir «on buscar» i pinta el valor.
  `ajust` i `validacio` es continuen pintant **per separat**, mai ajuntats.
- **§B**: la pestanya I0, avui buida i marcada com a pendent, passa a llegir `mapa.json` i pintar les capes que
  hi hagin; els talls espacials QUEDEN reservats i no s'implementen sense ordre.
- **§C**: quan neidet triï un nom i unes capes, la UI talla la divergència i el test que la fixa.
- **§D**: cada fila es tanca sols quan el camp hi és. `cfast.FALTS` **ja ha baixat de deu a nou** (D.1 tancada:
  el catàleg de tubs); les altres nou esperen l'exportació de neidet.

**Marcats com a pendents**: només **B2** (les dades no hi són). **CF.4a i CF.4c ja es llegeixen**
(`cf4a()` al pas Finestres, `cf4c()` a Fonts i comptatge).

**Avís ja fixat amb test**: el camp `forma` d'aquestes dues fases és la **font** (`C_AmBe`, `S_U235_Al27`, …) i no
la forma del detector, per això la UI només hi manda la selecció a `comptatge`/`suma_ponderacio`.