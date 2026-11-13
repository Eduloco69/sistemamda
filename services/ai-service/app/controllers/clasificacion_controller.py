from flask import jsonify, request

from app.services.clasificacion_service import clasificar_service, estado_service


def clasificar_controller():
    data = request.get_json(silent=True)

    if data is None:
        return jsonify({"Mensaje": "El cuerpo debe ser JSON"}), 400

    body, status = clasificar_service(data)
    return jsonify(body), status


def estado_controller():
    body, status = estado_service()
    return jsonify(body), status
