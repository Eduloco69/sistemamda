import logging
import math
import os
from datetime import datetime
from io import BytesIO

import requests
from flask import Response, send_file
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.utils.archivos import guardar_adjunto, obtener_adjunto
from app.utils.audit import registrar_log, registrar_log_aparte
from app.utils.crear_ticket import (
    MAX_TITULO,
    build_payload,
    generate_ticket_number,
    insert_initial_message,
    insert_ticket,
    resolve_solicitante_for_payload,
    update_ticket_number,
    validate_ticket_data,
)
from app.utils.db import db_cursor
from app.utils.fecha_hora import formatear_fechas
from app.utils.historial import describir_evento, registrar_historial
from app.utils.permisos import resolve_creation_mode
from app.utils.solicitante import find_solicitante_by_email, find_usuario_by_email
from app.utils.ubicacion import (
    UbicacionError,
    normalizar_ubicacion_ticket,
    ubicacion_para_externo,
    ubicacion_para_usuario,
)
from app.utils.ticket_helpers import (
    ESTADO_ASIGNADO,
    ESTADOS_BLOQUEADOS_AQUI,
    ESTADOS_ID_A_NOMBRE,
    ESTADOS_NOMBRE_A_ID,
    ESTADOS_SIN_ASIGNACION,
    TRANSICIONES_ESTADO,
    T_ADJUNTO,
    T_CATEGORIA,
    T_DERIVACION,
    T_EMPRESAS,
    T_ESTADO,
    T_HISTORIAL,
    T_PRIORIDAD,
    T_SOLICITANTE,
    T_SUBCATEGORIA,
    T_TICKET,
    T_TIPO_TICKET,
    T_USUARIO,
    _COLUMNAS_XLSX,
    _MSG_SIN_PERMISO_ESTADO,
    _SQL_FECHA_RESUELTO,
    _SQL_VENCIDO,
    _a_bit,
    _buscar_en_v_solicitantes,
    _construir_filtros_tickets,
    _denegado,
    _enviar_mail_creacion,
    _error,
    _es_staff,
    _escribir_celda,
    _estado_y_creador,
    _estados_ticket,
    _iso,
    _mail_executor,
    _manejar_derivado,
    _manejar_resuelto,
    _nombre_empresa,
    _nombre_sql,
    _nombre_usuario,
    _puede_cambiar_a,
    _puede_ver,
    _tiene_permiso_derivaciones,
    _tocar_ticket,
    _validar_derivaciones_pendientes,
    _validar_tipo_ticket,
)

os.makedirs("/app/logs", exist_ok=True)

logging.basicConfig(
    filename="/app/logs/app.log",
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
    force=True
)

logger = logging.getLogger(__name__)

PAGE_SIZE = 12

LIMITE_EXPORTACION = 5000
MIME_XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

ESTADO_ANULADO = 2
ESTADO_RESUELTO = 6
ESTADO_CERRADO = 8

# Un ticket anulado o cerrado ya no admite modificaciones
ESTADOS_NO_MODIFICABLES = (ESTADO_ANULADO, ESTADO_CERRADO)

PERMISO_MODIFICAR_TICKET = 'MODIFICAR_TICKET'
# Mismo criterio que al crear: los tipos/categorías marcados adminflg son solo para admin
PERMISO_ELEGIR_ADMINFLG = 'CREAR_TICKETS_ADMIN'

T_SUCURSAL = '[MesaDeAyuda].[dbo].[sucursal]'
T_COMUNAS = '[MesaDeAyuda].[dbo].[comunas]'

T_ENCUESTA = '[MesaDeAyuda].[dbo].[ticketEncuesta]'
LIMITE_MENSAJE_ENCUESTA = 300

MAIL_SERVICE_URL = os.environ.get('NOTIFICATION_SERVICE')
MAIL_CAMBIO_ESTADO_URL = f"{MAIL_SERVICE_URL}/mail/cambio-estado"
MAIL_TIMEOUT_SEGUNDOS = 10

MANEJADORES_ESTADO = {
    5: _manejar_derivado,
    6: _manejar_resuelto,
}

MANEJADORES_TRANSICION = {
    (5, 4): _validar_derivaciones_pendientes,
}

def _primer_valor(datos, *claves):
    for clave in claves:
        valor = datos.get(clave)
        if valor:
            return str(valor).strip()
    return None


