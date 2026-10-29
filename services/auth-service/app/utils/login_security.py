from app.utils.audit import get_request_context

T_USUARIO = "[MesaDeAyuda].[dbo].[usuario]"
T_INTENTO = "[MesaDeAyuda].[dbo].[intentoLogin]"

MAX_LOGIN_ATTEMPTS = 5
LOCK_MINUTES = 15


def registrar_intento_login(cursor, usuario_id, identificador, exitoso, motivo_fallo=None) -> None:
    ctx = get_request_context()
    cursor.execute(
        f"""
        INSERT INTO {T_INTENTO}
            (usuarioId, identificador, exitoso, motivoFallo, ip, userAgent)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            usuario_id,
            (identificador or "")[:100],
            1 if exitoso else 0,
            None if exitoso else motivo_fallo,
            ctx.get("ip"),
            ctx.get("userAgent"),
        ),
    )


def registrar_fallo_login(cursor, user_id) -> bool:
    cursor.execute(
        f"""
        UPDATE {T_USUARIO}
        SET intentosFallidos = intentosFallidos + 1,
            bloqueadoHasta = CASE
                WHEN intentosFallidos + 1 >= ? THEN DATEADD(MINUTE, ?, GETDATE())
                ELSE bloqueadoHasta
            END
        OUTPUT INSERTED.intentosFallidos
        WHERE userId = ?
        """,
        (MAX_LOGIN_ATTEMPTS, LOCK_MINUTES, user_id),
    )
    row = cursor.fetchone()
    return bool(row and row[0] >= MAX_LOGIN_ATTEMPTS)


def limpiar_bloqueo(cursor, user_id) -> None:
    cursor.execute(
        f"""
        UPDATE {T_USUARIO}
        SET intentosFallidos = 0, bloqueadoHasta = NULL
        WHERE userId = ? AND (intentosFallidos <> 0 OR bloqueadoHasta IS NOT NULL)
        """,
        (user_id,),
    )