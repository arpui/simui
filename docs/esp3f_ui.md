# Laboratori · Funcionals

Des del Laboratori, obrir **Funcionals**. La vista té dues parts de lectura. L'artefacte de neudet que l'alimenta
(`esp3f_demo_v1`) és **exploratori i provisional**: no és un contracte nou, no substituta `esp3_v2` ni el §30, i la UI
el mostra sempre amb l'avís visible.

- **Campanya sintètica** permet triar candidat, classe de pesos i calibratge M o un punt Pβ. El cercle continu marca un punt no dominat entre els ajustos exportats. El discontinu localitza el Pβ triat. La taula mostra els punts coincidents i els inviables. La resposta ideal del comptador és 1 a totes les energies. B i V són fraccions, no percentatges.
- **Estudis G4 i B1g** mostra l'efecte de reservar dades i desplaçar la font. Les taules de G4 i B1g usen pesos diferents ajustats amb el motor indicat. Els camps de biaix i de canvi relatiu s'hi mostren en percentatge. El percentil de la diferència de biaixos es llegeix en punts percentuals. Les conclusions són exploratòries. No s'activa cap campanya.

L'API GET /api/esp3/funcionals llegeix els artefactes de `NEUDET_ROOT/disseny/experiments/esp3f/resultats/`. El document base és `f3/esp3f_demo_v1.json`. Si hi ha les carpetes dels estudis, el servidor valida els hashes dels calibratges, selecciona els registres del contrast principal per índex i afegeix `estudis` a la resposta. Si falta una de les peces del contrast, mostra l'error. La vista no ajusta pesos, no corre simulacions i no modifica esp3_v2 ni el contracte de campanyes.

Per generar la mateixa vista local sense servidor, amb l'entorn de SimUI activat, cal un camí de sortida nou.

```bash
export NEUDET_ROOT=/camí/al/checkout/neudet
PYTHONPATH=src python scripts/exporta_funcionals.py /tmp/funcionals.html
PYTHONPATH=src python -m pytest -q tests/test_esp3f_ui.py
```

La còpia incorpora el renderitzador i les dades del moment. Tornar a exportar després de canviar les dades. Per actualitzar l'esquema, coordinar amb l'autor del laboratori la lectura dels arxius de neudet i les proves de les
dues vistes; `NEUDET_ROOT` apunta al base `~/projects/neudet`, on l'artefacte ja és a `main`. El text del mètode i els judicis viuen a neudet, §14 d'ESP3_metode.md i informes d'ESP-3F.
