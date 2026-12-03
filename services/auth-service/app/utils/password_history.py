"""Historial de contraseñas: impide reutilizar las últimas N."""
from app.utils.password import verify_password

T_USUARIO = "[MesaDeAyuda].[dbo].[usuario]"
T_HIST_PASS = "[MesaDeAyuda].[dbo].[historialPassword]"

PASSWORD_HISTORY_LIMIT = 3


def password_en_historial(cursor, user_id, password: str) -> bool:

    cursor.execute(
        f"""
        SELECT TOP {int(PASSWORD_HISTORY_LIMIT)} passwordHash
        FROM {T_HIST_PASS}
        WHERE usuarioId = ?
        ORDER BY historialPassId DESC
        """,
        (user_id,),
    )
    hashes = [row[0] for row in cursor.fetchall()]

    cursor.execute(f"SELECT [password] FROM {T_USUARIO} WHERE userId = ?", (user_id,))
    actual = cursor.fetchone()
    if actual and actual[0]:
        hashes.append(actual[0])

    return any(verify_password(password, h) for h in hashes)


def guardar_password_historial(cursor, user_id, password_hash: str, motivo: str, usuario_cambio=None) -> None:
    cursor.execute(
        f"""
        INSERT INTO {T_HIST_PASS} (usuarioId, passwordHash, motivo, usuarioCambio)
        VALUES (?, ?, ?, ?)
        """,
        (user_id, password_hash, motivo, usuario_cambio),
    )
