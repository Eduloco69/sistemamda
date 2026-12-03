"""Acceso a los mensajes de un ticket. Misma regla que ticket-service (utils/permisos.puede_ver):
ve el ticket quien tiene VER_TICKETS_TODOS o quien lo solicitó."""
PERMISO_VER_TODOS = 'VER_TICKETS_TODOS'


def acceso_ticket(cursor, ticket_id, user):
    """Devuelve (existe, puede_ver) para el usuario de request.user."""
    cursor.execute(
        "SELECT usuarioSolicitudTicket FROM ticket WHERE ticketId = ?",
        (ticket_id,),
    )
    fila = cursor.fetchone()
    if not fila:
        return False, False
    permisos = user.get('permisos') or []
    return True, PERMISO_VER_TODOS in permisos or fila[0] == user.get('userId')
