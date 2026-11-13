import logging
import math
import os
import re
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timedelta
from io import BytesIO
from flask import Response
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

import bcrypt
import pyodbc
import requests

from app.database.connection import get_connection
from app.utils.audit import registrar_log, registrar_log_aparte
from app.utils.login_security import (
    LOCK_MINUTES,
    MAX_LOGIN_ATTEMPTS,
    limpiar_bloqueo,
    registrar_fallo_login,
    registrar_intento_login,
)
from app.utils.password_gen import password_generator
from app.utils.password_history import guardar_password_historial, password_en_historial
from app.utils.password_val import password_check
from app.utils.token_change_pass import gen_token, hash_token
from app.utils.valida_rut import validar_rut
from shared.app.auth.jwt_handler import generate_token

logger = logging.getLogger(__name__)

MAIL_SERVICE = f"{os.environ['NOTIFICATION_SERVICE']}/mail"

T_USUARIO = "[MesaDeAyuda].[dbo].[usuario]"
T_TOKEN = "[MesaDeAyuda].[dbo].[TokenChangePass]"
T_ROL_PERMISO = "[MesaDeAyuda].[dbo].[rolPermiso]"
T_PERMISOS = "[MesaDeAyuda].[dbo].[permisos]"
T_DEPARTAMENTO = "[MesaDeAyuda].[dbo].[departamento]"
T_ROL = "[MesaDeAyuda].[dbo].[rol]"
T_MODALIDAD = "[MesaDeAyuda].[dbo].[modalidad]"
T_COMUNAS = "[MesaDeAyuda].[dbo].[comunas]"
T_LOG = "[MesaDeAyuda].[dbo].[logSistema]"
T_INTENTO_LOGIN = "[MesaDeAyuda].[dbo].[intentoLogin]"

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_PASSWORD_ATTEMPTS = 20
BCRYPT_MAX_BYTES = 72

LOGIN_BLOCKED_STATUS = 401

PERMISO_REPORTE_USUARIOS = "GESTIONAR_USUARIOS"
PERMISO_REPORTE_AUDITORIA = "VER_AUDITORIA"

MIME_XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
LIMITE_REPORTE = 100_000
MAX_DIAS_REPORTE = 31
EXCEL_MAX_CHARS = 32_000

MOTIVOS_FALLO = {
    'CLAVE_INCORRECTA': 'Clave incorrecta',
    'USUARIO_INEXISTENTE': 'Usuario inexistente',
    'USUARIO_INACTIVO': 'Usuario inactivo',
    'CUENTA_BLOQUEADA': 'Cuenta bloqueada',
}

_DUMMY_HASH = bcrypt.hashpw(b"dummy-password", bcrypt.gensalt()).decode()

_mail_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="mail")


class ServiceError(Exception):
    def __init__(self, body: dict, status: int):
        super().__init__(body.get("Mensaje") or body.get("Error"))
        self.body = body
        self.status = status


@contextmanager
def db_cursor():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        try:
            yield cursor
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()
    finally:
        conn.close()


def _send_mail(endpoint: str, body: dict, descripcion: str) -> None:
    try:
        resp = requests.post(f"{MAIL_SERVICE}/{endpoint}", json=body, timeout=10)
        resp.raise_for_status()
        logger.info("Correo '%s' enviado (status %s)", descripcion, resp.status_code)
    except requests.RequestException:
        logger.exception("Falló el envío del correo '%s'", descripcion)


def _send_mail_async(endpoint: str, body: dict, descripcion: str) -> None:
    _mail_executor.submit(_send_mail, endpoint, body, descripcion)


def _generate_valid_password() -> str:
    for _ in range(MAX_PASSWORD_ATTEMPTS):
        password = password_generator()
        if password_check(password):
            return password
    raise RuntimeError("No se pudo generar una contraseña válida")


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def _verify_password(password: str, stored_hash: str) -> bool:
    pw = password.encode()
    if len(pw) > BCRYPT_MAX_BYTES:
        return False
    return bcrypt.checkpw(pw, stored_hash.encode())


def _respuesta_bloqueo(segundos=None):
    minutos = LOCK_MINUTES if segundos is None else max(1, math.ceil(segundos / 60))
    return {
        "Error": f"Cuenta bloqueada temporalmente por intentos fallidos. "
                 f"Intente nuevamente en {minutos} minuto(s)"
    }, LOGIN_BLOCKED_STATUS


