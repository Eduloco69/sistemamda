"""Log de sistema (tabla logSistema): auditoría interna, no visible para el usuario final."""
import json
import logging

from flask import has_request_context, request

from app.database.connection import get_connection

logger = logging.getLogger(__name__)

T_LOG = "[MesaDeAyuda].[dbo].[logSistema]"

_CAMPOS_SENSIBLES = {
    "password", "passwordhash", "contraseña",
    "token", "tokenhash", "tokenchangepass",
}

def get_request_context() -> dict:
    if not has_request_context():
        return {}
    forwarded = request.headers.get("X-Forwarded-For", "")
    ip = forwarded.split(",")[0].strip() if forwarded else (request.remote_addr or "")
    return {
        "ip": ip[:45] or None,
        "userAgent": (request.headers.get("User-Agent") or "")[:255] or None,
        "metodoHttp": (request.method or "")[:10] or None,
        "endpoint": (request.path or "")[:255] or None,
    }


def _sanitizar(valor):
    if isinstance(valor, dict):
        return {
            k: ("***" if str(k).lower() in _CAMPOS_SENSIBLES else _sanitizar(v))
            for k, v in valor.items()
        }
    if isinstance(valor, (list, tuple)):
        return [_sanitizar(v) for v in valor]
    return valor


def _a_json(valor):
    if valor is None:
        return None
    return json.dumps(_sanitizar(valor), ensure_ascii=False, default=str)


def registrar_log(
    cursor,
    modulo: str,
    accion: str,
    usuario_id=None,
    entidad=None,
    entidad_id=None,
    resultado: str = "OK",
    datos_anteriores=None, 
    datos_nuevos=None,
    mensaje_error=None,
) -> None:
    ctx = get_request_context()
    cursor.execute(
        f"""
        INSERT INTO {T_LOG}
            (usuarioId, modulo, accion, entidad, entidadId, resultado,
             datosAnteriores, datosNuevos, mensajeError,
             metodoHttp, endpoint, ip, userAgent)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            usuario_id, modulo, accion, entidad, entidad_id, resultado,
            _a_json(datos_anteriores), _a_json(datos_nuevos),
            mensaje_error[:500] if mensaje_error else None,
            ctx.get("metodoHttp"), ctx.get("endpoint"), ctx.get("ip"), ctx.get("userAgent"),
        ),
    )


def registrar_log_aparte(*args, **kwargs) -> None:
    try:
        conn = get_connection()
        try:
            cursor = conn.cursor()
            registrar_log(cursor, *args, **kwargs)
            conn.commit()
        finally:
            conn.close()
    except Exception:
        logger.exception("No se pudo registrar el log de sistema")
