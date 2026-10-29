import logging
import math
import os

import requests
from flask import request, send_file

from app.utils.archivos import guardar_adjunto, obtener_adjunto
from app.utils.audit import registrar_log, registrar_log_aparte
from app.utils.crear_ticket import (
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
from app.utils.is_color import is_color
from app.utils.limpiar_json import limpiar_para_json
from app.utils.permisos import resolve_creation_mode
from app.utils.solicitante import find_solicitante_by_email, find_usuario_by_email

os.makedirs("/app/logs", exist_ok=True)

logging.basicConfig(
    filename="/app/logs/app.log",
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
    force=True
)

logger = logging.getLogger(__name__)

MAIL_SERVICE = f"{os.getenv('NOTIFICATION_SERVICE')}/mail"
MESSAGE_SERVICE = f"{os.getenv('MESSAGE_SERVICE')}/message"

T_TICKET = "[MesaDeAyuda].[dbo].[ticket]"
T_USUARIO = "[MesaDeAyuda].[dbo].[usuario]"
T_DERIVACION = "[MesaDeAyuda].[dbo].[derivacionTicket]"
T_EMPRESAS = "[MesaDeAyuda].[dbo].[empresas]"
T_TIPO_TICKET = "[MesaDeAyuda].[dbo].[tipoTicket]"

PAGE_SIZE = 12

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

def _a_bit(valor):
    if isinstance(valor, str):
        return valor.strip().lower() in ('1', 'true', 'si', 'sí', 'yes')
    return bool(valor)


def _es_staff(permisos):
    return 'ASIGNAR_TICKETS' in permisos or 'ASIGNAR_TICKETS_ADMIN' in permisos


def _puede_ver(permisos, user_id, usuario_solicitud):
    return 'VER_TICKETS_TODOS' in permisos or usuario_solicitud == user_id


def _puede_cambiar_a(estado_id, es_staff, es_creador):
    """Quién puede llevar un ticket al estado indicado."""
    if estado_id == 7:
        return es_creador or es_staff
    if estado_id == 8:
        return es_creador
    return es_staff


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

def _enviar_mail_creacion(ticket_id):
    try:
        with db_cursor() as cursor:
            cursor.execute("SELECT * FROM v_info_ticket_mail WHERE ticket_id = ?", (ticket_id,))
            row = cursor.fetchone()
            if not row:
                return {"statusCode": None, "error": "Sin datos para armar el correo"}
            columnas = [col[0] for col in cursor.description]
            datos = {col: limpiar_para_json(val) for col, val in zip(columnas, row)}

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
                },
            )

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

            usuario_solicitud = data[14]
            tipo_usuario = data[15]
            usuario_asignado = data[17]

            if not _puede_ver(permisos, user_id, usuario_solicitud):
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

        return {
            'Mensaje': 'Ticket obtenido correctamente',
            'Ticket': ticket,
            'estados': estados,
            'derivaciones': derivaciones,
            'solicitante': solicitante,
            'Asignado': asignado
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
                    'telefono': usuario['telefono']
                }, 200

            solicitante = find_solicitante_by_email(cursor, correo)

            if solicitante:
                return {
                    'tipo': 'SOLICITANTE_EXISTENTE',
                    'solicitanteId': solicitante["solicitanteId"],
                    'nombre': solicitante["nombre"],
                    'telefono': solicitante["telefono"]
                }, 200

        return {'tipo': 'SOLICITANTE_NUEVO'}, 200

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
    tipo = data.get('tipoTicket')
    color = data.get('color')

    if not isinstance(tipo, str) or not tipo.strip() or len(tipo.strip()) > 50:
        return {'Mensaje': 'El nombre del tipo de ticket es obligatorio (máx. 50 caracteres)'}, 406

    if not isinstance(color, str) or not is_color(color):
        return {'Mensaje': 'Color ingresado no valido'}, 406

    tipo = tipo.strip()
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
    tipo = data.get('tipoTicket')
    color = data.get('color')

    if not isinstance(tipo, str) or not tipo.strip() or len(tipo.strip()) > 50:
        return {'Mensaje': 'El nombre del tipo de ticket es obligatorio (máx. 50 caracteres)'}, 406

    if not isinstance(color, str) or not is_color(color):
        return {'Mensaje': 'Color ingresado no valido'}, 406

    tipo = tipo.strip()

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
                """
                SELECT a.adjuntoId, a.nomArchivo, a.nomOriginal, a.tipoArchivo,
                       a.ticketId, t.usuarioSolicitudTicket
                FROM [MesaDeAyuda].[dbo].[adjunto] a
                INNER JOIN [MesaDeAyuda].[dbo].[ticket] t ON t.ticketId = a.ticketId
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

        return {
            'Mensaje': 'Ticket Asignado',
            'TecnicoAnterior': nombre_anterior,
            'TecnicoNuevo': nombre_nuevo
        }, 200

    except Exception as e:
        return _error('Error asignando ticket', e, 500,
                      accion='TICKET_ASIGNAR', user_id=user_id, entidad_id=ticket_id)

def _estados_ticket(cursor, ticket_id, user_id, permisos):
    """Estado actual y próximos estados permitidos (usa el cursor recibido)."""
    cursor.execute(
        f"SELECT estadoTicket, usuarioSolicitudTicket FROM {T_TICKET} WHERE ticketId = ?",
        (ticket_id,),
    )
    row = cursor.fetchone()

    if not row:
        return {'Mensaje': 'Ticket no encontrado'}, 404

    estado_actual_id, usuario_creador_id = row[0], row[1]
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


def estados_ticket_service(ticket_id, user_id, permisos):
    try:
        with db_cursor() as cursor:
            return _estados_ticket(cursor, ticket_id, user_id, permisos)
    except Exception as e:
        return _error('Error obteniendo datos', e, 500)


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


MANEJADORES_ESTADO = {
    5: _manejar_derivado,
    6: _manejar_resuelto,
}

MANEJADORES_TRANSICION = {
    (5, 4): _validar_derivaciones_pendientes,
}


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

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f"SELECT estadoTicket, usuarioSolicitudTicket FROM {T_TICKET} WHERE ticketId = ?",
                (ticket_id,),
            )
            row = cursor.fetchone()

            if not row:
                return {'Mensaje': 'Ticket no encontrado'}, 404

            estado_actual_id, usuario_creador_id = row[0], row[1]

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

        return {
            'Mensaje': 'Ticket actualizado correctamente',
            'EstadoAnteriorId': estado_actual_id,
            'EstadoNuevoId': nuevo_estado_id
        }, 200

    except Exception as e:
        return _error('Error gestionando ticket', e, 500,
                      accion='TICKET_ESTADO', user_id=user_id, entidad_id=ticket_id)

def _tiene_permiso_derivaciones(permisos):
    return 'GESTIONAR_TICKET' in permisos or 'GESTIONAR_TICKET_ADMIN' in permisos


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
    sql = """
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
            LTRIM(RTRIM(CONCAT(
                COALESCE(u.userNom, ''),
                ' ',
                COALESCE(u.userApPat, ''),
                ' ',
                COALESCE(u.userApMat, '')
            ))) AS nombreUsuario,
            h.fechaCambio
        FROM [MesaDeAyuda].[dbo].[historialTicket] h
        LEFT JOIN [MesaDeAyuda].[dbo].[usuario] u
            ON u.userId = h.usuarioCambio
        LEFT JOIN [MesaDeAyuda].[dbo].[derivacionTicket] d
            ON (h.derivacionId = d.derivacionId)
        LEFT JOIN [MesaDeAyuda].[dbo].[empresas] e
            ON (d.empresaId = e.empresaId)
        WHERE h.ticketId = ?
          AND (? = 1 OR h.visibleUsuario = 1)
        ORDER BY h.fechaCambio DESC, h.historialId DESC
    """

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f"SELECT usuarioSolicitudTicket FROM {T_TICKET} WHERE ticketId = ?",
                (ticket_id,),
            )
            ticket = cursor.fetchone()

            if not ticket:
                return {'Mensaje': 'Ticket no encontrado'}, 404

            if not _puede_ver(permisos, user_id, ticket[0]):
                return {'Mensaje': 'Sin permisos'}, 403

            ve_todo = 1 if 'VER_TICKETS_TODOS' in permisos else 0

            cursor.execute(sql, (ticket_id, ve_todo))
            columnas = [columna[0] for columna in cursor.description]
            registros = cursor.fetchall()

        historial = []

        for registro in registros:
            evento = dict(zip(columnas, registro))

            fecha = evento.get("fechaCambio")
            evento["fechaCambio"] = (
                fecha.isoformat(timespec="milliseconds") if fecha else None
            )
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