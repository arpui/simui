"""El servidor de la consola: `http.server` de la stdlib, sense dependències.

Rutes: `/` (la pàgina), `/api/meta`, `/api/llm`, `/api/render`, `/api/ask` (Simulació) i
`/api/design/{meta,load,check,view,export,ask}` + `/api/results` (el full de disseny) i
`/api/campanya/{schema,defaults,yaml,comprova,compta,objectius,desa,confirma,tanteig}` (Definició de campanya) i
`/api/campanyes`, `/api/campanya/{vista,carrega,fitxer}` (Campanyes: la campanya com a conjunt) i
`/api/inventari/{tubs,fitxa}` (Inventari de tubs: només lectura del que n'hi ha a neudet) i
`/api/esp3` (Espectrometria ESP-3: l'exemple `esp3_v1` provisional i la porta A, només lectura).
Els errors d'un disseny o d'un resultat són un 400 amb el motiu (`{"error": …}`), no un
forat: el que la pàgina ha de dir és què falta.
"""
from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict
from urllib.parse import parse_qs, quote, urlsplit

from . import api
from .api import ask, llm_status, meta, render_all
from . import campanya_vista as CV
from . import inventari as INV
from . import motors as MOT

PAGE_PATH = Path(__file__).resolve().parent / "static" / "index.html"   # es llegeix a cada petició: un canvi es veu recarregant, sense reiniciar
PAGE = PAGE_PATH.read_text()   # només per compatibilitat (scripts/serve.py l'importa); el servidor no el fa servir

#: Errors que són culpa de l'entrada (un disseny que no es pot llegir, un hash que no hi és…).
#: Tot el que no és d'aquesta llista és un forat de simphy i es retorna com a 500.
_ERRORS_D_ENTRADA = (ValueError, KeyError, RuntimeError)


def _null_nan(obj: Any) -> Any:
    """NaN/±Inf (recursiu) → null, a totes les respostes JSON.

    `json.dumps` amb `allow_nan=True` (el defecte) en escriu literals NaN/Infinity que cap
    `JSON.parse` entén: la pàgina els rebutja i tot el que porta dades ve a caure en buit.
    Un valor que neudet no té és un valor que la UI no mostra com a 0 sinó com a «—».
    """
    import math

    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: _null_nan(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_null_nan(v) for v in obj]
    return obj