def _create_reset_token(cursor, user_id) -> str:
    cursor.execute(
        f"""
        UPDATE {T_TOKEN}
        SET fechaExpiracion = GETDATE()
        WHERE usuarioId = ? AND usado = 0 AND fechaExpiracion > GETDATE()
        """,
        (user_id,),
    )
    token, token_hash = gen_token()
    cursor.execute(
        f"""
        INSERT INTO {T_TOKEN} (usuarioId, tokenHash, fechaCreacion, fechaExpiracion)
        VALUES (?, ?, GETDATE(), DATEADD(MI, 30, GETDATE()))
        """,
        (user_id, token_hash),
    )
    if cursor.rowcount != 1:
        raise ServiceError({"Mensaje": "No se logró crear token"}, 400)
    return token


def _fetch_token(cursor, token_hash):
    cursor.execute(
        f"""
        SELECT usuarioId, usado, fechaUso,
               CASE WHEN fechaExpiracion <= GETDATE() THEN 1 ELSE 0 END AS expirado
        FROM {T_TOKEN}
        WHERE tokenHash = ?
        """,
        (token_hash,),
    )
    return cursor.fetchone()


def _token_error(row):
    if row is None:
        return {"Mensaje": "Token no valido"}, 404
    if row.expirado:
        return {"Mensaje": "Token expirado"}, 406
    if row.usado or row.fechaUso is not None:
        return {"Mensaje": "Token usado"}, 406
    return None


def _validate_registro(data: dict) -> list[str]:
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


def register_user(data, actor_id=None):
    data = data or {}
    errors = _validate_registro(data)
    if errors:
        return {"Mensaje": "Datos inválidos", "errores": errors}, 400

    nombre = data["userNom"].strip()
    rut = data["rut"].strip().upper()
    correo = data["userMail"].strip().lower()
    ap_mat = data.get("userApMat")
    ap_mat = ap_mat.strip() or None if isinstance(ap_mat, str) else None

    if not validar_rut(rut):
        return {
            'Mensaje': 'El Rut ingresado no es valido'
        }, 406

    try:
        password = _generate_valid_password()
        hashed_pw = _hash_password(password)
    except Exception:
        logger.exception("Error generando credenciales")
        return {"Mensaje": "Error con la creación del usuario"}, 500

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f"""
                INSERT INTO {T_USUARIO}
                    ([userNom], [userRut], [userApPat], [userApMat], [userMail],
                     [userTelMovil], [userTelFijo], [modalidad], [direccion], [comuna], [departamentoId],
                     [password], [rolId], [changePassFlg], [ActiveFlg])
                OUTPUT INSERTED.userId
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 1)
                """,
                (
                    nombre,
                    rut,
                    data["userApPat"].strip(),
                    ap_mat,
                    correo,
                    data.get("userTelMovil"),
                    data.get("userTelFijo"),
                    data.get("modalidad"),
                    data.get("direccion"),
                    data.get("comuna"),
                    data["departamento"],
                    hashed_pw,
                    data["rol"],
                ),
            )
            nuevo_id = cursor.fetchone()[0]

            guardar_password_historial(cursor, nuevo_id, hashed_pw, "CREACION", actor_id)
            registrar_log(
                cursor, "USUARIO", "USUARIO_CREAR",
                usuario_id=actor_id, entidad="usuario", entidad_id=nuevo_id,
                datos_nuevos={
                    "userNom": nombre, "rut": rut, "userMail": correo,
                    "departamento": data["departamento"], "rol": data["rol"],
                },
            )
    except pyodbc.IntegrityError:
        logger.warning("Violación de integridad al crear usuario %s", correo)
        registrar_log_aparte(
            "USUARIO", "USUARIO_CREAR", usuario_id=actor_id, entidad="usuario",
            resultado="ERROR",
            mensaje_error="Violación de integridad (usuario duplicado o referencias inválidas)",
            datos_nuevos={"rut": rut, "userMail": correo},
        )
        return {
            "Mensaje": "El usuario ya existe o los datos referenciados no son válidos"
        }, 409
    except Exception:
        logger.exception("Error al crear usuario %s", correo)
        registrar_log_aparte(
            "USUARIO", "USUARIO_CREAR", usuario_id=actor_id, entidad="usuario",
            resultado="ERROR", mensaje_error="Error interno al crear usuario",
            datos_nuevos={"rut": rut, "userMail": correo},
        )
        return {"Mensaje": "Error con la creación del usuario"}, 500

    _send_mail_async(
        "registro",
        {"nombre_usuario": nombre, "correo": correo, "password": password},
        "registro",
    )

    return {"message": "Usuario creado", "responseMail": {"status": "en cola"}}, 200


