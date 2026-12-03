"""Consultas SQL auxiliares de tickets (reciben el cursor de la transacción en curso)."""
from app.utils.constantes import (
    PERMISO_ELEGIR_ADMINFLG,
    T_CATEGORIA,
    T_COMUNAS,
    T_EMPRESAS,
    T_ENCUESTA,
    T_PRIORIDAD,
    T_SOLICITANTE,
    T_SUBCATEGORIA,
    T_SUCURSAL,
    T_TICKET,
    T_TIPO_TICKET,
    T_USUARIO,
)
from app.utils.db import fila_a_dict
from app.utils.fecha_hora import formatear_fechas


# --- Lecturas -------------------------------------------------------------------

def nombre_usuario(cursor, uid, solo_activo=False):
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


def nombre_empresa(cursor, empresa_id, solo_activa=False):
    sql = f"SELECT nomEmpresa FROM {T_EMPRESAS} WHERE empresaId = ?"
    if solo_activa:
        sql += " AND activo = 1"
    cursor.execute(sql, (empresa_id,))
    row = cursor.fetchone()
    return row[0] if row else None


def nombre_catalogo(cursor, tabla, col_id, col_nombre, valor):
    """Nombre legible de un registro de catálogo (para el historial)."""
    if valor is None:
        return 'Sin asignar'
    cursor.execute(f"SELECT {col_nombre} FROM {tabla} WHERE {col_id} = ?", (valor,))
    fila = cursor.fetchone()
    return str(fila[0]) if fila and fila[0] is not None else str(valor)


def texto_ubicacion(cursor, sucursal_id, direccion, comuna_id):
    """Texto de la ubicación del ticket (para el historial)."""
    if sucursal_id is not None:
        return 'Sucursal: ' + nombre_catalogo(
            cursor, T_SUCURSAL, 'sucursalId', 'sucursal', sucursal_id
        )
    if direccion or comuna_id is not None:
        comuna = (
            nombre_catalogo(cursor, T_COMUNAS, 'comunaId', 'comuna', comuna_id)
            if comuna_id is not None else None
        )
        return 'Dirección: ' + ', '.join(p for p in (direccion, comuna) if p)
    return 'Sin ubicación'


def estado_y_creador(cursor, ticket_id):
    """(estadoTicket, usuarioSolicitudTicket) o None si el ticket no existe."""
    cursor.execute(
        f"SELECT estadoTicket, usuarioSolicitudTicket FROM {T_TICKET} WHERE ticketId = ?",
        (ticket_id,),
    )
    row = cursor.fetchone()
    return (row[0], row[1]) if row else None


def buscar_en_v_solicitantes(cursor, uid, tipo):
    """Datos de contacto del solicitante (tipo 'Interno' o 'Externo') o None."""
    cursor.execute(
        """
        SELECT *
        FROM v_solicitantes
        WHERE userId = ?
          AND TipoUsuario = ?
        """,
        (uid, tipo),
    )
    datos = fila_a_dict(cursor, cursor.fetchone())
    return formatear_fechas(datos) if datos else None


def datos_edicion_ticket(cursor, ticket_id):
    """Valores actuales de los campos editables del ticket (o None)."""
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
    return fila_a_dict(cursor, cursor.fetchone())


def validar_catalogos_modificacion(cursor, cambios, permisos):
    """Valida solo los valores que cambian. Devuelve (body, status) si hay error, o None."""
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


# --- Escrituras -----------------------------------------------------------------

def tocar_ticket(cursor, ticket_id):
    """Actualiza la fecha de última modificación del ticket."""
    cursor.execute(
        f"UPDATE {T_TICKET} SET fechaActualizacionTicket = GETDATE() WHERE ticketId = ?",
        (ticket_id,),
    )


def insertar_encuesta(cursor, ticket_id, calificacion, mensaje):
    cursor.execute(
        f"""INSERT INTO {T_ENCUESTA} (ticketId, calificacion, mensaje, fechaEncuesta)
            OUTPUT INSERTED.encuestaId
            VALUES (?, ?, ?, GETDATE())""",
        (ticket_id, calificacion, mensaje),
    )
    return cursor.fetchone()[0]
