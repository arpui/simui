"""Laboratori · Lab CP (CP.0 a QSL.8). Documents estàtics de neudet, sense accés a les campanyes.

Els visors (`.html`) es serveixen tal com són, tancats en un `iframe` sense permisos. Els informes (`.md`) els dona
format la pàgina. Aquí no es copia ni es calcula res: si un fitxer no hi és, es diu en quina branca de neudet és.
"""
from pathlib import Path
from typing import Any, Dict

from simphy.mcgen import design

from . import neudet_branques as NB

DIR_REL = "disseny/experiments/esp3f/cp0"
#: el menú: grup → tema → documents (clau, nom del botó, fitxer). Cada clau surt una sola vegada.
GRUPS = (
    ("CP.0–2 · El camp de resposta", (
        ("CP.0 · Atles i generadors", (
            ("atles", "Visor", "atles.html"),
            ("informe", "Decisions i límits", "ATLES.md"),
            ("protocol", "Protocol", "PROTOCOL_ATLES.md"),
        )),
        ("CP.0 · Gradient i moviment", (
            ("gradient", "Visor", "visor.html"),
            ("origen", "Antecedent CP.0", "README.md"),
            ("protocol-cp0", "Protocol", "PROTOCOL.md"),
            ("prediccions", "Prediccions congelades", "PREDICCIONS.md"),
        )),
        ("CP.1 · Ombra i finestres", (
            ("ombra", "Visor", "ombra.html"),
            ("protocol-ombra", "Protocol", "PROTOCOL_OMBRA.md"),
        )),
        ("CP.1b–d · Forma i selecció", (
            ("forma", "Visor", "forma.html"),
            ("informe-forma", "Informe", "FORMA.md"),
            ("protocol-forma", "Protocol", "PROTOCOL_FORMA.md"),
        )),
        ("CP.1e–f · Tubs i llistes", (
            ("unitat", "Visor", "unitat.html"),
            ("informe-unitat", "Informe", "UNITAT.md"),
            ("protocol-unitat", "Protocol", "PROTOCOL_UNITAT.md"),
            ("inventari-cp2", "Inventari CP.2", "INVENTARI_CP2.md"),
        )),
        ("CP.1g–2b · Atles de 50 cm i soroll", (
            ("pilot", "Visor", "pilot.html"),
            ("informe-pilot", "Informe", "PILOT.md"),
            ("protocol-camp", "Protocol", "PROTOCOL_CAMP.md"),
        )),
    )),
    ("CP.3–8 · Transport i cost", (
        ("CP.3 · Trajectòries i K", (
            ("trajectories", "Visor", "trajectories.html"),
            ("informe-k", "Informe", "TRAJECTORIES.md"),
            ("protocol-k", "Protocol", "PROTOCOL_K.md"),
        )),
        ("CP.4 · Supervivència virtual", (
            ("supervivencia", "Visor", "supervivencia.html"),
            ("informe-sv", "Informe", "SUPERVIVENCIA.md"),
        )),
        ("CP.5 · Operador local de polietilè", (
            ("operador", "Visor", "operador.html"),
            ("informe-op", "Informe", "OPERADOR.md"),
        )),
        ("CP.5c–f · Llindar, angles i malla", (
            ("reduccio", "Visor", "reduccio.html"),
            ("informe-reduccio", "Informe", "REDUCCIO.md"),
            ("protocol-reduccio", "Protocol", "PROTOCOL_REDUCCIO.md"),
        )),
        ("CP.6 · Camp buit x04", (
            ("cp6", "Visor", "cp6.html"),
            ("informe-cp6", "Informe", "CP6.md"),
            ("protocol-cp6", "Protocol", "PROTOCOL_CP6.md"),
        )),
        ("CP.6b–7b · Vora i ombra", (
            ("cp7", "Visor", "cp7.html"),
            ("informe-cp7", "Informe", "CP7.md"),
            ("protocol-cp7", "Protocol", "PROTOCOL_CP7.md"),
        )),
        ("CP.7c–8a · Malla, material i cost", (
            ("cp8", "Visor", "cp8.html"),
            ("informe-cp8", "Informe", "CP8.md"),
            ("protocol-cp8", "Protocol", "PROTOCOL_CP8.md"),
        )),
        ("CP.8b–c · Convergència i interfícies", (
            ("cp8bc", "Visor", "cp8bc.html"),
            ("informe-cp8bc", "Informe", "CP8BC.md"),
            ("protocol-cp8bc", "Protocol", "PROTOCOL_CP8BC.md"),
        )),
        ("CP.8d–f · Cordes i transferència", (
            ("cp8def", "Visor", "cp8def.html"),
            ("informe-cp8def", "Informe", "CP8DEF.md"),
            ("protocol-cp8def", "Protocol", "PROTOCOL_CP8DEF.md"),
        )),
    )),
    ("Triar canals i posicions", (
        ("Cribratge · camp buit i radial", (
            ("tria", "Visor", "tria.html"),
            ("informe-tria", "Informe", "TRIA.md"),
            ("protocol-tria", "Protocol", "PROTOCOL_TRIA.md"),
        )),
        ("Invers continu i lectura", (
            ("continu", "Visor", "continu.html"),
            ("informe-continu", "Informe", "CONTINU.md"),
            ("protocol-continu", "Protocol", "PROTOCOL_CONTINU.md"),
        )),
        ("Signatures ideals", (
            ("signatures", "Visor", "signatures.html"),
            ("informe-signatures", "Informe", "SIGNATURES.md"),
            ("protocol-signatures", "Protocol", "PROTOCOL_SIGNATURES.md"),
        )),
        ("Terna 3D", (
            ("terna", "Visor", "terna.html"),
            ("informe-terna", "Informe", "TERNA.md"),
            ("protocol-terna", "Protocol", "PROTOCOL_TERNA.md"),
        )),
        ("Volum i informació", (
            ("volum", "Visor", "volum.html"),
            ("informe-volum", "Informe", "VOLUM.md"),
            ("protocol-volum", "Protocol", "PROTOCOL_VOLUM.md"),
        )),
        ("Projecció i cerca", (
            ("projeccio", "Visor", "projeccio.html"),
            ("informe-projeccio", "Informe", "PROJECCIO.md"),
            ("protocol-projeccio", "Protocol", "PROTOCOL_PROJECCIO.md"),
        )),
        ("Informació pendent", (
            ("innovacio", "Visor", "innovacio.html"),
            ("informe-innovacio", "Informe", "INNOVACIO.md"),
            ("protocol-innovacio", "Protocol", "PROTOCOL_INNOVACIO.md"),
        )),
        ("Canals complementaris", (
            ("parelles-cp", "Visor", "parelles.html"),
            ("informe-parelles-cp", "Informe", "PARELLES.md"),
            ("protocol-parelles-cp", "Protocol", "PROTOCOL_PARELLES.md"),
        )),
        ("Canvis espectrals", (
            ("subespais-cp", "Visor", "subespais.html"),
            ("informe-subespais", "Informe", "SUBESPAIS.md"),
            ("protocol-subespais", "Protocol", "PROTOCOL_SUBESPAIS.md"),
        )),
        ("Canvi de banc", (
            ("canvi-cp", "Visor", "canvi.html"),
            ("informe-canvi", "Informe", "CANVI.md"),
            ("protocol-canvi", "Protocol", "PROTOCOL_CANVI.md"),
        )),
        ("Perfil per energia", (
            ("perfil-cp", "Visor", "perfil.html"),
            ("informe-perfil", "Informe", "PERFIL.md"),
            ("protocol-perfil", "Protocol", "PROTOCOL_PERFIL.md"),
        )),
        ("Qualitat exclusiva", (
            ("contrastos-cp", "Visor", "contrastos.html"),
            ("informe-contrastos", "Informe", "CONTRASTOS.md"),
            ("protocol-contrastos", "Protocol", "PROTOCOL_CONTRASTOS.md"),
        )),
    )),
    ("Q · Què pot donar la geometria", (
        ("Dossier de recerca", (
            ("dossier-q-cp", "Visor", "dossier_q.html"),
            ("index-q-cp", "Arxiu Q", "INDEX_Q.md"),
            ("integracio-q", "Integració de Q", "INTEGRACIO_Q.md"),
            ("bibliografia-q", "Bibliografia Q", "BIBLIOGRAFIA_Q.md"),
        )),
        ("Selecció i marge d’error", (
            ("disseny-q-cp", "Visor", "disseny_q.html"),
            ("informe-disseny-q", "Informe", "DISSENY_Q.md"),
            ("protocol-disseny-q", "Protocol", "PROTOCOL_DISSENY_Q.md"),
        )),
        ("Geometries noves", (
            ("genera-q-cp", "Visor", "genera_q.html"),
            ("informe-genera-q", "Informe", "GENERACIO_Q.md"),
            ("protocol-genera-q", "Protocol", "PROTOCOL_GENERACIO_Q.md"),
            ("suport-genera-q", "Control del model d’ombres", "PROTOCOL_SUPORT_Q.md"),
        )),
        ("Contrast B1", (
            ("xarxa-q-cp", "Visor", "xarxa_q.html"),
            ("informe-xarxa-q", "Informe", "XARXA_Q.md"),
            ("protocol-xarxa-q", "Protocol", "PROTOCOL_XARXA_Q.md"),
            ("ombra-caixa18-cp", "Q · Correcció d’ombres", "OMBRA_CAIXA18.md"),
        )),
        ("30 repeticions", (
            ("replica-q-cp", "Visor", "replica_q.html"),
            ("informe-replica-q", "Informe", "REPLICA_Q.md"),
            ("protocol-replica-q", "Protocol", "PROTOCOL_REPLICA_Q.md"),
        )),
        ("Sis parelles B1", (
            ("replica-b1-cp", "Visor", "replica_b1.html"),
            ("informe-replica-b1", "Informe", "REPLICA_B1.md"),
            ("protocol-replica-b1", "Protocol", "PROTOCOL_REPLICA_B1.md"),
        )),
        ("Lector i extrapolació", (
            ("fora-q-cp", "Visor", "fora_q.html"),
            ("informe-fora-q", "Informe", "FORA_Q.md"),
        )),
        ("Informació sense lector", (
            ("ambiguitat-q-cp", "Visor", "ambiguitat_q.html"),
            ("informe-ambiguitat-q", "Informe", "AMBIGUITAT_Q.md"),
            ("protocol-ambiguitat-q", "Protocol", "PROTOCOL_AMBIGUITAT_Q.md"),
        )),
        ("Separació de pèrdues", (
            ("perdues-q-cp", "Visor", "perdues_q.html"),
            ("informe-perdues-q", "Informe", "PERDUES_Q.md"),
            ("protocol-perdues-q", "Protocol", "PROTOCOL_PERDUES_Q.md"),
        )),
        ("Mapa de finestres lliures", (
            ("finestres-lliures-cp", "Visor", "finestres_lliures.html"),
            ("informe-finestres-lliures", "Informe", "FINESTRES_LLIURES.md"),
            ("protocol-finestres-lliures", "Protocol", "PROTOCOL_FINESTRES_LLIURES.md"),
        )),
    )),
    ("Gas lliure · ³He", (
        ("Sis repartiments i finestres", (
            ("gas-familia-cp", "Visor", "gas_familia.html"),
            ("informe-gas-familia", "Informe", "GAS_FAMILIA.md"),
            ("protocol-gas-familia", "Protocol", "PROTOCOL_GAS_FAMILIA.md"),
            ("gas-mostres-cp", "Quatre configuracions sintètiques", "nuvol_exemple.html"),
            ("gas-nuvol-cp", "Núvol de tubs", "GAS_NUVOL.md"),
            ("gas-exposicio-cp", "Gas exterior i exposició", "GAS_BLOC_EXPOSICIO.md"),
            ("demandes-gas-cp", "Demandes", "GAS_DEMANDES.md"),
        )),
        ("Evolució de la cerca", (
            ("cerca-gas-cp", "Visor", "cerca_gas.html"),
            ("informe-gas-lliure", "On separar les captures", "GAS_LLIURE.md"),
            ("informe-gas-robust", "Modes i finestres", "GAS_ROBUST.md"),
        )),
        ("Què aporta la regió llunyana", (
            ("informe-gas-bloc", "Informe", "GAS_BLOC.md"),
            ("protocol-gas-bloc", "Protocol", "PROTOCOL_GAS_BLOC.md"),
        )),
        ("Q quan només canvia la malla de gas", (
            ("informe-gas-q", "Informe", "GAS_Q.md"),
            ("protocol-gas-q", "Protocol", "PROTOCOL_GAS_Q.md"),
        )),
    )),
    ("QSL · Detector, font i lector", (
        ("QSL.0–3 · Detector, font i lector", (
            ("qsl", "Visor", "qsl.html"),
            ("informe-qsl", "Informe", "QSL.md"),
            ("protocol-qsl", "Protocol", "PROTOCOL_QSL.md"),
            ("metode-qsl", "Mètode i reproducció QSL", "QSL_REPRODUCCIO.md"),
        )),
        ("QSL.4 · Les 26 geometries i el lector", (
            ("qsl4", "Visor", "qsl4.html"),
            ("informe-qsl4", "Informe", "QSL4.md"),
            ("protocol-qsl4", "Protocol", "PROTOCOL_QSL4.md"),
            ("lector-qsl", "Q, S i el lector · Estat i decisió", "QSL_LECTOR.md"),
        )),
        ("QSL.5 · Sense informació de font", (
            ("qsl5", "Visor", "qsl5.html"),
            ("informe-qsl5", "Informe", "QSL5.md"),
            ("protocol-qsl5", "Protocol", "PROTOCOL_QSL5.md"),
            ("control-qsl5", "Contraexemples QSL.5", "QSL5_CONTROL.md"),
        )),
        ("QSL.6 · Geometries i intervals", (
            ("qsl6", "Visor", "qsl6.html"),
            ("informe-qsl6", "Informe", "QSL6.md"),
            ("protocol-qsl6", "Protocol", "PROTOCOL_QSL6.md"),
        )),
        ("QSL.7 · Quan el lector fa servir una resposta equivocada", (
            ("qsl7", "Visor", "qsl7.html"),
            ("informe-qsl7", "Informe", "QSL7.md"),
            ("protocol-qsl7", "Protocol", "PROTOCOL_QSL7.md"),
        )),
        ("QSL.8 · Què continua sent ambigu amb comptatge perfecte", (
            ("qsl8", "Visor", "qsl8.html"),
            ("informe-qsl8", "Informe", "QSL8.md"),
            ("protocol-qsl8", "Protocol", "PROTOCOL_QSL8.md"),
            ("calcul-qsl8", "Càlcul", "QSL8_CALCUL.md"),
            ("revisio-qsl8", "Revisió de la decisió", "QSL8_REVISIO.md"),
        )),
    )),
)
PAGES = {clau: fitxer for _, temes in GRUPS for _, docs in temes for clau, _, fitxer in docs}
#: fitxers que es baixen des de l'arxiu Q (`/lab/q`); no surten al menú.
DOWNLOADS = {"pdf-q": "Dossier_Q.pdf", "font-q": "DOSSIER_Q.md"}
POLICY = "sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; frame-ancestors 'self'"
#: el dossier enllaça altres documents: el clic el rep la pàgina, que els obre amb format (dins l'iframe sortirien en brut).
ENLLACOS_JS = (b"<script>document.addEventListener('click',e=>{const a=e.target.closest('a[href]');if(!a)return;"
               b"const h=a.getAttribute('href');if(h[0]==='#')return;e.preventDefault();"
               b"parent.postMessage({labcp:h},'*');});</script>")


