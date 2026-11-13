from flask import Blueprint, request
from app.controllers.ticket_controller import *
from shared.app.auth.middleware import auth_required

ticket_bp = Blueprint("ticket", __name__)

@ticket_bp.route("/ping")
def ping():
    return "Conexión Ok"

@ticket_bp.route("", methods=['GET'])
@auth_required
def get_tickets():
    return obtener_tickets()

@ticket_bp.route("", methods=['POST'])
@auth_required
def post_ticket():
    return crear_ticket()

@ticket_bp.route("/detalle/<int:ticket_id>", methods=['GET'])
@auth_required
def get_detalle_ticket(ticket_id):
    return obtener_detalle(ticket_id)

@ticket_bp.route("/dashboard", methods=['GET'])
@auth_required
def get_dashboard():
    return obtener_dashboard()

@ticket_bp.route("/tecnico", methods=['GET'])
@auth_required
def get_tecnicos():
    return obtener_tecnicos()

@ticket_bp.route("/solicitante", methods=['GET'])
@auth_required
def get_solicitante():
    return obtener_solicitante()

@ticket_bp.route("/<int:ticket_id>/historial", methods=['GET'])
@auth_required
def obtener_historial(ticket_id):
    return obtener_historial_controller(ticket_id)

@ticket_bp.route("/tipoticket", methods=['GET'])
@auth_required
def get_tipo_ticket():
    return obtener_tipo_ticket()

@ticket_bp.route("/tipoticket", methods=['POST'])
@auth_required
def post_tipo_ticket():
    return crear_tipo_ticket()

@ticket_bp.route("/tipoticket/<int:id>", methods=['PUT'])
@auth_required
def put_tipo_ticket(id):
    return editar_tipo_ticket(id)

@ticket_bp.route("/archivo/<int:adjunto_id>", methods=['GET'])
@auth_required
def get_archivo(adjunto_id):
    return archivo_controller(adjunto_id)

@ticket_bp.route("/asignar/<int:ticket_id>", methods=['POST'])
@auth_required
def asignar_ticket(ticket_id):
    return asignar_ticket_controller(ticket_id)

@ticket_bp.route("/estados/<int:ticket_id>", methods=['GET'])
@auth_required
def estados_ticket(ticket_id):
    return estados_ticket_controller(ticket_id)

@ticket_bp.route("/gestionar/<int:ticket_id>", methods=['POST'])
@auth_required
def gestionar_ticket(ticket_id):
    return gestionar_ticket_controller(ticket_id)

@ticket_bp.route("/derivacion/<int:derivacion_id>", methods=['PUT'])
@auth_required
def modificar_derivacion(derivacion_id):
    return modificar_derivacion_controller(derivacion_id)

@ticket_bp.route("/derivacion/<int:derivacion_id>", methods=['POST'])
@auth_required
def finalizar_derivacion(derivacion_id):
    return finalizar_derivacion_controller(derivacion_id)

@ticket_bp.route("/exportar", methods=['GET'])
@auth_required
def exportar_tickets_xlsx():
    return exportar_tickets_xlsx_controller()

@ticket_bp.route("/autocierre", methods=['POST'])
def cerrar_ticket_resueltos():
    return cerrar_ticket_resueltos_controller()

@ticket_bp.route("/modificar/<int:ticket_id>", methods=['PUT'])
@auth_required
def modificar_ticket(ticket_id):
    return modificar_ticket_controller(ticket_id)