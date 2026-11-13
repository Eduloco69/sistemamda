from flask import Blueprint

from app.controllers.clasificacion_controller import *

clasificacion_bp = Blueprint("clasificacion", __name__)


@clasificacion_bp.route("/clasificar", methods=["POST"])
def clasificar():
    return clasificar_controller()


@clasificacion_bp.route("/health", methods=["GET"])
def health():
    return estado_controller()
