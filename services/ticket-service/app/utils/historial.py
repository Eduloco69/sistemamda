"""Historial del ticket (tabla historialTicket): registro y texto legible de cada evento."""
from app.utils.constantes import T_HISTORIAL
from app.utils.validaciones import a_bit


def _cortar(valor, largo):
    if valor is None:
        return None
    texto = str(valor)
    return texto if len(texto) <= largo else texto[: largo - 1] + "…"

def registrar_historial(
    cursor,
    ticket_id,
    tipo_accion,
    usuario_id,
    valor_anterior=None,
    valor_nuevo=None,
    campo=None,
    derivacion_id=None,
    visible=True,
):
    cursor.execute(
        f"""
        INSERT INTO {T_HISTORIAL}
            (ticketId, derivacionId, tipoAccion, campo,
             valorAnterior, valorNuevo, usuarioCambio, visibleUsuario)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ticket_id,
            derivacion_id,
            tipo_accion,
            _cortar(campo, 50),
            _cortar(valor_anterior, 255),
            _cortar(valor_nuevo, 255),
            usuario_id,
            1 if visible else 0,
        ),
    )


def describir_evento(evento):
    campo = str(evento.get("campoModificado") or "").strip().upper()
    tipo = str(evento.get("tipoDato") or "").strip().lower()

    anterior = _texto(evento.get("valorAnterior"))
    nuevo = _texto(evento.get("valorNuevo"))

    if evento.get("usuarioCambio") is None:
        usuario = "El sistema"
    else:
        usuario = evento.get("nombreUsuario") or "Usuario desconocido"

    if campo == "CREACION":
        if usuario == "Usuario desconocido":
            return "Se creó el ticket."

        return f"{usuario} creó el ticket."

    if campo in ("ASIGNACION", "ASIGNACIÓN"):
        if anterior == nuevo:
            return f"Se registró a {nuevo} como técnico responsable."

        if nuevo.lower() in ("sin asignar", "ninguno", "null", ""):
            return f"Se quitó la asignación del técnico {anterior}."

        if anterior.lower() in ("sin asignar", "ninguno", "null", ""):
            return f"Se asignó el ticket al técnico {nuevo}."

        return f"Se cambió el técnico responsable de {anterior} a {nuevo}."

    if campo == "ESTADO":
        if anterior == nuevo:
            return f"El estado se mantuvo en {nuevo}."

        return f"El estado cambió de {anterior} a {nuevo}."

    if campo == "PRIORIDAD":
        if anterior == nuevo:
            return f"La prioridad se mantuvo en {nuevo}."

        return f"La prioridad cambió de {anterior} a {nuevo}."

    if campo in ("ANULACION", "ANULACIÓN"):
        if anterior and nuevo and anterior != nuevo:
            return f"El ticket fue anulado. Estado anterior: {anterior}; nuevo: {nuevo}."

        return "Se registró la anulación del ticket."

    if campo in ("DERIVACION", "DERIVACIÓN"):
        if tipo == "nueva":
            return f"El ticket fue derivado a {nuevo}."

        if tipo == "comentario":
            if nuevo:
                return f"Comentario de derivación: {nuevo}"

            return "Se modificó el comentario de derivación."

        if tipo == "derivacionfinalizada":
            if a_bit(nuevo):
                return "La derivación fue finalizada."

            return "La derivación quedó pendiente."

        if tipo == "activo":
            if a_bit(nuevo):
                return "La derivación quedó activa."

            return "La derivación fue desactivada."

        return _describir_modificacion(tipo, anterior, nuevo)

    if campo in ("MODIFICACION", "MODIFICACIÓN"):
        return _describir_modificacion(tipo, anterior, nuevo)

    nombre_campo = tipo or campo.lower() or "dato"

    if anterior == nuevo:
        return f"Se registró el dato {nombre_campo}: {nuevo}."

    return f"Se modificó {nombre_campo}: de {anterior} a {nuevo}."


def _describir_modificacion(tipo, anterior, nuevo):
    nombres = {
        "titulo": "el título",
        "tituloticket": "el título",
        "ticketdesc": "la descripción",
        "descripcion": "la descripción",
        "subcategoria": "la subcategoría",
        "subcategoriaticket": "la subcategoría",
        "tipoticket": "el tipo de ticket",
        "prioridadticket": "la prioridad",
        "solicitante": "el solicitante",
        "tecnico": "el técnico responsable",
        "empresa": "la empresa de la derivación",
        "empresaid": "la empresa de la derivación",
        "nroticket": "el N° de ticket de la empresa",
    }

    campo_legible = nombres.get(tipo, tipo or "dato")

    if anterior == nuevo:
        return f"Se registró {campo_legible}: {nuevo}."

    return f"Se modificó {campo_legible}: de {anterior} a {nuevo}."


def _texto(valor):
    if valor is None:
        return "Sin valor"

    return str(valor).strip()
