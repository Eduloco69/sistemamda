import os
from flask import Blueprint
from app.services.proxy_service import proxy_request

auth_bp = Blueprint("auth", __name__)

AUTH_SERVICE = os.getenv("AUTH_SERVICE")

@auth_bp.route("/login", methods=["POST"])
def login():
    return proxy_request(f"{AUTH_SERVICE}/auth/login")

@auth_bp.route("/register", methods=["POST"])
def register():
    return proxy_request(f"{AUTH_SERVICE}/auth/register")

@auth_bp.route("/perfil", methods=["GET"])
def perfil():
    return proxy_request(f"{AUTH_SERVICE}/auth/perfil")

@auth_bp.route("/logout", methods=["POST"])
def logout():
    return proxy_request(f"{AUTH_SERVICE}/auth/logout")

@auth_bp.route("/verify", methods=['GET'])
def verify():
    return proxy_request(f"{AUTH_SERVICE}/auth/verify")

@auth_bp.route("/acceso/<pagina>", methods=['GET'])
def acceso_pagina(pagina):
    return proxy_request(f"{AUTH_SERVICE}/auth/acceso/{pagina}")

@auth_bp.route("/menu", methods=['GET'])
def menu():
    return proxy_request(f"{AUTH_SERVICE}/auth/menu")

@auth_bp.route("/token", methods=['GET'])
def validar_token():
    return proxy_request(f"{AUTH_SERVICE}/auth/token")

@auth_bp.route("/cambiar_contraseña", methods=['POST'])
def cambiar_contraseña():
    return proxy_request(f"{AUTH_SERVICE}/auth/cambiar_contraseña")

@auth_bp.route("/recuperar_contraseña", methods=['POST'])
def recuperar_contraseña():
    return proxy_request(f"{AUTH_SERVICE}/auth/recuperar_contraseña")

@auth_bp.route("/usuario", methods=['GET'])
def buscar_usuario():
    return proxy_request(f"{AUTH_SERVICE}/auth/usuario")

@auth_bp.route("/usuario/<int:user_id>", methods=['PUT'])
def modificar_usuario(user_id):
    return proxy_request(f"{AUTH_SERVICE}/auth/usuario/{user_id}")

@auth_bp.route("/roles", methods=['GET'])
def obtener_roles():
    return proxy_request(f"{AUTH_SERVICE}/auth/roles")

@auth_bp.route("/exportar/usuarios", methods=['GET'])
def exportar_usuarios():
    return proxy_request(f"{AUTH_SERVICE}/auth/exportar/usuarios")

@auth_bp.route("/exportar/logs", methods=['GET'])
def exportar_logs():
    return proxy_request(f"{AUTH_SERVICE}/auth/exportar/logs")

@auth_bp.route("/exportar/logins", methods=['GET'])
def exportar_logins():
    return proxy_request(f"{AUTH_SERVICE}/auth/exportar/logins")
