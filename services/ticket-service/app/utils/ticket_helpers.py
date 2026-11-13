"""Constantes y funciones auxiliares de ticket_service (app/utils/ticket_helpers.py)."""
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import requests
from flask import request

from app.utils.audit import registrar_log_aparte
from app.utils.db import db_cursor
from app.utils.fecha_hora import formatear_fechas
from app.utils.historial import registrar_historial
from app.utils.is_color import is_color
from app.utils.limpiar_json import limpiar_para_json

logger = logging.getLogger(__name__)

MAIL_SERVICE = f"{os.getenv('NOTIFICATION_SERVICE')}/mail"
MESSAGE_SERVICE = f"{os.getenv('MESSAGE_SERVICE')}/message"

_mail_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="mail")

T_TICKET = "[MesaDeAyuda].[dbo].[ticket]"
T_USUARIO = "[MesaDeAyuda].[dbo].[usuario]"
T_DERIVACION = "[MesaDeAyuda].[dbo].[derivacionTicket]"
T_EMPRESAS = "[MesaDeAyuda].[dbo].[empresas]"
T_TIPO_TICKET = "[MesaDeAyuda].[dbo].[tipoTicket]"
T_ESTADO = "[MesaDeAyuda].[dbo].[estadoTicket]"
T_PRIORIDAD = "[MesaDeAyuda].[dbo].[prioridadTicket]"
T_CATEGORIA = "[MesaDeAyuda].[dbo].[categoria]"
T_SUBCATEGORIA = "[MesaDeAyuda].[dbo].[subCategoriaTicket]"
T_SOLICITANTE = "[MesaDeAyuda].[dbo].[solicitante]"
T_HISTORIAL = "[MesaDeAyuda].[dbo].[historialTicket]"
T_ADJUNTO = "[MesaDeAyuda].[dbo].[adjunto]"

ESTADOS_ID_A_NOMBRE = {
    1: 'Abierto',
    2: 'Anulado',
    3: 'Asignado',
    4: 'En Gestión',
    5: 'Derivado',
    6: 'Resuelto',
    7: 'Reabierto',
    8: 'Cerrado',
}

ESTADOS_NOMBRE_A_ID = {v: k for k, v in ESTADOS_ID_A_NOMBRE.items()}

ESTADO_ASIGNADO = 3

TRANSICIONES_ESTADO = {
    1: [2, 3],
    3: [2, 4],
    4: [2, 5, 6],
    5: [4, 5],
    6: [7, 8],
    7: [4],
    2: [],
    8: [],
}

ESTADOS_BLOQUEADOS_AQUI = {1, 3}

ESTADOS_SIN_ASIGNACION = {2, 5, 6, 8}

_MSG_SIN_PERMISO_ESTADO = {
    7: 'Usuario sin privilegios para reabrir el ticket',
    8: 'Solo el usuario que creó el ticket puede cerrarlo',
}

_FILTROS_ENTEROS = {
    'estadoId':       ('El estado',            't.estadoTicket = ?'),
    'prioridadId':    ('La prioridad',         't.prioridadTicket = ?'),
    'asignadoId':     ('El usuario asignado',  't.usuarioTicketAsignado = ?'),
    'categoriaId':    ('La categoría',         'sc.categoriaId = ?'),
    'subcategoriaId': ('La subcategoría',      't.subcategoriaTicket = ?'),
}

_COLUMNAS_XLSX = [
    ('N° Ticket', 14), ('Título', 40), ('Fecha creación', 18),
    ('Última actualización', 20), ('Estado', 16), ('Prioridad', 12),
    ('Tipo', 18), ('Categoría', 20), ('Subcategoría', 22),
    ('Asignado a', 26), ('Solicitante', 26),
    ('Último cambio', 60), ('Fecha último cambio', 20),
]

