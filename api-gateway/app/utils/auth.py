"""Utilidades de autenticación del gateway."""
import base64
import json
import os

import jwt

USER_HEADER = "X-User-Data"
INTERNAL_TOKEN_HEADER = "X-Internal-Token"
INTERNAL_HEADERS = (USER_HEADER, INTERNAL_TOKEN_HEADER)

JWT_SECRET = os.getenv("JWT_SECRET", "secret123")


def get_internal_key():
    return os.getenv("INTERNAL_API_KEY", "dev-internal-key")


def verify_token(token):
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except Exception:
        return None


def encode_user(user):
    raw = json.dumps(user, ensure_ascii=False).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def internal_headers(user):
    """Headers con los que el gateway reenvía el usuario a los servicios."""
    return {
        USER_HEADER: encode_user(user),
        INTERNAL_TOKEN_HEADER: get_internal_key(),
    }
