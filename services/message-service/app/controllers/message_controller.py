from flask import request, jsonify

from app.services.message_service import obtener_mensajes_service, crear_mensaje_service


def get_messages(ticket_id):
    r, s = obtener_mensajes_service(ticket_id, request.user)
    return jsonify(r), s


def create_message():
    data = request.form
    files = request.files.getlist('files')
    r, s = crear_mensaje_service(request.user, data, files)
    return jsonify(r), s
