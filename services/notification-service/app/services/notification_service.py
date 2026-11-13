import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from app.templates.email_templates import *

FRONTEND_URL = os.getenv('FRONTEND_URL')

def enviar_correo(destinatario, asunto, contenido_html):

    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", 587))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    mail_from = os.getenv("MAIL_FROM")

    mensaje = MIMEMultipart("alternative")

    mensaje["From"] = mail_from
    mensaje["To"] = destinatario
    mensaje["Subject"] = asunto

    contenido = MIMEText(
        contenido_html,
        "html",
        "utf-8"
    )

    mensaje.attach(contenido)

    try:
        with smtplib.SMTP(
            smtp_host,
            smtp_port
        ) as servidor:

            servidor.ehlo()

            servidor.starttls()

            servidor.ehlo()

            servidor.login(
                smtp_user,
                smtp_password
            )

            servidor.sendmail(
                mail_from,
                destinatario,
                mensaje.as_string()
            )

        return {
            'Mensaje':'Correo enviado correctamente'
        }, 200

    except Exception as e:
        return {
            'Mensaje':'No se ha logrado enviar el correo',
            'Error':str(e)
        }, 400

def test_mail_service(destinatario):
    contenido = prueba_mail()

    r, s = enviar_correo(destinatario, "Prueba Mail", contenido)

    return r, s

def mail_register_service(data):
    asunto = "Cuenta creada con exito"
    enlace_login = f"{FRONTEND_URL}/login"

    nombre_usuario = data['nombre_usuario']
    correo = data['correo']
    password = data['password']
    
    contenido = template_register(nombre_usuario, correo, password, enlace_login)

    r, s = enviar_correo(correo, asunto, contenido)

    return r, s

def mail_cambio_contraseña_service(data):
    nombre_usuario = data['nombre_usuario']
    token = data['token']
    correo = data['correo']
    asunto = 'Cambio de contraseña sistema MDA'

    url_cambio = f"{FRONTEND_URL}/cambiar-contraseña?token={token}"

    contenido = template_cambio_contraseña(nombre_usuario, url_cambio)

    r, s = enviar_correo(correo, asunto, contenido)

    return r, s

def mail_creacion_ticket_service(data):
    nombre_usuario = data['nombre_usuario']
    correo = data['correo']
    nro_ticket = data['nro_ticket']
    titulo_ticket = data['titulo_ticket']
    categoria = data['categoria']
    subcategoria = data['subcategoria']
    tipo_ticket = data['tipo_ticket']
    fecha_creacion = data['fecha_creacion']

    enlace_ticket = f"{FRONTEND_URL}/tickets/{data['ticket_id']}"

    asunto = f"Se ha creado el Ticket {nro_ticket}"
    contenido = template_ticket_creado(nombre_usuario, nro_ticket, titulo_ticket, categoria, subcategoria, tipo_ticket, fecha_creacion, enlace_ticket)

    r, s = enviar_correo(correo, asunto, contenido)

    return r, s

def mail_cambio_estado_ticket_service(data):

    ESTADOS = {
        1: {
            'nombre': 'Abierto',
            'mensaje': 'Tu solicitud ha sido registrada y se encuentra '
                       'disponible en la Mesa de Ayuda.',
            'color': '#25336d'
        },
        2: {
            'nombre': 'Anulado',
            'mensaje': 'Tu solicitud ha sido anulada y ya no continuará '
                       'su proceso de atención.',
            'color': '#b42318'
        },
        3: {
            'nombre': 'Asignado',
            'mensaje': 'Tu solicitud ha sido asignada a un técnico '
                       'para su atención.',
            'color': '#3d4d8a'
        },
        4: {
            'nombre': 'En Gestión',
            'mensaje': 'Un técnico se encuentra trabajando en tu solicitud. '
                       'Te informaremos cuando existan nuevas actualizaciones.',
            'color': '#2563a6'
        },
        5: {
            'nombre': 'Derivado',
            'mensaje': 'Tu solicitud ha sido derivada a otra área '
                       'para continuar con su atención.',
            'color': '#7653a6'
        },
        6: {
            'nombre': 'Resuelto',
            'mensaje': 'Tu solicitud ha sido marcada como resuelta. '
                       'Puedes ingresar al sistema para revisar los detalles.',
            'color': '#21845b'
        },
        7: {
            'nombre': 'Reabierto',
            'mensaje': 'Tu solicitud ha sido reabierta y volverá a '
                       'ser considerada para su atención.',
            'color': '#bd7918'
        },
        8: {
            'nombre': 'Cerrado',
            'mensaje': 'Tu solicitud ha sido cerrada. '
                       'Puedes consultar su información e historial '
                       'desde el Sistema MDA.',
            'color': '#64748b'
        }
    }

    try:
        nombre_usuario = data['nombre_usuario']
        correo = data['correo']

        ticket_id = data['ticket_id']
        nro_ticket = data['nro_ticket']
        titulo_ticket = data['titulo_ticket']

        estado_anterior_id = int(data['estado_anterior_id'])
        estado_nuevo_id = int(data['estado_nuevo_id'])

        if estado_anterior_id == estado_nuevo_id:
            return {
                'Mensaje': 'El estado del ticket no ha cambiado.'
            }, 200

        if estado_nuevo_id not in ESTADOS:
            return {
                'Mensaje': 'El estado indicado no es válido.'
            }, 400

        estado_anterior = ESTADOS.get(
            estado_anterior_id,
            {'nombre': 'Sin información'}
        )['nombre']

        estado_actual = ESTADOS[estado_nuevo_id]

        fecha_cambio = data.get('fecha_cambio', '')

        observacion = data.get('observacion')

        enlace_ticket = (
            f"{FRONTEND_URL.rstrip('/')}/tickets/{ticket_id}"
        )

        asunto = (
            f"Actualización del Ticket {nro_ticket}: "
            f"{estado_actual['nombre']}"
        )

        contenido = template_cambio_estado_ticket(
            nombre_usuario=nombre_usuario,
            nro_ticket=nro_ticket,
            titulo_ticket=titulo_ticket,
            estado_anterior=estado_anterior,
            estado_nuevo=estado_actual['nombre'],
            mensaje_estado=estado_actual['mensaje'],
            fecha_cambio=fecha_cambio,
            enlace_ticket=enlace_ticket,
            observacion=observacion,
            color_estado=estado_actual['color']
        )

        return enviar_correo(correo, asunto, contenido)

    except KeyError as e:
        return {
            'Mensaje': 'Falta información para enviar la notificación.',
            'Error': str(e)
        }, 400

    except (TypeError, ValueError) as e:
        return {
            'Mensaje': 'Los datos proporcionados no son válidos.',
            'Error': str(e)
        }, 400

    except Exception as e:
        return {
            'Mensaje': 'Error al procesar la notificación.',
            'Error': str(e)
        }, 500
