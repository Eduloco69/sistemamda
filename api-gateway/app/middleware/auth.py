import hmac
import logging
import os

from flask import g, request

from app.utils.auth import verify_token

API_KEY_HEADER = "X-API-Key"

logger = logging.getLogger("gateway.auth")


def get_gateway_api_key():
    return os.getenv("GATEWAY_API_KEY", "")


def is_valid_api_key(value):
    expected = get_gateway_api_key()
    return bool(expected) and bool(value) and hmac.compare_digest(value, expected)

def check_api_key(value):
    """Devuelve una respuesta de error si la API key no es válida, si no None."""
    if not get_gateway_api_key():
        logger.error("GATEWAY_API_KEY no está configurada")
        return {"error": "Gateway sin GATEWAY_API_KEY configurada"}, 500

    if not is_valid_api_key(value):
        _log_denied("API key inválida")
        return {"error": "API key inválida"}, 401

    return None

PUBLIC_PATHS = {
    "/auth/login",
    "/auth/register",
    "/auth/logout",
    "/auth/token",
    "/auth/cambiar_contraseña",
    "/auth/recuperar_contraseña",
    "/ticket/autocierre",
    # Solo el health de la IA es público; /ia/clasificar exige sesión
    "/ia/health",
}

PUBLIC_PREFIXES = (
    "/socket.io",
)


def _log_denied(motivo):
    logger.warning(
        "DENEGADO %s %s - %s - ip=%s ua=%s",
        request.method, request.path, motivo,
        request.headers.get("X-Forwarded-For", request.remote_addr),
        (request.headers.get("User-Agent") or "")[:120],
    )


def is_public(path):
    path = path.rstrip("/") or "/"
    return path in PUBLIC_PATHS or path.startswith(PUBLIC_PREFIXES)


def authenticate():
    g.user = None

    if request.method == "OPTIONS":
        return None

    api_key_error = check_api_key(request.headers.get(API_KEY_HEADER))
    if api_key_error:
        return api_key_error

    token = request.cookies.get("access_token")

    if is_public(request.path):
        if token:
            g.user = verify_token(token)
        return None

    if not token:
        _log_denied("Sin sesión")
        return {"error": "No autenticado"}, 401

    data = verify_token(token)

    if not data:
        _log_denied("Token inválido o expirado")
        return {"error": "Token inválido"}, 401

    g.user = data
    return None


def init_auth(app):
    app.before_request(authenticate)