def login_user(data):
    data = data or {}
    email = data.get("email")
    password = data.get("password")

    if not isinstance(email, str) or not isinstance(password, str) or not email or not password:
        return {"Error": "Credenciales inválidas"}, 400

    email = email.strip()

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f"""
                SELECT userId, userMail, password, rolId, ActiveFlg, changePassFlg,
                       bloqueadoHasta,
                       CASE WHEN bloqueadoHasta > GETDATE() THEN 1 ELSE 0 END AS bloqueado,
                       DATEDIFF(SECOND, GETDATE(), bloqueadoHasta) AS segundosBloqueo
                FROM {T_USUARIO}
                WHERE userMail = ?
                """,
                (email,),
            )
            user = cursor.fetchone()

            if not user:
                _verify_password(password, _DUMMY_HASH)
                registrar_intento_login(cursor, None, email, False, "USUARIO_INEXISTENTE")
                return {"Error": "Credenciales inválidas"}, 401

            if user.bloqueado:
                registrar_intento_login(cursor, user.userId, email, False, "CUENTA_BLOQUEADA")
                return _respuesta_bloqueo(user.segundosBloqueo)

            if user.bloqueadoHasta is not None:
                limpiar_bloqueo(cursor, user.userId)

            if not _verify_password(password, user.password):
                bloqueada = registrar_fallo_login(cursor, user.userId)
                registrar_intento_login(cursor, user.userId, email, False, "CLAVE_INCORRECTA")
                if bloqueada:
                    registrar_log(
                        cursor, "AUTH", "CUENTA_BLOQUEADA",
                        usuario_id=user.userId, entidad="usuario", entidad_id=user.userId,
                        resultado="DENEGADO",
                        datos_nuevos={
                            "intentosFallidos": MAX_LOGIN_ATTEMPTS,
                            "minutosBloqueo": LOCK_MINUTES,
                        },
                    )
                    return _respuesta_bloqueo()
                return {"Error": "Credenciales inválidas"}, 401

            if not bool(user.ActiveFlg):
                registrar_intento_login(cursor, user.userId, email, False, "USUARIO_INACTIVO")
                return {"Error": "Usuario no vigente en sistema"}, 401

            # Credenciales correctas
            registrar_intento_login(cursor, user.userId, email, True)
            limpiar_bloqueo(cursor, user.userId)

            if bool(user.changePassFlg):
                token = _create_reset_token(cursor, user.userId)
                return {
                    "Error": "usuario debe cambiar clave",
                    "tokenChangePass": token,
                }, 422

            cursor.execute(
                f"""
                SELECT b.nomPermiso
                FROM {T_ROL_PERMISO} a
                LEFT JOIN {T_PERMISOS} b ON a.permisoId = b.permisoId
                WHERE a.rolId = ?
                """,
                (user.rolId,),
            )
            permisos = [row[0] for row in cursor.fetchall() if row[0]]

        token = generate_token(
            {"userId": user.userId, "userMail": user.userMail, "permisos": permisos}
        )
        return {"token": token}, 200

    except ServiceError as e:
        return e.body, e.status
    except Exception:
        logger.exception("Error en login")
        return {"Error": "Error interno"}, 500


def perfil_user(user_id):
    try:
        with db_cursor() as cursor:
            cursor.execute(
                f"""
                SELECT u.userId, u.userRut, u.userNom, u.userApPat, u.userApMat, u.userMail,
                       u.userTelMovil, u.userTelFijo, u.departamentoId, u.rolId, u.ActiveFlg,
                       u.fechaCreacion, u.fechaTerminoVig, u.changePassFlg,
                       u.modalidad, m.modalidad AS modalidadNombre,
                       u.direccion,
                       u.comuna, c.comuna AS comunaNombre
                FROM {T_USUARIO} u
                LEFT JOIN {T_MODALIDAD} m ON m.modalidadId = u.modalidad
                LEFT JOIN {T_COMUNAS} c ON c.comunaId = u.comuna
                WHERE u.userId = ?
                """,
                (user_id,),
            )
            row = cursor.fetchone()
            if not row:
                return {"Mensaje": "Usuario no encontrado"}, 404
            columns = [c[0] for c in cursor.description]
            return dict(zip(columns, row)), 200
    except Exception:
        logger.exception("Error obteniendo perfil del usuario %s", user_id)
        return {"Mensaje": "Error obteniendo perfil"}, 500


