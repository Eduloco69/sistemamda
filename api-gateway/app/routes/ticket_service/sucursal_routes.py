import os 
from flask import Blueprint
from app.services.proxy_service import proxy_request

sucursal_bp = Blueprint("sucursal_bp", __name__)

TICKET_SERVICE = os.getenv("TICKET_SERVICE")

@sucursal_bp.route("", methods=['GET'])
def ver_sucursal():
    return proxy_request(f"{TICKET_SERVICE}/sucursal")

@sucursal_bp.route("", methods=['POST'])
def crear_sucursal():
    return proxy_request(f"{TICKET_SERVICE}/sucursal")

@sucursal_bp.route("/<int:id_sucursal>", methods=['PUT'])
def editar_sucursal(id_sucursal):
    return proxy_request(f"{TICKET_SERVICE}/sucursal/{id_sucursal}")