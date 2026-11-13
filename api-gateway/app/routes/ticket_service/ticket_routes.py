import os
from flask import Blueprint
from app.services.proxy_service import proxy_request

ticket_bp = Blueprint("ticket", __name__)

TICKET_SERVICE = os.getenv("TICKET_SERVICE")

@ticket_bp.route("", methods=["POST"])
def crear():
    return proxy_request(f"{TICKET_SERVICE}/ticket")

@ticket_bp.route("", methods=["GET"], strict_slashes=False)
def obtener():
    return proxy_request(f"{TICKET_SERVICE}/ticket")

@ticket_bp.route("/detalle/<int:ticket_id>", methods=["GET"])
def detalle(ticket_id):
    return proxy_request(f"{TICKET_SERVICE}/ticket/detalle/{ticket_id}")

@ticket_bp.route("/dashboard", methods=['GET'])
def dashboard():
    return proxy_request(f"{TICKET_SERVICE}/ticket/dashboard")

@ticket_bp.route("/tecnico", methods=['GET'])
def tecnicos():
    return proxy_request(f"{TICKET_SERVICE}/ticket/tecnico")

@ticket_bp.route("/tipoticket", methods=['GET'])
def tipo_tickets():
    return proxy_request(f"{TICKET_SERVICE}/ticket/tipoticket")

@ticket_bp.route("/tipoticket", methods=['POST'])
def crear_tipo_ticket():
    return proxy_request(f"{TICKET_SERVICE}/ticket/tipoticket")

@ticket_bp.route("/tipoticket/<int:id>", methods=['PUT'])
def editar_tipo_ticket(id):
    return proxy_request(f"{TICKET_SERVICE}/ticket/tipoticket/{id}")

@ticket_bp.route("/solicitante", methods=['GET'])
def solicitante():
    return proxy_request(f"{TICKET_SERVICE}/ticket/solicitante")

@ticket_bp.route("/archivo/<int:adjunto_id>", methods=['GET'])
def obtener_archivo(adjunto_id):
    return proxy_request(f"{TICKET_SERVICE}/ticket/archivo/{adjunto_id}")

@ticket_bp.route("/asignar/<int:ticket_id>", methods=['POST'])
def asignar_ticket(ticket_id):
    return proxy_request(f"{TICKET_SERVICE}/ticket/asignar/{ticket_id}")

@ticket_bp.route("/estados/<int:ticket_id>", methods=['GET'])
def estados_ticket(ticket_id):
    return proxy_request(f"{TICKET_SERVICE}/ticket/estados/{ticket_id}")

@ticket_bp.route("/gestionar/<int:ticket_id>", methods=['POST'])
def gestionar_ticket(ticket_id):
    return proxy_request(f"{TICKET_SERVICE}/ticket/gestionar/{ticket_id}")

@ticket_bp.route("/derivacion/<int:derivacion_id>", methods=['PUT'])
def modificar_derivacion(derivacion_id):
    return proxy_request(f"{TICKET_SERVICE}/ticket/derivacion/{derivacion_id}")

@ticket_bp.route("/derivacion/<int:derivacion_id>", methods=['POST'])
def finalizar_derivacion(derivacion_id):
    return proxy_request(f"{TICKET_SERVICE}/ticket/derivacion/{derivacion_id}")

@ticket_bp.route("/<int:ticket_id>/historial", methods=['GET'])
def obtener_historial(ticket_id):
    return proxy_request(f"{TICKET_SERVICE}/ticket/{ticket_id}/historial")

@ticket_bp.route("/exportar", methods=['GET'])
def expotar_tickets_xlsx():
    return proxy_request(f"{TICKET_SERVICE}/ticket/exportar")

@ticket_bp.route("/autocierre", methods=['POST'])
def cerrar_tickets_resueltos():
    return proxy_request(f"{TICKET_SERVICE}/ticket/autocierre")

@ticket_bp.route("/modificar/<int:ticket_id>", methods=['PUT'])
def modificar_ticket(ticket_id):
    return proxy_request(f"{TICKET_SERVICE}/ticket/modificar/{ticket_id}")