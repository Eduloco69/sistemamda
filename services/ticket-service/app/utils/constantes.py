"""Constantes compartidas de ticket-service: tablas, estados de ticket y permisos."""

# --- Tablas -----------------------------------------------------------------
T_TICKET = "[MesaDeAyuda].[dbo].[ticket]"
T_USUARIO = "[MesaDeAyuda].[dbo].[usuario]"
T_DERIVACION = "[MesaDeAyuda].[dbo].[derivacionTicket]"
T_EMPRESAS = "[MesaDeAyuda].[dbo].[empresas]"
T_TIPO_TICKET = "[MesaDeAyuda].[dbo].[tipoTicket]"
T_ESTADO = "[MesaDeAyuda].[dbo].[estadoTicket]"
T_PRIORIDAD = "[MesaDeAyuda].[dbo].[prioridadTicket]"
T_CATEGORIA = "[MesaDeAyuda].[dbo].[categoria]"
T_SUBCATEGORIA = "[MesaDeAyuda].[dbo].[subCategoriaTicket]"
T_SOLICITANTE = "[MesaDeAyuda].[dbo].[solicitante]"
T_HISTORIAL = "[MesaDeAyuda].[dbo].[historialTicket]"
T_ADJUNTO = "[MesaDeAyuda].[dbo].[adjunto]"
T_SUCURSAL = "[MesaDeAyuda].[dbo].[sucursal]"
T_COMUNAS = "[MesaDeAyuda].[dbo].[comunas]"
T_DEPARTAMENTO = "[MesaDeAyuda].[dbo].[departamento]"
T_DEPTO_SUCURSAL = "[MesaDeAyuda].[dbo].[departamentoSucursal]"
T_ENCUESTA = "[MesaDeAyuda].[dbo].[ticketEncuesta]"

# --- Estados de ticket --------------------------------------------------------
ESTADOS_ID_A_NOMBRE = {
    1: 'Abierto',
    2: 'Anulado',
    3: 'Asignado',
    4: 'En Gestión',
    5: 'Derivado',
    6: 'Resuelto',
    7: 'Reabierto',
    8: 'Cerrado',
}
ESTADOS_NOMBRE_A_ID = {v: k for k, v in ESTADOS_ID_A_NOMBRE.items()}

ESTADO_ANULADO = 2
ESTADO_ASIGNADO = 3
ESTADO_EN_GESTION = 4
ESTADO_DERIVADO = 5
ESTADO_RESUELTO = 6
ESTADO_REABIERTO = 7
ESTADO_CERRADO = 8

# Estado actual -> estados a los que se puede pasar
TRANSICIONES_ESTADO = {
    1: [2, 3],
    3: [2, 4],
    4: [2, 5, 6],
    5: [4, 5],
    6: [7, 8],
    7: [4],
    2: [],
    8: [],
}

# Estados que no se pueden elegir en "gestionar" (se llega a ellos al crear/asignar)
ESTADOS_BLOQUEADOS_AQUI = {1, 3}
# Estados en los que no se puede (re)asignar el ticket
ESTADOS_SIN_ASIGNACION = {2, 5, 6, 8}
# Un ticket anulado o cerrado ya no admite modificaciones
ESTADOS_NO_MODIFICABLES = (ESTADO_ANULADO, ESTADO_CERRADO)

MSG_SIN_PERMISO_ESTADO = {
    ESTADO_REABIERTO: 'Usuario sin privilegios para reabrir el ticket',
    ESTADO_CERRADO: 'Solo el usuario que creó el ticket puede cerrarlo',
}

# --- Permisos -----------------------------------------------------------------
PERMISO_VER_TODOS = 'VER_TICKETS_TODOS'
PERMISO_MODIFICAR_TICKET = 'MODIFICAR_TICKET'
# Mismo criterio que al crear: los tipos/categorías marcados adminflg son solo para admin
PERMISO_ELEGIR_ADMINFLG = 'CREAR_TICKETS_ADMIN'
PERMISOS_STAFF = ('ASIGNAR_TICKETS', 'ASIGNAR_TICKETS_ADMIN')
PERMISOS_DERIVACIONES = ('GESTIONAR_TICKET', 'GESTIONAR_TICKET_ADMIN')
PERMISO_CHATBOT = 'VER_CHATBOT'

# Origen del ticket (campo "origen" del formulario de creación)
ORIGEN_CHATBOT = 'CHATBOT'