def _fitxer(nom: str) -> Path | None:
    """El fitxer dins de `DIR_REL`, o `None` si no hi és o és un enllaç cap a un altre lloc."""
    try:
        root = Path(design.neudet_root()).resolve(strict=True)
        file = root / DIR_REL / nom
        return file if file.resolve(strict=True) == file and file.is_file() else None
    except (OSError, RuntimeError, ValueError):
        return None


def menu() -> Dict[str, Any]:
    """El menú sencer, amb els documents que aquest neudet no té i on són."""
    falten = [f"{DIR_REL}/{f}" for f in PAGES.values() if _fitxer(f) is None]
    grups = [{"nom": g, "temes": [{"titol": t, "docs": [
        {"clau": k, "nom": n, "fitxer": f, "visor": f.endswith(".html"), "hi_es": f"{DIR_REL}/{f}" not in falten}
        for k, n, f in docs]} for t, docs in temes]} for g, temes in GRUPS]
    return {"rel": DIR_REL, "total": len(PAGES), "grups": grups, "falta": NB.on_es(falten) if falten else None}


def pagina(key: str):
    headers = {"Content-Security-Policy": POLICY, "X-Content-Type-Options": "nosniff"}
    plain = "text/plain; charset=utf-8"
    nom = PAGES.get(key) or DOWNLOADS.get(key)
    if nom is None:
        return 404, f"No hi ha cap document «{key}» al Lab CP.".encode(), plain, headers
    file = _fitxer(nom)
    if file is None:
        return 404, NB.text(NB.on_es([f"{DIR_REL}/{nom}"])).encode(), plain, headers
    data = file.read_bytes()
    if key in DOWNLOADS:
        headers["Content-Disposition"] = f'attachment; filename="{file.name}"'
        return 200, data, "application/pdf" if file.suffix == ".pdf" else plain, headers
    if file.suffix != ".html":
        return 200, data, plain, headers
    if key == "dossier-q-cp":
        for route, filename in PAGES.items():
            data = data.replace(f'href="{filename}"'.encode(), f'href="{route}"'.encode())
        data = data.replace(b'href="dual_q.py"', b'href="informe-ambiguitat-q"') + ENLLACOS_JS
    return 200, data, "text/html; charset=utf-8", headers
