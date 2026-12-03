"""Flujo de estados del ticket: próximos estados permitidos y validaciones/acciones al cambiar."""
import logging
import os

import requests
from flask import request

from app.utils.auth import internal_headers
from app.utils.constantes import (
    ESTADO_DERIVADO,
    ESTADO_EN_GESTION,
    ESTADO_RESUELTO,
    ESTADOS_ID_A_NOMBRE,
    T_DERIVACION,
    TRANSICIONES_ESTADO,
)
from app.utils.consultas import estado_y_creador, nombre_empresa
from app.utils.historial import registrar_historial
from app.utils.permisos import es_staff, puede_cambiar_a

logger = logging.getLogger(__name__)

MESSAGE_SERVICE = f"{os.getenv('MESSAGE_SERVICE')}/message"


def estados_ticket(cursor, ticket_id, user_id, permisos):
    """Estado actual y próximos estados permitidos (usa el cursor recibido)."""
    fila = estado_y_creador(cursor, ticket_id)

    if fila is None:
        return {'Mensaje': 'Ticket no encontrado'}, 404

    estado_actual_id, usuario_creador_id = fila
    estado_actual_nombre = ESTADOS_ID_A_NOMBRE.get(estado_actual_id)

    if estado_actual_nombre is None:
        return {'Mensaje': f'Estado con ID {estado_actual_id} no reconocido'}, 500

    staff = es_staff(permisos)
    creador = usuario_creador_id == user_id

    prox_estados = [
        {'estadoId': estado_id, 'estadoNombre': ESTADOS_ID_A_NOMBRE[estado_id]}
        for estado_id in TRANSICIONES_ESTADO.get(estado_actual_id, [])
        if puede_cambiar_a(estado_id, staff, creador)
    ]

    return {
        'Mensaje': 'Datos obtenidos correctamente',
        'EstadoActual': {
            'estadoId': estado_actual_id,
            'estadoNombre': estado_actual_nombre
        },
        'ProximosEstados': prox_estados
    }, 200


# --- Acciones al pasar a un estado (devuelven None o (body, status) de error) -------

def manejar_derivado(cursor, ticket_id, data, user_id, files):
    empresa_id = data.get('empresaId')
    nro_ticket = data.get('nroTicket')

    if not empresa_id or not nro_ticket:
        return {
            'Mensaje': 'Debe indicar empresaId y nroTicket para derivar el ticket'
        }, 400

    nro_ticket = str(nro_ticket).strip()
    if len(nro_ticket) > 30:
        return {'Mensaje': 'El nroTicket de la derivación no puede superar los 30 caracteres'}, 400

    empresa = nombre_empresa(cursor, empresa_id, solo_activa=True)
    if empresa is None:
        return {'Mensaje': 'La empresa indicada no existe o está inactiva'}, 400

    comentario = data.get('comentario')
    comentario = comentario.strip()[:300] or None if isinstance(comentario, str) else None

    cursor.execute(
        f'''INSERT INTO {T_DERIVACION}
            (ticketId, empresaId, nroTicket, comentario, fechaDerivacion, derivacionFinalizada)
            OUTPUT INSERTED.derivacionId
            VALUES (?, ?, ?, ?, GETDATE(), 0)''',
        (ticket_id, empresa_id, nro_ticket, comentario),
    )
    derivacion_id = cursor.fetchone()[0]

    registrar_historial(
        cursor, ticket_id, 'DERIVACION', user_id,
        valor_nuevo=f'{empresa} (N° {nro_ticket})',
        campo='nueva', derivacion_id=derivacion_id,
    )
    return None


def manejar_resuelto(cursor, ticket_id, data, user_id, files):
    """La resolución se publica como mensaje del ticket (message-service)."""
    resolucion = data.get('resolucion')

    if not resolucion:
        return {
            'Mensaje': 'Debe indicar el detalle de la resolución del ticket'
        }, 400

    form = {
        'ticketId': str(ticket_id),
        'mensaje': resolucion
    }

    archivos = [
        ('files', (archivo.filename, archivo.stream, archivo.mimetype))
        for archivo in (files or [])
    ]

    try:
        r = requests.post(
            url=MESSAGE_SERVICE,
            data=form,
            files=archivos,
            headers=internal_headers(request.user),
            timeout=30,
        )
    except requests.RequestException as e:
        logger.error("Servicio de mensajes no disponible: %s", e, exc_info=e)
        return {
            'Mensaje': 'No fue posible comunicarse con el servicio de mensajes',
            'Error': str(e)
        }, 502

    if not r.ok:
        return {
            'Mensaje': 'Error enviando la resolución al servicio de mensajes',
            'Error': r.text
        }, r.status_code

    return None


def validar_derivaciones_pendientes(cursor, ticket_id):
    cursor.execute(
        f'''
        SELECT COUNT(*)
        FROM {T_DERIVACION}
        WHERE [ticketId] = ?
          AND [derivacionFinalizada] = 0
          AND [activo] = 1
        ''',
        (ticket_id,),
    )

    if cursor.fetchone()[0] > 0:
        return {
            'Mensaje': 'El ticket posee derivaciones pendientes de gestión'
        }, 400

    return None


# Acción a ejecutar según el estado nuevo
MANEJADORES_ESTADO = {
    ESTADO_DERIVADO: manejar_derivado,
    ESTADO_RESUELTO: manejar_resuelto,
}

# Validación según la transición (estado actual, estado nuevo)
MANEJADORES_TRANSICION = {
    (ESTADO_DERIVADO, ESTADO_EN_GESTION): validar_derivaciones_pendientes,
}
