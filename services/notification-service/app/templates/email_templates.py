from html import escape

COLOR_PRIMARIO = "#25336d"
COLOR_SECUNDARIO = "#3d4d8a"
COLOR_TEXTO = "#26324b"
COLOR_TEXTO_SUAVE = "#65708a"
COLOR_FONDO = "#f3f5fa"
COLOR_PANEL = "#f0f2fa"
COLOR_BORDE = "#dce1ee"
COLOR_BLANCO = "#ffffff"

def _e(valor):
    """Escapa valores dinámicos para insertarlos de forma segura en HTML."""
    return escape(str(valor if valor is not None else ""), quote=True)

def _base_email(titulo, contenido):
    """Estructura común para mantener consistencia entre los correos."""
    return f"""\
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="color-scheme" content="light">
    <title>{_e(titulo)}</title>
</head>
<body style="margin:0; padding:0; background-color:{COLOR_FONDO}; font-family:Arial, Helvetica, sans-serif; color:{COLOR_TEXTO};">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
           bgcolor="{COLOR_FONDO}" style="width:100%; background-color:{COLOR_FONDO}; padding:32px 12px;">
        <tr>
            <td align="center">
                <table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0"
                       style="width:100%; max-width:600px; background-color:{COLOR_BLANCO}; border:1px solid {COLOR_BORDE}; border-radius:10px; overflow:hidden;">

                    <tr>
                        <td bgcolor="{COLOR_PRIMARIO}"
                            style="padding:25px 34px; background-color:{COLOR_PRIMARIO};">
                            <div style="font-size:21px; line-height:1.3; font-weight:bold; color:{COLOR_BLANCO}; letter-spacing:0.2px;">
                                Sistema MDA
                            </div>
                            <div style="margin-top:5px; font-size:13px; line-height:1.5; color:#dce2f7;">
                                Mesa de Ayuda
                            </div>
                        </td>
                    </tr>

                    <tr>
                        <td style="padding:34px 36px;">
                            {contenido}
                        </td>
                    </tr>

                    <tr>
                        <td bgcolor="#f8f9fc"
                            style="padding:19px 30px; background-color:#f8f9fc; border-top:1px solid {COLOR_BORDE}; text-align:center;">
                            <p style="margin:0; color:{COLOR_TEXTO_SUAVE}; font-size:12px; line-height:1.6;">
                                Mensaje automático del Sistema MDA.
                                <br>
                                Por favor, no respondas directamente a este correo.
                            </p>
                        </td>
                    </tr>

                </table>
            </td>
        </tr>
    </table>
</body>
</html>
"""


def _boton(texto, url):
    """Botón basado en tablas para mejorar su compatibilidad con clientes de correo."""
    return f"""
<table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center"
       style="margin:26px auto 0 auto;">
    <tr>
        <td align="center" bgcolor="{COLOR_PRIMARIO}"
            style="background-color:{COLOR_PRIMARIO}; border-radius:6px;">
            <a href="{_e(url)}" target="_blank" role="button"
               style="display:inline-block; padding:14px 30px; border:1px solid {COLOR_PRIMARIO}; border-radius:6px; background-color:{COLOR_PRIMARIO}; color:#ffffff; font-family:Arial, Helvetica, sans-serif; font-size:14px; line-height:1.2; font-weight:bold; text-decoration:none; text-align:center;">
                {_e(texto)}
            </a>
        </td>
    </tr>
</table>
"""


def _enlace_alternativo(url):
    return f"""
<p style="margin:25px 0 0 0; color:{COLOR_TEXTO_SUAVE}; font-size:12px; line-height:1.6; text-align:center;">
    Si el botón no funciona, copia y pega este enlace en tu navegador:
</p>
<p style="margin:7px 0 0 0; font-size:12px; line-height:1.5; text-align:center; word-break:break-all;">
    <a href="{_e(url)}" target="_blank"
       style="color:{COLOR_SECUNDARIO}; text-decoration:underline;">
        {_e(url)}
    </a>
</p>
"""


def prueba_mail():
    return "PRUEBA CORREO ENVIADO"