def _armar_payload_cambio_estado(cursor, ticket_id, estado_anterior_id,
                                 estado_nuevo_id, observacion=None):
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
    columnas = [c[0] for c in cursor.description]
    detalle = cursor.fetchone()
    if not detalle:
        logger.warning("Correo omitido: ticket %s sin detalle en la vista", ticket_id)
        return None

    detalle_dict = dict(zip(columnas, detalle))
    usuario_solicitud = detalle[14]
    tipo_usuario = detalle[15]

    solicitante = _buscar_en_v_solicitantes(cursor, usuario_solicitud, tipo_usuario) or {}

    correo = _primer_valor(solicitante, 'userMail', 'correo', 'email', 'mail')
    if not correo:
        logger.warning(
            "Correo omitido: ticket %s sin correo del solicitante (claves: %s)",
            ticket_id, list(solicitante.keys()),
        )
        return None

    nombre = (
        detalle_dict.get('usuarioSolicitante')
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
            MAIL_CAMBIO_ESTADO_URL, json=payload, timeout=MAIL_TIMEOUT_SEGUNDOS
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


def _encolar_mail_cambio_estado(payload):
    if not payload:
        logger.warning("No se encoló correo de cambio de estado: payload vacío")
        return False
    _mail_executor.submit(_enviar_mail_cambio_estado, payload)
    return True

def _validar_encuesta(data):
    """Devuelve (calificacion, mensaje, error)."""
    bruto = data.get('calificacion')

    if bruto is None or isinstance(bruto, bool):
        return None, None, 'Debe responder la encuesta de satisfacción (calificación de 1 a 5)'

    try:
        calificacion = int(str(bruto).strip())
    except (TypeError, ValueError):
        return None, None, 'La calificación debe ser un número entero entre 1 y 5'

    if not 1 <= calificacion <= 5:
        return None, None, 'La calificación debe ser un número entero entre 1 y 5'

    mensaje = data.get('mensaje')
    mensaje = mensaje.strip() if isinstance(mensaje, str) else None

    if mensaje and len(mensaje) > LIMITE_MENSAJE_ENCUESTA:
        return None, None, (
            f'El comentario no puede superar los {LIMITE_MENSAJE_ENCUESTA} caracteres'
        )

    return calificacion, (mensaje or None), None


def _insertar_encuesta(cursor, ticket_id, calificacion, mensaje):
    cursor.execute(
        f"""INSERT INTO {T_ENCUESTA} (ticketId, calificacion, mensaje, fechaEncuesta)
            OUTPUT INSERTED.encuestaId
            VALUES (?, ?, ?, GETDATE())""",
        (ticket_id, calificacion, mensaje),
    )
    return cursor.fetchone()[0]

def ver_tickets_service(userId, permisos, request):
    args = request.args

    estado = args.get("estado")
    asignado = args.get("asignado")
    categoria = args.get("categoria")
    subcategoria = args.get("subcategoria")
    prioridad = args.get("prioridad")
    nro_ticket = args.get("nroTicket")
    fecha_desde = args.get("fechaDesde")
    fecha_hasta = args.get("fechaHasta")

    try:
        pagina = max(1, int(args.get("pagina", 1)))
    except ValueError:
        pagina = 1

    where = []
    params = []

    if estado:
        where.append("estadoTicketId = ?")
        params.append(estado)
    else:
        where.append("estadoTicketId not in (2,6,8)")

    if asignado:
        where.append("usuarioAsignado LIKE CONCAT(?, '%')")
        params.append(asignado)

    if prioridad:
        where.append("prioridadTicket = ?")
        params.append(prioridad)

    if categoria:
        where.append("categoriaId = ?")
        params.append(categoria)

    if subcategoria:
        where.append("subCatId = ?")
        params.append(subcategoria)

    if nro_ticket:
        where.append("NroTicket LIKE ?")
        params.append(f"%{nro_ticket}%")

    if fecha_desde:
        where.append("fechaCreacionTicket >= ?")
        params.append(fecha_desde)

    if fecha_hasta:
        if len(fecha_hasta) == 10:
            where.append("fechaCreacionTicket < DATEADD(DAY, 1, CAST(? AS date))")
        else:
            where.append("fechaCreacionTicket <= ?")
        params.append(fecha_hasta)

    if 'VER_TICKETS_TODOS' not in permisos:
        where.append("usuarioSolicitudTicket = ?")
        params.append(userId)

    where_clause = "WHERE " + " AND ".join(where)

    sql_total = f"""SELECT COUNT(*) as total
                    FROM [MesaDeAyuda].[dbo].[v_lista_tickets]
                    {where_clause}"""

    sql_tickets = f"""SELECT *
                      FROM [MesaDeAyuda].[dbo].[v_lista_tickets]
                      {where_clause}
                      ORDER BY fechaCreacionTicket DESC
                      OFFSET ? ROWS
                      FETCH NEXT {PAGE_SIZE} ROWS ONLY"""

    try:
        with db_cursor() as cursor:
            cursor.execute(sql_total, params)
            total_tickets = int(cursor.fetchone()[0])

            cursor.execute(sql_tickets, params + [(pagina - 1) * PAGE_SIZE])
            columns = [column[0] for column in cursor.description]
            tickets = [dict(zip(columns, row)) for row in cursor.fetchall()]

        return {
            'Mensaje': 'Tickets obtenidos correctamente',
            'tickets': tickets,
            'pagina_actual': pagina,
            'total_paginas': math.ceil(total_tickets / PAGE_SIZE)
        }, 200

    except Exception as e:
        return _error('Error al obtener los tickets', e)


def ver_dashboard_service():
    try:
        with db_cursor() as cursor:
            cursor.execute(
                'SELECT * FROM [MesaDeAyuda].[dbo].[v_tickets_por_estado] '
                'WHERE estadoTicketId not in (2,6,8)'
            )
            estados = [
                {
                    "estadoTicketId": row.estadoTicketId,
                    "nombre": row.estadoTicket,
                    "cantidad": row.CantTickets
                }
                for row in cursor.fetchall()
            ]

            cursor.execute('SELECT * FROM [MesaDeAyuda].[dbo].[v_tickets_hoy]')
            hoy = cursor.fetchone().TicketsHoy

            cursor.execute('SELECT * FROM [MesaDeAyuda].[dbo].[v_tickets_ultimos_30_dias]')
            ultimos_30_dias = [
                {"fecha": str(row.fecha), "cantidad": row.CantTickets}
                for row in cursor.fetchall()
            ]

            cursor.execute('SELECT * FROM [MesaDeAyuda].[dbo].[v_tickets_por_categoria]')
            categorias = [
                {
                    "categoriaId": row.categoriaId,
                    "nombre": row.categoria,
                    "cantidad": row.CantTickets
                }
                for row in cursor.fetchall()
            ]

        return {
            "ticketsHoy": hoy,
            "porEstado": estados,
            "ultimos30Dias": ultimos_30_dias,
            "porCategoria": categorias
        }, 200

    except Exception as e:
        return _error('Error obteniendo datos', e)

def crear_tickets_service(user_id, permisos, data, files):
    validacion = validate_ticket_data(data)
    if not validacion["valido"]:
        return {"Mensaje": "Datos faltantes", "Error": validacion["errores"]}, 406

    try:
        mode = resolve_creation_mode(permisos)
    except Exception:
        _denegado('TICKET_CREAR', user_id, None, 'Sin permisos de creación de tickets')
        return {"Mensaje": "Usuario sin privilegios para crear tickets"}, 403

    try:
        payload = build_payload(mode, user_id, data)

        with db_cursor() as cursor:
            resolve_solicitante_for_payload(cursor, mode, payload, data)
            normalizar_ubicacion_ticket(cursor, payload)
            ticket_id = insert_ticket(cursor, payload)
            nro_ticket = generate_ticket_number(ticket_id)
            update_ticket_number(cursor, ticket_id, nro_ticket)
            mensaje_id = insert_initial_message(cursor, ticket_id, payload["ticketDesc"], user_id)

            registrar_historial(cursor, ticket_id, 'CREACION', user_id, valor_nuevo='Ticket creado')
            asignado_id = payload.get("usuarioTicketAsignado")
            if asignado_id:
                registrar_historial(
                    cursor, ticket_id, 'ASIGNACION', user_id,
                    valor_anterior='Sin asignar',
                    valor_nuevo=_nombre_usuario(cursor, asignado_id) or 'Usuario desconocido',
                )

            adjuntos = guardar_adjunto(cursor, ticket_id, mensaje_id, user_id, files)

            registrar_log(
                cursor, 'TICKET', 'TICKET_CREAR',
                usuario_id=user_id, entidad='ticket', entidad_id=ticket_id,
                datos_nuevos={
                    'nroTicket': nro_ticket,
                    'modo': mode,
                    'estado': payload["estadoTicket"],
                    'asignado': asignado_id,
                    'solicitanteUsuario': payload.get("usuarioSolicitudTicket"),
                    'solicitanteExterno': payload.get("solicitanteTicket"),
                    'adjuntos': len(adjuntos),
                    'ubicacionTicket': payload.get('ubicacionTicket'),
                    'direccion': payload.get('direccion'),
                    'comuna': payload.get('comuna'),
                },
            )

    except UbicacionError as e:
        # La transacción se revierte (incluido un solicitante nuevo recién insertado)
        return {"Mensaje": "Datos faltantes", "Error": [str(e)]}, 406

    except Exception as e:
        return _error("Error creando Ticket", e, accion='TICKET_CREAR', user_id=user_id)

    logger.info("Ticket %s creado correctamente", nro_ticket)

    return {
        "Mensaje": "Ticket creado correctamente",
        "ticketId": ticket_id,
        "NroTicket": nro_ticket,
        "responseMail": _enviar_mail_creacion(ticket_id)
    }, 200


def ver_detalle_ticket_service(ticket_id, user_id, permisos):
    try:
        with db_cursor() as cursor:
            cursor.execute(
                """
                SELECT *
                FROM [MesaDeAyuda].[dbo].[v_detalle_tickets]
                WHERE ticketId = ?
                """,
                (ticket_id,),
            )
            data = cursor.fetchone()

            if data is None:
                return {'Mensaje': 'No se ha encontrado el Ticket'}, 404

            usuario_solicitud = data[15]
            tipo_usuario = data[16]
            usuario_asignado = data[18]

            if not _puede_ver(permisos, user_id, usuario_solicitud, tipo_usuario):
                return {'Mensaje': 'Sin permisos'}, 403

            columns = [col[0] for col in cursor.description]
            ticket = formatear_fechas(dict(zip(columns, data)))

            cursor.execute(
                """
                SELECT *
                FROM [MesaDeAyuda].[dbo].[v_derivaciones_tickets]
                WHERE ticketId = ?
                """,
                (ticket_id,),
            )
            columns = [col[0] for col in cursor.description]
            derivaciones = formatear_fechas(
                [dict(zip(columns, d)) for d in cursor.fetchall()]
            )

            solicitante = _buscar_en_v_solicitantes(cursor, usuario_solicitud, tipo_usuario)

            asignado = None
            if usuario_asignado is not None:
                asignado = _buscar_en_v_solicitantes(cursor, usuario_asignado, 'Interno')

            estados, _ = _estados_ticket(cursor, ticket_id, user_id, permisos)

            edicion = None
            if PERMISO_MODIFICAR_TICKET in (permisos or []):
                edicion = _datos_edicion_ticket(cursor, ticket_id)

        return {
            'Mensaje': 'Ticket obtenido correctamente',
            'Ticket': ticket,
            'estados': estados,
            'derivaciones': derivaciones,
            'solicitante': solicitante,
            'Asignado': asignado,
            'Edicion': edicion
        }, 200

    except Exception as e:
        return _error('Error obteniendo datos', e)


def ver_tecnicos():
    sql = f"""SELECT userId,
                     RTRIM(CONCAT(userNom, ' ', userApPat, ' ', userApMat)) AS Nombre,
                     rolId
              FROM {T_USUARIO}
              WHERE rolId IN (1,2,3)
                AND ActiveFlg = 1"""

    try:
        with db_cursor() as cursor:
            cursor.execute(sql)
            columns = [col[0] for col in cursor.description]
            tecnicos = [dict(zip(columns, row)) for row in cursor.fetchall()]

        return {
            'Mensaje': 'Tecnicos obtenidos correctamente',
            'Tecnicos': tecnicos
        }, 200
    except Exception as e:
        return _error('Error obteniendo los datos', e)


def solicitante_services(correo):
    correo = (correo or '').strip().lower()

    if not correo:
        return {'Mensaje': 'Correo obligatorio'}, 400

    try:
        with db_cursor() as cursor:
            usuario = find_usuario_by_email(cursor, correo)

            if usuario:
                return {
                    'tipo': 'USUARIO',
                    'usuarioId': usuario["userId"],
                    'nombre': usuario['nombre'],
                    'telefono': usuario['telefono'],
                    'ubicacion': ubicacion_para_usuario(cursor, usuario)
                }, 200

            solicitante = find_solicitante_by_email(cursor, correo)

            if solicitante:
                return {
                    'tipo': 'SOLICITANTE_EXISTENTE',
                    'solicitanteId': solicitante["solicitanteId"],
                    'nombre': solicitante["nombre"],
                    'telefono': solicitante["telefono"],
                    'ubicacion': ubicacion_para_externo(cursor)
                }, 200

            return {
                'tipo': 'SOLICITANTE_NUEVO',
                'ubicacion': ubicacion_para_externo(cursor)
            }, 200

    except Exception as e:
        return _error('Error buscando solicitante', e)

def obtener_tipo_ticket_service():
    try:
        with db_cursor() as cursor:
            cursor.execute(f"SELECT * FROM {T_TIPO_TICKET}")
            columns = [col[0] for col in cursor.description]
            tipos_ticket = [dict(zip(columns, row)) for row in cursor.fetchall()]

        return {
            'Mensaje': 'Tipos de ticket obtenidos con exito',
            'TipoTicket': tipos_ticket
        }, 200
    except Exception as e:
        return _error('Error obteniendo los datos', e)


def crear_tipo_ticket_service(data, user_id=None):
    data = data or {}

    tipo, color, error = _validar_tipo_ticket(data)
    if error:
        return {'Mensaje': error}, 406

    adminflg = 1 if _a_bit(data.get('adminflg', 0)) else 0

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f"""INSERT INTO {T_TIPO_TICKET} (tipoTicket, color, activo, adminflg)
                    OUTPUT INSERTED.tipoTicketId
                    VALUES (?, ?, 1, ?)""",
                (tipo, color, adminflg),
            )
            nuevo_id = cursor.fetchone()[0]

            registrar_log(
                cursor, 'CATALOGO', 'TIPO_TICKET_CREAR',
                usuario_id=user_id, entidad='tipoTicket', entidad_id=nuevo_id,
                datos_nuevos={'tipoTicket': tipo, 'color': color, 'adminflg': adminflg},
            )

        return {
            'Mensaje': 'Tipo de ticket creado con exito',
            'TipoTicketId': nuevo_id
        }, 200
    except Exception as e:
        return _error('Error creando registro', e, modulo='CATALOGO',
                      accion='TIPO_TICKET_CREAR', user_id=user_id, entidad='tipoTicket')


