import logging

from app.utils.audit import registrar_log, registrar_log_aparte
from app.utils.is_color import is_color

logger = logging.getLogger(__name__)

MANTENER = object()

def a_bit(valor) -> int:
    if isinstance(valor, str):
        return 1 if valor.strip().lower() in ('1', 'true', 'si', 'sí', 'yes') else 0
    return 1 if valor else 0


def bit_o_mantener(data: dict, clave: str):
    return a_bit(data[clave]) if clave in data else MANTENER


def validar_texto(valor, etiqueta: str, largo: int):
    if not isinstance(valor, str) or not valor.strip():
        return None, 'Faltan datos obligatorios'
    valor = valor.strip()
    if len(valor) > largo:
        return None, f'{etiqueta} no puede superar los {largo} caracteres'
    return valor, None

def color_valido(color) -> bool:
    return color is not None and is_color(str(color))

def error_respuesta(mensaje, exc, status=400, *, accion=None, user_id=None,
                    entidad=None, entidad_id=None):
    logger.error("%s: %s", mensaje, exc, exc_info=exc)
    if accion:
        registrar_log_aparte(
            'CATALOGO', accion, usuario_id=user_id, entidad=entidad,
            entidad_id=entidad_id, resultado='ERROR', mensaje_error=str(exc),
        )
    return {'Mensaje': mensaje, 'Error': str(exc)}, status

def existe_registro(cursor, tabla: str, pk: str, id_) -> bool:
    cursor.execute(f"SELECT 1 FROM {tabla} WHERE [{pk}] = ?", (id_,))
    return cursor.fetchone() is not None

def insertar_registro(cursor, tabla, pk, campos: dict, *, entidad, accion, user_id=None) -> int:
    columnas = ', '.join(f'[{c}]' for c in campos)
    marcas = ', '.join('?' for _ in campos)
    cursor.execute(
        f"INSERT INTO {tabla} ({columnas}) OUTPUT INSERTED.[{pk}] VALUES ({marcas})",
        list(campos.values()),
    )
    nuevo_id = cursor.fetchone()[0]

    registrar_log(
        cursor, 'CATALOGO', accion,
        usuario_id=user_id, entidad=entidad, entidad_id=nuevo_id, datos_nuevos=campos,
    )
    return nuevo_id

def actualizar_registro(cursor, tabla, pk, id_, campos: dict, *, entidad, accion, user_id=None) -> bool:
    columnas = ', '.join(f'[{c}]' for c in campos)
    cursor.execute(f"SELECT {columnas} FROM {tabla} WHERE [{pk}] = ?", (id_,))
    previo = cursor.fetchone()
    if not previo:
        return False

    anteriores = dict(zip(campos, previo))
    nuevos = {c: (anteriores[c] if v is MANTENER else v) for c, v in campos.items()}

    asignaciones = ', '.join(f'[{c}] = ?' for c in nuevos)
    cursor.execute(
        f"UPDATE {tabla} SET {asignaciones} WHERE [{pk}] = ?",
        list(nuevos.values()) + [id_],
    )

    registrar_log(
        cursor, 'CATALOGO', accion,
        usuario_id=user_id, entidad=entidad, entidad_id=id_,
        datos_anteriores=anteriores, datos_nuevos=nuevos,
    )
    return True

def entero_positivo(valor, nombre):
    """Devuelve (int, None) o (None, mensaje_de_error)."""
    if isinstance(valor, bool):
        return None, f'{nombre} no es válido'
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return None, f'{nombre} no es válido'
    if numero <= 0:
        return None, f'{nombre} no es válido'
    return numero, None