def val_change_pass_service(token):
    try:
        with db_cursor() as cursor:
            row = _fetch_token(cursor, hash_token(token))

        error = _token_error(row)
        if error:
            return error

        return {"Mensaje": "Token Valido", "userId": row.usuarioId}, 200
    except Exception:
        logger.exception("Error validando token")
        return {"Mensaje": "Error validando token"}, 500


def cambiar_contraseña_service(token, data):
    password = (data or {}).get("password")

    if not isinstance(password, str) or not password:
        return {"Mensaje": "Contraseña obligatoria"}, 400
    if len(password.encode()) > BCRYPT_MAX_BYTES or not password_check(password):
        return {"Mensaje": "Contraseña no cumple con politicas de seguridad"}, 422

    token_hash = hash_token(token)
    hashed_pw = _hash_password(password)

    try:
        with db_cursor() as cursor:
            row = _fetch_token(cursor, token_hash)
            error = _token_error(row)
            if error:
                return error
            user_id = row.usuarioId

            if password_en_historial(cursor, user_id, password):
                registrar_log(
                    cursor, "AUTH", "PASSWORD_CAMBIO",
                    usuario_id=user_id, entidad="usuario", entidad_id=user_id,
                    resultado="DENEGADO",
                    mensaje_error="Contraseña coincide con una de las últimas utilizadas",
                )
                return {
                    "Mensaje": "La contraseña no puede ser igual a una de las últimas 3 utilizadas"
                }, 422

            cursor.execute(
                f"""
                UPDATE {T_TOKEN}
                SET usado = 1, fechaUso = GETDATE()
                WHERE tokenHash = ? AND usado = 0 AND fechaUso IS NULL
                  AND fechaExpiracion > GETDATE()
                """,
                (token_hash,),
            )
            if cursor.rowcount != 1:
                error = _token_error(_fetch_token(cursor, token_hash))
                raise ServiceError(*(error or ({"Mensaje": "No se pudo validar Token"}, 400)))

            cursor.execute(
                f"""
                UPDATE {T_USUARIO}
                SET [password] = ?, [changePassFlg] = 0,
                    [intentosFallidos] = 0, [bloqueadoHasta] = NULL
                WHERE userId = ?
                """,
                (hashed_pw, user_id),
            )
            if cursor.rowcount != 1:
                raise ServiceError({"Mensaje": "No se encontró usuario"}, 404)

            guardar_password_historial(cursor, user_id, hashed_pw, "RESET_TOKEN", user_id)

            cursor.execute(
                f"""
                UPDATE {T_TOKEN}
                SET fechaExpiracion = GETDATE()
                WHERE usuarioId = ? AND usado = 0 AND fechaExpiracion > GETDATE()
                """,
                (user_id,),
            )

            registrar_log(
                cursor, "AUTH", "PASSWORD_CAMBIO",
                usuario_id=user_id, entidad="usuario", entidad_id=user_id,
                datos_nuevos={"motivo": "RESET_TOKEN"},
            )

        return {"Mensaje": "Contraseña cambiada con exito"}, 200

    except ServiceError as e:
        return e.body, e.status
    except Exception:
        logger.exception("Error cambiando contraseña")
        return {"Mensaje": "Error cambiando contraseña"}, 500


def recuperar_contraseña_service(mail):
    respuesta_generica = {"Mensaje": "Solicitud procesada"}, 200

    if not isinstance(mail, str) or not EMAIL_RE.match(mail.strip()):
        return {"Mensaje": "Correo inválido"}, 400
    mail = mail.strip()

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f"SELECT userId, userMail, activeFlg, userNom FROM {T_USUARIO} WHERE userMail = ?",
                (mail,),
            )
            user = cursor.fetchone()

            if not user or not bool(user.activeFlg):
                logger.info("Recuperación solicitada para usuario inexistente o inactivo")
                return respuesta_generica

            token = _create_reset_token(cursor, user.userId)
            registrar_log(
                cursor, "AUTH", "PASSWORD_RECUPERACION_SOLICITADA",
                usuario_id=user.userId, entidad="usuario", entidad_id=user.userId,
            )

        _send_mail_async(
            "cambio-contraseña",
            {"nombre_usuario": user.userNom, "token": token, "correo": user.userMail},
            "cambio-contraseña",
        )
        return respuesta_generica

    except ServiceError as e:
        return e.body, e.status
    except Exception:
        logger.exception("Error solicitando cambio de contraseña")
        return {"Mensaje": "Error solicitando cambio de contraseña"}, 500


