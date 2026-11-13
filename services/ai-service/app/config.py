import os


class Config:
    # Artefacto generado por scripts/train.py
    MODEL_PATH = os.getenv("MODEL_PATH", "modelo/clasificador.joblib")

    # Confianza mínima para que el front prellene la subcategoría sugerida
    UMBRAL_CONFIANZA = float(os.getenv("UMBRAL_CONFIANZA", "0.55"))

    # Si está vacía, el servicio no exige API key (útil en desarrollo).
    # En producción defínela y envíala desde el backend en el header X-API-Key.
    API_KEY = os.getenv("AI_API_KEY", "")

    TOP_MAX = 5
    MAX_TITULO = 200
    MAX_DESCRIPCION = 5000