_SQL_FECHA_RESUELTO = f"""
    OUTER APPLY (
        SELECT MAX(h.fechaCambio) AS fechaResuelto
        FROM {T_HISTORIAL} h
        WHERE h.ticketId = t.ticketId
          AND h.tipoAccion = 'ESTADO'
          AND h.valorNuevo = 'Resuelto'
    ) r
"""
_SQL_VENCIDO = (
    "COALESCE(r.fechaResuelto, t.fechaActualizacionTicket, t.fechaCreacionTicket) "
    "< DATEADD(HOUR, ?, GETDATE())"
)

def _a_bit(valor):
    if isinstance(valor, str):
        return valor.strip().lower() in ('1', 'true', 'si', 'sí', 'yes')
    return bool(valor)


def _entero_opcional(valor, nombre):
    """Devuelve (int|None, None) o (None, mensaje_de_error). Vacío = sin filtro."""
    if valor is None or valor == '':
        return None, None
    if isinstance(valor, bool):
        return None, f'{nombre} no es válido'
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return None, f'{nombre} no es válido'
    if numero <= 0:
        return None, f'{nombre} no es válido'
    return numero, None


def _fecha_opcional(valor, nombre):
    """Acepta AAAA-MM-DD (o ISO, usando solo la parte de la fecha)."""
    if valor is None or valor == '':
        return None, None
    try:
        return datetime.strptime(str(valor)[:10], '%Y-%m-%d'), None
    except ValueError:
        return None, f'{nombre} no es válida (use AAAA-MM-DD)'


def _iso(fecha):
    return fecha.isoformat(timespec="milliseconds") if fecha else None


def _validar_tipo_ticket(data):
    """Devuelve (tipo, color, None) o (None, None, mensaje_de_error)."""
    tipo = data.get('tipoTicket')
    color = data.get('color')

    if not isinstance(tipo, str) or not tipo.strip() or len(tipo.strip()) > 50:
        return None, None, 'El nombre del tipo de ticket es obligatorio (máx. 50 caracteres)'

    if not isinstance(color, str) or not is_color(color):
        return None, None, 'Color ingresado no valido'

    return tipo.strip(), color, None

def _es_staff(permisos):
    return 'ASIGNAR_TICKETS' in permisos or 'ASIGNAR_TICKETS_ADMIN' in permisos


def _puede_ver(permisos, user_id, usuario_solicitud, tipo_usuario):
    return 'VER_TICKETS_TODOS' in permisos or (usuario_solicitud == user_id and tipo_usuario == "Interno") 


def _puede_cambiar_a(estado_id, es_staff, es_creador):
    """Quién puede llevar un ticket al estado indicado."""
    if estado_id == 7:
        return es_creador or es_staff
    if estado_id == 8:
        return es_creador
    return es_staff


def _tiene_permiso_derivaciones(permisos):
    return 'GESTIONAR_TICKET' in permisos or 'GESTIONAR_TICKET_ADMIN' in permisos

def _error(mensaje, exc, status=400, *, modulo='TICKET', accion=None,
           user_id=None, entidad='ticket', entidad_id=None):
    """Registra el error en el log de archivo y devuelve la misma respuesta de siempre.
    Si se indica `accion`, además queda en logSistema (transacción propia)."""
    logger.error("%s: %s", mensaje, exc, exc_info=exc)
    if accion:
        registrar_log_aparte(
            modulo, accion, usuario_id=user_id, entidad=entidad, entidad_id=entidad_id,
            resultado='ERROR', mensaje_error=str(exc),
        )
    return {'Mensaje': mensaje, 'Error': str(exc)}, status


def _denegado(accion, user_id, entidad_id, motivo, *, modulo='TICKET', entidad='ticket'):
    registrar_log_aparte(
        modulo, accion, usuario_id=user_id, entidad=entidad, entidad_id=entidad_id,
        resultado='DENEGADO', mensaje_error=motivo,
    )

def _nombre_sql(alias):
    return (
        f"LTRIM(RTRIM(CONCAT(COALESCE({alias}.userNom, ''), ' ', "
        f"COALESCE({alias}.userApPat, ''), ' ', COALESCE({alias}.userApMat, ''))))"
    )