def buscar_usuario_service(rut, mail, permisos, actor_id=None):
    if not 'GESTIONAR_USUARIOS' in permisos:
        registrar_log_aparte(
            "USUARIO", "USUARIO_BUSCAR", usuario_id=actor_id, entidad="usuario",
            resultado="DENEGADO", mensaje_error="Sin permiso GESTIONAR_USUARIOS",
        )
        return {
            'Mensaje': 'Usuario sin privilegios'
        }, 401
    sql = f"SELECT [userId] FROM {T_USUARIO} "

    if rut is not None:
        busqueda = rut
        sql += "WHERE userRut = ?"
    elif mail is not None:
        busqueda = mail
        sql += "WHERE userMail = ?"
    else:
        return {
            'Mensaje': 'Error validando datos'
        }, 406

    try:
        with db_cursor() as cursor:
            cursor.execute(sql, (busqueda,))
            row = cursor.fetchone()
            if not row:
                return {'Mensaje': 'Usuario no encontrado'}, 404
            user, s = perfil_user(row[0])

            return user, s

    except Exception:
        logger.exception("Error obteniendo perfil del usuario %s", busqueda)
        return {"Mensaje": "Error obteniendo perfil"}, 500


def modificar_usuario_service(user_id, data, permisos, actor_id=None):
    if 'MODIFICAR_USUARIOS' not in permisos:
        registrar_log_aparte(
            "USUARIO", "USUARIO_MODIFICAR", usuario_id=actor_id, entidad="usuario",
            entidad_id=user_id, resultado="DENEGADO",
            mensaje_error="Sin permiso MODIFICAR_USUARIOS",
        )
        return {
            'Mensaje': 'Usuario sin privilegios'
        }, 403

    if not isinstance(data, dict) or not data:
        return {
            'Mensaje': 'Debe enviar al menos un campo para modificar'
        }, 400

    campos_permitidos = {
        'rut': 'userRut',
        'userNom': 'userNom',
        'userApPat': 'userApPat',
        'userApMat': 'userApMat',
        'userMail': 'userMail',
        'telMovil': 'userTelMovil',
        'telFijo': 'userTelFijo',
        'departamento': 'departamentoId',
        'rol': 'rolId',
        'activo': 'activeFlg',
        'modalidad': 'modalidad',
        'direccion': 'direccion',
        'comuna': 'comuna'
    }

    campos = {
        columna: data[clave]
        for clave, columna in campos_permitidos.items()
        if clave in data
    }

    if not campos:
        return {
            'Mensaje': 'No se recibieron campos válidos para modificar'
        }, 400

    if 'rut' in data:
        rut = data['rut']

        if not rut or not validar_rut(rut):
            return {
                'Mensaje': 'El RUT ingresado no es válido'
            }, 400

    asignaciones = ', '.join(
        f'[{columna}] = ?'
        for columna in campos
    )

    sql = f"""
        UPDATE {T_USUARIO}
        SET {asignaciones}
        WHERE [userId] = ?
    """

    valores = list(campos.values())
    valores.append(user_id)

    columnas_sql = ', '.join(f'[{columna}]' for columna in campos)

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f"SELECT {columnas_sql} FROM {T_USUARIO} WHERE [userId] = ?",
                (user_id,),
            )
            previo = cursor.fetchone()
            if not previo:
                return {
                    'Mensaje': 'Usuario no encontrado'
                }, 404
            anteriores = dict(zip(campos.keys(), previo))

            cursor.execute(sql, valores)

            if cursor.rowcount == 0:
                return {
                    'Mensaje': 'Usuario no encontrado'
                }, 404

            registrar_log(
                cursor, "USUARIO", "USUARIO_MODIFICAR",
                usuario_id=actor_id, entidad="usuario", entidad_id=user_id,
                datos_anteriores=anteriores, datos_nuevos=campos,
            )

        return {
            'Mensaje': 'Usuario modificado correctamente'
        }, 200

    except pyodbc.IntegrityError:
        logger.warning(
            'Error de integridad al modificar usuario %s',
            user_id
        )
        registrar_log_aparte(
            "USUARIO", "USUARIO_MODIFICAR", usuario_id=actor_id, entidad="usuario",
            entidad_id=user_id, resultado="ERROR", mensaje_error="Violación de integridad",
            datos_nuevos=campos,
        )
        return {
            'Mensaje': 'No se pudo modificar el usuario; '
                       'revise el correo, RUT y las referencias relacionadas'
        }, 409

    except Exception:
        logger.exception(
            'Error modificando al usuario %s',
            user_id
        )
        registrar_log_aparte(
            "USUARIO", "USUARIO_MODIFICAR", usuario_id=actor_id, entidad="usuario",
            entidad_id=user_id, resultado="ERROR", mensaje_error="Error interno",
            datos_nuevos=campos,
        )
        return {
            'Mensaje': 'Error interno modificando al usuario'
        }, 500


