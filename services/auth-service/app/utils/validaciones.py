"""Validación de datos de entrada (sin acceso a BD)."""
import re
from datetime import datetime, timedelta
from itertools import cycle

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_DIAS_REPORTE = 31


def validar_rut(rut):
    """RUT chileno (con o sin puntos y guion) con dígito verificador correcto."""
    rut = rut.upper().replace("-", "").replace(".", "")
    rut_aux = rut[:-1]
    dv = rut[-1:]

    if not rut_aux.isdigit() or not (1_000_000 <= int(rut_aux) <= 25_000_000):
        return False

    revertido = map(int, reversed(rut_aux))
    factors = cycle(range(2, 8))
    suma = sum(d * f for d, f in zip(revertido, factors))
    residuo = suma % 11

    # dv = 11 - residuo, donde 11 -> '0' y 10 -> 'K'
    if dv == 'K':
        return residuo == 1
    if dv == '0':
        return residuo == 0
    if not dv.isdigit():
        return False
    return residuo == 11 - int(dv)


def validar_registro(data: dict) -> list[str]:
    """Errores de los datos de creación de usuario (lista vacía si están bien)."""
    errors = []
    for f in ("userNom", "userApPat", "userMail", "rut"):
        v = data.get(f)
        if not isinstance(v, str) or not v.strip():
            errors.append(f"Falta el campo '{f}'")
    for f in ("departamento", "rol"):
        if data.get(f) in (None, ""):
            errors.append(f"Falta el campo '{f}'")
    mail = data.get("userMail")
    if isinstance(mail, str) and mail.strip() and not EMAIL_RE.match(mail.strip()):
        errors.append("El correo no tiene un formato válido")
    return errors


def _parse_fecha_reporte(valor, nombre):
    if valor is None or not str(valor).strip():
        return None, f'{nombre} es obligatoria'
    try:
        return datetime.strptime(str(valor).strip()[:10], '%Y-%m-%d'), None
    except ValueError:
        return None, f'{nombre} no es válida (use AAAA-MM-DD)'


def rango_reporte(filtros):
    """Devuelve (desde, hasta_exclusivo, error). Rango obligatorio y de máximo 31 días."""
    filtros = filtros or {}

    desde, error = _parse_fecha_reporte(filtros.get('fechaDesde'), 'La fecha desde')
    if error:
        return None, None, error
    hasta, error = _parse_fecha_reporte(filtros.get('fechaHasta'), 'La fecha hasta')
    if error:
        return None, None, error

    if desde > hasta:
        return None, None, 'La fecha desde no puede ser posterior a la fecha hasta'
    if (hasta - desde).days + 1 > MAX_DIAS_REPORTE:
        return None, None, f'El rango no puede superar {MAX_DIAS_REPORTE} días (1 mes)'

    # "hasta" inclusivo: se consulta hasta el inicio del día siguiente
    return desde, hasta + timedelta(days=1), None
