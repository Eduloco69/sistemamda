"""Validación y normalización de datos de entrada (sin acceso a BD)."""
import re
from datetime import datetime

COLOR_RE = re.compile(r'^#(?:[0-9a-fA-F]{3}){1,2}$')
VALORES_VERDADEROS = ('1', 'true', 'si', 'sí', 'yes')
# Lo que llega desde formularios cuando el campo no se completó
VALORES_VACIOS = ('', 'undefined', 'null')

LIMITE_MENSAJE_ENCUESTA = 300


# --- Valores genéricos ----------------------------------------------------------

def a_bit(valor) -> int:
    """1/0 a partir de bool, número o texto ('1', 'true', 'sí', ...)."""
    if isinstance(valor, str):
        return 1 if valor.strip().lower() in VALORES_VERDADEROS else 0
    return 1 if valor else 0


def valor_opcional(valor):
    """El mismo valor, o None si viene vacío ('', 'undefined', 'null')."""
    if valor is None:
        return None
    if isinstance(valor, str) and valor.strip().lower() in VALORES_VACIOS:
        return None
    return valor


def texto_opcional(valor):
    """Texto sin espacios extremos, o None si viene vacío."""
    if valor is None:
        return None
    texto = str(valor).strip()
    return None if texto.lower() in VALORES_VACIOS else texto


def es_vacio(valor) -> bool:
    return texto_opcional(valor) is None


def validar_texto(valor, etiqueta: str, largo: int):
    """Devuelve (texto, None) o (None, mensaje_de_error). Obligatorio."""
    if not isinstance(valor, str) or not valor.strip():
        return None, 'Faltan datos obligatorios'
    valor = valor.strip()
    if len(valor) > largo:
        return None, f'{etiqueta} no puede superar los {largo} caracteres'
    return valor, None


def a_entero(valor):
    """int o None si no es un entero válido (no valida el signo)."""
    if valor is None or isinstance(valor, bool):
        return None
    try:
        return int(str(valor).strip())
    except ValueError:
        return None


def entero_positivo(valor, nombre):
    """Devuelve (int, None) o (None, mensaje_de_error). Obligatorio."""
    if isinstance(valor, bool):
        return None, f'{nombre} no es válido'
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return None, f'{nombre} no es válido'
    if numero <= 0:
        return None, f'{nombre} no es válido'
    return numero, None


def entero_opcional(valor, nombre):
    """Como entero_positivo, pero vacío = (None, None)."""
    if valor is None or valor == '':
        return None, None
    return entero_positivo(valor, nombre)


def fecha_opcional(valor, nombre):
    """Acepta AAAA-MM-DD (o ISO, usando solo la parte de la fecha). Vacío = (None, None)."""
    if valor is None or valor == '':
        return None, None
    try:
        return datetime.strptime(str(valor)[:10], '%Y-%m-%d'), None
    except ValueError:
        return None, f'{nombre} no es válida (use AAAA-MM-DD)'


def es_color(valor) -> bool:
    """Color hexadecimal #RGB o #RRGGBB."""
    return valor is not None and bool(COLOR_RE.match(str(valor)))


# --- Validaciones de negocio ----------------------------------------------------

def validar_tipo_ticket(data):
    """Devuelve (tipo, color, None) o (None, None, mensaje_de_error)."""
    tipo = data.get('tipoTicket')
    color = data.get('color')

    if not isinstance(tipo, str) or not tipo.strip() or len(tipo.strip()) > 50:
        return None, None, 'El nombre del tipo de ticket es obligatorio (máx. 50 caracteres)'

    if not isinstance(color, str) or not es_color(color):
        return None, None, 'Color ingresado no valido'

    return tipo.strip(), color, None


def validar_encuesta(data):
    """Devuelve (calificacion, mensaje, error)."""
    bruto = data.get('calificacion')

    if bruto is None or isinstance(bruto, bool):
        return None, None, 'Debe responder la encuesta de satisfacción (calificación de 1 a 5)'

    try:
        calificacion = int(str(bruto).strip())
    except (TypeError, ValueError):
        return None, None, 'La calificación debe ser un número entero entre 1 y 5'

    if not 1 <= calificacion <= 5:
        return None, None, 'La calificación debe ser un número entero entre 1 y 5'

    mensaje = data.get('mensaje')
    mensaje = mensaje.strip() if isinstance(mensaje, str) else None

    if mensaje and len(mensaje) > LIMITE_MENSAJE_ENCUESTA:
        return None, None, (
            f'El comentario no puede superar los {LIMITE_MENSAJE_ENCUESTA} caracteres'
        )

    return calificacion, (mensaje or None), None
