import logging
import threading

import joblib
import numpy as np

from flask import current_app

from app.utils.texto import construir_texto

logger = logging.getLogger(__name__)

NO_CORRESPONDE_ID = 0


class Clasificador:
    """Carga el artefacto entrenado y predice la subcategoría de un ticket.

    El artefacto (joblib) contiene:
      clf          LogisticRegression entrenada
      backend      "sbert" (embeddings) o "tfidf"
      model_name   nombre del modelo de embeddings (solo sbert)
      vectorizer   TfidfVectorizer (solo tfidf)
      catalogo     {subcatId: {subcategoria, categoriaId, categoria}}
      version      etiqueta de versión
      metricas     métricas de validación
    """

    def __init__(self, ruta):
        art = joblib.load(ruta)
        self.clf = art["clf"]
        self.backend = art["backend"]
        self.model_name = art.get("model_name")
        self.vectorizer = art.get("vectorizer")
        self.catalogo = art["catalogo"]
        self.version = art.get("version", "sin-version")
        self.metricas = art.get("metricas", {})
        self._encoder = None

    def _vectorizar(self, textos):
        if self.backend == "tfidf":
            return self.vectorizer.transform(textos)

        if self._encoder is None:
            from sentence_transformers import SentenceTransformer

            self._encoder = SentenceTransformer(self.model_name)

        return self._encoder.encode(
            textos, normalize_embeddings=True, show_progress_bar=False
        )

    def _info(self, subcat_id):
        info = self.catalogo.get(subcat_id) or {}
        return {
            "subcatId": subcat_id,
            "subcategoria": info.get("subcategoria", "Desconocida"),
            "categoriaId": info.get("categoriaId"),
            "categoria": info.get("categoria"),
        }

    def predecir(self, titulo, descripcion, top=3):
        """Devuelve las `top` clases más probables, ordenadas de mayor a menor."""
        X = self._vectorizar([construir_texto(titulo, descripcion)])
        probs = self.clf.predict_proba(X)[0]

        resultados = []
        for i in np.argsort(probs)[::-1][:top]:
            item = self._info(int(self.clf.classes_[i]))
            item["confianza"] = round(float(probs[i]), 4)
            resultados.append(item)

        return resultados


# Instancia única, cargada la primera vez que se usa (el modelo es pesado)
_clasificador = None
_lock = threading.Lock()


def obtener_clasificador():
    """Clasificador cargado desde MODEL_PATH (se carga una sola vez por proceso)."""
    global _clasificador

    if _clasificador is None:
        with _lock:
            if _clasificador is None:
                ruta = current_app.config["MODEL_PATH"]
                _clasificador = Clasificador(ruta)
                logger.info("Modelo cargado: versión %s (%s)", _clasificador.version, ruta)

    return _clasificador
