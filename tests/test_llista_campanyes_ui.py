"""La llista de campanyes (Albert, 27-12): plegada, per data de creació, amb l'estat a cada fila."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

INDEX = (Path(__file__).resolve().parents[1] / "src" / "simui" / "static" / "index.html").read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("node") is None, reason="cal node")
def test_el_mes_surt_de_la_data_de_creacio(tmp_path):
    a = INDEX.index("const NZ_MESOS")
    f = tmp_path / "m.js"
    f.write_text(INDEX[a:INDEX.index("// La llista va plegada", a)] +
                 "console.log(JSON.stringify([{creada:'2026-12-27'},{creada:'2026-10-01'},{creada:null}].map(nzMes)))", encoding="utf-8")
    r = subprocess.run(["node", str(f)], capture_output=True, text=True, check=True).stdout
    assert json.loads(r) == ["Desembre 2026", "Octubre 2026", "Sense data"]


def test_la_llista_va_plegada_i_cada_fila_porta_data_nom_i_estat():
    cos = INDEX.split("function nzPintaLlista", 1)[1].split("function nzMarcaLlista", 1)[0]
    assert "n-dia" in cos and "n-nom" in cos and "kTagYaml(c.estat_yaml)" in cos and "perMes(princ)" in cos
    assert "#n-calaix{display:none}" in INDEX and 'id="n-fixa"' in INDEX and 'id="n-cerca"' in INDEX


def test_el_calaix_obert_tapa_el_que_hi_ha_a_la_dreta():
    """Albert, 27-12: els passos i «Modifica la proposta» es veien per sobre de la llista. «sticky» fa capa pròpia i necessita z-index."""
    assert "z-index:40" in INDEX.split(".n-enganxat{")[1].split("}")[0]