def _nombre_usuario(cursor, uid, solo_activo=False):
    """Nombre completo o None si el usuario no existe (o no está vigente)."""
    if uid is None:
        return None
    sql = f"""SELECT LTRIM(RTRIM(CONCAT(userNom, ' ', userApPat, ' ', userApMat)))
              FROM {T_USUARIO} WHERE userId = ?"""
    if solo_activo:
        sql += " AND ActiveFlg = 1"
    cursor.execute(sql, (uid,))
    row = cursor.fetchone()
    return row[0] if row else None


def _nombre_empresa(cursor, empresa_id, solo_activa=False):
    sql = f"SELECT nomEmpresa FROM {T_EMPRESAS} WHERE empresaId = ?"
    if solo_activa:
        sql += " AND activo = 1"
    cursor.execute(sql, (empresa_id,))
    row = cursor.fetchone()
    return row[0] if row else None


def _tocar_ticket(cursor, ticket_id):
    cursor.execute(
        f"UPDATE {T_TICKET} SET fechaActualizacionTicket = GETDATE() WHERE ticketId = ?",
        (ticket_id,),
    )


def _estado_y_creador(cursor, ticket_id):
    """(estadoTicket, usuarioSolicitudTicket) o None si el ticket no existe."""
    cursor.execute(
        f"SELECT estadoTicket, usuarioSolicitudTicket FROM {T_TICKET} WHERE ticketId = ?",
        (ticket_id,),
    )
    row = cursor.fetchone()
    return (row[0], row[1]) if row else None


def _buscar_en_v_solicitantes(cursor, uid, tipo):
    cursor.execute(
        """
        SELECT *
        FROM v_solicitantes
        WHERE userId = ?
          AND TipoUsuario = ?
        """,
        (uid, tipo),
    )
    row = cursor.fetchone()
    if not row:
        return None
    columns = [col[0] for col in cursor.description]
    return formatear_fechas(dict(zip(columns, row)))

def _estados_ticket(cursor, ticket_id, user_id, permisos):
    """Estado actual y próximos estados permitidos (usa el cursor recibido)."""
    fila = _estado_y_creador(cursor, ticket_id)

    if fila is None:
        return {'Mensaje': 'Ticket no encontrado'}, 404

    estado_actual_id, usuario_creador_id = fila
    estado_actual_nombre = ESTADOS_ID_A_NOMBRE.get(estado_actual_id)

    if estado_actual_nombre is None:
        return {'Mensaje': f'Estado con ID {estado_actual_id} no reconocido'}, 500

    es_staff = _es_staff(permisos)
    es_creador = usuario_creador_id == user_id

    prox_estados = [
        {'estadoId': estado_id, 'estadoNombre': ESTADOS_ID_A_NOMBRE[estado_id]}
        for estado_id in TRANSICIONES_ESTADO.get(estado_actual_id, [])
        if _puede_cambiar_a(estado_id, es_staff, es_creador)
    ]

    return {
        'Mensaje': 'Datos obtenidos correctamente',
        'EstadoActual': {
            'estadoId': estado_actual_id,
            'estadoNombre': estado_actual_nombre
        },
        'ProximosEstados': prox_estados
    }, 200


def _manejar_derivado(cursor, ticket_id, data, user_id, files):
    empresa_id = data.get('empresaId')
    nro_ticket = data.get('nroTicket')

    if not empresa_id or not nro_ticket:
        return {
            'Mensaje': 'Debe indicar empresaId y nroTicket para derivar el ticket'
        }, 400

    nro_ticket = str(nro_ticket).strip()
    if len(nro_ticket) > 30:
        return {'Mensaje': 'El nroTicket de la derivación no puede superar los 30 caracteres'}, 400

    nombre_empresa = _nombre_empresa(cursor, empresa_id, solo_activa=True)
    if nombre_empresa is None:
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
        valor_nuevo=f'{nombre_empresa} (N° {nro_ticket})',
        campo='nueva', derivacion_id=derivacion_id,
    )
    return None


