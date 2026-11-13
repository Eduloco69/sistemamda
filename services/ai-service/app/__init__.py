import logging
import os

from flask import Flask

from app.config import Config


def create_app():
    os.makedirs("logs", exist_ok=True)
    logging.basicConfig(
        filename="logs/ai_service.log",
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        force=True,
    )
    logging.getLogger().addHandler(logging.StreamHandler())

    app = Flask(__name__)
    app.config.from_object(Config)

    from app.routes.clasificacion_routes import clasificacion_bp

    app.register_blueprint(clasificacion_bp)

    with app.app_context():
        try:
            from app.services.clasificacion_service import _obtener_clasificador

            _obtener_clasificador()
        except FileNotFoundError:
            logging.getLogger(__name__).warning(
                "Modelo no encontrado en %s. Ejecuta scripts/train.py", Config.MODEL_PATH
            )
        except Exception as e:
            logging.getLogger(__name__).error("No se pudo precargar el modelo: %s", e)

    return app
