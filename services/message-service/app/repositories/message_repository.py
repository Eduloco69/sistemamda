def get_ticket_messages_query(cursor, ticket_id):

    cursor.execute(
        """
        SELECT
            m.mensajeId,
            m.ticketId,
            m.mensaje,
            m.fechaMensaje,
            u.userId,
            CONCAT(u.userNom, ' ', u.userApPat) AS nombreCompleto
        FROM mensajesTicket m
        INNER JOIN usuario u
            ON m.userMensaje = u.userId
        WHERE m.ticketId = ?
        ORDER BY m.fechaMensaje ASC
        """,
        (ticket_id,)
    )

    columns = [col[0] for col in cursor.description]
    messages = [dict(zip(columns, row)) for row in cursor.fetchall()]

    if not messages:
        return messages

    cursor.execute(
        """
        SELECT
            a.adjuntoId,
            a.mensajeId,
            a.nomOriginal,
            a.tipoArchivo
        FROM [MesaDeAyuda].[dbo].[adjunto] a
        INNER JOIN mensajesTicket m
            ON a.mensajeId = m.mensajeId
        WHERE m.ticketId = ?
        """,
        (ticket_id,)
    )

    columns = [col[0] for col in cursor.description]
    adjuntos = [dict(zip(columns, row)) for row in cursor.fetchall()]

    adjuntos_por_mensaje = {}
    for a in adjuntos:
        adjuntos_por_mensaje.setdefault(a["mensajeId"], []).append({
            "archivoId": a["adjuntoId"],
            "nomArchivo": a["nomOriginal"],
            "extension": a["tipoArchivo"],
        })

    for msg in messages:
        msg["archivos"] = adjuntos_por_mensaje.get(msg["mensajeId"], [])

    return messages


def insert_message_query(
    cursor,
    ticket_id,
    mensaje,
    user_id
):

    cursor.execute(
        """
        INSERT INTO mensajesTicket
        (
            ticketId,
            mensaje,
            fechaMensaje,
            userMensaje
        )

        OUTPUT INSERTED.mensajeId

        VALUES
        (
            ?,
            ?,
            GETDATE(),
            ?
        )
        """,
        ticket_id,
        mensaje,
        user_id
    )

    row = cursor.fetchone()

    return row[0]


def get_message_by_id_query(cursor,mensaje_id):

    cursor.execute(
        """
        SELECT
            m.mensajeId,
            m.ticketId,
            m.mensaje,
            m.fechaMensaje,

            u.userId,

            CONCAT(
                u.userNom,
                ' ',
                u.userApPat
            ) as nombreCompleto

        FROM mensajesTicket m

        INNER JOIN usuario u
            ON m.userMensaje = u.userId

        WHERE m.mensajeId = ?
        """,
        mensaje_id
    )

    return cursor.fetchone()