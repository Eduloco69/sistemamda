"""Filtros SQL de listados/exportación de tickets y fragmentos SQL reutilizables."""
from datetime import timedelta

from app.utils.constantes import (
    ESTADO_ANULADO,
    ESTADO_CERRADO,
    ESTADO_RESUELTO,
    PERMISO_VER_TODOS,
    T_HISTORIAL,
)
from app.utils.validaciones import entero_opcional, fecha_opcional

# parámetro -> (nombre para el mensaje de error, condición SQL)
FILTROS_ENTEROS = {
    'estadoId':       ('El estado',            't.estadoTicket = ?'),
    'prioridadId':    ('La prioridad',         't.prioridadTicket = ?'),
    'asignadoId':     ('El usuario asignado',  't.usuarioTicketAsignado = ?'),
    'categoriaId':    ('La categoría',         'sc.categoriaId = ?'),
    'subcategoriaId': ('La subcategoría',      't.subcategoriaTicket = ?'),
}

# Fecha en que el ticket pasó a Resuelto (alias r.fechaResuelto)
SQL_FECHA_RESUELTO = f"""
    OUTER APPLY (
        SELECT MAX(h.fechaCambio) AS fechaResuelto
        FROM {T_HISTORIAL} h
        WHERE h.ticketId = t.ticketId
          AND h.tipoAccion = 'ESTADO'
          AND h.valorNuevo = 'Resuelto'
    ) r
"""
# Resuelto hace más de N horas (el parámetro es -N)
SQL_VENCIDO = (
    "COALESCE(r.fechaResuelto, t.fechaActualizacionTicket, t.fechaCreacionTicket) "
    "< DATEADD(HOUR, ?, GETDATE())"
)


def construir_filtros_tickets(filtros, user_id, permisos):
    """Devuelve (where, params, ve_todo, error)."""
    condiciones, params = [], []
    ve_todo = 1 if PERMISO_VER_TODOS in permisos else 0

    if not ve_todo:
        condiciones.append('t.usuarioSolicitudTicket = ?')
        params.append(user_id)

    for clave, (nombre, condicion) in FILTROS_ENTEROS.items():
        valor, error = entero_opcional(filtros.get(clave), nombre)
        if error:
            return None, None, None, error
        if valor:
            condiciones.append(condicion)
            params.append(valor)

    desde, error = fecha_opcional(filtros.get('fechaDesde'), 'La fecha desde')
    if error:
        return None, None, None, error
    hasta, error = fecha_opcional(filtros.get('fechaHasta'), 'La fecha hasta')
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


def construir_filtros_lista(args, user_id, permisos):
    """WHERE y parámetros del listado paginado (v_lista_tickets). Devuelve (where, params).
    Sin filtro de estado:
      - quien ve todos los tickets (VER_TICKETS_TODOS) no ve anulados, resueltos ni cerrados;
      - el usuario común (solo ve los suyos) ve todos sus tickets menos los anulados."""
    where, params = [], []
    ve_todos = PERMISO_VER_TODOS in permisos

    estado = args.get("estado")
    if estado:
        where.append("estadoTicketId = ?")
        params.append(estado)
    elif ve_todos:
        where.append(f"estadoTicketId NOT IN ({ESTADO_ANULADO}, {ESTADO_RESUELTO}, {ESTADO_CERRADO})")
    else:
        where.append(f"estadoTicketId <> {ESTADO_ANULADO}")

    asignado = args.get("asignado")
    if asignado:
        where.append("usuarioAsignado LIKE CONCAT(?, '%')")
        params.append(asignado)

    for clave, columna in (("prioridad", "prioridadTicket"),
                           ("categoria", "categoriaId"),
                           ("subcategoria", "subCatId")):
        valor = args.get(clave)
        if valor:
            where.append(f"{columna} = ?")
            params.append(valor)

    nro_ticket = args.get("nroTicket")
    if nro_ticket:
        where.append("NroTicket LIKE ?")
        params.append(f"%{nro_ticket}%")

    fecha_desde = args.get("fechaDesde")
    if fecha_desde:
        where.append("fechaCreacionTicket >= ?")
        params.append(fecha_desde)

    fecha_hasta = args.get("fechaHasta")
    if fecha_hasta:
        if len(fecha_hasta) == 10:
            where.append("fechaCreacionTicket < DATEADD(DAY, 1, CAST(? AS date))")
        else:
            where.append("fechaCreacionTicket <= ?")
        params.append(fecha_hasta)

    if not ve_todos:
        where.append("usuarioSolicitudTicket = ?")
        params.append(user_id)

    return "WHERE " + " AND ".join(where), params
