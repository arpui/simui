"""Empaqueta la vista de lectura de SimUI amb la demostració actual de neudet."""
import argparse
import json
from pathlib import Path

from simui.esp3_ui import funcionals
from simui.server import PAGE


def pagina():
    # Només incloure el renderitzador de lectura i les dades, sense cap accés a la xarxa.
    bloc = PAGE[PAGE.index("// ESP3-UI-BEGIN"):PAGE.index("// ESP3-UI-END")]
    mobil = PAGE[PAGE.index("<style>"):PAGE.index("</style>") + len("</style>")]
    text = PAGE[PAGE.index("const escD ="):].splitlines()[0]
    format_num = PAGE[PAGE.index("function fmtNum("):].split("\n}", 1)[0] + "\n}"
    dades = json.dumps(funcionals(), ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    return f"""<!doctype html><html lang="ca"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SimUI · Laboratori · Funcionals</title>
{mobil}<style>body{{overflow:auto;height:auto}}main{{max-width:1180px;margin:auto;padding:16px;display:block}}
main h1{{font-size:21px}} #e-funcionals{{padding:16px}}</style>
<main><h1>SimUI · Laboratori · Funcionals</h1>
<p>Campanya de demostració · còpia local interactiva · només lectura</p>
<article class="card"><div id="e-funcionals"></div></article></main>
<script>
const Q=s=>document.querySelector(s), api=async()=>({dades});
{text}
{format_num}
{bloc}
e3FunCarrega();
</script></html>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sortida", type=Path)
    args = parser.parse_args()
    with args.sortida.open("x", encoding="utf-8") as f:
        f.write(pagina())
