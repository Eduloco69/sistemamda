"""Tokens de cambio/recuperación de contraseña (tabla TokenChangePass). En BD solo se guarda el hash."""
import hashlib
import secrets

from app.utils.errores import ServiceError

T_TOKEN = "[MesaDeAyuda].[dbo].[TokenChangePass]"
MINUTOS_VIGENCIA = 30


def gen_token():
    """Devuelve (token, hash_del_token)."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def crear_token_reset(cursor, user_id) -> str:
    """Invalida los tokens vigentes del usuario y crea uno nuevo. Devuelve el token en claro."""
    cursor.execute(
        f"""
        UPDATE {T_TOKEN}
        SET fechaExpiracion = GETDATE()
        WHERE usuarioId = ? AND usado = 0 AND fechaExpiracion > GETDATE()
        """,
        (user_id,),
    )
    token, token_hash = gen_token()
    cursor.execute(
        f"""
        INSERT INTO {T_TOKEN} (usuarioId, tokenHash, fechaCreacion, fechaExpiracion)
        VALUES (?, ?, GETDATE(), DATEADD(MI, {MINUTOS_VIGENCIA}, GETDATE()))
        """,
        (user_id, token_hash),
    )
    if cursor.rowcount != 1:
        raise ServiceError({"Mensaje": "No se logró crear token"}, 400)
    return token


def buscar_token(cursor, token_hash):
    """Fila (usuarioId, usado, fechaUso, expirado) o None."""
    cursor.execute(
        f"""
        SELECT usuarioId, usado, fechaUso,
               CASE WHEN fechaExpiracion <= GETDATE() THEN 1 ELSE 0 END AS expirado
        FROM {T_TOKEN}
        WHERE tokenHash = ?
        """,
        (token_hash,),
    )
    return cursor.fetchone()


def error_token(row):
    """(body, status) si el token no sirve; None si es válido."""
    if row is None:
        return {"Mensaje": "Token no valido"}, 404
    if row.expirado:
        return {"Mensaje": "Token expirado"}, 406
    if row.usado or row.fechaUso is not None:
        return {"Mensaje": "Token usado"}, 406
    return None
