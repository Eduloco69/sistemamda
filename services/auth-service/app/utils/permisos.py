"""Permisos del usuario: lectura desde BD y rechazo estándar (con registro DENEGADO)."""
from app.utils.audit import registrar_log_aparte
from app.utils.db import db_cursor

T_USUARIO = "[MesaDeAyuda].[dbo].[usuario]"
T_ROL_PERMISO = "[MesaDeAyuda].[dbo].[rolPermiso]"
T_PERMISOS = "[MesaDeAyuda].[dbo].[permisos]"


def permisos_usuario(user_id):
    """Devuelve (activo, set de permisos) o (None, None) si el usuario no existe."""
    with db_cursor() as cursor:
        cursor.execute(
            f"""
            SELECT u.ActiveFlg, p.nomPermiso
            FROM {T_USUARIO} u
            LEFT JOIN {T_ROL_PERMISO} rp ON rp.rolId = u.rolId
            LEFT JOIN {T_PERMISOS} p ON p.permisoId = rp.permisoId
            WHERE u.userId = ?
            """,
            (user_id,),
        )
        filas = cursor.fetchall()

    if not filas:
        return None, None
    return bool(filas[0].ActiveFlg), {f.nomPermiso for f in filas if f.nomPermiso}


def cargar_permisos(user_id):
    """(permisos, None) si el usuario es válido; (None, respuesta_error) si no existe o está inactivo."""
    activo, permisos = permisos_usuario(user_id)
    if not activo:
        return None, ({"Mensaje": "Usuario no vigente"}, 401)
    return permisos, None


def sin_permiso(permiso, permisos, *, modulo, accion, entidad, actor_id,
                entidad_id=None, status=403):
    """None si tiene el permiso; si no, deja el rechazo en logSistema y devuelve (body, status)."""
    if permiso in (permisos or []):
        return None
    registrar_log_aparte(
        modulo, accion, usuario_id=actor_id, entidad=entidad, entidad_id=entidad_id,
        resultado="DENEGADO", mensaje_error=f"Sin permiso {permiso}",
    )
    return {'Mensaje': 'Usuario sin privilegios'}, status


def resolver_modo(cfg, permisos, modo_default):
    """Primer modo de cfg["modos"] cuyo permiso tenga el usuario.
    Sin modos configurados -> modo_default; sin coincidencia -> None si cfg["modo_requerido"]."""
    modos = cfg.get("modos")
    if not modos:
        return modo_default
    for modo, permiso in modos:
        if permiso in permisos:
            return modo
    return None if cfg.get("modo_requerido") else modo_default
