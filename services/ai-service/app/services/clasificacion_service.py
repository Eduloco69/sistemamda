import logging
import threading

from flask import current_app

from app.models.clasificador import NO_CORRESPONDE_ID, Clasificador

logger = logging.getLogger(__name__)

_clasificador = None
_lock = threading.Lock()


def _obtener_clasificador():
    global _clasificador

    if _clasificador is None:
        with _lock:
            if _clasificador is None:
                ruta = current_app.config["MODEL_PATH"]
                _clasificador = Clasificador(ruta)
                logger.info("Modelo cargado: versión %s (%s)", _clasificador.version, ruta)

    return _clasificador


def clasificar_service(data):
    data = data or {}
    cfg = current_app.config

    titulo = str(data.get("titulo") or "").strip()
    descripcion = str(data.get("descripcion") or "").strip()

    errores = []
    if not titulo:
        errores.append("El título es obligatorio")
    elif len(titulo) > cfg["MAX_TITULO"]:
        errores.append(f"El título no puede superar los {cfg['MAX_TITULO']} caracteres")

    if not descripcion:
        errores.append("La descripción es obligatoria")
    elif len(descripcion) > cfg["MAX_DESCRIPCION"]:
        errores.append(
            f"La descripción no puede superar los {cfg['MAX_DESCRIPCION']} caracteres"
        )

    if errores:
        return {"Mensaje": "Datos faltantes o inválidos", "Error": errores}, 406

    try:
        top = int(data.get("top", 3))
    except (TypeError, ValueError):
        top = 3
    top = max(1, min(top, cfg["TOP_MAX"]))

    try:
        clasificador = _obtener_clasificador()
        # Se piden top+1 para poder omitir "NO CORRESPONDE" de las alternativas
        resultados = clasificador.predecir(titulo, descripcion, top=top + 1)
    except FileNotFoundError:
        logger.error("No existe el modelo en %s", cfg["MODEL_PATH"])
        return {"Mensaje": "El modelo de clasificación aún no está disponible"}, 503
    except Exception as e:
        logger.error("Error clasificando ticket: %s", e, exc_info=e)
        return {"Mensaje": "Error clasificando el ticket"}, 500

    mejor = resultados[0]
    no_corresponde = mejor["subcatId"] == NO_CORRESPONDE_ID
    candidatos = [r for r in resultados if r["subcatId"] != NO_CORRESPONDE_ID][:top]

    sugerencia = candidatos[0] if candidatos else None
    sugerir = (
        not no_corresponde
        and sugerencia is not None
        and sugerencia["confianza"] >= cfg["UMBRAL_CONFIANZA"]
    )

    return {
        "Mensaje": "Clasificación realizada correctamente",
        "noCorresponde": no_corresponde,
        "confianzaNoCorresponde": next(
            (r["confianza"] for r in resultados if r["subcatId"] == NO_CORRESPONDE_ID), 0.0
        ),
        "sugerir": sugerir,
        "sugerencia": sugerencia,
        "alternativas": candidatos[1:],
        "umbral": cfg["UMBRAL_CONFIANZA"],
        "modeloVersion": clasificador.version,
    }, 200


def estado_service():
    try:
        c = _obtener_clasificador()
        return {
            "estado": "ok",
            "modeloVersion": c.version,
            "backend": c.backend,
            "clases": len(c.clf.classes_),
            "metricas": c.metricas,
        }, 200
    except FileNotFoundError:
        return {"estado": "sin_modelo"}, 503
    except Exception as e:
        logger.error("Error en health: %s", e, exc_info=e)
        return {"estado": "error"}, 500
