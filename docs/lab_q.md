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

## Afegir un estudi

1. Registra els documents estàtics a `PAGES` de `src/simui/atles_cp.py`
   i al selector de l’Atles a `static/index.html`. Conserva les claus anteriors.
2. Afegeix una fila a `groups` de `static/q.html` amb títol, pregunta,
   clau del visor, informe, protocol opcional i annexos opcionals.
   La cerca i la navegació es generen a partir de les files.
3. Executa `python -m unittest discover -s tests -p test_atles_cp.py`.
   Comprova el visor en el marc aïllat, el retorn i els documents amb
   la versió corresponent de neudet.
