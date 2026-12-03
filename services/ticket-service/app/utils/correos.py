"""Correos de tickets (vía notification-service). Los envíos no bloquean la respuesta al usuario."""
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import requests

from app.utils.constantes import ESTADO_RESUELTO, T_TICKET
from app.utils.consultas import buscar_en_v_solicitantes
from app.utils.db import db_cursor, fila_a_dict
from app.utils.fecha_hora import limpiar_para_json

logger = logging.getLogger(__name__)

MAIL_SERVICE = f"{os.getenv('NOTIFICATION_SERVICE')}/mail"
MAIL_TIMEOUT_SEGUNDOS = 10

mail_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="mail")


def _primer_valor(datos, *claves):
    for clave in claves:
        valor = datos.get(clave)
        if valor:
            return str(valor).strip()
    return None


def _datos_mail_ticket(ticket_id):
    """Datos del ticket para armar un correo (v_info_ticket_mail), o None."""
    with db_cursor() as cursor:
        cursor.execute("SELECT * FROM v_info_ticket_mail WHERE ticket_id = ?", (ticket_id,))
        datos = fila_a_dict(cursor, cursor.fetchone())
    if datos is None:
        return None
    return {col: limpiar_para_json(val) for col, val in datos.items()}


# --- Creación ---------------------------------------------------------------------

def enviar_mail_creacion(ticket_id):
    """Envía el correo de ticket creado. Devuelve {"statusCode", "response"|"error"}."""
    try:
        datos = _datos_mail_ticket(ticket_id)
        if datos is None:
            return {"statusCode": None, "error": "Sin datos para armar el correo"}

        mail = requests.post(
            url=f"{MAIL_SERVICE}/creacion-ticket",
            json=datos,
            timeout=MAIL_TIMEOUT_SEGUNDOS,
        )
        try:
            mail_response = mail.json()
        except ValueError:
            mail_response = None

        return {"statusCode": mail.status_code, "response": mail_response}

    except Exception as e:
        logger.error("Error enviando correo de creación del ticket %s: %s", ticket_id, e, exc_info=e)
        return {"statusCode": None, "error": str(e)}


# --- Cambio de estado -------------------------------------------------------------

def armar_payload_cambio_estado(cursor, ticket_id, estado_anterior_id,
                                estado_nuevo_id, observacion=None):
    """Datos del correo de cambio de estado, o None si no se puede enviar."""
    cursor.execute(
        f"SELECT NroTicket, tituloTicket FROM {T_TICKET} WHERE ticketId = ?",
        (ticket_id,),
    )
    ticket = cursor.fetchone()
    if not ticket:
        logger.warning("Correo omitido: ticket %s no encontrado", ticket_id)
        return None

    cursor.execute(
        """
        SELECT *
        FROM [MesaDeAyuda].[dbo].[v_detalle_tickets]
        WHERE ticketId = ?
        """,
        (ticket_id,),
    )
    detalle = fila_a_dict(cursor, cursor.fetchone())
    if not detalle:
        logger.warning("Correo omitido: ticket %s sin detalle en la vista", ticket_id)
        return None

    solicitante = buscar_en_v_solicitantes(
        cursor, detalle.get('usuarioSolicitudTicket'), detalle.get('TipoUsuarioSolicitante')
    ) or {}

    correo = _primer_valor(solicitante, 'userMail', 'correo', 'email', 'mail')
    if not correo:
        logger.warning(
            "Correo omitido: ticket %s sin correo del solicitante (claves: %s)",
            ticket_id, list(solicitante.keys()),
        )
        return None

    nombre = (
        detalle.get('usuarioSolicitante')
        or _primer_valor(solicitante, 'nombre', 'Nombre', 'userNom')
        or ''
    )

    payload = {
        'nombre_usuario': nombre,
        'correo': correo,
        'ticket_id': ticket_id,
        'nro_ticket': ticket[0],
        'titulo_ticket': ticket[1],
        'estado_anterior_id': estado_anterior_id,
        'estado_nuevo_id': estado_nuevo_id,
        'fecha_cambio': datetime.now().strftime('%d-%m-%Y %H:%M'),
    }

    if estado_nuevo_id == ESTADO_RESUELTO:
        observacion = observacion.strip() if isinstance(observacion, str) else None
        if observacion:
            payload['observacion'] = observacion

    return payload


def _enviar_mail_cambio_estado(payload):
    try:
        respuesta = requests.post(
            f"{MAIL_SERVICE}/cambio-estado", json=payload, timeout=MAIL_TIMEOUT_SEGUNDOS
        )
        respuesta.raise_for_status()
        logger.info("Correo de cambio de estado enviado (ticket %s)", payload.get('ticket_id'))
        return True
    except Exception as e:
        logger.error(
            "No se pudo enviar el correo de cambio de estado (ticket %s): %s",
            payload.get('ticket_id'), e, exc_info=e,
        )
        return False


def encolar_mail_cambio_estado(payload):
    """Envía el correo en segundo plano. False si no había nada que enviar."""
    if not payload:
        logger.warning("No se encoló correo de cambio de estado: payload vacío")
        return False
    mail_executor.submit(_enviar_mail_cambio_estado, payload)
    return True