def template_ticket_creado(
    nombre_usuario,
    nro_ticket,
    titulo_ticket,
    categoria,
    subcategoria,
    tipo_ticket,
    fecha_creacion,
    enlace_ticket
):
    contenido = f"""
<h1 style="margin:0 0 16px 0; color:{COLOR_PRIMARIO}; font-size:23px; line-height:1.3; font-weight:bold;">
    Tu solicitud fue registrada
</h1>

<p style="margin:0 0 13px 0; color:{COLOR_TEXTO}; font-size:14px; line-height:1.7;">
    Hola <strong>{_e(nombre_usuario)}</strong>,
</p>

<p style="margin:0 0 24px 0; color:{COLOR_TEXTO_SUAVE}; font-size:14px; line-height:1.7;">
    Recibimos tu solicitud y ya se encuentra registrada en la Mesa de Ayuda.
    Te compartimos los datos principales para que puedas identificarla y consultar
    su avance cuando lo necesites.
</p>

<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
       style="width:100%; margin:0 0 20px 0; border:1px solid {COLOR_BORDE}; border-radius:8px; background-color:{COLOR_PANEL};">
    <tr>
        <td style="padding:20px 21px;">
            <p style="margin:0 0 5px 0; color:{COLOR_TEXTO_SUAVE}; font-size:11px; line-height:1.4; text-transform:uppercase; letter-spacing:0.7px;">
                Número de ticket
            </p>
            <p style="margin:0 0 19px 0; color:{COLOR_PRIMARIO}; font-size:21px; line-height:1.3; font-weight:bold;">
                #{_e(nro_ticket)}
            </p>

            <p style="margin:0 0 5px 0; color:{COLOR_TEXTO_SUAVE}; font-size:11px; line-height:1.4; text-transform:uppercase; letter-spacing:0.7px;">
                Asunto
            </p>
            <p style="margin:0 0 19px 0; color:{COLOR_TEXTO}; font-size:15px; line-height:1.5; font-weight:bold;">
                {_e(titulo_ticket)}
            </p>

            <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                <tr>
                    <td width="50%" valign="top" style="padding:0 10px 15px 0;">
                        <p style="margin:0 0 4px 0; color:{COLOR_TEXTO_SUAVE}; font-size:11px;">Categoría</p>
                        <p style="margin:0; color:{COLOR_TEXTO}; font-size:13px; line-height:1.5; font-weight:bold;">{_e(categoria)}</p>
                    </td>
                    <td width="50%" valign="top" style="padding:0 0 15px 10px;">
                        <p style="margin:0 0 4px 0; color:{COLOR_TEXTO_SUAVE}; font-size:11px;">Subcategoría</p>
                        <p style="margin:0; color:{COLOR_TEXTO}; font-size:13px; line-height:1.5; font-weight:bold;">{_e(subcategoria)}</p>
                    </td>
                </tr>
                <tr>
                    <td colspan="2" valign="top">
                        <p style="margin:0 0 4px 0; color:{COLOR_TEXTO_SUAVE}; font-size:11px;">Tipo de solicitud</p>
                        <p style="margin:0; color:{COLOR_TEXTO}; font-size:13px; line-height:1.5; font-weight:bold;">{_e(tipo_ticket)}</p>
                    </td>
                </tr>
            </table>
        </td>
    </tr>
</table>

<p style="margin:0; padding:13px 15px; border-left:3px solid {COLOR_SECUNDARIO}; background-color:#f8f9fc; color:{COLOR_TEXTO_SUAVE}; font-size:12px; line-height:1.6;">
    Registrado el <strong style="color:{COLOR_TEXTO};">{_e(fecha_creacion)}</strong>.
    Puedes ingresar al sistema para revisar el estado y las actualizaciones de tu solicitud.
</p>

{_boton("Ver mi ticket", enlace_ticket)}
{_enlace_alternativo(enlace_ticket)}
"""
    return _base_email("Confirmación de ticket", contenido)


