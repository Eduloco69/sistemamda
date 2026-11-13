import logging

logger = logging.getLogger(__name__)

MODALIDAD_PRESENCIAL = 1


class UbicacionError(Exception):
    """Error de validación de la ubicación del ticket (se responde 406)."""


def _texto(valor):
    if valor is None:
        return None
    texto = str(valor).strip()
    return None if texto.lower() in ("", "undefined", "null") else texto


def _entero(valor, nombre):
    texto = _texto(valor)
    if texto is None:
        return None
    try:
        return int(texto)
    except ValueError:
        raise UbicacionError(f"{nombre} no es válida")


def _sucursal_dict(fila):
    return {
        "sucursalId": fila[0],
        "sucursal": fila[1],
        "direccion": fila[2],
        "comuna": fila[3],
    }


def sucursales_activas(cursor):
    cursor.execute(
        """
        SELECT sucursalId, sucursal, direccion, comuna
        FROM sucursal
        WHERE activo = 1
        ORDER BY sucursal
        """
    )
    return [_sucursal_dict(f) for f in cursor.fetchall()]


def sucursales_de_departamento(cursor, departamento_id):
    """Sucursales activas en las que tiene presencia el departamento."""
    if departamento_id is None:
        return []

    cursor.execute(
        """
        SELECT s.sucursalId, s.sucursal, s.direccion, s.comuna
        FROM departamentoSucursal ds
        INNER JOIN sucursal s ON s.sucursalId = ds.sucursalId
        WHERE ds.departamentoId = ? AND s.activo = 1
        ORDER BY s.sucursal
        """,
        (departamento_id,),
    )
    return [_sucursal_dict(f) for f in cursor.fetchall()]


def ubicacion_para_usuario(cursor, usuario):
    """Sugerencia de ubicación para un usuario interno (resultado de find_usuario_by_email)."""
    presencial = usuario.get("modalidad") == MODALIDAD_PRESENCIAL
    sucursales = sucursales_de_departamento(cursor, usuario.get("departamentoId"))

    # Presencial: solo sucursal, dirección y comuna no se consideran
    direccion = None if presencial else _texto(usuario.get("direccion"))
    comuna = None if presencial else usuario.get("comuna")

    if presencial:
        modo = "sucursal"
    elif direccion and comuna:
        modo = "direccion"
    elif sucursales:
        modo = "sucursal"
    else:
        modo = "direccion"

    return {
        "modalidad": usuario.get("modalidad"),
        "permiteDireccion": not presencial,
        "direccion": direccion,
        "comuna": comuna,
        "sucursales": sucursales,
        "modoSugerido": modo,
    }


def ubicacion_para_externo(cursor):
    """Solicitante externo: sin datos para sugerir ni limitar, puede usar cualquier sucursal activa."""
    sucursales = sucursales_activas(cursor)
    return {
        "modalidad": None,
        "permiteDireccion": True,
        "direccion": None,
        "comuna": None,
        "sucursales": sucursales,
        "modoSugerido": "sucursal" if sucursales else "direccion",
    }


def normalizar_ubicacion_ticket(cursor, payload):
    """
    Valida y normaliza ubicacionTicket / direccion / comuna del payload.
    Debe llamarse DESPUÉS de resolver al solicitante.

    Reglas:
      - Se registra la sucursal O la dirección (con su comuna), nunca ambas.
      - Solicitante con modalidad Presencial: solo sucursal (dirección y comuna se descartan).
      - La sucursal debe estar activa y, para usuarios internos, pertenecer a las
        sucursales de su departamento (aplica a todos, también a admin y técnicos).
      - Solicitante externo: cualquier sucursal activa.
    """
    sucursal_id = _entero(payload.get("ubicacionTicket"), "La sucursal")
    direccion = _texto(payload.get("direccion"))
    comuna_id = _entero(payload.get("comuna"), "La comuna")

    usuario_id = payload.get("usuarioSolicitudTicket")
    modalidad = departamento_id = None

    if usuario_id is not None:
        cursor.execute(
            "SELECT modalidad, departamentoId FROM usuario WHERE userId = ?",
            (usuario_id,),
        )
        fila = cursor.fetchone()
        if fila:
            modalidad, departamento_id = fila[0], fila[1]

    if modalidad == MODALIDAD_PRESENCIAL:
        direccion = comuna_id = None
        if sucursal_id is None:
            raise UbicacionError("Debe seleccionar la sucursal del ticket")
    else:
        tiene_direccion = direccion is not None or comuna_id is not None

        if sucursal_id is not None and tiene_direccion:
            raise UbicacionError(
                "Indique la sucursal o la dirección del ticket, no ambas"
            )

        if sucursal_id is None:
            if not tiene_direccion:
                raise UbicacionError("Debe indicar la sucursal o la dirección del ticket")
            if direccion is None:
                raise UbicacionError("Debe indicar la dirección del ticket")
            if comuna_id is None:
                raise UbicacionError("La dirección debe incluir la comuna")

    if sucursal_id is not None:
        if usuario_id is not None:
            permitidas = sucursales_de_departamento(cursor, departamento_id)
            if not permitidas:
                raise UbicacionError(
                    "El solicitante no tiene sucursales asignadas a su departamento"
                )
        else:
            permitidas = sucursales_activas(cursor)

        if sucursal_id not in {s["sucursalId"] for s in permitidas}:
            raise UbicacionError(
                "La sucursal seleccionada no está disponible para el solicitante"
            )

    if comuna_id is not None:
        cursor.execute("SELECT 1 FROM comunas WHERE comunaId = ?", (comuna_id,))
        if cursor.fetchone() is None:
            raise UbicacionError("La comuna indicada no existe")

    payload["ubicacionTicket"] = sucursal_id
    payload["direccion"] = direccion
    payload["comuna"] = comuna_id
