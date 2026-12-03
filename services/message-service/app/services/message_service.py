from app import socketio
from app.database.connection import get_connection
from app.repositories.message_repository import get_ticket_messages_query, insert_message_query, get_message_by_id_query
from app.utils.archivos import guardar_adjunto
from app.utils.audit import registrar_log, registrar_log_aparte
from app.utils.permisos import acceso_ticket

def obtener_mensajes_service(ticket_id, user):
    user_id = user.get("userId")

    conn = get_connection()
    cursor = conn.cursor()

    try:
        existe, puede = acceso_ticket(cursor, ticket_id, user)

        if not existe:
            return {"Mensaje": "Ticket no encontrado"}, 404

        if not puede:
            registrar_log_aparte(
                'MENSAJE', 'MENSAJE_VER', usuario_id=user_id, entidad='ticket',
                entidad_id=ticket_id, resultado='DENEGADO', mensaje_error='Sin acceso al ticket',
            )
            return {"Mensaje": "Sin permisos"}, 403

        messages = get_ticket_messages_query(cursor, ticket_id)

        result = []

        for row in messages:
            result.append({
                "mensajeId": row["mensajeId"],
                "ticketId": row["ticketId"],
                "mensaje": row["mensaje"],
                "fechaMensaje": str(row["fechaMensaje"]),
                "usuario": {
                    "userId": row["userId"],
                    "nombre": row["nombreCompleto"],
                },
                "mine": row["userId"] == user_id,
                "archivos": row["archivos"],
            })

        return {
            "Mensaje": "Mensajes obtenidos correctamente",
            "mensajes": result,
        }, 200

    finally:
        cursor.close()
        conn.close()

def crear_mensaje_service(user, data, files):
    user_id = user["userId"]
    conn = get_connection()
    cursor = conn.cursor()
    try:
        ticket_id = data.get("ticketId")
        mensaje = data.get("mensaje")
        if not ticket_id:
            return {
                "Mensaje": "ticketId es obligatorio"
            }, 400

        if not mensaje and len(files) == 0:

            return {
                "Mensaje": "Debe enviar mensaje o adjuntos"
            }, 400

        existe, puede = acceso_ticket(cursor, ticket_id, user)

        if not existe:
            return {
                "Mensaje": "Ticket no existe"
            }, 404

        if not puede:
            registrar_log_aparte(
                'MENSAJE', 'MENSAJE_CREAR', usuario_id=user_id, entidad='ticket',
                entidad_id=ticket_id, resultado='DENEGADO', mensaje_error='Sin acceso al ticket',
            )
            return {"Mensaje": "Sin permisos"}, 403

        mensaje_id = insert_message_query(cursor,ticket_id,mensaje,user_id)

        attachments = []
        attachments_response = []


        if files:   

            attachments = guardar_adjunto(cursor,ticket_id,mensaje_id,user_id,files)

        registrar_log(
            cursor, 'MENSAJE', 'MENSAJE_CREAR',
            usuario_id=user_id, entidad='mensajesTicket', entidad_id=mensaje_id,
            datos_nuevos={
                'ticketId': ticket_id,
                'adjuntos': [a.get('nombre') for a in attachments],
            },
        )

        conn.commit()

        message = get_message_by_id_query(
            cursor,
            mensaje_id
        )

        for a in attachments:
            attachments_response.append(
                {
                    'archivoId':a['adjuntoId'],
                    'nomArchivo':a['nombre'],
                    'extension':a['extension']
                    }
            )

        response = {
            "mensajeId": message.mensajeId,
            "ticketId": message.ticketId,
            "mensaje": message.mensaje,
            "fechaMensaje": str(message.fechaMensaje),
            "usuario": {
                "userId": message.userId,
                "nombre": message.nombreCompleto
            },
            "archivos":attachments_response
        }

        socketio.emit(
            "new_message",
            response,
            room=f"ticket_{ticket_id}"
        )

        return {
            "Mensaje": "Mensaje creado correctamente",
            "data": response
        }, 200

    except Exception as e:
        conn.rollback()

        registrar_log_aparte(
            'MENSAJE', 'MENSAJE_CREAR', usuario_id=user_id,
            entidad='mensajesTicket', resultado='ERROR', mensaje_error=str(e),
        )

        return {
            "Mensaje": "Error creando mensaje",
            "Error": str(e)
        }, 400

    finally:    
        cursor.close()
        conn.close()