def obtener_roles_service():
    sql = "SELECT [rolId] ,[rolGlosa] FROM [MesaDeAyuda].[dbo].[rol]"

    try:
        with db_cursor() as cursor:
            cursor.execute(sql)
            columns = [col[0] for col in cursor.description]
            roles = [
                dict(zip(columns, row))
                for row in cursor.fetchall()
            ]
            return {
                'Mensaje': 'Roles obtenidos correctamente',
                'Roles': roles
            }, 200
    except Exception:
        logger.exception("Error obteniendo los datos")
        return {
            'Mensaje': 'Error obteniendo los datos'
        }, 500


def _nombre_completo_sql(alias):
    return (
        f"NULLIF(LTRIM(RTRIM(CONCAT(COALESCE({alias}.userNom, ''), ' ', "
        f"COALESCE({alias}.userApPat, ''), ' ', COALESCE({alias}.userApMat, '')))), '')"
    )


def _sin_permiso(permiso, accion, entidad, permisos, actor_id):
    """Devuelve None si tiene el permiso; si no, la respuesta de error (y deja log)."""
    if permiso in (permisos or []):
        return None
    registrar_log_aparte(
        "REPORTE", accion, usuario_id=actor_id, entidad=entidad,
        resultado="DENEGADO", mensaje_error=f"Sin permiso {permiso}",
    )
    return {'Mensaje': 'Usuario sin privilegios'}, 403


def _parse_fecha_reporte(valor, nombre):
    if valor is None or not str(valor).strip():
        return None, f'{nombre} es obligatoria'
    try:
        return datetime.strptime(str(valor).strip()[:10], '%Y-%m-%d'), None
    except ValueError:
        return None, f'{nombre} no es válida (use AAAA-MM-DD)'


def _rango_reporte(filtros):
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


def _iterar(cursor, tamano=2000):
    """Lee el resultado por bloques para no cargar todo en memoria."""
    while True:
        bloque = cursor.fetchmany(tamano)
        if not bloque:
            return
        yield from bloque


def _celda_xlsx(ws, valor):
    if isinstance(valor, bool):
        valor = 'Sí' if valor else 'No'

    celda = WriteOnlyCell(ws, value=None)
    if isinstance(valor, str):
        # Quita caracteres de control (ej. en userAgent) que romperían el archivo
        valor = ILLEGAL_CHARACTERS_RE.sub('', valor)[:EXCEL_MAX_CHARS]
        celda.value = valor
        # Siempre texto: un valor como "=HYPERLINK(...)" no se ejecuta como fórmula
        celda.data_type = 's'
    else:
        celda.value = valor
        if isinstance(valor, datetime):
            celda.number_format = 'dd-mm-yyyy hh:mm:ss'
    return celda


def _generar_xlsx(hoja, columnas, filas):
    """
    columnas: lista de (encabezado, ancho). filas: iterable de listas.
    Devuelve (bytes, total_filas). Lanza ServiceError 413 si supera LIMITE_REPORTE.
    """
    wb = Workbook(write_only=True)
    ws = wb.create_sheet(hoja)

    # En modo write_only, columnas y panel congelado se definen antes de escribir filas
    for i, (_, ancho) in enumerate(columnas, start=1):
        ws.column_dimensions[get_column_letter(i)].width = ancho
    ws.freeze_panes = 'A2'

    relleno = PatternFill('solid', start_color='1E4E79')
    encabezado = []
    for titulo, _ in columnas:
        celda = WriteOnlyCell(ws, value=titulo)
        celda.font = Font(bold=True, color='FFFFFF')
        celda.fill = relleno
        encabezado.append(celda)
    ws.append(encabezado)

    total = 0
    for fila in filas:
        total += 1
        if total > LIMITE_REPORTE:
            raise ServiceError({
                'Mensaje': f'El reporte supera los {LIMITE_REPORTE} registros. '
                           'Acote el rango de fechas.'
            }, 413)
        ws.append([_celda_xlsx(ws, valor) for valor in fila])

    ws.auto_filter.ref = f'A1:{get_column_letter(len(columnas))}{total + 1}'

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue(), total


def _respuesta_xlsx(contenido, prefijo):
    nombre = f'{prefijo}_{datetime.now():%Y%m%d_%H%M}.xlsx'
    return Response(
        contenido,
        mimetype=MIME_XLSX,
        headers={'Content-Disposition': f'attachment; filename="{nombre}"'},
    )