def _manejar_resuelto(cursor, ticket_id, data, user_id, files):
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
            cookies={'access_token': request.cookies.get('access_token')},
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


def _validar_derivaciones_pendientes(cursor, ticket_id):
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

def _datos_mail_ticket(ticket_id):
    """Datos del ticket para armar un correo, o None si no hay información."""
    with db_cursor() as cursor:
        cursor.execute("SELECT * FROM v_info_ticket_mail WHERE ticket_id = ?", (ticket_id,))
        row = cursor.fetchone()
        if not row:
            return None
        columnas = [col[0] for col in cursor.description]
        return {col: limpiar_para_json(val) for col, val in zip(columnas, row)}


def _enviar_mail_creacion(ticket_id):
    try:
        datos = _datos_mail_ticket(ticket_id)
        if datos is None:
            return {"statusCode": None, "error": "Sin datos para armar el correo"}

        mail = requests.post(
            url=f"{MAIL_SERVICE}/creacion-ticket",
            json=datos,
            timeout=10
        )
        try:
            mail_response = mail.json()
        except ValueError:
            mail_response = None

        return {"statusCode": mail.status_code, "response": mail_response}

    except Exception as e:
        logger.error("Error enviando correo de creación del ticket %s: %s", ticket_id, e, exc_info=e)
        return {"statusCode": None, "error": str(e)}


def _enviar_mail_autocierre(ticket_id, horas):
    """Se ejecuta en segundo plano; un fallo se registra pero no afecta al cierre."""
    try:
        datos = _datos_mail_ticket(ticket_id)
        if datos is None:
            logger.warning("Autocierre del ticket %s: sin datos para armar el correo", ticket_id)
            return

        datos['horasEnResuelto'] = horas

        resp = requests.post(f"{MAIL_SERVICE}/cierre", json=datos, timeout=10)
        resp.raise_for_status()
        logger.info("Correo de autocierre enviado para el ticket %s", ticket_id)
    except Exception:
        logger.exception("Falló el correo de autocierre del ticket %s", ticket_id)

def _construir_filtros_tickets(filtros, user_id, permisos):
    """Devuelve (where, params, ve_todo, error)."""
    condiciones, params = [], []
    ve_todo = 1 if 'VER_TICKETS_TODOS' in permisos else 0

    if not ve_todo:
        condiciones.append('t.usuarioSolicitudTicket = ?')
        params.append(user_id)

    for clave, (nombre, condicion) in _FILTROS_ENTEROS.items():
        valor, error = _entero_opcional(filtros.get(clave), nombre)
        if error:
            return None, None, None, error
        if valor:
            condiciones.append(condicion)
            params.append(valor)

    desde, error = _fecha_opcional(filtros.get('fechaDesde'), 'La fecha desde')
    if error:
        return None, None, None, error
    hasta, error = _fecha_opcional(filtros.get('fechaHasta'), 'La fecha hasta')
    if error:
        return None, None, None, error

    if desde and hasta and desde > hasta:
        return None, None, None, 'La fecha desde no puede ser posterior a la fecha hasta'
    if desde:
        condiciones.append('t.fechaCreacionTicket >= ?')
        params.append(desde)
    if hasta:
        condiciones.append('t.fechaCreacionTicket < ?')
        params.append(hasta + timedelta(days=1))

    where = ('WHERE ' + ' AND '.join(condiciones)) if condiciones else ''
    return where, params, ve_todo, None


def _escribir_celda(ws, fila, columna, valor):
    celda = ws.cell(row=fila, column=columna, value=valor)
    if isinstance(valor, str):
        celda.data_type = 's'
    elif isinstance(valor, datetime):
        celda.number_format = 'dd-mm-yyyy hh:mm'
    return celda