from app.utils.catalogos import (
    a_bit,
    actualizar_registro,
    bit_o_mantener,
    color_valido,
    error_respuesta,
    insertar_registro,
    validar_texto,
)
from app.utils.db import db_cursor

T_EMPRESAS = "[MesaDeAyuda].[dbo].[empresas]"

def ver_empresas_service():
    try:
        with db_cursor() as cursor:
            cursor.execute(f"SELECT * FROM {T_EMPRESAS}")
            columns = [col[0] for col in cursor.description]
            empresas = [dict(zip(columns, row)) for row in cursor.fetchall()]

        return {
            'Mensaje': 'Empresas obtenidas correctamente',
            'Empresas': empresas
        }, 200
    except Exception as e:
        return error_respuesta('Error obteniendo datos', e)


def crear_empresas_service(data, user_id=None):
    data = data or {}

    nom_empresa, error = validar_texto(data.get('nomEmpresa'), 'El nombre de la empresa', 255)
    if error:
        return {'Mensaje': error}, 406

    color = data.get('color')
    if not color_valido(color):
        return {'Mensaje': 'Color ingresado no valido'}, 406

    try:
        with db_cursor() as cursor:
            nuevo_id = insertar_registro(
                cursor, T_EMPRESAS, 'empresaId',
                {'nomEmpresa': nom_empresa, 'color': color, 'activo': 1},
                entidad='empresa', accion='EMPRESA_CREAR', user_id=user_id,
            )

        return {
            'Mensaje': 'Empresa creada con exito',
            'EmpresaId': nuevo_id
        }, 200
    except Exception as e:
        return error_respuesta('Error creando empresa', e, accion='EMPRESA_CREAR',
                               user_id=user_id, entidad='empresa')

def editar_empresa_service(data, empresaId, user_id=None):
    data = data or {}

    nom_empresa, error = validar_texto(data.get('nomEmpresa'), 'El nombre de la empresa', 255)
    if error:
        return {'Mensaje': error}, 406

    color = data.get('color')
    if not color_valido(color):
        return {'Mensaje': 'Color ingresado no valido'}, 406

    try:
        with db_cursor() as cursor:
            existe = actualizar_registro(
                cursor, T_EMPRESAS, 'empresaId', empresaId,
                {
                    'nomEmpresa': nom_empresa,
                    'color': color,
                    'activo': bit_o_mantener(data, 'activo'),
                },
                entidad='empresa', accion='EMPRESA_EDITAR', user_id=user_id,
            )
            if not existe:
                return {'Mensaje': 'Empresa no encontrada'}, 404

        return {'Mensaje': 'Registro actualizado con exito'}, 200
    except Exception as e:
        return error_respuesta('Error actualizando registro', e, accion='EMPRESA_EDITAR',
                               user_id=user_id, entidad='empresa', entidad_id=empresaId)