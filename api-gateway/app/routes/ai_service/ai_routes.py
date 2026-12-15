import os
import logging
from functools import wraps
from flask import Blueprint
from app.services.proxy_service import proxy_request

logger = logging.getLogger(__name__)

ia_bp = Blueprint("ia", __name__)

AI_SERVICE = os.getenv("AI_SERVICE")

# Key propia de ai-service (opcional): el gateway la agrega al reenviar
AI_HEADERS = {"X-API-Key": os.getenv("AI_API_KEY", "")}

# La IA es opcional: solo se reenvía a ai-service si IA_HABILITADA=true (.env).
# Para habilitarla también hay que levantar ai-service con el perfil "ia" de Docker Compose.
IA_HABILITADA = os.getenv("IA_HABILITADA", "false").strip().lower() == "true"
IA_DESHABILITADA_MSG = "El servicio de IA se encuentra deshabilitado temporalmente"

if not IA_HABILITADA:
    logger.info("IA deshabilitada (IA_HABILITADA != true): /ia/* responde 503")


def requiere_ia(f):
    """Responde 503 sin contactar a ai-service cuando la IA está deshabilitada."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not IA_HABILITADA:
            return {"Mensaje": IA_DESHABILITADA_MSG}, 503
        return f(*args, **kwargs)
    return wrapper


@ia_bp.route("/clasificar", methods=['POST'])
@requiere_ia
def clasificar():
    return proxy_request(f"{AI_SERVICE}/clasificar", AI_HEADERS)

@ia_bp.route("/health", methods=['GET'])
@requiere_ia
def health():
    return proxy_request(f"{AI_SERVICE}/health", AI_HEADERS)
