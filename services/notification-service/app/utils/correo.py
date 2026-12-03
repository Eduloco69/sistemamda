"""Envío de correos por SMTP (configuración en SMTP_* y MAIL_FROM del .env)."""
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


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
