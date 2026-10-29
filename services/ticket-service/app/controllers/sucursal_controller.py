from flask import request, jsonify
from app.services.sucursal_service import *

def ver_sucursales_controller():
    r, s = ver_sucursal_service()
    return jsonify(r), s

def crear_sucursal_controller():
    user_data = request.user
    user_id = user_data.get("userId")
    data = request.json
    r, s = crear_sucursal_service(data, user_id=user_id)

    return jsonify(r), s

def editar_sucursal_controller(sucursal_id):
    user_data = request.user
    user_id = user_data.get("userId")
    data = request.json
    r, s = editar_sucursal_service(data, sucursal_id, user_id)

    return jsonify(r), s