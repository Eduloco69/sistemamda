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

T_SUCURSAL = "[MesaDeAyuda].[dbo].[sucursal]"

def ver_sucursal_service():
    try:
        with db_cursor() as cursor:
            cursor.execute(f"SELECT * FROM {T_SUCURSAL}")
            columns = [col[0] for col in cursor.description]
            sucursales = [dict(zip(columns, row)) for row in cursor.fetchall()]

        return {
            'Mensaje': 'Sucursales obtenidas correctamente',
            'Sucursales': sucursales
        }, 200
    
    except Exception as e:
        return error_respuesta('Error obteniendo datos', e)

def crear_sucursal_service(data, user_id=None):
    data = data or {}

    nom_sucursal, error = validar_texto(data.get('nomSucursal'), 'El nombre de la sucursal', 50)
    if error:
        return {'Mensaje':error}, 406

    direccion, error = validar_texto(data.get('direccion'), 'La dirección de la sucursal', 255)
    if error:
        return {'Mensaje':error}, 406

    try:
        with db_cursor() as cursor:
            nuevo_id = insertar_registro(
                cursor, T_SUCURSAL, 'sucursalId',
                {'sucursal': nom_sucursal, 'direccion':direccion, 'comuna':data.get('comuna'), 'activo':1},
                 entidad='sucursal', accion='SUCURSAL_CREAR', user_id=user_id,
            )

        return {
            'Mensaje': 'Sucursal creada con exito',
            'SucursalId': nuevo_id
        }, 200
    except Exception as e:
        return error_respuesta('Error creando sucursal', e, accion='SUCURSAL_CREAR',
                               user_id=user_id, entidad='sucursal')

def editar_sucursal_service(data, sucursal_id, user_id=None):
    data = data or {}

    nom_sucursal, error = validar_texto(data.get('nomSucursal'), 'El nombre de la sucursal', 50)
    if error:
        return {'Mensaje':error}, 406
    
    direccion, error = validar_texto(data.get('direccion'), 'La dirección de la sucursal', 255)
    if error:
        return {'Mensaje':error}, 406

    try:
        with db_cursor() as cursor:
            existe = actualizar_registro(
                cursor, T_SUCURSAL, 'sucursalId', sucursal_id,
                {
                    'sucursal': nom_sucursal,
                    'direccion': direccion,
                    'comuna': data.get('comuna'),
                    'activo': bit_o_mantener(data, 'activo')
                },
                entidad='empresa', accion='SUCURSAL_EDITAR', user_id=user_id,
            )
            if not existe:
                return {'Mensaje':'Sucursal no encontrada'}, 404

            return {'Mensaje':'Registro actualizado con exito'}, 200
    except Exception as e:
        return error_respuesta('Error actualizando registro', e, accion='SUCURSAL_EDITAR',
                               user_id=user_id, entidad='sucursal', entidad_id=sucursalId)