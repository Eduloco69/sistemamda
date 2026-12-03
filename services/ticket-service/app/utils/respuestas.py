"""Respuestas de error estándar de los servicios (con su registro en logs)."""
import logging

from app.utils.audit import registrar_log_aparte

logger = logging.getLogger(__name__)


def error_respuesta(mensaje, exc, status=400, *, modulo='TICKET', accion=None,
                    user_id=None, entidad='ticket', entidad_id=None):
    """Registra el error en el log de archivo y devuelve {'Mensaje', 'Error'}, status.
    Si se indica `accion`, además queda en logSistema (transacción propia)."""
    logger.error("%s: %s", mensaje, exc, exc_info=exc)
    if accion:
        registrar_log_aparte(
            modulo, accion, usuario_id=user_id, entidad=entidad, entidad_id=entidad_id,
            resultado='ERROR', mensaje_error=str(exc),
        )
    return {'Mensaje': mensaje, 'Error': str(exc)}, status


def error_catalogo(mensaje, exc, status=400, *, accion=None, user_id=None,
                   entidad=None, entidad_id=None):
    """error_respuesta para los mantenedores (módulo CATALOGO)."""
    return error_respuesta(
        mensaje, exc, status, modulo='CATALOGO', accion=accion,
        user_id=user_id, entidad=entidad, entidad_id=entidad_id,
    )


def registrar_denegado(accion, user_id, entidad_id, motivo, *, modulo='TICKET', entidad='ticket'):
    """Deja en logSistema un rechazo por permisos (resultado DENEGADO)."""
    registrar_log_aparte(
        modulo, accion, usuario_id=user_id, entidad=entidad, entidad_id=entidad_id,
        resultado='DENEGADO', mensaje_error=motivo,
    )
