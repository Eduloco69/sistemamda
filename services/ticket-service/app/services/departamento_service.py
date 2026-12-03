from app.utils.audit import registrar_log
from app.utils.catalogos import (
    actualizar_registro,
    bit_o_mantener,
    insertar_registro,
)
from app.utils.constantes import T_DEPARTAMENTO, T_DEPTO_SUCURSAL, T_SUCURSAL
from app.utils.db import db_cursor, filas_a_dicts
from app.utils.respuestas import error_catalogo
from app.utils.validaciones import entero_positivo, validar_texto


def ver_departamentos_service():
    try:
        with db_cursor() as cursor:
            cursor.execute(f'SELECT * FROM {T_DEPARTAMENTO}')
            departamentos = filas_a_dicts(cursor)

        return {
            'Mensaje': 'Departamentos obtenidad correctamente',
            'Departamentos': departamentos
        }, 200
    except Exception as e:
        return error_catalogo('Error obteniendo datos', e)


def crear_departamento_service(data, user_id=None):
    """user_id (del JWT) es opcional y solo se usa para auditoría."""
    data = data or {}

    nombre, error = validar_texto(data.get('nombre'), 'El nombre', 50)
    if error:
        return {'Mensaje': error}, 406

    tipo_departamento, error = validar_texto(
        data.get('tipoDepartamento'), 'El tipo de departamento', 20
    )
    if error:
        return {'Mensaje': error}, 406

    try:
        with db_cursor() as cursor:
            nuevo_id = insertar_registro(
                cursor, T_DEPARTAMENTO, 'departamentoId',
                {'nombre': nombre, 'tipoDepartamento': tipo_departamento},
                entidad='departamento', accion='DEPARTAMENTO_CREAR', user_id=user_id,
            )

        return {
            'Mensaje': 'Departamento creado con exito',
            'departamentoId': nuevo_id
        }, 200
    except Exception as e:
        return error_catalogo('Error creando departamento', e, accion='DEPARTAMENTO_CREAR',
                              user_id=user_id, entidad='departamento')


def editar_departamento_service(departamento_id, data, user_id=None):
    data = data or {}

    nombre, error = validar_texto(data.get('nombre'), 'El nombre', 50)
    if error:
        return {'Mensaje': error}, 406

    tipo_departamento, error = validar_texto(
        data.get('tipoDepartamento'), 'El tipo de departamento', 20
    )
    if error:
        return {'Mensaje': error}, 406

    try:
        with db_cursor() as cursor:
            existe = actualizar_registro(
                cursor, T_DEPARTAMENTO, 'departamentoId', departamento_id,
                {
                    'nombre': nombre,
                    'tipoDepartamento': tipo_departamento,
                    'activo': bit_o_mantener(data, 'activo'),
                },
                entidad='departamento', accion='DEPARTAMENTO_EDITAR', user_id=user_id,
            )
            if not existe:
                return {'Mensaje': 'Departamento no encontrado'}, 404

        return {'Mensaje': 'Registro modificado con exito'}, 200

    except Exception as e:
        return error_catalogo('Error modificando registro', e, accion='DEPARTAMENTO_EDITAR',
                              user_id=user_id, entidad='departamento', entidad_id=departamento_id)

def ver_sucursales_departamento_service(departamento_id):
    departamento_id, error = entero_positivo(departamento_id, 'El departamento')
    if error:
        return {'Mensaje': error}, 406

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f'SELECT 1 FROM {T_DEPARTAMENTO} WHERE departamentoId = ?',
                (departamento_id,)
            )
            if not cursor.fetchone():
                return {'Mensaje': 'Departamento no encontrado'}, 404

            cursor.execute(
                f'''
                SELECT ds.DeptoSucurId, s.sucursalId, s.sucursal,
                       s.direccion, s.comuna, s.activo
                FROM {T_DEPTO_SUCURSAL} ds
                INNER JOIN {T_SUCURSAL} s ON s.sucursalId = ds.sucursalId
                WHERE ds.departamentoId = ?
                ORDER BY s.sucursal
                ''',
                (departamento_id,)
            )
            sucursales = filas_a_dicts(cursor)

        return {
            'Mensaje': 'Sucursales obtenidas correctamente',
            'Sucursales': sucursales
        }, 200
    except Exception as e:
        return error_catalogo('Error obteniendo sucursales del departamento', e)