def editar_tipo_ticket_service(data, id, user_id=None):
    data = data or {}

    tipo, color, error = _validar_tipo_ticket(data)
    if error:
        return {'Mensaje': error}, 406

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f"SELECT tipoTicket, color, activo, adminflg FROM {T_TIPO_TICKET} "
                "WHERE tipoTicketId = ?",
                (id,),
            )
            previo = cursor.fetchone()
            if not previo:
                return {'Mensaje': 'Tipo de ticket no encontrado'}, 404

            # Si no se envían activo/adminflg se conservan los actuales
            activo = 1 if (_a_bit(data['activo']) if 'activo' in data else previo[2]) else 0
            adminflg = 1 if (_a_bit(data['adminflg']) if 'adminflg' in data else previo[3]) else 0

            cursor.execute(
                f"""UPDATE {T_TIPO_TICKET}
                    SET tipoTicket = ?, color = ?, activo = ?, adminflg = ?
                    WHERE tipoTicketId = ?""",
                (tipo, color, activo, adminflg, id),
            )

            registrar_log(
                cursor, 'CATALOGO', 'TIPO_TICKET_EDITAR',
                usuario_id=user_id, entidad='tipoTicket', entidad_id=id,
                datos_anteriores={
                    'tipoTicket': previo[0], 'color': previo[1],
                    'activo': previo[2], 'adminflg': previo[3],
                },
                datos_nuevos={
                    'tipoTicket': tipo, 'color': color,
                    'activo': activo, 'adminflg': adminflg,
                },
            )

        return {'Mensaje': 'Registro modificado con exito'}, 200

    except Exception as e:
        return _error('Error modificando registro', e, modulo='CATALOGO',
                      accion='TIPO_TICKET_EDITAR', user_id=user_id,
                      entidad='tipoTicket', entidad_id=id)

def obtener_archivos_service(adjunto_id, user_id, permisos):
    try:
        with db_cursor() as cursor:
            cursor.execute(
                f"""
                SELECT a.adjuntoId, a.nomArchivo, a.nomOriginal, a.tipoArchivo,
                       a.ticketId, t.usuarioSolicitudTicket
                FROM {T_ADJUNTO} a
                INNER JOIN {T_TICKET} t ON t.ticketId = a.ticketId
                WHERE a.adjuntoId = ?
                """,
                (adjunto_id,),
            )
            adjunto = cursor.fetchone()

            if not adjunto:
                return {"Mensaje": "Archivo no encontrado"}, 404

            if not _puede_ver(permisos, user_id, adjunto.usuarioSolicitudTicket):
                registrar_log(
                    cursor, 'TICKET', 'ADJUNTO_DESCARGAR',
                    usuario_id=user_id, entidad='adjunto', entidad_id=adjunto_id,
                    resultado='DENEGADO', mensaje_error='Sin acceso al ticket del adjunto',
                )
                return {"Mensaje": "Sin permisos"}, 403

            archivo = obtener_adjunto(adjunto)

        return send_file(
            archivo,
            as_attachment=True,
            download_name=adjunto.nomOriginal
        ), 200

    except Exception as e:
        return _error("Error obteniendo archivo", e)

