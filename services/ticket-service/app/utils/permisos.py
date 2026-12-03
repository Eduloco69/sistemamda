"""Reglas de permisos sobre tickets (a partir de la lista de permisos del usuario)."""
from app.utils.constantes import (
    ESTADO_CERRADO,
    ESTADO_REABIERTO,
    ORIGEN_CHATBOT,
    PERMISO_CHATBOT,
    PERMISO_VER_TODOS,
    PERMISOS_DERIVACIONES,
    PERMISOS_STAFF,
)


def resolve_creation_mode(permisos, origen=None):
    """Modo de creación de tickets: ADMIN, TECNICO o USUARIO.
    Desde el chatbot (origen CHATBOT) el ticket siempre es para uno mismo (USUARIO),
    sin importar el rol, y solo exige VER_CHATBOT."""
    if origen == ORIGEN_CHATBOT:
        if PERMISO_CHATBOT in permisos:
            return "USUARIO"
        raise Exception("Sin permisos")
    if "CREAR_TICKETS_ADMIN" in permisos:
        return "ADMIN"
    if "CREAR_TICKET_TEC" in permisos:
        return "TECNICO"
    if "CREAR_TICKETS" in permisos:
        return "USUARIO"
    raise Exception("Sin permisos")


def es_staff(permisos):
    return any(p in permisos for p in PERMISOS_STAFF)


def puede_ver(permisos, user_id, usuario_solicitud, tipo_usuario='Interno'):
    """
    Ve todos los tickets, o solo los que él mismo solicitó.
    `tipo_usuario` solo importa con datos de v_detalle_tickets, donde usuarioSolicitudTicket
    puede ser el id de un solicitante externo; en la tabla ticket siempre es un usuario interno.
    """
    return PERMISO_VER_TODOS in permisos or (
        usuario_solicitud == user_id and tipo_usuario == 'Interno'
    )


def puede_cambiar_a(estado_id, staff, creador):
    """Quién puede llevar un ticket al estado indicado."""
    if estado_id == ESTADO_REABIERTO:
        return creador or staff
    if estado_id == ESTADO_CERRADO:
        return creador
    return staff


def tiene_permiso_derivaciones(permisos):
    return any(p in permisos for p in PERMISOS_DERIVACIONES)
