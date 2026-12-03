"""Formato de fechas y valores para respuestas JSON."""
import datetime as dt
import decimal
from zoneinfo import ZoneInfo

ZONA_CHILE = ZoneInfo("America/Santiago")


def fecha_chile(valor):
    """datetime -> ISO con zona horaria de Chile; cualquier otro valor se devuelve igual."""
    if valor is None:
        return None

    if isinstance(valor, dt.datetime):
        return valor.replace(tzinfo=ZONA_CHILE).isoformat()

    return valor


def formatear_fechas(data):
    """Aplica fecha_chile a los valores de un dict (o de una lista de dicts)."""
    if isinstance(data, dict):
        return {
            key: fecha_chile(value)
            for key, value in data.items()
        }

    if isinstance(data, list):
        return [
            formatear_fechas(item)
            for item in data
        ]

    return data


def a_iso(fecha):
    """datetime -> ISO con milisegundos (sin zona), o None."""
    return fecha.isoformat(timespec="milliseconds") if fecha else None


def limpiar_para_json(valor):
    """Fechas -> ISO y Decimal -> float, para poder serializar a JSON."""
    if isinstance(valor, (dt.datetime, dt.date)):
        return valor.isoformat()
    if isinstance(valor, decimal.Decimal):
        return float(valor)
    return valor
