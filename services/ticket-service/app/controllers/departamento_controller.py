from flask import request, jsonify
from app.services.departamento_service import *

def ver_departamentos_controller():
    r, s = ver_departamentos_service()
    return jsonify(r), s

def crear_departamento_controller():
    user_data = request.user
    user_id = user_data.get("userId")
    data = request.json
    r, s = crear_departamento_service(data, user_id)
    return jsonify(r), s

def editar_departamento_controller(departamento_id):
    user_data = request.user
    user_id = user_data.get("userId")
    data = request.json
    r, s = editar_departamento_service(departamento_id, data, user_id)
    return jsonify(r), s