def asignar_ticket_service(ticket_id, data, user_id, permisos):
    if not _es_staff(permisos):
        _denegado('TICKET_ASIGNAR', user_id, ticket_id, 'Sin permiso ASIGNAR_TICKETS')
        return {'Mensaje': 'Usuario sin privilegios para asignar tickets'}, 401

    data = data or {}
    accion = data.get('accion')

    if accion == 'Tomar':
        nuevo_tec = user_id
    elif accion == 'Asignar':
        nuevo_tec = data.get('tecnico')
        if not nuevo_tec:
            return {'Mensaje': 'Falta indicar el técnico a asignar'}, 400
    else:
        return {'Mensaje': 'Acción inválida, debe ser "Tomar" o "Asignar"'}, 400

    payload_correo = None

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f"SELECT estadoTicket, usuarioTicketAsignado FROM {T_TICKET} WHERE ticketId = ?",
                (ticket_id,),
            )
            row = cursor.fetchone()
            if not row:
                return {'Mensaje': 'Ticket no encontrado'}, 404

            estado_actual_id, asignado_anterior_id = row[0], row[1]
            estado_actual_nombre = ESTADOS_ID_A_NOMBRE.get(estado_actual_id)

            if estado_actual_id in ESTADOS_SIN_ASIGNACION:
                return {
                    'Mensaje': f'No es posible asignar un ticket mientras está en estado '
                               f'"{estado_actual_nombre}"'
                }, 400

            nombre_nuevo = _nombre_usuario(cursor, nuevo_tec, solo_activo=True)
            if nombre_nuevo is None:
                return {'Mensaje': 'Técnico no encontrado o inactivo'}, 404

            if asignado_anterior_id is None:
                nombre_anterior = 'Sin asignar'
            else:
                nombre_anterior = (
                    _nombre_usuario(cursor, asignado_anterior_id) or 'Usuario desconocido'
                )

            cursor.execute(
                f"""UPDATE {T_TICKET}
                    SET usuarioTicketAsignado = ?,
                        estadoTicket = ?,
                        fechaActualizacionTicket = GETDATE()
                    WHERE ticketId = ?""",
                (nuevo_tec, ESTADO_ASIGNADO, ticket_id),
            )

            registrar_historial(
                cursor, ticket_id, 'ASIGNACION', user_id, nombre_anterior, nombre_nuevo
            )
            if estado_actual_id != ESTADO_ASIGNADO:
                registrar_historial(
                    cursor, ticket_id, 'ESTADO', user_id,
                    ESTADOS_ID_A_NOMBRE.get(estado_actual_id), ESTADOS_ID_A_NOMBRE[ESTADO_ASIGNADO],
                )

            registrar_log(
                cursor, 'TICKET', 'TICKET_ASIGNAR',
                usuario_id=user_id, entidad='ticket', entidad_id=ticket_id,
                datos_anteriores={'tecnico': asignado_anterior_id, 'estado': estado_actual_id},
                datos_nuevos={'tecnico': nuevo_tec, 'estado': ESTADO_ASIGNADO, 'accion': accion},
            )

            if estado_actual_id != ESTADO_ASIGNADO:
                try:
                    payload_correo = _armar_payload_cambio_estado(
                        cursor, ticket_id, estado_actual_id, ESTADO_ASIGNADO
                    )
                except Exception as e:
                    logger.error("No se pudo armar el correo de asignación (ticket %s): %s",
                                 ticket_id, e, exc_info=e)

        correo_encolado = _encolar_mail_cambio_estado(payload_correo)

        return {
            'Mensaje': 'Ticket Asignado',
            'TecnicoAnterior': nombre_anterior,
            'TecnicoNuevo': nombre_nuevo,
            'correoEncolado': correo_encolado
        }, 200

    except Exception as e:
        return _error('Error asignando ticket', e, 500,
                      accion='TICKET_ASIGNAR', user_id=user_id, entidad_id=ticket_id)


def estados_ticket_service(ticket_id, user_id, permisos):
    try:
        with db_cursor() as cursor:
            return _estados_ticket(cursor, ticket_id, user_id, permisos)
    except Exception as e:
        return _error('Error obteniendo datos', e, 500)


def gestionar_ticket_service(ticket_id, data, user_id, permisos, files=None):
    data = data or {}
    valor_recibido = data.get('nuevoEstado')

    try:
        nuevo_estado_id = int(valor_recibido)
    except (TypeError, ValueError):
        nuevo_estado_id = None

    if nuevo_estado_id not in ESTADOS_ID_A_NOMBRE:
        return {'Mensaje': f'Estado con ID "{valor_recibido}" no es válido'}, 400

    if nuevo_estado_id in ESTADOS_BLOQUEADOS_AQUI:
        if nuevo_estado_id == ESTADO_ASIGNADO:
            return {
                'Mensaje': 'Para asignar un ticket use el endpoint de asignación'
            }, 400
        return {
            'Mensaje': f'No es posible cambiar el ticket al estado "{ESTADOS_ID_A_NOMBRE[nuevo_estado_id]}"'
        }, 400

    payload_correo = None

    try:
        with db_cursor() as cursor:
            fila = _estado_y_creador(cursor, ticket_id)

            if fila is None:
                return {'Mensaje': 'Ticket no encontrado'}, 404

            estado_actual_id, usuario_creador_id = fila

            if estado_actual_id not in ESTADOS_ID_A_NOMBRE:
                return {
                    'Mensaje': f'Estado actual con ID {estado_actual_id} no reconocido'
                }, 500

            if not _puede_cambiar_a(
                nuevo_estado_id, _es_staff(permisos), usuario_creador_id == user_id
            ):
                registrar_log(
                    cursor, 'TICKET', 'TICKET_ESTADO',
                    usuario_id=user_id, entidad='ticket', entidad_id=ticket_id,
                    resultado='DENEGADO',
                    mensaje_error=f'Sin privilegios para pasar a {ESTADOS_ID_A_NOMBRE[nuevo_estado_id]}',
                )
                return {
                    'Mensaje': _MSG_SIN_PERMISO_ESTADO.get(
                        nuevo_estado_id, 'Usuario sin privilegios para gestionar tickets'
                    )
                }, 401

            if nuevo_estado_id not in TRANSICIONES_ESTADO.get(estado_actual_id, []):
                return {
                    'Mensaje': f'No es posible cambiar de "{ESTADOS_ID_A_NOMBRE[estado_actual_id]}" '
                               f'a "{ESTADOS_ID_A_NOMBRE[nuevo_estado_id]}"'
                }, 400

            # Cierre manual: la encuesta de satisfacción es obligatoria
            calificacion = mensaje_encuesta = None
            if nuevo_estado_id == ESTADO_CERRADO:
                calificacion, mensaje_encuesta, error_encuesta = _validar_encuesta(data)
                if error_encuesta:
                    return {'Mensaje': error_encuesta}, 400

            handler_transicion = MANEJADORES_TRANSICION.get((estado_actual_id, nuevo_estado_id))
            if handler_transicion:
                error = handler_transicion(cursor, ticket_id)
                if error is not None:
                    return error

            handler = MANEJADORES_ESTADO.get(nuevo_estado_id)
            if handler:
                error = handler(cursor, ticket_id, data, user_id, files)
                if error is not None:
                    return error

            cursor.execute(
                f"""UPDATE {T_TICKET}
                    SET estadoTicket = ?, fechaActualizacionTicket = GETDATE()
                    WHERE ticketId = ?""",
                (nuevo_estado_id, ticket_id),
            )

            registrar_historial(
                cursor, ticket_id, 'ESTADO', user_id,
                ESTADOS_ID_A_NOMBRE[estado_actual_id],
                ESTADOS_ID_A_NOMBRE[nuevo_estado_id],
            )

            registrar_log(
                cursor, 'TICKET', 'TICKET_ESTADO',
                usuario_id=user_id, entidad='ticket', entidad_id=ticket_id,
                datos_anteriores={'estado': estado_actual_id},
                datos_nuevos={'estado': nuevo_estado_id},
            )

            if nuevo_estado_id == ESTADO_CERRADO:
                encuesta_id = _insertar_encuesta(
                    cursor, ticket_id, calificacion, mensaje_encuesta
                )
                registrar_log(
                    cursor, 'TICKET', 'ENCUESTA_CREAR',
                    usuario_id=user_id, entidad='encuesta', entidad_id=encuesta_id,
                    datos_nuevos={
                        'ticketId': ticket_id,
                        'calificacion': calificacion,
                        'conMensaje': bool(mensaje_encuesta),
                    },
                )

            # La observación solo viaja cuando el ticket pasa a Resuelto
            observacion = data.get('observacion') if nuevo_estado_id == ESTADO_RESUELTO else None
            try:
                payload_correo = _armar_payload_cambio_estado(
                    cursor, ticket_id, estado_actual_id, nuevo_estado_id, observacion
                )
            except Exception as e:
                logger.error("No se pudo armar el correo de cambio de estado (ticket %s): %s",
                             ticket_id, e, exc_info=e)

        # Se envía después del commit para no notificar cambios que se pudieran revertir
        correo_encolado = _encolar_mail_cambio_estado(payload_correo)

        return {
            'Mensaje': 'Ticket actualizado correctamente',
            'EstadoAnteriorId': estado_actual_id,
            'EstadoNuevoId': nuevo_estado_id,
            'correoEncolado': correo_encolado
        }, 200

    except Exception as e:
        return _error('Error gestionando ticket', e, 500,
                      accion='TICKET_ESTADO', user_id=user_id, entidad_id=ticket_id)