def template_register(nombre_usuario, correo, password, enlace_login):
    contenido = f"""
<h1 style="margin:0 0 16px 0; color:{COLOR_PRIMARIO}; font-size:23px; line-height:1.3; font-weight:bold;">
    Tu cuenta ya está lista
</h1>

<p style="margin:0 0 13px 0; color:{COLOR_TEXTO}; font-size:14px; line-height:1.7;">
    Hola <strong>{_e(nombre_usuario)}</strong>,
</p>

<p style="margin:0 0 24px 0; color:{COLOR_TEXTO_SUAVE}; font-size:14px; line-height:1.7;">
    Se ha habilitado tu acceso a la Mesa de Ayuda. A continuación encontrarás
    los datos que necesitas para iniciar sesión.
</p>

<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
       style="width:100%; margin:0 0 20px 0; border:1px solid {COLOR_BORDE}; border-radius:8px; background-color:{COLOR_PANEL};">
    <tr>
        <td style="padding:20px 21px;">
            <p style="margin:0 0 5px 0; color:{COLOR_TEXTO_SUAVE}; font-size:11px; text-transform:uppercase; letter-spacing:0.6px;">
                Correo electrónico
            </p>
            <p style="margin:0 0 19px 0; color:{COLOR_PRIMARIO}; font-size:15px; line-height:1.5; font-weight:bold; word-break:break-word;">
                {_e(correo)}
            </p>

            <p style="margin:0 0 5px 0; color:{COLOR_TEXTO_SUAVE}; font-size:11px; text-transform:uppercase; letter-spacing:0.6px;">
                Contraseña temporal
            </p>
            <p style="margin:0; color:{COLOR_PRIMARIO}; font-size:17px; line-height:1.5; font-weight:bold; letter-spacing:0.4px; word-break:break-word;">
                {_e(password)}
            </p>
        </td>
    </tr>
</table>

<p style="margin:0; padding:13px 15px; border-left:3px solid {COLOR_SECUNDARIO}; background-color:#f8f9fc; color:{COLOR_TEXTO_SUAVE}; font-size:12px; line-height:1.6;">
    Por seguridad, te recomendamos cambiar la contraseña temporal después de ingresar por primera vez.
</p>

{_boton("Ingresar al sistema", enlace_login)}
{_enlace_alternativo(enlace_login)}
"""
    return _base_email("Acceso al Sistema MDA", contenido)


def template_cambio_contraseña(nombre_usuario, url_cambio):
    contenido = f"""
<h1 style="margin:0 0 16px 0; color:{COLOR_PRIMARIO}; font-size:23px; line-height:1.3; font-weight:bold;">
    Cambio de contraseña
</h1>

<p style="margin:0 0 13px 0; color:{COLOR_TEXTO}; font-size:14px; line-height:1.7;">
    Hola <strong>{_e(nombre_usuario)}</strong>,
</p>

<p style="margin:0 0 14px 0; color:{COLOR_TEXTO_SUAVE}; font-size:14px; line-height:1.7;">
    Recibimos una solicitud para restablecer la contraseña de tu cuenta del Sistema MDA.
</p>

<p style="margin:0; color:{COLOR_TEXTO_SUAVE}; font-size:14px; line-height:1.7;">
    Si realizaste esta solicitud, utiliza el siguiente botón para definir una nueva contraseña.
</p>

{_boton("Crear nueva contraseña", url_cambio)}

<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
       style="width:100%; margin-top:28px; border:1px solid {COLOR_BORDE}; border-left:3px solid {COLOR_SECUNDARIO}; background-color:{COLOR_PANEL};">
    <tr>
        <td style="padding:14px 16px;">
            <p style="margin:0; color:{COLOR_TEXTO_SUAVE}; font-size:12px; line-height:1.6;">
                <strong style="color:{COLOR_PRIMARIO};">Ten en cuenta:</strong>
                el enlace es temporal y solo puede utilizarse una vez.
                Si no solicitaste este cambio, puedes ignorar este correo.
            </p>
        </td>
    </tr>
</table>

{_enlace_alternativo(url_cambio)}
"""
    return _base_email("Restablecer contraseña - Sistema MDA", contenido)

