from flask import Blueprint, request
from app.controllers.auth_controller import *
from app.utils.auth import auth_required

auth_bp = Blueprint("auth", __name__)

@auth_bp.route("/")
def ping():
    return "Conexión Ok"

@auth_bp.route("/register", methods=["POST"])
def register_route():
    return register()

@auth_bp.route("/login", methods=["POST"])
def login_route():
    return login()

@auth_bp.route("/perfil", methods=["GET"])
@auth_required
def perfil():
    return get_perfil()

@auth_bp.route("/logout", methods=["POST"])
def logout_route():
    return logout()

@auth_bp.route("/verify", methods=['GET'])
@auth_required
def verify():
    return verify_controller()

@auth_bp.route("/acceso/<pagina>", methods=['GET'])
@auth_required
def acceso_pagina(pagina):
    return acceso_pagina_controller(pagina)

@auth_bp.route("/menu", methods=['GET'])
@auth_required
def menu():
    return menu_controller()

@auth_bp.route("/token", methods=['GET'])
def validar_token():
    return validar_token_controller()

@auth_bp.route("/cambiar_contraseña", methods=['POST'])
def cambiar_contraseña():
    return cambiar_contraseña_controller()

@auth_bp.route("/recuperar_contraseña", methods=['POST'])
def recuperar_contraseña():
    return recuperar_contraseña_controller()

@auth_bp.route("/usuario", methods=['GET'])
@auth_required
def buscar_usuario():
    return buscar_usuario_controller()

@auth_bp.route("/usuario/<int:user_id>", methods=['PUT'])
@auth_required
def modificar_usuario(user_id):
    return modificar_usuario_controller(user_id)

@auth_bp.route("/roles", methods=['GET'])
@auth_required
def obtener_roles():
    return obtener_roles_controller()

@auth_bp.route("/exportar/usuarios", methods=['GET'])
@auth_required
def exportar_usuarios():
    return exportar_usuarios_controller()

@auth_bp.route("/exportar/logs", methods=['GET'])
@auth_required
def exportar_logs():
    return exportar_logs_controller()

@auth_bp.route("/exportar/logins", methods=['GET'])
@auth_required
def exportar_logins():
    return exportar_logins_controller()