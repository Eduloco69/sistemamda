"""Excepciones de negocio que los services convierten en respuesta (body, status)."""


class ServiceError(Exception):
    def __init__(self, body: dict, status: int):
        super().__init__(body.get("Mensaje") or body.get("Error"))
        self.body = body
        self.status = status
