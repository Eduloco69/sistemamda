import hmac
from functools import wraps

from flask import current_app, jsonify, request


def requiere_api_key(fn):
    """Protege el endpoint con el header X-API-Key (si AI_API_KEY está definida)."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        esperada = current_app.config.get("API_KEY")
        if esperada:
            recibida = request.headers.get("X-API-Key", "")
            if not hmac.compare_digest(recibida, esperada):
                return jsonify({"Mensaje": "No autorizado"}), 401
        return fn(*args, **kwargs)

    return wrapper