def exportar_usuarios_service(permisos, actor_id=None):
    denegado = _sin_permiso(
        PERMISO_REPORTE_USUARIOS, "REPORTE_USUARIOS", "usuario", permisos, actor_id
    )
    if denegado:
        return denegado

    # Nunca se incluye la columna password
    sql = f"""
        SELECT u.userId, u.userRut, u.userNom, u.userApPat, u.userApMat, u.userMail,
               u.userTelMovil, u.userTelFijo,
               d.nombre   AS departamento,
               r.rolGlosa AS rol,
               m.modalidad AS modalidad,
               u.direccion,
               c.comuna   AS comuna,
               u.fechaCreacion, u.fechaTerminoVig,
               u.ActiveFlg, u.changePassFlg, u.intentosFallidos, u.bloqueadoHasta
        FROM {T_USUARIO} u
        LEFT JOIN {T_DEPARTAMENTO} d ON d.departamentoId = u.departamentoId
        LEFT JOIN {T_ROL} r ON r.rolId = u.rolId
        LEFT JOIN {T_MODALIDAD} m ON m.modalidadId = u.modalidad
        LEFT JOIN {T_COMUNAS} c ON c.comunaId = u.comuna
        ORDER BY u.userId
    """
    columnas = [
        ('ID', 8), ('RUT', 13), ('Nombre', 20), ('Apellido paterno', 20),
        ('Apellido materno', 20), ('Correo', 32), ('Teléfono móvil', 16),
        ('Teléfono fijo', 16), ('Departamento', 24), ('Rol', 18),
        ('Modalidad', 16), ('Dirección', 32), ('Comuna', 18),
        ('Fecha creación', 19), ('Fecha término vigencia', 19), ('Activo', 9),
        ('Debe cambiar clave', 12), ('Intentos fallidos', 11), ('Bloqueado hasta', 19),
    ]

    try:
        with db_cursor() as cursor:
            cursor.execute(sql)
            filas = (
                [r.userId, r.userRut, r.userNom, r.userApPat, r.userApMat, r.userMail,
                 r.userTelMovil, r.userTelFijo, r.departamento, r.rol, r.modalidad,
                 r.direccion, r.comuna, r.fechaCreacion, r.fechaTerminoVig,
                 r.ActiveFlg, r.changePassFlg, r.intentosFallidos, r.bloqueadoHasta]
                for r in _iterar(cursor)
            )
            contenido, total = _generar_xlsx('Usuarios', columnas, filas)

            registrar_log(
                cursor, "REPORTE", "REPORTE_USUARIOS",
                usuario_id=actor_id, entidad="usuario",
                datos_nuevos={"registros": total},
            )

        return _respuesta_xlsx(contenido, 'usuarios'), 200

    except ServiceError as e:
        return e.body, e.status
    except Exception:
        logger.exception("Error generando reporte de usuarios")
        registrar_log_aparte(
            "REPORTE", "REPORTE_USUARIOS", usuario_id=actor_id, entidad="usuario",
            resultado="ERROR", mensaje_error="Error interno generando reporte",
        )
        return {'Mensaje': 'Error generando el reporte de usuarios'}, 500

