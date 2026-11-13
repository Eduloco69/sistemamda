import re

_CORREO = re.compile(r"[\w\.\-]+@[\w\.\-]+\.\w+")
_RUT = re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}-?[\dkK]\b")
_TEL = re.compile(r"(\+?56)?\s?9\s?\d{4}\s?\d{4}")
_URL = re.compile(r"https?://\S+")
_CLAVE = re.compile(r"(clave de acceso es|contraseña|password|clave)\s*:?\s*\S+", re.I)
_NUMERO_LARGO = re.compile(r"\d{6,}")

MAX_CARACTERES = 1500


def normalizar_texto(texto, max_len=MAX_CARACTERES):
    """Enmascara datos personales y compacta espacios.

    Debe aplicarse igual en entrenamiento y en producción.
    """
    t = str(texto or "")
    t = _CLAVE.sub(r"\1: [CLAVE]", t)
    t = _CORREO.sub("[CORREO]", t)
    t = _RUT.sub("[RUT]", t)
    t = _TEL.sub("[TEL]", t)
    t = _URL.sub("[URL]", t)
    t = _NUMERO_LARGO.sub("[NUM]", t)
    t = re.sub(r"\s+", " ", t).strip().lower()
    return t[:max_len]


def construir_texto(titulo, descripcion):
    """El título pesa el doble: suele resumir mejor el requerimiento."""
    t = normalizar_texto(titulo, 300)
    d = normalizar_texto(descripcion)
    return f"{t}. {t}. {d}"
