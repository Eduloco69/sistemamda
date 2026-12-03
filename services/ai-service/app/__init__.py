import logging
import os

from flask import Flask

from app.config import Config
from app.utils.logger import setup_logging


def create_app():
    setup_logging()

    app = Flask(__name__)
    app.config.from_object(Config)

    from app.routes.clasificacion_routes import clasificacion_bp

    app.register_blueprint(clasificacion_bp)

    with app.app_context():
        try:
            from app.models.clasificador import obtener_clasificador

            obtener_clasificador()
        except FileNotFoundError:
            logging.getLogger(__name__).warning(
                "Modelo no encontrado en %s. Ejecuta scripts/train.py", Config.MODEL_PATH
            )
        except Exception as e:
            logging.getLogger(__name__).error("No se pudo precargar el modelo: %s", e)

    return app
