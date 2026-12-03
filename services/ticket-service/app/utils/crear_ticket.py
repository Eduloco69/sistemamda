"""Pasos de la creación de un ticket (validación, payload según el modo, inserts)."""
import json

from app.utils.solicitante import resolve_solicitante
from app.utils.validaciones import es_vacio, valor_opcional

MAX_TITULO = 50
MAX_DESCRIPCION = 1000
MAX_DIRECCION = 255

def build_payload(mode, user_id, data):

    payload = dict(data)
    payload["usuarioTicketCreacion"] = user_id
    payload["solicitanteTicket"] = None

    if mode == "USUARIO":
        payload["usuarioSolicitudTicket"] = user_id
        payload["usuarioTicketAsignado"] = None
        payload["estadoTicket"] = 1

    elif mode == "TECNICO":
        payload["usuarioTicketAsignado"] = user_id
        payload["estadoTicket"] = 3

    elif mode in ("ADMIN", "SUPERVISOR"):
        asignado = payload.get("usuarioTicketAsignado")

        if asignado in (None, "", "undefined", "null"):
            payload["usuarioTicketAsignado"] = None
            payload["estadoTicket"] = 1  # Abierto
        else:
            payload["usuarioTicketAsignado"] = int(asignado)
            payload["estadoTicket"] = 3  # Asignado

    return payload


def insert_ticket(cursor, p):

    sql = """
    INSERT INTO ticket
    (
        tituloTicket,
        ticketDesc,
        estadoTicket,
        tipoTicket,
        prioridadTicket,
        subcategoriaTicket,
        usuarioSolicitudTicket,
        solicitanteTicket,
        usuarioTicketCreacion,
        usuarioTicketAsignado,
        ubicacionTicket,
        direccion,
        comuna,
        fechaActualizacionTicket
    )

    OUTPUT INSERTED.ticketId

    VALUES
    (
        ?,?,?,?,?,?,?,?,?,?,?,?,?,
        GETDATE()
    )
    """

    cursor.execute(
        sql,
        (
            p["tituloTicket"],
            p["ticketDesc"],
            p["estadoTicket"],
            p["tipoTicket"],
            p["prioridadTicket"],
            p["subcategoriaTicket"],
            p["usuarioSolicitudTicket"],
            p["solicitanteTicket"],
            p["usuarioTicketCreacion"],
            p["usuarioTicketAsignado"],
            valor_opcional(p.get("ubicacionTicket")),
            valor_opcional(p.get("direccion")),
            valor_opcional(p.get("comuna")),
        )
    )

    return cursor.fetchone()[0]


def resolve_solicitante_for_payload(cursor, mode, payload, data):

    if mode == "USUARIO":
        return

    solicitante_info = data.get("solicitanteInfo")

    if not solicitante_info:
        raise Exception("Falta informacion del solicitante")

    if isinstance(solicitante_info, str):
        try:
            solicitante_info = json.loads(solicitante_info)
        except json.JSONDecodeError:
            raise Exception("solicitanteInfo no contiene un JSON válido")

    resultado = resolve_solicitante(cursor, solicitante_info)

    payload["usuarioSolicitudTicket"] = resultado["usuarioSolicitudTicket"]
    payload["solicitanteTicket"] = resultado["solicitanteTicket"]


def update_ticket_number(cursor, ticket_id, nro):

    cursor.execute(
        """
        UPDATE ticket
        SET NroTicket = ?
        WHERE ticketId = ?
        """,
        (nro, ticket_id)
    )


def insert_initial_message(cursor, ticket_id, mensaje, user_id):

    sql = """
    INSERT INTO mensajesTicket (ticketId,mensaje,fechaMensaje,userMensaje)

    OUTPUT INSERTED.mensajeId

    VALUES (?,?,GETDATE(),?)
    """

    cursor.execute(sql, (ticket_id, mensaje, user_id))

    return cursor.fetchone()[0]


def validate_ticket_data(data):

    errores = []

    titulo = data.get("tituloTicket")
    descripcion = data.get("ticketDesc")

    if not titulo or not str(titulo).strip():
        errores.append("El título del ticket es obligatorio")
    elif len(str(titulo).strip()) > MAX_TITULO:
        errores.append(f"El título no puede superar los {MAX_TITULO} caracteres")

    if not descripcion or not str(descripcion).strip():
        errores.append("La descripción del ticket es obligatoria")
    elif len(str(descripcion)) > MAX_DESCRIPCION:
        errores.append(f"La descripción no puede superar los {MAX_DESCRIPCION} caracteres")

    if es_vacio(data.get("tipoTicket")):
        errores.append("El tipo de ticket es obligatorio")

    if es_vacio(data.get("prioridadTicket")):
        errores.append("La prioridad del ticket es obligatoria")

    if es_vacio(data.get("subcategoriaTicket")):
        errores.append("La subcategoría del ticket es obligatoria")

    direccion = valor_opcional(data.get("direccion"))
    if direccion is not None and len(str(direccion)) > MAX_DIRECCION:
        errores.append(f"La dirección no puede superar los {MAX_DIRECCION} caracteres")

    return {"valido": not errores, "errores": errores}


def generate_ticket_number(ticket_id):
    return f"TCK-{ticket_id:06}"
