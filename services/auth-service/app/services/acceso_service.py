"""
Acceso a páginas del frontend: el backend decide si el usuario puede ver una página
y en qué modo. El frontend solo recibe el resultado (nunca la lista de permisos).

Los permisos se leen desde la BD en cada consulta (no desde el JWT), así un cambio de
rol o la desactivación del usuario se aplican de inmediato, sin esperar a que expire el token.
"""
import logging

from app.utils.audit import registrar_log_aparte
from app.utils.permisos import cargar_permisos, resolver_modo

logger = logging.getLogger(__name__)

# Modo de visualización de las páginas de tickets: gana el primero que el usuario tenga
MODOS_TICKET = [
    ("admin", "CREAR_TICKETS_ADMIN"),
    ("tecnico", "CREAR_TICKET_TEC"),
    ("usuario", "CREAR_TICKETS"),
]

MODO_DEFAULT = "ver"

# pagina -> configuración
#   permiso:        permiso obligatorio para ver la página
#   modos:          [(modo, permiso)] en orden de prioridad
#   modo_requerido: si no calza ningún modo -> 403 (si es False se usa MODO_DEFAULT)
#   acciones:       {accion: [permisos]} -> True si tiene cualquiera de ellos
#   menu:           aparece en el menú lateral (/auth/menu)
PAGINAS = {
    "crear-ticket": {
        "permiso": "VER_MENU_NUEVO_TICKET",
        "modos": MODOS_TICKET,
        "modo_requerido": True,
        "menu": True,
    },
    # Asistente que clasifica el problema con ai-service y crea el ticket para uno mismo
    "chatbot": {"permiso": "VER_CHATBOT", "menu": True},
    "tickets": {
        "permiso": "VER_MENU_TICKETS",
        "modos": MODOS_TICKET,
        "modo_requerido": True,
        "menu": True,
    },
    "ticket-detalle": {
        "permiso": "VER_MENU_TICKETS",
        "modos": MODOS_TICKET,
        "modo_requerido": False,
        "acciones": {
            "gestionar": ["GESTIONAR_TICKET", "GESTIONAR_TICKET_ADMIN"],
            "modificar": ["MODIFICAR_TICKET"],
            "elegirAdmin": ["CREAR_TICKETS_ADMIN"],
            "responder": ["CREAR_TICKETS"],
        },
    },
    "usuarios": {"permiso": "VER_MENU_USUARIOS", "menu": True},
    "dashboard": {"permiso": "VER_MENU_DASHBOARDS", "menu": True},
    "reportes": {"permiso": "VER_TICKETS_TODOS", "menu": True},
    "configuracion": {"permiso": "VER_MENU_CONFIGURACION", "menu": True},
}

# Orden del menú lateral
MENU = [p for p, cfg in PAGINAS.items() if cfg.get("menu")]


def acceso_pagina_service(pagina, user_id):
    cfg = PAGINAS.get(pagina)
    if not cfg:
        return {"Mensaje": "Página no encontrada"}, 404

    try:
        permisos, error = cargar_permisos(user_id)
    except Exception:
        logger.exception("Error validando acceso a página %s", pagina)
        return {"Mensaje": "Error interno"}, 500
    if error:
        return error

    modo = resolver_modo(cfg, permisos, MODO_DEFAULT) if cfg["permiso"] in permisos else None

    if modo is None:
        motivo = (
            f"Sin permiso {cfg['permiso']}" if cfg["permiso"] not in permisos
            else "Sin permiso para ningún modo de la página"
        )
        registrar_log_aparte(
            "ACCESO", "VER_PAGINA", usuario_id=user_id, entidad="pagina",
            resultado="DENEGADO", mensaje_error=f"{pagina}: {motivo}",
        )
        return {"Mensaje": "Usuario sin privilegios"}, 403

    respuesta = {"modo": modo}
    if cfg.get("acciones"):
        respuesta["acciones"] = {
            accion: any(p in permisos for p in requeridos)
            for accion, requeridos in cfg["acciones"].items()
        }
    return respuesta, 200


def menu_service(user_id):
    try:
        permisos, error = cargar_permisos(user_id)
    except Exception:
        logger.exception("Error obteniendo menú")
        return {"Mensaje": "Error interno"}, 500
    if error:
        return error

    paginas = [
        p for p in MENU
        if PAGINAS[p]["permiso"] in permisos and resolver_modo(PAGINAS[p], permisos, MODO_DEFAULT)
    ]
    return {"paginas": paginas}, 200
