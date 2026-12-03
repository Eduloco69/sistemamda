"""Envío de correos vía notification-service, en segundo plano."""
import logging
import os
from concurrent.futures import ThreadPoolExecutor

import requests

logger = logging.getLogger(__name__)

MAIL_SERVICE = f"{os.environ['NOTIFICATION_SERVICE']}/mail"
MAIL_TIMEOUT_SEGUNDOS = 10

_mail_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="mail")


def send_mail(endpoint: str, body: dict, descripcion: str) -> None:
    """POST a /mail/<endpoint>. Un fallo solo queda en el log."""
    try:
        resp = requests.post(f"{MAIL_SERVICE}/{endpoint}", json=body, timeout=MAIL_TIMEOUT_SEGUNDOS)
        resp.raise_for_status()
        logger.info("Correo '%s' enviado (status %s)", descripcion, resp.status_code)
    except requests.RequestException:
        logger.exception("Falló el envío del correo '%s'", descripcion)


def send_mail_async(endpoint: str, body: dict, descripcion: str) -> None:
    _mail_executor.submit(send_mail, endpoint, body, descripcion)
