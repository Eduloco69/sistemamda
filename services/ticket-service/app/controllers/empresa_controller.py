from flask import request, jsonify
from app.services.empresas_service import *

def obtener_empresas():
    r, s = ver_empresas_service()
    return jsonify(r), s

def crear_empresa():
    user_data = request.user
    user_id = user_data.get("userId")
    data = request.json
    r, s = crear_empresas_service(data, user_id)
    return jsonify(r), s

def editar_empresa(empresaId):
    user_data = request.user
    user_id = user_data.get("userId")
    data = request.json
    r, s = editar_empresa_service(data, empresaId, user_id)
    return jsonify(r), s