def exportar_logs_service(filtros, permisos, actor_id=None):
    """filtros: fechaDesde y fechaHasta (AAAA-MM-DD), ambas obligatorias."""
    denegado = _sin_permiso(
        PERMISO_REPORTE_AUDITORIA, "REPORTE_LOGS", "logSistema", permisos, actor_id
    )
    if denegado:
        return denegado

    desde, hasta_excl, error = _rango_reporte(filtros)
    if error:
        return {'Mensaje': error}, 406

    sql = f"""
        SELECT l.logId, l.fechaLog, l.usuarioId,
               {_nombre_completo_sql('u')} AS usuario,
               l.modulo, l.accion, l.entidad, l.entidadId, l.resultado,
               l.mensajeError, l.metodoHttp, l.endpoint, l.ip, l.userAgent,
               l.datosAnteriores, l.datosNuevos
        FROM {T_LOG} l
        LEFT JOIN {T_USUARIO} u ON u.userId = l.usuarioId
        WHERE l.fechaLog >= ? AND l.fechaLog < ?
        ORDER BY l.fechaLog DESC, l.logId DESC
    """
    columnas = [
        ('ID log', 10), ('Fecha', 19), ('ID usuario', 10), ('Usuario', 28),
        ('Módulo', 14), ('Acción', 30), ('Entidad', 16), ('ID entidad', 10),
        ('Resultado', 11), ('Mensaje de error', 40), ('Método', 9),
        ('Endpoint', 36), ('IP', 16), ('User agent', 40),
        ('Datos anteriores', 50), ('Datos nuevos', 50),
    ]

    try:
        with db_cursor() as cursor:
            cursor.execute(sql, (desde, hasta_excl))
            filas = (
                [r.logId, r.fechaLog, r.usuarioId, r.usuario, r.modulo, r.accion,
                 r.entidad, r.entidadId, r.resultado, r.mensajeError, r.metodoHttp,
                 r.endpoint, r.ip, r.userAgent, r.datosAnteriores, r.datosNuevos]
                for r in _iterar(cursor)
            )
            contenido, total = _generar_xlsx('Logs del sistema', columnas, filas)

            registrar_log(
                cursor, "REPORTE", "REPORTE_LOGS",
                usuario_id=actor_id, entidad="logSistema",
                datos_nuevos={
                    "fechaDesde": f"{desde:%Y-%m-%d}",
                    "fechaHasta": f"{hasta_excl - timedelta(days=1):%Y-%m-%d}",
                    "registros": total,
                },
            )

        return _respuesta_xlsx(contenido, f'logs_{desde:%Y%m%d}_{(hasta_excl - timedelta(days=1)):%Y%m%d}'), 200

    except ServiceError as e:
        return e.body, e.status
    except Exception:
        logger.exception("Error generando reporte de logs")
        registrar_log_aparte(
            "REPORTE", "REPORTE_LOGS", usuario_id=actor_id, entidad="logSistema",
            resultado="ERROR", mensaje_error="Error interno generando reporte",
        )
        return {'Mensaje': 'Error generando el reporte de logs'}, 500

def exportar_logins_service(filtros, permisos, actor_id=None):
    denegado = _sin_permiso(
        PERMISO_REPORTE_AUDITORIA, "REPORTE_LOGINS", "intentoLogin", permisos, actor_id
    )
    if denegado:
        return denegado

    desde, hasta_excl, error = _rango_reporte(filtros)
    if error:
        return {'Mensaje': error}, 406

    sql = f"""
        SELECT i.intentoId, i.fechaIntento, i.usuarioId, i.identificador,
               {_nombre_completo_sql('u')} AS usuario,
               i.exitoso, i.motivoFallo, i.ip, i.userAgent
        FROM {T_INTENTO_LOGIN} i
        LEFT JOIN {T_USUARIO} u ON u.userId = i.usuarioId
        WHERE i.fechaIntento >= ? AND i.fechaIntento < ?
        ORDER BY i.fechaIntento DESC, i.intentoId DESC
    """
    columnas = [
        ('ID intento', 11), ('Fecha', 19), ('ID usuario', 10),
        ('Identificador ingresado', 32), ('Usuario', 28), ('Resultado', 11),
        ('Motivo de fallo', 22), ('IP', 16), ('User agent', 50),
    ]

    try:
        with db_cursor() as cursor:
            cursor.execute(sql, (desde, hasta_excl))
            filas = (
                [r.intentoId, r.fechaIntento, r.usuarioId, r.identificador, r.usuario,
                 'Exitoso' if r.exitoso else 'Fallido',
                 MOTIVOS_FALLO.get(r.motivoFallo, r.motivoFallo),
                 r.ip, r.userAgent]
                for r in _iterar(cursor)
            )
            contenido, total = _generar_xlsx('Logins', columnas, filas)

            registrar_log(
                cursor, "REPORTE", "REPORTE_LOGINS",
                usuario_id=actor_id, entidad="intentoLogin",
                datos_nuevos={
                    "fechaDesde": f"{desde:%Y-%m-%d}",
                    "fechaHasta": f"{hasta_excl - timedelta(days=1):%Y-%m-%d}",
                    "registros": total,
                },
            )

        return _respuesta_xlsx(contenido, f'logins_{desde:%Y%m%d}_{(hasta_excl - timedelta(days=1)):%Y%m%d}'), 200

    except ServiceError as e:
        return e.body, e.status
    except Exception:
        logger.exception("Error generando reporte de logins")
        registrar_log_aparte(
            "REPORTE", "REPORTE_LOGINS", usuario_id=actor_id, entidad="intentoLogin",
            resultado="ERROR", mensaje_error="Error interno generando reporte",
        )
        return {'Mensaje': 'Error generando el reporte de logins'}, 500