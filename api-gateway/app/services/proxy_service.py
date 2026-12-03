from flask import g, request, Response
import requests

from app.utils.auth import INTERNAL_HEADERS, internal_headers

# Headers del cliente que no se reenvían a los servicios
# (x-api-key es la key del gateway: no debe salir de aquí)
_BLOCKED_HEADERS = {"host", "content-length", "x-api-key"} | {h.lower() for h in INTERNAL_HEADERS}

def proxy_request(url, extra_headers=None):
    headers = {
        key: value
        for key, value in request.headers
        if key.lower() not in _BLOCKED_HEADERS
    }

    # Usuario validado por el gateway (app/middleware/auth.py)
    if g.get("user"):
        headers.update(internal_headers(g.user))

    if extra_headers:
        headers.update({k: v for k, v in extra_headers.items() if v})

    # IP real del cliente para los logs de los servicios (audit.get_request_context usa la 1ª IP)
    previous = request.headers.get("X-Forwarded-For")
    client_ip = request.remote_addr or ""
    headers["X-Forwarded-For"] = f"{previous}, {client_ip}" if previous else client_ip

    response = requests.request(
        method=request.method,
        url=url,
        headers=headers,
        params=request.args,
        data=request.get_data(),
        cookies=request.cookies,
        allow_redirects=False
    )
    excluded_headers = [
        "content-encoding",
        "content-length",
        "transfer-encoding",
        "connection"
    ]
    response_headers = [
        (name, value)
        for (name, value) in response.raw.headers.items()
        if name.lower() not in excluded_headers
    ]
    return Response(
        response.content,
        response.status_code,
        response_headers
    )