def template_cambio_estado_ticket(
    nombre_usuario,
    nro_ticket,
    titulo_ticket,
    estado_anterior,
    estado_nuevo,
    mensaje_estado,
    fecha_cambio,
    enlace_ticket,
    observacion=None,
    color_estado="#25336d"
):
    nombre_usuario = escape(str(nombre_usuario or ""), quote=True)
    nro_ticket = escape(str(nro_ticket or ""), quote=True)
    titulo_ticket = escape(str(titulo_ticket or ""), quote=True)
    estado_anterior = escape(str(estado_anterior or ""), quote=True)
    estado_nuevo = escape(str(estado_nuevo or ""), quote=True)
    mensaje_estado = escape(str(mensaje_estado or ""), quote=True)
    fecha_cambio = escape(str(fecha_cambio or ""), quote=True)
    enlace_ticket = escape(str(enlace_ticket or ""), quote=True)

    observacion_html = ""

    if observacion and str(observacion).strip():
        observacion_texto = escape(str(observacion), quote=True)
        observacion_texto = observacion_texto.replace("\n", "<br>")

        observacion_html = f"""
        <table role="presentation" width="100%" cellpadding="0"
               cellspacing="0" border="0"
               style="margin-top:20px; background-color:#f0f2fa;
                      border:1px solid #dce1ee; border-radius:7px;">
            <tr>
                <td style="padding:16px 18px;">
                    <p style="margin:0 0 7px 0; color:#65708a;
                              font-size:11px; font-weight:bold;
                              text-transform:uppercase;">
                        Observación
                    </p>
                    <p style="margin:0; color:#26324b;
                              font-size:13px; line-height:1.6;">
                        {observacion_texto}
                    </p>
                </td>
            </tr>
        </table>
        """

    return f"""
    <!DOCTYPE html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Actualización de ticket</title>
    </head>

    <body style="margin:0; padding:0; background-color:#f3f5fa;
                 font-family:Arial, Helvetica, sans-serif; color:#26324b;">

        <table role="presentation" width="100%" cellpadding="0"
               cellspacing="0" border="0"
               style="padding:32px 12px; background-color:#f3f5fa;">
            <tr>
                <td align="center">

                    <table role="presentation" width="600"
                           cellpadding="0" cellspacing="0" border="0"
                           style="width:100%; max-width:600px;
                                  background-color:#ffffff;
                                  border:1px solid #dce1ee;
                                  border-radius:10px; overflow:hidden;">

                        <!-- ENCABEZADO -->
                        <tr>
                            <td style="padding:25px 34px;
                                       background-color:#25336d;">
                                <div style="font-size:21px; font-weight:bold;
                                            color:#ffffff;">
                                    Sistema MDA
                                </div>
                                <div style="margin-top:5px; font-size:13px;
                                            color:#dce2f7;">
                                    Mesa de Ayuda
                                </div>
                            </td>
                        </tr>

                        <!-- CONTENIDO -->
                        <tr>
                            <td style="padding:34px 36px;">

                                <h1 style="margin:0 0 16px 0;
                                           color:#25336d; font-size:23px;">
                                    Actualización de tu solicitud
                                </h1>

                                <p style="margin:0 0 15px 0;
                                          font-size:14px; line-height:1.7;">
                                    Hola <strong>{nombre_usuario}</strong>,
                                </p>

                                <p style="margin:0 0 24px 0;
                                          color:#65708a; font-size:14px;
                                          line-height:1.7;">
                                    Te informamos que tu solicitud ha tenido
                                    una actualización en la Mesa de Ayuda.
                                    A continuación encontrarás los detalles.
                                </p>

                                <!-- ESTADO ACTUAL -->
                                <table role="presentation" width="100%"
                                       cellpadding="0" cellspacing="0"
                                       border="0"
                                       style="background-color:#f0f2fa;
                                              border:1px solid #dce1ee;
                                              border-radius:8px;">
                                    <tr>
                                        <td style="padding:20px;">

                                            <p style="margin:0 0 7px 0;
                                                      color:#65708a;
                                                      font-size:11px;
                                                      text-transform:uppercase;
                                                      letter-spacing:0.6px;">
                                                Ticket #{nro_ticket}
                                            </p>

                                            <p style="margin:0 0 20px 0;
                                                      color:#25336d;
                                                      font-size:16px;
                                                      font-weight:bold;
                                                      line-height:1.5;">
                                                {titulo_ticket}
                                            </p>

                                            <p style="margin:0 0 7px 0;
                                                      color:#65708a;
                                                      font-size:11px;">
                                                Estado anterior
                                            </p>

                                            <p style="margin:0 0 17px 0;
                                                      color:#26324b;
                                                      font-size:13px;">
                                                {estado_anterior}
                                            </p>

                                            <p style="margin:0 0 7px 0;
                                                      color:#65708a;
                                                      font-size:11px;">
                                                Estado actual
                                            </p>

                                            <span style="display:inline-block;
                                                         padding:7px 13px;
                                                         border-radius:5px;
                                                         background-color:{color_estado};
                                                         color:#ffffff;
                                                         font-size:13px;
                                                         font-weight:bold;">
                                                {estado_nuevo}
                                            </span>

                                        </td>
                                    </tr>
                                </table>

                                <!-- MENSAJE -->
                                <table role="presentation" width="100%"
                                       cellpadding="0" cellspacing="0"
                                       border="0" style="margin-top:20px;">
                                    <tr>
                                        <td style="padding:14px 16px;
                                                   border-left:3px solid {color_estado};
                                                   background-color:#f8f9fc;">
                                            <p style="margin:0;
                                                      color:#26324b;
                                                      font-size:13px;
                                                      line-height:1.6;">
                                                {mensaje_estado}
                                            </p>
                                        </td>
                                    </tr>
                                </table>

                                {observacion_html}

                                <p style="margin:20px 0 0 0;
                                          color:#65708a;
                                          font-size:12px;">
                                    Fecha de actualización:
                                    <strong style="color:#26324b;">
                                        {fecha_cambio}
                                    </strong>
                                </p>

                                <!-- BOTÓN -->
                                <table role="presentation" cellpadding="0"
                                       cellspacing="0" border="0"
                                       align="center"
                                       style="margin:28px auto 0 auto;">
                                    <tr>
                                        <td align="center"
                                            bgcolor="#25336d"
                                            style="background-color:#25336d;
                                                   border-radius:6px;">
                                            <a href="{enlace_ticket}"
                                               target="_blank"
                                               style="display:inline-block;
                                                      padding:14px 30px;
                                                      color:#ffffff;
                                                      font-size:14px;
                                                      font-weight:bold;
                                                      text-decoration:none;
                                                      border-radius:6px;">
                                                Ver mi ticket
                                            </a>
                                        </td>
                                    </tr>
                                </table>

                                <p style="margin:25px 0 7px 0;
                                          color:#65708a;
                                          font-size:12px;
                                          text-align:center;">
                                    Si el botón no funciona, copia y pega
                                    el siguiente enlace en tu navegador:
                                </p>

                                <p style="margin:0; font-size:12px;
                                          line-height:1.5;
                                          text-align:center;
                                          word-break:break-all;">
                                    <a href="{enlace_ticket}"
                                       target="_blank"
                                       style="color:#3d4d8a;">
                                        {enlace_ticket}
                                    </a>
                                </p>

                            </td>
                        </tr>

                        <!-- PIE -->
                        <tr>
                            <td style="padding:19px 30px;
                                       background-color:#f8f9fc;
                                       border-top:1px solid #dce1ee;
                                       text-align:center;">
                                <p style="margin:0; color:#65708a;
                                          font-size:12px; line-height:1.6;">
                                    Mensaje automático del Sistema MDA.
                                    <br>
                                    Por favor, no respondas directamente
                                    a este correo.
                                </p>
                            </td>
                        </tr>

                    </table>
                </td>
            </tr>
        </table>

    </body>
    </html>
    """
