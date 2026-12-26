# Q al Laboratori

Obre **Laboratori → Q · Espectrometria** o entra directament a
`/lab/q`. La ruta `/lab/q#finestres-lliures-cp` obre el mapa.
L’accés directe funciona sense carregar cap campanya ni l’exemple ESP-3.

Amb l’entorn habitual de SimUI, des de l’arrel del repositori es pot executar

```sh
NEUDET_ROOT="$(cd ../neudet && pwd)" python scripts/serve.py --port 18765
```

La primera edició resumeix els documents de neudet a `dac2c929`.
Els fitxers es llegeixen de `NEUDET_ROOT/disseny/experiments/esp3f/cp0`
en cada consulta. Per repetir aquesta edició cal apuntar a aquella revisió.
La portada manté el resum datat de B1. Si es canvia d’edició, revisa també
la data, el nombre de pàgines, els recomptes i les hipòtesis amb el dossier
i l’informe de finestres lliures.

## Gas lliure de ³He

Al grup **Experiments**, obre **Gas lliure de ³He → Visor** o entra a
`/lab/q#gas-familia-cp`. També hi ha accés des del selector de l’Atles.
Cal una revisió de neudet amb `gas_familia.html` i els informes del gas.
La primera edició de l’arxiu no els inclou. El visor permet comparar sis
dissenys, explorar el mapa de talls i calcular la qualitat de finestres
pròpies amb les respostes arxivades. Aquest estudi compara
distribucions de gas en camp de PE massís. Encara queda pendent validar
el transport amb la cavitat d’aire i el gas instal·lat.

## Afegir un estudi

1. Registra els documents estàtics a `PAGES` de `src/simui/atles_cp.py`
   i al selector de l’Atles a `static/index.html`. Conserva les claus anteriors.
2. Afegeix una fila a `groups` de `static/q.html` amb títol, pregunta,
   clau del visor, informe, protocol opcional i annexos opcionals.
   La cerca i la navegació es generen a partir de les files.
3. Executa `python -m unittest discover -s tests -p test_atles_cp.py`.
   Comprova el visor en el marc aïllat, el retorn i els documents amb
   la versió corresponent de neudet.

**Evolució de la cerca** obre `/lab/q#cerca-gas-cp`. Compara els passos
dels tres ajustos i les rèpliques. **Demandes** explica la sintaxi de les
finestres. Vegeu [l’inventari entre branques](seguiment_lab.md) per triar
la parella de revisions i comprovar quin Lab les serveix.
