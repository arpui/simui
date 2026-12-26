"""Laboratori CP.0. Documents estàtics de neudet, sense accés a les campanyes."""
from pathlib import Path
from simphy.mcgen import design

PAGES = {
    "atles": "atles.html",
    "trajectories": "trajectories.html",
    "supervivencia": "supervivencia.html",
    "operador": "operador.html",
    "reduccio": "reduccio.html",
    "cp6": "cp6.html",
    "cp7": "cp7.html",
    "gas-familia-cp": "gas_familia.html",
    "cerca-gas-cp": "cerca_gas.html",
    "demandes-gas-cp": "GAS_DEMANDES.md",
    "informe-gas-familia": "GAS_FAMILIA.md",
    "protocol-gas-familia": "PROTOCOL_GAS_FAMILIA.md",
    "informe-gas-lliure": "GAS_LLIURE.md",
    "informe-gas-robust": "GAS_ROBUST.md",
    "finestres-lliures-cp": "finestres_lliures.html",
    "informe-finestres-lliures": "FINESTRES_LLIURES.md",
    "protocol-finestres-lliures": "PROTOCOL_FINESTRES_LLIURES.md",
    "dossier-q-cp": "dossier_q.html",
    "index-q-cp": "INDEX_Q.md",
    "perdues-q-cp": "perdues_q.html",
    "informe-perdues-q": "PERDUES_Q.md",
    "protocol-perdues-q": "PROTOCOL_PERDUES_Q.md",
    "ambiguitat-q-cp": "ambiguitat_q.html",
    "informe-ambiguitat-q": "AMBIGUITAT_Q.md",
    "protocol-ambiguitat-q": "PROTOCOL_AMBIGUITAT_Q.md",
    "fora-q-cp": "fora_q.html",
    "informe-fora-q": "FORA_Q.md",
    "integracio-q": "INTEGRACIO_Q.md",
    "replica-b1-cp": "replica_b1.html",
    "informe-replica-b1": "REPLICA_B1.md",
    "protocol-replica-b1": "PROTOCOL_REPLICA_B1.md",
    "replica-q-cp": "replica_q.html",
    "informe-replica-q": "REPLICA_Q.md",
    "protocol-replica-q": "PROTOCOL_REPLICA_Q.md",
    "xarxa-q-cp": "xarxa_q.html",
    "informe-xarxa-q": "XARXA_Q.md",
    "ombra-caixa18-cp": "OMBRA_CAIXA18.md",
    "protocol-xarxa-q": "PROTOCOL_XARXA_Q.md",
    "genera-q-cp": "genera_q.html",
    "informe-genera-q": "GENERACIO_Q.md",
    "protocol-genera-q": "PROTOCOL_GENERACIO_Q.md",
    "suport-genera-q": "PROTOCOL_SUPORT_Q.md",
    "disseny-q-cp": "disseny_q.html",
    "informe-disseny-q": "DISSENY_Q.md",
    "bibliografia-q": "BIBLIOGRAFIA_Q.md",
    "protocol-disseny-q": "PROTOCOL_DISSENY_Q.md",
    "contrastos-cp": "contrastos.html",
    "informe-contrastos": "CONTRASTOS.md",
    "protocol-contrastos": "PROTOCOL_CONTRASTOS.md",
    "perfil-cp": "perfil.html",
    "informe-perfil": "PERFIL.md",
    "protocol-perfil": "PROTOCOL_PERFIL.md",
    "canvi-cp": "canvi.html",
    "informe-canvi": "CANVI.md",
    "protocol-canvi": "PROTOCOL_CANVI.md",
    "subespais-cp": "subespais.html",
    "informe-subespais": "SUBESPAIS.md",
    "protocol-subespais": "PROTOCOL_SUBESPAIS.md",
    "parelles-cp": "parelles.html",
    "informe-parelles-cp": "PARELLES.md",
    "protocol-parelles-cp": "PROTOCOL_PARELLES.md",
    "innovacio": "innovacio.html",
    "informe-innovacio": "INNOVACIO.md",
    "protocol-innovacio": "PROTOCOL_INNOVACIO.md",
    "projeccio": "projeccio.html",
    "informe-projeccio": "PROJECCIO.md",
    "protocol-projeccio": "PROTOCOL_PROJECCIO.md",
    "volum": "volum.html",
    "informe-volum": "VOLUM.md",
    "protocol-volum": "PROTOCOL_VOLUM.md",
    "terna": "terna.html",
    "informe-terna": "TERNA.md",
    "protocol-terna": "PROTOCOL_TERNA.md",
    "signatures": "signatures.html",
    "informe-signatures": "SIGNATURES.md",
    "protocol-signatures": "PROTOCOL_SIGNATURES.md",
    "continu": "continu.html",
    "informe-continu": "CONTINU.md",
    "protocol-continu": "PROTOCOL_CONTINU.md",
    "tria": "tria.html",
    "informe-tria": "TRIA.md",
    "protocol-tria": "PROTOCOL_TRIA.md",
    "cp8def": "cp8def.html",
    "informe-cp8def": "CP8DEF.md",
    "protocol-cp8def": "PROTOCOL_CP8DEF.md",
    "cp8bc": "cp8bc.html",
    "informe-cp8bc": "CP8BC.md",
    "protocol-cp8bc": "PROTOCOL_CP8BC.md",
    "cp8": "cp8.html",
    "informe-cp8": "CP8.md",
    "protocol-cp8": "PROTOCOL_CP8.md",
    "informe-cp7": "CP7.md",
    "protocol-cp7": "PROTOCOL_CP7.md",
    "informe-cp6": "CP6.md",
    "protocol-cp6": "PROTOCOL_CP6.md",
    "informe-reduccio": "REDUCCIO.md",
    "protocol-reduccio": "PROTOCOL_REDUCCIO.md",
    "informe-op": "OPERADOR.md",
    "informe-sv": "SUPERVIVENCIA.md",
    "informe-k": "TRAJECTORIES.md",
    "protocol-k": "PROTOCOL_K.md",
    "pilot": "pilot.html",
    "informe-pilot": "PILOT.md",
    "protocol-camp": "PROTOCOL_CAMP.md",
    "unitat": "unitat.html",
    "informe-unitat": "UNITAT.md",
    "protocol-unitat": "PROTOCOL_UNITAT.md",
    "inventari-cp2": "INVENTARI_CP2.md",
    "forma": "forma.html",
    "informe-forma": "FORMA.md",
    "protocol-forma": "PROTOCOL_FORMA.md",
    "protocol-cp0": "PROTOCOL.md",
    "ombra": "ombra.html",
    "protocol-ombra": "PROTOCOL_OMBRA.md",
    "gradient": "visor.html",
    "informe": "ATLES.md",
    "origen": "README.md",
    "protocol": "PROTOCOL_ATLES.md",
    "prediccions": "PREDICCIONS.md",
}
DOWNLOADS = {"pdf-q": "Dossier_Q.pdf", "font-q": "DOSSIER_Q.md"}
POLICY = "sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; frame-ancestors 'self'"


def pagina(key: str):
    headers = {"Content-Security-Policy": POLICY, "X-Content-Type-Options": "nosniff"}
    plain = "text/plain; charset=utf-8"
    if key in PAGES or key in DOWNLOADS:
        try:
            root = Path(design.neudet_root()).resolve(strict=True)
            file = root / "disseny/experiments/esp3f/cp0" / (PAGES.get(key) or DOWNLOADS[key])
            if file.resolve(strict=True) == file and file.is_file():
                mime = "text/html; charset=utf-8" if file.suffix == ".html" else plain
                data = file.read_bytes()
                if key in DOWNLOADS:
                    headers["Content-Disposition"] = f'attachment; filename="{file.name}"'
                    mime = "application/pdf" if file.suffix == ".pdf" else plain
                if key == "dossier-q-cp":
                    for route, filename in PAGES.items():
                        data = data.replace(f'href="{filename}"'.encode(), f'href="{route}"'.encode())
                    data = data.replace(b'href="dual_q.py"', b'href="informe-ambiguitat-q"')
                return 200, data, mime, headers
        except (OSError, RuntimeError, ValueError):
            pass
    return 404, "Falta el document de CP.0. Comprova la versió de neudet a NEUDET_ROOT.".encode(), plain, headers
