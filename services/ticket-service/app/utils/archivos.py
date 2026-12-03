"""Adjuntos de tickets: subida/descarga por FTP y registro en la tabla adjunto.
(guardar_adjunto también está copiado en message-service/app/utils/archivos.py.)"""
import logging
import os
from ftplib import FTP
from io import BytesIO
from uuid import uuid4

from werkzeug.utils import secure_filename

logger = logging.getLogger(__name__)

FTP_HOST = os.getenv('FTP_HOST')
FTP_PORT = int(os.getenv('FTP_PORT'))
FTP_USER = os.getenv('FTP_USER')
FTP_PASSWORD = os.getenv('FTP_PASSWORD')
FTP_FOLDER = os.getenv('FTP_FOLDER')
FTP_TIMEOUT = 30

MAX_EXTENSION = 8


def _conectar():
    ftp = FTP(timeout=FTP_TIMEOUT)
    ftp.connect(host=FTP_HOST, port=FTP_PORT)
    ftp.login(user=FTP_USER, passwd=FTP_PASSWORD)
    ftp.cwd(FTP_FOLDER)
    return ftp


def _cerrar(ftp):
    try:
        ftp.quit()
    except Exception:
        ftp.close()


def guardar_adjunto(cursor, ticket_id, mensaje_id, user_id, files):

    archivos = [f for f in (files or []) if f and f.filename]

    if not archivos:
        return []

    adjuntos = []
    subidos = []
    ftp = _conectar()

    try:
        for file in archivos:

            original_filename = secure_filename(file.filename) or "archivo"

            extension = (
                original_filename.rsplit(".", 1)[-1].lower()[:MAX_EXTENSION]
                if "." in original_filename
                else ""
            )

            filename = (
                f"{uuid4()}.{extension}"
                if extension
                else str(uuid4())
            )

            file.stream.seek(0)
            ftp.storbinary(f"STOR {filename}", file.stream)
            subidos.append(filename)

            cursor.execute(
                """
                INSERT INTO adjunto
                (
                    ticketId,
                    mensajeId,
                    nomArchivo,
                    nomOriginal,
                    tipoArchivo,
                    fechaArchivo,
                    usuarioAdjunto
                )
                OUTPUT INSERTED.adjuntoId
                VALUES (?, ?, ?, ?, ?, GETDATE(), ?)
                """,
                (
                    ticket_id,
                    mensaje_id,
                    filename,
                    original_filename,
                    extension,
                    user_id
                )
            )

            adjuntos.append({
                "adjuntoId": cursor.fetchone()[0],
                "nombre": original_filename,
                "nombreServidor": filename,
                "extension": extension
            })

        return adjuntos

    except Exception:
        for nombre in subidos:
            try:
                ftp.delete(nombre)
            except Exception:
                logger.warning("No se pudo borrar el archivo huérfano %s", nombre)
        raise
    finally:
        _cerrar(ftp)


def obtener_adjunto(adjunto):
    ftp = _conectar()

    try:
        archivo = BytesIO()
        ftp.retrbinary(f"RETR {adjunto.nomArchivo}", archivo.write)
        archivo.seek(0)
        return archivo
    finally:
        _cerrar(ftp)  # antes la conexión FTP nunca se cerraba
