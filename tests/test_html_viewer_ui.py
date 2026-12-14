"""Test mínim per a la visualització d'informes .html dins simui (CAMPANYA-INFORMES)."""
import json
from pathlib import Path
from simui import campanya_vista as CV


def test_html_servible_i_iframe_al_visor(tmp_path: Path):
    assert CV.TIPUS[".html"] == "text/html; charset=utf-8"
    d = tmp_path / "camp_html"
    inf = d / "etapes" / "S1" / "informes"
    inf.mkdir(parents=True)
    f = inf / "esquema.html"
    f.write_text("<html><body>ok</body></html>", encoding="utf-8")
    manifest = {
        "id": "camp_html",
        "definicio": {"campanya_yaml": "campanya.yaml", "definicio": None},
        "certificacio": None,
        "etapes": [],
        "export": None,
        "judici": None,
        "report": [],
        "estat": "definitiva",
    }
    (d / "campanya_ui.json").write_text(json.dumps(manifest), encoding="utf-8")
    res = CV.fitxer(d, "etapes/S1/informes/esquema.html")
    assert res == f.resolve()
    assert CV.tipus_de(res) == "text/html; charset=utf-8"
    idx = (Path(CV.__file__).parent / "static" / "index.html").read_text(encoding="utf-8")
    assert "ifr.srcdoc = FX.text" in idx