def _datos_edicion_ticket(cursor, ticket_id):
    cursor.execute(
        f"""
        SELECT t.tipoTicket, t.prioridadTicket, t.subcategoriaTicket, sc.categoriaId,
               t.ubicacionTicket, su.sucursal AS sucursalNombre, t.direccion, t.comuna,
               t.usuarioSolicitudTicket,
               COALESCE(us.userMail, so.correo) AS solicitanteCorreo
        FROM {T_TICKET} t
        LEFT JOIN {T_SUBCATEGORIA} sc ON sc.subCatId = t.subcategoriaTicket
        LEFT JOIN {T_SUCURSAL} su ON su.sucursalId = t.ubicacionTicket
        LEFT JOIN {T_USUARIO} us ON us.userId = t.usuarioSolicitudTicket
        LEFT JOIN {T_SOLICITANTE} so ON so.solicitanteId = t.solicitanteTicket
        WHERE t.ticketId = ?
        """,
        (ticket_id,),
    )
    columnas = [c[0] for c in cursor.description]
    fila = cursor.fetchone()
    return dict(zip(columnas, fila)) if fila else None


def _a_entero(valor):
    if valor is None or isinstance(valor, bool):
        return None
    try:
        return int(str(valor).strip())
    except ValueError:
        return None


def _nombre_catalogo(cursor, tabla, col_id, col_nombre, valor):
    """Nombre legible de un registro de catálogo (para el historial)."""
    if valor is None:
        return 'Sin asignar'
    cursor.execute(f"SELECT {col_nombre} FROM {tabla} WHERE {col_id} = ?", (valor,))
    fila = cursor.fetchone()
    return str(fila[0]) if fila and fila[0] is not None else str(valor)


def _texto_ubicacion(cursor, sucursal_id, direccion, comuna_id):
    if sucursal_id is not None:
        return 'Sucursal: ' + _nombre_catalogo(
            cursor, T_SUCURSAL, 'sucursalId', 'sucursal', sucursal_id
        )
    if direccion or comuna_id is not None:
        comuna = (
            _nombre_catalogo(cursor, T_COMUNAS, 'comunaId', 'comuna', comuna_id)
            if comuna_id is not None else None
        )
        return 'Dirección: ' + ', '.join(p for p in (direccion, comuna) if p)
    return 'Sin ubicación'


def _validar_catalogos_modificacion(cursor, cambios, permisos):
    """Valida solo los valores que cambian. Devuelve (body, status) si hay error."""
    puede_admin = PERMISO_ELEGIR_ADMINFLG in (permisos or [])

    if 'tipoTicket' in cambios:
        cursor.execute(
            f"SELECT activo, adminflg FROM {T_TIPO_TICKET} WHERE tipoTicketId = ?",
            (cambios['tipoTicket'],),
        )
        fila = cursor.fetchone()
        if not fila:
            return {'Mensaje': 'El tipo de ticket indicado no existe'}, 406
        if not fila[0]:
            return {'Mensaje': 'El tipo de ticket indicado está inactivo'}, 406
        if fila[1] and not puede_admin:
            return {'Mensaje': 'Usuario sin privilegios para asignar ese tipo de ticket'}, 403

    if 'prioridadTicket' in cambios:
        cursor.execute(
            f"SELECT 1 FROM {T_PRIORIDAD} WHERE idPrioridad = ?",
            (cambios['prioridadTicket'],),
        )
        if not cursor.fetchone():
            return {'Mensaje': 'La prioridad indicada no existe'}, 406

    if 'subcategoriaTicket' in cambios:
        cursor.execute(
            f"""SELECT sc.activo, sc.adminflg, c.activo, c.adminflg
                FROM {T_SUBCATEGORIA} sc
                LEFT JOIN {T_CATEGORIA} c ON c.categoriaId = sc.categoriaId
                WHERE sc.subCatId = ?""",
            (cambios['subcategoriaTicket'],),
        )
        fila = cursor.fetchone()
        if not fila:
            return {'Mensaje': 'La subcategoría indicada no existe'}, 406
        if not fila[0] or fila[2] is not None and not fila[2]:
            return {'Mensaje': 'La subcategoría indicada está inactiva'}, 406
        if (fila[1] or fila[3]) and not puede_admin:
            return {'Mensaje': 'Usuario sin privilegios para asignar esa subcategoría'}, 403

    return None


