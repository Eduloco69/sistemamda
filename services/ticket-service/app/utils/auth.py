"""Autenticación interna: el gateway valida la sesión y envía el usuario en headers."""
from functools import wraps

from flask import request

import base64
import hmac
import json
import os

USER_HEADER = "X-User-Data"
INTERNAL_TOKEN_HEADER = "X-Internal-Token"


def get_internal_key():
    return os.getenv("INTERNAL_API_KEY", "dev-internal-key")


def decode_user(value):
    try:
        raw = base64.urlsafe_b64decode(value.encode("ascii"))
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def auth_required(func):
    """
    La sesión ya la validó el gateway. Aquí se confirma que la petición viene
    del gateway (X-Internal-Token) y se carga el usuario en request.user
    (userId, email, permisos, exp) para logs e historial.
    """
    @wraps(func)
    def wrapper(*args, **kwargs):

        token = request.headers.get(INTERNAL_TOKEN_HEADER, "")

        if not token or not hmac.compare_digest(token, get_internal_key()):
            return {"error": "Petición no autorizada"}, 401

        header = request.headers.get(USER_HEADER)
        user = decode_user(header) if header else None

        if not user:
            return {"error": "No autenticado"}, 401

        request.user = user
        return func(*args, **kwargs)

    return wrapper


def encode_user(user):
    raw = json.dumps(user, ensure_ascii=False).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def internal_headers(user):
    """Headers para llamar a otro servicio en nombre del usuario."""
    return {
        USER_HEADER: encode_user(user),
        INTERNAL_TOKEN_HEADER: get_internal_key(),
    }
