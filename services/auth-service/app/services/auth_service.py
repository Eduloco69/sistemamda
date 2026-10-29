import logging
import math
import os
import re
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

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

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_PASSWORD_ATTEMPTS = 20
BCRYPT_MAX_BYTES = 72

LOGIN_BLOCKED_STATUS = 401 # Cambiar a 423 dsp de corregir en Front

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
    """actor_id: userId (del JWT) de quien crea el usuario; solo se usa para auditoría."""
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
                     [userTelMovil], [userTelFijo], [departamentoId],
                     [password], [rolId], [changePassFlg], [ActiveFlg])
                OUTPUT INSERTED.userId
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 1)
                """,
                (
                    nombre,
                    rut,
                    data["userApPat"].strip(),
                    ap_mat,
                    correo,
                    data.get("userTelMovil"),
                    data.get("userTelFijo"),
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
                SELECT userId, userRut, userNom, userApPat, userApMat, userMail,
                       userTelMovil, userTelFijo, departamentoId, rolId, ActiveFlg,
                       fechaCreacion, fechaTerminoVig, changePassFlg
                FROM {T_USUARIO}
                WHERE userId = ?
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
        'activo': 'activeFlg'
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