def modificar_ticket_service(ticket_id, data, user_id, permisos):
    if PERMISO_MODIFICAR_TICKET not in (permisos or []):
        _denegado('TICKET_MODIFICAR', user_id, ticket_id,
                  f'Sin permiso {PERMISO_MODIFICAR_TICKET}')
        return {'Mensaje': 'Usuario sin privilegios para modificar tickets'}, 403

    if not isinstance(data, dict):
        return {'Mensaje': 'Debe enviar al menos un campo para modificar'}, 400

    claves_ubicacion = ('ubicacionTicket', 'direccion', 'comuna')
    campos_validos = (
        'tituloTicket', 'tipoTicket', 'prioridadTicket',
        'subcategoriaTicket',
    ) + claves_ubicacion

    if not any(c in data for c in campos_validos):
        return {'Mensaje': 'Debe enviar al menos un campo para modificar'}, 400

    # ---- Validación de formato (sin tocar la BD) ----
    nuevos = {}

    if 'tituloTicket' in data:
        titulo = str(data.get('tituloTicket') or '').strip()
        if not titulo:
            return {'Mensaje': 'El título del ticket es obligatorio'}, 406
        if len(titulo) > MAX_TITULO:
            return {'Mensaje': f'El título no puede superar los {MAX_TITULO} caracteres'}, 406
        nuevos['tituloTicket'] = titulo

    etiquetas = {
        'tipoTicket': 'El tipo de ticket',
        'prioridadTicket': 'La prioridad',
        'subcategoriaTicket': 'La subcategoría',
    }
    for campo, etiqueta in etiquetas.items():
        if campo in data:
            valor = _a_entero(data[campo])
            if valor is None:
                return {'Mensaje': f'{etiqueta} no es válido'}, 406
            nuevos[campo] = valor

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f"""SELECT tituloTicket, tipoTicket, prioridadTicket, subcategoriaTicket,
                           usuarioSolicitudTicket, solicitanteTicket, ubicacionTicket,
                           direccion, comuna, estadoTicket
                    FROM {T_TICKET} WHERE ticketId = ?""",
                (ticket_id,),
            )
            columnas = [c[0] for c in cursor.description]
            fila = cursor.fetchone()
            if not fila:
                return {'Mensaje': 'Ticket no encontrado'}, 404

            actual = dict(zip(columnas, fila))

            if not _puede_ver(permisos, user_id, actual['usuarioSolicitudTicket']):
                _denegado('TICKET_MODIFICAR', user_id, ticket_id, 'Sin acceso al ticket')
                return {'Mensaje': 'Sin permisos'}, 403

            if actual['estadoTicket'] in ESTADOS_NO_MODIFICABLES:
                return {
                    'Mensaje': 'No es posible modificar un ticket en estado '
                               f'"{ESTADOS_ID_A_NOMBRE.get(actual["estadoTicket"])}"'
                }, 400

            # ---- Solo lo que cambia ----
            cambios = {
                c: v for c, v in nuevos.items()
                if v != (actual[c].strip() if c == 'tituloTicket' and actual[c] else actual[c])
            }

            error = _validar_catalogos_modificacion(cursor, cambios, permisos)
            if error:
                return error

            # ---- Ubicación: se valida contra el solicitante actual del ticket ----
            if any(c in data for c in claves_ubicacion):
                payload_ubicacion = {c: data.get(c) for c in claves_ubicacion}
                payload_ubicacion['usuarioSolicitudTicket'] = actual['usuarioSolicitudTicket']

                normalizar_ubicacion_ticket(cursor, payload_ubicacion)

                for c in claves_ubicacion:
                    if payload_ubicacion[c] != actual[c]:
                        cambios[c] = payload_ubicacion[c]

            if not cambios:
                return {'Mensaje': 'No se detectaron cambios en el ticket'}, 400

            # ---- Textos legibles para el historial (antes de actualizar) ----
            historial = []

            if 'tituloTicket' in cambios:
                historial.append(('MODIFICACION', 'titulo',
                                  actual['tituloTicket'], cambios['tituloTicket']))

            if 'tipoTicket' in cambios:
                historial.append(('MODIFICACION', 'tipoTicket',
                    _nombre_catalogo(cursor, T_TIPO_TICKET, 'tipoTicketId', 'tipoTicket', actual['tipoTicket']),
                    _nombre_catalogo(cursor, T_TIPO_TICKET, 'tipoTicketId', 'tipoTicket', cambios['tipoTicket'])))

            if 'prioridadTicket' in cambios:
                historial.append(('PRIORIDAD', 'prioridad',
                    _nombre_catalogo(cursor, T_PRIORIDAD, 'idPrioridad', 'prioridadTicket', actual['prioridadTicket']),
                    _nombre_catalogo(cursor, T_PRIORIDAD, 'idPrioridad', 'prioridadTicket', cambios['prioridadTicket'])))

            if 'subcategoriaTicket' in cambios:
                historial.append(('MODIFICACION', 'subcategoria',
                    _nombre_catalogo(cursor, T_SUBCATEGORIA, 'subCatId', 'subCat', actual['subcategoriaTicket']),
                    _nombre_catalogo(cursor, T_SUBCATEGORIA, 'subCatId', 'subCat', cambios['subcategoriaTicket'])))

            if any(c in cambios for c in claves_ubicacion):
                nueva = {c: cambios.get(c, actual[c]) for c in claves_ubicacion}
                historial.append(('MODIFICACION', 'ubicacion',
                    _texto_ubicacion(cursor, actual['ubicacionTicket'], actual['direccion'], actual['comuna']),
                    _texto_ubicacion(cursor, nueva['ubicacionTicket'], nueva['direccion'], nueva['comuna'])))

            # ---- Actualización ----
            # Las columnas salen de claves fijas definidas arriba, nunca del request
            asignaciones = ', '.join(f'[{c}] = ?' for c in cambios)
            cursor.execute(
                f"""UPDATE {T_TICKET}
                    SET {asignaciones}, fechaActualizacionTicket = GETDATE()
                    WHERE ticketId = ?""",
                list(cambios.values()) + [ticket_id],
            )

            for tipo_accion, campo, anterior, nuevo in historial:
                registrar_historial(
                    cursor, ticket_id, tipo_accion, user_id,
                    valor_anterior=(str(anterior)[:255] if anterior is not None else None),
                    valor_nuevo=(str(nuevo)[:255] if nuevo is not None else None),
                    campo=campo,
                )

            registrar_log(
                cursor, 'TICKET', 'TICKET_MODIFICAR',
                usuario_id=user_id, entidad='ticket', entidad_id=ticket_id,
                datos_anteriores={c: actual[c] for c in cambios},
                datos_nuevos=cambios,
            )

        return {
            'Mensaje': 'Ticket modificado correctamente',
            'TicketId': ticket_id,
            'CamposModificados': [h[1] for h in historial],
        }, 200

    except UbicacionError as e:
        return {'Mensaje': str(e)}, 406
    except Exception as e:
        return _error('Error modificando ticket', e, 500,
                      accion='TICKET_MODIFICAR', user_id=user_id, entidad_id=ticket_id)


def modificar_derivacion_service(derivacion_id, user_id, permisos, data):
    if not _tiene_permiso_derivaciones(permisos):
        _denegado('DERIVACION_MODIFICAR', user_id, derivacion_id,
                  'Sin permiso GESTIONAR_TICKET', entidad='derivacion')
        return {
            'Mensaje': 'Usuario sin privilegios para modificar la derivación'
        }, 401

    data = data or {}

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f'''
                SELECT ticketId, empresaId, nroTicket, comentario, activo
                FROM {T_DERIVACION}
                WHERE derivacionId = ?
                ''',
                (derivacion_id,),
            )
            derivacion = cursor.fetchone()

            if not derivacion:
                return {'Mensaje': 'Derivación no encontrada'}, 404

            ticket_id = derivacion.ticketId
            actual = {
                'empresaId': derivacion.empresaId,
                'nroTicket': derivacion.nroTicket,
                'comentario': derivacion.comentario or None,
                'activo': 1 if derivacion.activo else 0,
            }

            nuevos = {}

            if 'empresaId' in data:
                try:
                    nuevos['empresaId'] = int(data['empresaId'])
                except (TypeError, ValueError):
                    return {'Mensaje': 'empresaId no es válido'}, 400

            if 'nroTicket' in data:
                nro = str(data['nroTicket'] or '').strip()
                if not nro or len(nro) > 30:
                    return {'Mensaje': 'nroTicket es obligatorio (máx. 30 caracteres)'}, 400
                nuevos['nroTicket'] = nro

            if 'comentario' in data:
                comentario = data['comentario']
                comentario = comentario.strip() if isinstance(comentario, str) else None
                if comentario and len(comentario) > 300:
                    return {'Mensaje': 'El comentario no puede superar los 300 caracteres'}, 400
                nuevos['comentario'] = comentario or None

            if 'activo' in data:
                nuevos['activo'] = 1 if _a_bit(data['activo']) else 0

            cambios = {col: val for col, val in nuevos.items() if val != actual[col]}

            if not cambios:
                return {'Mensaje': 'No se detectaron cambios en la derivación'}, 400

            textos = {col: (actual[col], cambios[col]) for col in cambios}
            if 'empresaId' in cambios:
                nombre_nuevo = _nombre_empresa(cursor, cambios['empresaId'], solo_activa=True)
                if nombre_nuevo is None:
                    return {'Mensaje': 'La empresa indicada no existe o está inactiva'}, 400
                nombre_anterior = (
                    _nombre_empresa(cursor, actual['empresaId']) or str(actual['empresaId'])
                )
                textos['empresaId'] = (nombre_anterior, nombre_nuevo)

            asignaciones = ', '.join(f'[{col}] = ?' for col in cambios)
            cursor.execute(
                f"UPDATE {T_DERIVACION} SET {asignaciones} WHERE [derivacionId] = ?",
                list(cambios.values()) + [derivacion_id],
            )

            campo_historial = {
                'empresaId': 'empresa',
                'nroTicket': 'nroTicket',
                'comentario': 'comentario',
                'activo': 'activo',
            }

            for col, (anterior, nuevo) in textos.items():
                registrar_historial(
                    cursor, ticket_id, 'DERIVACION', user_id,
                    valor_anterior=anterior, valor_nuevo=nuevo,
                    campo=campo_historial[col], derivacion_id=derivacion_id,
                )

            _tocar_ticket(cursor, ticket_id)

            registrar_log(
                cursor, 'TICKET', 'DERIVACION_MODIFICAR',
                usuario_id=user_id, entidad='derivacion', entidad_id=derivacion_id,
                datos_anteriores={col: actual[col] for col in cambios},
                datos_nuevos=cambios,
            )

        return {
            'Mensaje': 'Derivación modificada correctamente',
            'DerivacionId': derivacion_id,
            'TicketId': ticket_id
        }, 200

    except Exception as e:
        return _error('Error modificando derivación', e, 500,
                      accion='DERIVACION_MODIFICAR', user_id=user_id,
                      entidad='derivacion', entidad_id=derivacion_id)


