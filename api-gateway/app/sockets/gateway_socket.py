"""
Socket.IO del gateway (frontend <-> gateway).

Socket.IO no pasa por before_request, así que aquí se valida todo:
  - connect:     API key (auth.apiKey) + sesión (cookie access_token)
  - join_ticket: el usuario debe poder ver el ticket (lo decide ticket-service, /ticket/detalle/<id>)
Los mensajes nuevos solo se reenvían a la sala del ticket (ver message_socket.py).
"""
import logging
import os
import threading

import requests
from flask import request
from flask_socketio import join_room, leave_room, rooms

from app import socketio
from app.middleware.auth import is_valid_api_key
from app.sockets.message_socket import suscribir_ticket
from app.utils.auth import internal_headers, verify_token

logger = logging.getLogger("gateway.socket")

TICKET_SERVICE = os.getenv("TICKET_SERVICE")
ROOM_PREFIX = "ticket_"

# sid -> usuario (payload del JWT) de cada conexión autenticada
_usuarios = {}
_lock = threading.Lock()


def _ip():
    forwarded = request.headers.get("X-Forwarded-For", "")
    return forwarded.split(",")[0].strip() if forwarded else request.remote_addr


def _denegar(motivo, user=None):
    logger.warning(
        "DENEGADO socket - %s - user=%s ip=%s",
        motivo, (user or {}).get("userId"), _ip(),
    )


def _usuario_actual():
    """Usuario de la conexión, revalidando el token (puede haber expirado o cerrado sesión)."""
    with _lock:
        user = _usuarios.get(request.sid)
    if not user:
        return None
    token = request.cookies.get("access_token")
    if not token or not verify_token(token):
        return None
    return user


@socketio.on("connect")
def handle_connect(auth=None):
    api_key = (auth or {}).get("apiKey") if isinstance(auth, dict) else None

    if not is_valid_api_key(api_key):
        _denegar("API key inválida")
        return False

    token = request.cookies.get("access_token")
    user = verify_token(token) if token else None

    if not user:
        _denegar("Sin sesión o token inválido")
        return False

    with _lock:
        _usuarios[request.sid] = user

    logger.info("Socket conectado user=%s", user.get("userId"))


@socketio.on("disconnect")
def handle_disconnect(*args):
    with _lock:
        user = _usuarios.pop(request.sid, None)
    logger.info("Socket desconectado user=%s", (user or {}).get("userId"))


def _puede_ver_ticket(user, ticket_id):
    try:
        response = requests.get(
            f"{TICKET_SERVICE}/ticket/detalle/{ticket_id}",
            headers={**internal_headers(user), "X-Forwarded-For": _ip() or ""},
            timeout=10,
        )
        return 200 <= response.status_code < 300
    except requests.RequestException:
        logger.exception("No se pudo validar acceso al ticket %s", ticket_id)
        return False


@socketio.on("join_ticket")
def handle_join_ticket(data):
    user = _usuario_actual()
    if not user:
        _denegar("join_ticket sin sesión válida")
        return {"ok": False, "error": "No autenticado"}

    try:
        ticket_id = int((data or {}).get("ticketId"))
    except (TypeError, ValueError):
        return {"ok": False, "error": "ticketId inválido"}

    if not _puede_ver_ticket(user, ticket_id):
        _denegar(f"join_ticket sin acceso al ticket {ticket_id}", user)
        return {"ok": False, "error": "Sin acceso al ticket"}

    # Solo una sala de ticket a la vez por conexión
    room = f"{ROOM_PREFIX}{ticket_id}"
    for r in rooms():
        if r.startswith(ROOM_PREFIX) and r != room:
            leave_room(r)

    join_room(room)

    # El gateway (cliente de message-service) se suscribe a la sala para recibir sus mensajes
    suscribir_ticket(ticket_id)

    return {"ok": True}
