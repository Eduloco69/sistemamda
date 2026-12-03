"""
Conexión gateway -> message-service (Socket.IO cliente).

El gateway se une en message-service a la sala de cada ticket que algún usuario autorizado abrió
(suscribir_ticket) y reenvía cada `new_message` SOLO a la sala de ese ticket en el gateway,
donde únicamente están los usuarios que pasaron el control de acceso de join_ticket.
"""
import logging
import os
import threading
import time

import socketio as socketio_client

from app import socketio

logger = logging.getLogger("gateway.message_socket")

MESSAGE_SERVICE = os.getenv("MESSAGE_SERVICE")

message_client = socketio_client.Client(
    reconnection=True,
    reconnection_attempts=0,
    reconnection_delay=2,
    reconnection_delay_max=10
)

# Tickets a los que el gateway está suscrito en message-service (se re-suscriben al reconectar)
_tickets_suscritos = set()
_lock = threading.Lock()


def suscribir_ticket(ticket_id):
    with _lock:
        _tickets_suscritos.add(int(ticket_id))
    if message_client.connected:
        message_client.emit("join_ticket", {"ticketId": int(ticket_id)})


@message_client.event
def connect():
    logger.info("Conectado a message-service")
    with _lock:
        tickets = list(_tickets_suscritos)
    for ticket_id in tickets:
        message_client.emit("join_ticket", {"ticketId": ticket_id})


@message_client.event
def disconnect():
    logger.warning("Desconectado de message-service")


@message_client.on("new_message")
def on_new_message(data):
    try:
        ticket_id = int((data or {}).get("ticketId"))
    except (TypeError, ValueError):
        logger.warning("new_message sin ticketId válido: se descarta")
        return

    socketio.emit("new_message", data, room=f"ticket_{ticket_id}")


def connect_to_message_service():
    while True:
        try:
            logger.info("Intentando conectar a message-service: %s", MESSAGE_SERVICE)
            message_client.connect(MESSAGE_SERVICE, transports=["polling"])
            break
        except Exception as e:
            logger.warning("No se pudo conectar a message-service (%s). Reintentando en 5 s", e)
            time.sleep(5)


def init_message_socket():
    thread = threading.Thread(
        target=connect_to_message_service,
        daemon=True
    )

    thread.start()