class Handler(BaseHTTPRequestHandler):
    server_version = "simphy-ui"

    def _send(self, code: int, body: bytes, ctype: str, extra: Dict[str, str] | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj: Any, code: int = 200) -> None:
        self._send(code, json.dumps(_null_nan(obj), ensure_ascii=False, allow_nan=False).encode(),
                   "application/json; charset=utf-8")

    def _body(self) -> Dict[str, Any]:
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def _tracta(self, fn, *args) -> None:
        """Crida una funció de l'API i converteix els errors en una resposta llegible."""
        try:
            self._json(fn(*args))
        except _ERRORS_D_ENTRADA as exc:
            self._json({"error": str(exc) or type(exc).__name__}, 400)
        except Exception as exc:                              # noqa: BLE001
            self._json({"error": f"{type(exc).__name__}: {exc}", "forat": True}, 500)

    def do_GET(self) -> None:                                  # noqa: N802
        # La query (`/?ex=un_perp_detector`) la llegeix la pàgina, no el servidor.
        url = urlsplit(self.path)
        path = url.path
        if path in ("/", "/index.html"):
            self._send(200, PAGE_PATH.read_bytes(), "text/html; charset=utf-8")
        elif path == "/lab/q":
            self._send(200, PAGE_PATH.with_name("q.html").read_bytes(), "text/html; charset=utf-8")
        elif path.startswith("/lab/cp0/"):
            from .atles_cp import pagina
            self._send(*pagina(path.removeprefix("/lab/cp0/")))
        elif path.startswith("/lab/campanya/") and path.endswith("/visor"):
            from .passos_campanya import visor
            self._send(*visor(path.removeprefix("/lab/campanya/").removesuffix("/visor")))
        elif path == "/api/meta":
            self._json(meta())
        elif path == "/api/llm":
            self._json(llm_status())
        elif path == "/api/design/meta":
            self._tracta(api.design_meta)
        elif path == "/api/campanya/schema":
            self._tracta(api.campanya_schema)
        elif path == "/api/campanya/defaults":
            self._tracta(api.campanya_defaults)
        elif path == "/api/campanya/escenari":                # un escenari de simphy per omplir la taula (només lectura; si és de §24, rebot §25)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.campanya_escenari, q.get("nom", ""))
        elif path == "/api/results":
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.results, q.get("hash", ""), q.get("stage") or None, q.get("energia"),
                         q.get("campanya") or None)
        elif path == "/api/campanyes":
            # `?substituides=1` per veure també les declarades `substituïda_per` (clau ASCII: les altres del
            # nivell `/api` també ho són). Per defecte, fora de la llista (Albert, 24-11).
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.campanyes, q.get("substituides") or False)
        elif path == "/api/campanya/vista":
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.campanya_vista, q.get("id", ""))
        elif path == "/api/campanya/simulacre":               # «Prova amb un espectre»: només lectura
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.campanya_simulacre, q.get("id", ""), q.get("nom", ""))
        elif path == "/api/campanya/carrega":
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.campanya_carrega, q.get("id", ""))
        elif path == "/api/campanya/candidat":
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.campanya_candidat, q.get("id", ""), q.get("hash", ""), q.get("etapa") or None)
        elif path == "/api/campanya/candidat_escenari":        # RESULTATS-ESCENARI: l'escenari expandit del candidat (només lectura)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.campanya_candidat_escenari, q.get("id", ""), q.get("hash", ""), q.get("etapa") or None)
        elif path == "/api/esp3":                               # només lectura (GET): ESP-3, esquema esp3_v2 (provisional)
            self._tracta(api.esp3)
        elif path == "/api/esp3/demandes":                      # només lectura (GET): LABORATORI F1, demandes de l'exemple
            self._tracta(api.esp3_demandes)
        elif path == "/api/esp3/demanda":                       # només lectura (GET): una demanda YAML de l'exemple
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.esp3_demanda, q.get("id", ""))
        elif path == "/api/esp3/recerca":                      # només lectura (GET): LABORATORI F2, recerca ESP3-RES/F/F2
            self._tracta(api.esp3_recerca)
        elif path == "/api/esp3/funcionals":
            self._tracta(api.esp3_funcionals)
        elif path == "/api/esp3/laboratori":                   # només lectura (GET): prova L3/L4, exemple 64550e
            self._tracta(api.esp3_laboratori)
        elif path == "/api/esp3/campanyes":                    # només lectura (GET): LAB-CREF, campanyes reals
            self._tracta(api.esp3_campanyes)
        elif path == "/api/esp3/campanya":                     # només lectura (GET): LAB-CREF, una campanya
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.esp3_campanya, q.get("id", ""))
        elif path == "/api/perfil/llista":                     # només lectura (GET): perfil de capacitat, la galeria
            self._tracta(api.perfil_llista)
        elif path == "/api/perfil/finestres/llista":           # només lectura (GET): perfils reals + previsió d'A i I
            self._tracta(api.perfil_finestres_llista)
        elif path == "/api/perfil/finestres":                  # només lectura (GET): un `neudet_perfil_finestres_v1`
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.perfil_finestres, q.get("detector", ""))
        elif path == "/api/perfil/comparador":                 # només lectura (GET): comparador C1 · A · I
            self._tracta(api.perfil_comparador)
        elif path == "/api/perfil":                            # només lectura (GET): perfil d'un detector
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.perfil, q.get("detector", ""))
        elif path == "/api/algorisme/demandes":                # només lectura (GET): v7 S4, què es pot comparar
            self._tracta(api.algorisme_demandes)
        elif path == "/api/algorisme/compara":
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.algorisme_compara, q.get("sel", ""))
        elif path == "/api/passos/llista":                     # només lectura (GET): campanya pas a pas, quines en tenen
            self._tracta(api.passos_llista)
        elif path == "/api/passos":                            # només lectura (GET): campanya pas a pas, `neudet_passos_v1`
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.passos, q.get("id", ""))
        elif path == "/api/labcp":                             # només lectura (GET): Lab CP, el menú i què hi falta
            self._tracta(api.labcp)
        elif path == "/api/marc":                              # només lectura (GET): mètode i marc, trossos dels documents
            self._tracta(api.marc)
        elif path == "/api/esp3/galeria":                      # només lectura (GET): LAB-D3C, banc de geometries
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.esp3_galeria, q.get("id", ""))
        elif path == "/api/esp3/matriu":                       # només lectura (GET): LAB-D3C, E/R/sig d'un R.npz
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.esp3_matriu, q.get("id", ""), q.get("dir", ""))
        elif path == "/api/cfast":                             # només lectura (GET): LAB-CFAST, resum del banc
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.cfast, q.get("index_R", ""))
        elif path == "/api/cfast/vista":                       # només lectura (GET): LAB-CFAST, una vista amb la selecció
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.cfast_vista, q.get("nom", ""), q.get("index_R", ""), q.get("forma", ""),
                         q.get("id_espectre", ""), q.get("corbes", ""))
        elif path == "/api/campanya/espectro":                 # només lectura (GET): ESPECTRO-UI, contracte §30
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.campanya_espectro, q.get("id", ""), q.get("hash", ""))
        elif path == "/api/campanya/informes":                 # només lectura (GET): INFORMES-UI, contracte §34
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.campanya_informes, q.get("id", ""), q.get("hash", ""))
        elif path == "/api/campanya/dieaway":                  # només lectura (GET): DIEAWAY, contracte §33
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.campanya_dieaway, q.get("id", ""), q.get("hash", ""))
        elif path == "/api/campanya/fluencia_3d":              # només lectura (GET): FLUENCIA-3D, contracte §37
            self._fluencia_3d(parse_qs(url.query))
        elif path == "/api/campanya/formules":
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.campanya_formules, q.get("id", ""), q.get("etapa", ""), q.get("hash", ""))
        elif path == "/api/campanya/criteris":                 # només lectura (GET): els criteris de l'etapa i els seus guanyadors
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.campanya_criteris, {"id": q.get("id", ""), "etapa": q.get("etapa", ""), "motor": q.get("motor", "")})
        elif path == "/api/campanya/pla_verificacio":          # només lectura (GET): el pla de Geant4; no llança res
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.campanya_pla_verificacio, {"id": q.get("id", ""), "etapa": q.get("etapa", ""), "motor": q.get("motor", "")})
        elif path == "/api/campanya/entre":                    # només lectura (GET): fracció d'H₂O i ρ de neudet (§17b/§23)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._tracta(api.campanya_entre, q)
        elif path == "/api/campanya/fitxer":
            self._fitxer_campanya(parse_qs(url.query))
        elif path == "/api/inventari/tubs":                    # només lectura (GET): l'inventari de neudet, tal com és
            self._tracta(api.inventari_tubs)
        elif path == "/api/tasques":                           # només lectura (GET): els TAULER i el backlog de neudet
            self._tracta(api.tasques)
        elif path == "/api/motors":                            # només lectura (GET): límits dels motors i discrepàncies de neudet
            self._tracta(api.motors)
        elif path == "/api/motors/doc":                        # documentació de referència de motors (llista blanca explícita)
            self._doc_motors(parse_qs(url.query))
        elif path == "/api/inventari/fitxa":                   # el .md que anomena validacions.json per un tub del catàleg
            self._fitxa_inventari(parse_qs(url.query))
        else:
            self._json({"error": f"no hi ha {path}"}, 404)

    def _fitxer_campanya(self, q: Dict[str, Any]) -> None:
        """Un fitxer d'una campanya (figura, report, yaml). Fora de la campanya, un 403; sense fitxer, un 404."""
        try:
            f = api.campanya_fitxer(q.get("id", [""])[0], q.get("rel", [""])[0])
        except CV.Prohibit as exc:
            self._json({"error": str(exc)}, 403)
            return
        except _ERRORS_D_ENTRADA as exc:
            self._json({"error": str(exc) or type(exc).__name__}, 400)
            return
        if not f.is_file():
            self._json({"error": f"no hi ha {f.name} a la campanya"}, 404)
            return
        # FITXERS-UI (encàrrec 2026-11-19): el visor posa el camí absolut i la data a dalt; per un enllaç del
        # llistat no hi ha cap `_fitxers_veure` on mirar-los, així que van amb la resposta. El camí, escapats
        # per si un nom té caràcters que una capçalera HTTP no accepta (el visor el torna a llegir sencer).
        extra = {"X-Content-Type-Options": "nosniff",
                 "X-Cam-i": quote(str(f)), "X-Mtime": CV.mtime_iso(f)}
        if f.suffix.lower() == ".svg":
            extra["Content-Security-Policy"] = "sandbox"       # un SVG servit no executa res
        self._send(200, f.read_bytes(), CV.tipus_de(f), extra)

    def _fluencia_3d(self, q: Dict[str, Any]) -> None:
        """La fluència 3D d'un candidat (§37e): el veredicte com a JSON, o els bytes del `.npz`
        amb `dades=1`. El tall i la quantització els fa el navegador: aquí no es calcula res.
        Sense dades, un 404 amb el motiu (on s'ha buscat), no un forat."""
        id_ = (q.get("id") or [""])[0]
        hash_ = (q.get("hash") or [""])[0]
        motor = (q.get("motor") or [""])[0]
        try:
            if (q.get("dades") or [""])[0]:
                f = api.campanya_fluencia_fitxer(id_, hash_, motor or None)
                if f is None:
                    self._json({"error": f"no hi ha fluència 3D per a {id_}/{hash_}"}, 404)
                    return
                self._send(200, f.read_bytes(), "application/octet-stream",
                           {"X-Content-Type-Options": "nosniff", "X-Cam-i": quote(str(f))})
                return
            e = api.campanya_fluencia(id_, hash_, motor or None)
        except _ERRORS_D_ENTRADA as exc:
            self._json({"error": str(exc) or type(exc).__name__}, 400)
            return
        except Exception as exc:                                # noqa: BLE001
            self._json({"error": f"{type(exc).__name__}: {exc}", "forat": True}, 500)
            return
        if not e.get("dades"):
            # §37e: sense dades, 404. El cos porta també `error` perquè `api()` del JS mostri el motiu
            # (on s'ha buscat) i no «HTTP 404».
            self._json({**e, "error": e.get("motiu") or f"sense càlcul de fluència 3D per a {id_}/{hash_}"}, 404)
            return
        self._json(e, 200)

    def _doc_motors(self, q: Dict[str, Any]) -> None:
        """Documentació associada als motors (només lectura, llista blanca a `motors.DOCS_MOTORS`)."""
        try:
            f = MOT.doc_fitxer(q.get("rel", [""])[0])
        except PermissionError as exc:
            self._json({"error": str(exc)}, 403)
            return
        except FileNotFoundError as exc:
            self._json({"error": str(exc)}, 404)
            return
        except _ERRORS_D_ENTRADA as exc:
            self._json({"error": str(exc) or type(exc).__name__}, 400)
            return
        self._send(200, f.read_bytes(), CV.tipus_de(f),
                   {"X-Content-Type-Options": "nosniff",
                    "X-Cam-i": quote(str(f)), "X-Mtime": CV.mtime_iso(f)})

    def _fitxa_inventari(self, q: Dict[str, Any]) -> None:
        """La fitxa d'un tub del catàleg (INVENTARI-UI): el .md que anomena `validacions.json`.

        El camí no el tria la pàgina: només se'n serveixen els que `inventari.fitxes()` ha donat
        (relatius a neudet); qualsevol altre, un 403. Les mateixes capçaleres de camí i data que
        el visor de campanyes, perquè el visor les llegeix igual.
        """
        try:
            f = INV.fitxa_fitxer(q.get("rel", [""])[0])
        except PermissionError as exc:
            self._json({"error": str(exc)}, 403)
            return
        except _ERRORS_D_ENTRADA as exc:
            self._json({"error": str(exc) or type(exc).__name__}, 400)
            return
        self._send(200, f.read_bytes(), CV.tipus_de(f),
                   {"X-Content-Type-Options": "nosniff",
                    "X-Cam-i": quote(str(f)), "X-Mtime": CV.mtime_iso(f)})

    def do_POST(self) -> None:                                 # noqa: N802
        try:
            body = self._body()
        except json.JSONDecodeError as exc:
            self._json({"error": f"el cos no és JSON: {exc}"}, 400)
            return
        path = urlsplit(self.path).path
        if path == "/api/render":
            self._json({"results": render_all(body.get("spec") or {})})
        elif path == "/api/ask":
            self._json(ask(str(body.get("prompt") or ""), body.get("backend")))
        elif path == "/api/design/load":
            self._tracta(api.design_load, body)
        elif path == "/api/design/check":
            self._tracta(api.design_check, body)
        elif path == "/api/design/view":
            self._tracta(api.design_view, body)
        elif path == "/api/design/ask":
            self._tracta(api.design_ask, body)
        elif path == "/api/campanya/yaml":
            self._tracta(api.campanya_yaml, body)
        elif path == "/api/campanya/comprova":
            self._tracta(api.campanya_comprova, body)
        elif path == "/api/campanya/compta":
            self._tracta(api.campanya_compta, body)
        elif path == "/api/campanya/escenari":
            self._tracta(api.campanya_escenari, body)
        elif path == "/api/campanya/yaml_bloc":
            self._tracta(api.campanya_yaml_bloc, body)
        elif path == "/api/campanya/bases_c1":
            self._tracta(api.campanya_bases_c1, body)
        elif path == "/api/campanya/reselecciona":
            self._tracta(api.campanya_reselecciona, body)
        elif path == "/api/campanya/desa_criteri":
            self._tracta(api.campanya_desa_criteri, body)
        elif path == "/api/campanya/exemple":
            self._tracta(api.campanya_exemple, body)
        elif path == "/api/campanya/geometria":
            self._tracta(api.campanya_geometria, body)
        elif path == "/api/campanya/objectius":
            self._tracta(api.campanya_objectius, body)
        elif path == "/api/campanya/desa":
            self._tracta(api.campanya_desa, body)
        elif path == "/api/campanya/desa_nova":
            self._tracta(api.campanya_desa_nova, body)
        elif path == "/api/campanya/confirma":
            self._tracta(api.campanya_confirma, body)
        elif path == "/api/campanya/tanteig":
            self._tracta(api.campanya_tanteig, body)
        elif path == "/api/design/export":
            try:
                data, nom = api.design_export(body)
            except _ERRORS_D_ENTRADA as exc:
                self._json({"error": str(exc) or type(exc).__name__}, 400)
                return
            except Exception as exc:                          # noqa: BLE001
                self._json({"error": f"{type(exc).__name__}: {exc}", "forat": True}, 500)
                return
            self._send(200, data, "application/zip",
                       {"Content-Disposition": f'attachment; filename="{nom}.zip"'})
        else:
            self._json({"error": f"no hi ha {path}"}, 404)

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write(f"[ui] {self.address_string()} {fmt % args}\n")


class _Servidor(ThreadingHTTPServer):
    """Si el navegador tanca la connexió a mitges (recarregar, anar a una altra pestanya), no és cap error nostre:
    no s'imprimeix la traça. Tota la resta d'excepcions es continuen veient."""

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            return
        super().handle_error(request, client_address)


def make_server(host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    return _Servidor((host, port), Handler)