def finalizar_derivacion_service(derivacion_id, user_id, permisos):
    if not _tiene_permiso_derivaciones(permisos):
        _denegado('DERIVACION_FINALIZAR', user_id, derivacion_id,
                  'Sin permiso GESTIONAR_TICKET', entidad='derivacion')
        return {
            'Mensaje': 'Usuario sin privilegios para finalizar la derivación'
        }, 401

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f'''
                SELECT ticketId, derivacionFinalizada, activo
                FROM {T_DERIVACION}
                WHERE derivacionId = ?
                ''',
                (derivacion_id,),
            )
            derivacion = cursor.fetchone()

            if not derivacion:
                return {'Mensaje': 'Derivación no encontrada'}, 404

            ticket_id, derivacion_finalizada, activo = derivacion

            if not activo:
                return {
                    'Mensaje': 'No es posible finalizar una derivación inactiva'
                }, 400

            if derivacion_finalizada:
                return {
                    'Mensaje': 'La derivación ya se encuentra finalizada'
                }, 400

            cursor.execute(
                f'''
                UPDATE {T_DERIVACION}
                SET derivacionFinalizada = 1,
                    fechaFinalizacion = GETDATE()
                WHERE derivacionId = ?
                ''',
                (derivacion_id,),
            )

            registrar_historial(
                cursor, ticket_id, 'DERIVACION', user_id,
                valor_anterior='0', valor_nuevo='1',
                campo='derivacionFinalizada', derivacion_id=derivacion_id,
            )

            _tocar_ticket(cursor, ticket_id)

            registrar_log(
                cursor, 'TICKET', 'DERIVACION_FINALIZAR',
                usuario_id=user_id, entidad='derivacion', entidad_id=derivacion_id,
                datos_nuevos={'ticketId': ticket_id, 'derivacionFinalizada': 1},
            )

        return {
            'Mensaje': 'Derivación finalizada correctamente',
            'DerivacionId': derivacion_id,
            'TicketId': ticket_id
        }, 200

    except Exception as e:
        return _error('Error finalizando derivación', e, 500,
                      accion='DERIVACION_FINALIZAR', user_id=user_id,
                      entidad='derivacion', entidad_id=derivacion_id)

def obtener_historial_ticket_service(ticket_id, user_id, permisos):
    sql = f"""
        SELECT
            h.historialId,
            h.ticketId,
            h.derivacionId,
            d.nroTicket,
            e.nomEmpresa,
            h.tipoAccion AS campoModificado,
            h.campo AS tipoDato,
            h.valorAnterior,
            h.valorNuevo,
            h.usuarioCambio,
            {_nombre_sql('u')} AS nombreUsuario,
            h.fechaCambio
        FROM {T_HISTORIAL} h
        LEFT JOIN {T_USUARIO} u
            ON u.userId = h.usuarioCambio
        LEFT JOIN {T_DERIVACION} d
            ON (h.derivacionId = d.derivacionId)
        LEFT JOIN {T_EMPRESAS} e
            ON (d.empresaId = e.empresaId)
        WHERE h.ticketId = ?
          AND (? = 1 OR h.visibleUsuario = 1)
        ORDER BY h.fechaCambio DESC, h.historialId DESC
    """

    try:
        with db_cursor() as cursor:
            fila = _estado_y_creador(cursor, ticket_id)

            if fila is None:
                return {'Mensaje': 'Ticket no encontrado'}, 404

            if not _puede_ver(permisos, user_id, fila[1]):
                return {'Mensaje': 'Sin permisos'}, 403

            ve_todo = 1 if 'VER_TICKETS_TODOS' in permisos else 0

            cursor.execute(sql, (ticket_id, ve_todo))
            columnas = [columna[0] for columna in cursor.description]
            registros = cursor.fetchall()

        historial = []

        for registro in registros:
            evento = dict(zip(columnas, registro))
            evento["fechaCambio"] = _iso(evento.get("fechaCambio"))
            evento["descripcion"] = describir_evento(evento)
            historial.append(evento)

        return {
            "Mensaje": "Historial obtenido correctamente",
            "ticketId": ticket_id,
            "total": len(historial),
            "historial": historial
        }, 200

    except Exception as e:
        return _error("Error obteniendo el historial del ticket", e, 500)