def vincular_sucursal_departamento_service(departamento_id, data, user_id=None):
    data = data or {}

    departamento_id, error = entero_positivo(departamento_id, 'El departamento')
    if error:
        return {'Mensaje': error}, 406

    sucursal_id, error = entero_positivo(data.get('sucursalId'), 'La sucursal')
    if error:
        return {'Mensaje': error}, 406

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f'SELECT activo FROM {T_DEPARTAMENTO} WHERE departamentoId = ?',
                (departamento_id,)
            )
            fila = cursor.fetchone()
            if not fila:
                return {'Mensaje': 'Departamento no encontrado'}, 404
            if not fila[0]:
                return {'Mensaje': 'El departamento está inactivo'}, 406

            cursor.execute(
                f'SELECT activo FROM {T_SUCURSAL} WHERE sucursalId = ?',
                (sucursal_id,)
            )
            fila = cursor.fetchone()
            if not fila:
                return {'Mensaje': 'Sucursal no encontrada'}, 404
            if not fila[0]:
                return {'Mensaje': 'La sucursal está inactiva'}, 406

            cursor.execute(
                f'''SELECT 1 FROM {T_DEPTO_SUCURSAL}
                    WHERE departamentoId = ? AND sucursalId = ?''',
                (departamento_id, sucursal_id)
            )
            if cursor.fetchone():
                return {'Mensaje': 'La sucursal ya está vinculada a este departamento'}, 409

            nuevo_id = insertar_registro(
                cursor, T_DEPTO_SUCURSAL, 'DeptoSucurId',
                {'departamentoId': departamento_id, 'sucursalId': sucursal_id},
                entidad='departamentoSucursal',
                accion='DEPARTAMENTO_SUCURSAL_VINCULAR',
                user_id=user_id,
            )

        return {
            'Mensaje': 'Sucursal vinculada con exito',
            'DeptoSucurId': nuevo_id
        }, 200
    except Exception as e:
        return error_catalogo('Error vinculando sucursal', e,
                              accion='DEPARTAMENTO_SUCURSAL_VINCULAR',
                              user_id=user_id, entidad='departamentoSucursal')


def desvincular_sucursal_departamento_service(departamento_id, sucursal_id, user_id=None):
    departamento_id, error = entero_positivo(departamento_id, 'El departamento')
    if error:
        return {'Mensaje': error}, 406

    sucursal_id, error = entero_positivo(sucursal_id, 'La sucursal')
    if error:
        return {'Mensaje': error}, 406

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f'''DELETE FROM {T_DEPTO_SUCURSAL}
                    WHERE departamentoId = ? AND sucursalId = ?''',
                (departamento_id, sucursal_id)
            )
            if cursor.rowcount == 0:
                return {'Mensaje': 'La sucursal no está vinculada a este departamento'}, 404

            registrar_log(
                cursor, 'CATALOGO', 'DEPARTAMENTO_SUCURSAL_DESVINCULAR',
                usuario_id=user_id, entidad='departamentoSucursal', entidad_id=departamento_id,
                datos_anteriores={'departamentoId': departamento_id, 'sucursalId': sucursal_id},
            )

        return {'Mensaje': 'Sucursal desvinculada con exito'}, 200
    except Exception as e:
        return error_catalogo('Error desvinculando sucursal', e,
                              accion='DEPARTAMENTO_SUCURSAL_DESVINCULAR',
                              user_id=user_id, entidad='departamentoSucursal',
                              entidad_id=departamento_id)