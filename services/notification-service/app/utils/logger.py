"""
Logs a archivo, uno por día: /app/logs/app-AAAA-MM-DD.log
(montado en ./logs/notification-service/ del proyecto). La limpieza de archivos antiguos la hace bat/limpiar_logs.bat.
"""
import logging
import os
import sys
import threading
from datetime import date

LOG_DIR = os.getenv("LOG_DIR", "/app/logs")
LOG_PREFIX = "app"
LOG_FORMAT = "%(asctime)s - %(levelname)s - %(name)s - %(message)s"


class DailyFileHandler(logging.FileHandler):
    """
    Escribe en <prefijo>-AAAA-MM-DD.log y cambia de archivo al cambiar el día.
    No renombra archivos, por lo que es seguro con varios workers de gunicorn
    escribiendo a la vez (todos agregan al archivo del día).
    """

    def __init__(self, directory, prefix):
        self.directory = directory
        self.prefix = prefix
        self.current_date = date.today()
        self._switch_lock = threading.Lock()
        super().__init__(self._path_for(self.current_date), encoding="utf-8", delay=True)

    def _path_for(self, day):
        return os.path.join(self.directory, f"{self.prefix}-{day.isoformat()}.log")

    def emit(self, record):
        today = date.today()
        if today != self.current_date:
            with self._switch_lock:
                if today != self.current_date:
                    if self.stream:
                        self.stream.close()
                        self.stream = None
                    self.current_date = today
                    self.baseFilename = os.path.abspath(self._path_for(today))
        super().emit(record)


def setup_logging(service_name="notification-service"):
    """
    Envía todos los logs (app + werkzeug/gunicorn) a archivo diario y a consola.
    Se llama una sola vez, al inicio de la aplicación.
    """
    os.makedirs(LOG_DIR, exist_ok=True)

    level = getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO)
    formatter = logging.Formatter(LOG_FORMAT)

    file_handler = DailyFileHandler(LOG_DIR, LOG_PREFIX)
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(level)
    root.addHandler(file_handler)
    root.addHandler(console_handler)

    # Logs de gunicorn también al archivo
    for name in ("gunicorn.error", "gunicorn.access"):
        logging.getLogger(name).handlers = [file_handler, console_handler]

    logging.getLogger(service_name).info("Logging iniciado en %s", LOG_DIR)
