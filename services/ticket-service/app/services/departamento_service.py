from app.utils.catalogos import (
    actualizar_registro,
    bit_o_mantener,
    error_respuesta,
    insertar_registro,
    validar_texto,
)
from app.utils.db import db_cursor

T_DEPARTAMENTO = "[MesaDeAyuda].[dbo].[departamento]"

def ver_departamentos_service():
    try:
        with db_cursor() as cursor:
            cursor.execute(f'SELECT * FROM {T_DEPARTAMENTO}')
            columns = [col[0] for col in cursor.description]
            departamentos = [dict(zip(columns, row)) for row in cursor.fetchall()]

        return {
            'Mensaje': 'Departamentos obtenidad correctamente',
            'Departamentos': departamentos
        }, 200
    except Exception as e:
        return error_respuesta('Error obteniendo datos', e)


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
        return error_respuesta('Error creando departamento', e, accion='DEPARTAMENTO_CREAR',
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
        return error_respuesta('Error modificando registro', e, accion='DEPARTAMENTO_EDITAR',
                               user_id=user_id, entidad='departamento', entidad_id=departamento_id)