def exportar_tickets_xlsx_service(user_id, permisos, filtros=None):
    filtros = filtros or {}

    where, params, ve_todo, error = _construir_filtros_tickets(filtros, user_id, permisos)
    if error:
        return {'Mensaje': error}, 406

    sql = f"""
        SELECT TOP (?)
            t.NroTicket,
            t.tituloTicket,
            t.fechaCreacionTicket,
            t.fechaActualizacionTicket,
            et.estadoTicket       AS estado,
            p.prioridadTicket     AS prioridad,
            tt.tipoTicket         AS tipo,
            c.categoria           AS categoria,
            sc.subCat             AS subcategoria,
            {_nombre_sql('ua')}   AS asignado,
            COALESCE(NULLIF({_nombre_sql('us')}, ''), so.nombre) AS solicitante,
            ult.historialId       AS ultHistorialId,
            ult.campoModificado   AS ultCampoModificado,
            ult.tipoDato          AS ultTipoDato,
            ult.valorAnterior     AS ultValorAnterior,
            ult.valorNuevo        AS ultValorNuevo,
            ult.usuarioCambio     AS ultUsuarioCambio,
            ult.nombreUsuario     AS ultNombreUsuario,
            ult.fechaCambio       AS ultFechaCambio
        FROM {T_TICKET} t
        LEFT JOIN {T_ESTADO} et ON et.estadoTicketId = t.estadoTicket
        LEFT JOIN {T_PRIORIDAD} p ON p.idPrioridad = t.prioridadTicket
        LEFT JOIN {T_TIPO_TICKET} tt ON tt.tipoTicketId = t.tipoTicket
        LEFT JOIN {T_SUBCATEGORIA} sc ON sc.subCatId = t.subcategoriaTicket
        LEFT JOIN {T_CATEGORIA} c ON c.categoriaId = sc.categoriaId
        LEFT JOIN {T_USUARIO} ua ON ua.userId = t.usuarioTicketAsignado
        LEFT JOIN {T_USUARIO} us ON us.userId = t.usuarioSolicitudTicket
        LEFT JOIN {T_SOLICITANTE} so ON so.solicitanteId = t.solicitanteTicket
        OUTER APPLY (
            SELECT TOP 1
                h.historialId,
                h.tipoAccion AS campoModificado,
                h.campo      AS tipoDato,
                h.valorAnterior,
                h.valorNuevo,
                h.usuarioCambio,
                h.fechaCambio,
                {_nombre_sql('uh')} AS nombreUsuario
            FROM {T_HISTORIAL} h
            LEFT JOIN {T_USUARIO} uh ON uh.userId = h.usuarioCambio
            WHERE h.ticketId = t.ticketId
              AND (? = 1 OR h.visibleUsuario = 1)
            ORDER BY h.fechaCambio DESC, h.historialId DESC
        ) ult
        {where}
        ORDER BY t.fechaCreacionTicket DESC, t.ticketId DESC
    """
    params_sql = [LIMITE_EXPORTACION + 1, ve_todo] + params

    try:
        with db_cursor() as cursor:
            cursor.execute(sql, params_sql)
            columnas = [columna[0] for columna in cursor.description]
            registros = cursor.fetchall()

        if len(registros) > LIMITE_EXPORTACION:
            return {
                'Mensaje': f'La exportación supera los {LIMITE_EXPORTACION} tickets. '
                           'Acota los filtros (por ejemplo, el rango de fechas).'
            }, 413

        wb = Workbook()
        ws = wb.active
        ws.title = 'Tickets'

        relleno = PatternFill('solid', start_color='1E4E79')
        for i, (titulo, ancho) in enumerate(_COLUMNAS_XLSX, start=1):
            celda = ws.cell(row=1, column=i, value=titulo)
            celda.font = Font(bold=True, color='FFFFFF')
            celda.fill = relleno
            celda.alignment = Alignment(vertical='center', wrap_text=True)
            ws.column_dimensions[get_column_letter(i)].width = ancho
        ws.row_dimensions[1].height = 24

        for n, registro in enumerate(registros, start=2):
            fila = dict(zip(columnas, registro))

            if fila['ultHistorialId'] is None:
                ultimo_cambio, fecha_ultimo = None, None
            else:
                ultimo_cambio = describir_evento({
                    'campoModificado': fila['ultCampoModificado'],
                    'tipoDato': fila['ultTipoDato'],
                    'valorAnterior': fila['ultValorAnterior'],
                    'valorNuevo': fila['ultValorNuevo'],
                    'usuarioCambio': fila['ultUsuarioCambio'],
                    'nombreUsuario': fila['ultNombreUsuario'],
                })
                fecha_ultimo = fila['ultFechaCambio']

            valores = [
                fila['NroTicket'], fila['tituloTicket'],
                fila['fechaCreacionTicket'], fila['fechaActualizacionTicket'],
                fila['estado'], fila['prioridad'], fila['tipo'],
                fila['categoria'], fila['subcategoria'],
                fila['asignado'] or 'Sin asignar', fila['solicitante'],
                ultimo_cambio, fecha_ultimo,
            ]
            for col, valor in enumerate(valores, start=1):
                celda = _escribir_celda(ws, n, col, valor)
                if col in (2, 12):
                    celda.alignment = Alignment(wrap_text=True, vertical='top')

        ws.freeze_panes = 'A2'
        ws.auto_filter.ref = f'A1:{get_column_letter(len(_COLUMNAS_XLSX))}{max(len(registros) + 1, 2)}'

        buffer = BytesIO()
        wb.save(buffer)

        nombre_archivo = f'tickets_{datetime.now():%Y%m%d_%H%M}.xlsx'
        respuesta = Response(
            buffer.getvalue(),
            mimetype=MIME_XLSX,
            headers={'Content-Disposition': f'attachment; filename="{nombre_archivo}"'},
        )
        return respuesta, 200

    except Exception as e:
        return _error('Error exportando los tickets', e, 500)

def cerrar_tickets_resueltos_service(horas=48, simular=False):
    try:
        horas = int(horas)
        if horas <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return {'Mensaje': 'El número de horas no es válido'}, 400

    sql_candidatos = f"""
        SELECT TOP (1000) t.ticketId, t.NroTicket
        FROM {T_TICKET} t
        {_SQL_FECHA_RESUELTO}
        WHERE t.estadoTicket = 6
          AND {_SQL_VENCIDO}
        ORDER BY t.ticketId
    """

    sql_cerrar = f"""
        UPDATE t
        SET t.estadoTicket = 8,
            t.fechaActualizacionTicket = GETDATE()
        FROM {T_TICKET} t
        {_SQL_FECHA_RESUELTO}
        WHERE t.ticketId = ?
          AND t.estadoTicket = 6
          AND {_SQL_VENCIDO}
    """

    try:
        with db_cursor() as cursor:
            cursor.execute(sql_candidatos, (-horas,))
            candidatos = [(row.ticketId, row.NroTicket) for row in cursor.fetchall()]

        if simular:
            return {
                'Mensaje': 'Simulación: estos tickets se cerrarían',
                'total': len(candidatos),
                'tickets': [{'ticketId': i, 'NroTicket': n} for i, n in candidatos],
            }, 200

        cerrados, omitidos, errores = [], 0, 0

        for ticket_id, nro_ticket in candidatos:
            try:
                with db_cursor() as cursor:
                    cursor.execute(sql_cerrar, (ticket_id, -horas))
                    if cursor.rowcount != 1:
                        omitidos += 1
                        continue

                    registrar_historial(cursor, ticket_id, 'ESTADO', None, 'Resuelto', 'Cerrado')
                    registrar_log(
                        cursor, 'TICKET', 'TICKET_AUTOCIERRE',
                        usuario_id=None, entidad='ticket', entidad_id=ticket_id,
                        datos_anteriores={'estado': 6},
                        datos_nuevos={
                            'estado': 8,
                            'motivo': 'AUTOCIERRE',
                            'horasEnResuelto': horas,
                            'nroTicket': nro_ticket,
                        },
                    )
                cerrados.append(ticket_id)

            except Exception as e:
                errores += 1
                logger.error("Autocierre del ticket %s falló: %s", ticket_id, e, exc_info=e)
                registrar_log_aparte(
                    'TICKET', 'TICKET_AUTOCIERRE', usuario_id=None, entidad='ticket',
                    entidad_id=ticket_id, resultado='ERROR', mensaje_error=str(e),
                )

        correos_encolados = 0
        for ticket_id in cerrados:
            try:
                with db_cursor() as cursor:
                    payload_correo = _armar_payload_cambio_estado(
                        cursor, ticket_id, ESTADO_RESUELTO, ESTADO_CERRADO
                    )
                if _encolar_mail_cambio_estado(payload_correo):
                    correos_encolados += 1
            except Exception as e:
                logger.error("No se pudo armar el correo de autocierre (ticket %s): %s",
                             ticket_id, e, exc_info=e)

        return {
            'Mensaje': 'Autocierre ejecutado correctamente',
            'ticketsCerrados': len(cerrados),
            'omitidos': omitidos,
            'errores': errores,
            'correosEncolados': correos_encolados,
        }, 200

    except Exception as e:
        return _error('Error ejecutando el autocierre de tickets', e, 500)