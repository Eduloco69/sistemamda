from flask import Blueprint
from shared.app.auth.middleware import auth_required
from app.controllers.sucursal_controller import *

sucursal_bp = Blueprint("sucursal",__name__)

@sucursal_bp.route("", methods=['GET'])
@auth_required
def get_sucursales():
    return ver_sucursales_controller()

@sucursal_bp.route("", methods=['POST'])
@auth_required
def post_sucursal():
    return crear_sucursal_controller()

@sucursal_bp.route("/<int:sucursal_id>", methods=['PUT'])
@auth_required
def put_sucursal(sucursal_id):
    return editar_sucursal_controller(sucursal_id)