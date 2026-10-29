from app.utils.catalogos import (
    a_bit,
    actualizar_registro,
    bit_o_mantener,
    color_valido,
    error_respuesta,
    existe_registro,
    insertar_registro,
    MANTENER,
    validar_texto,
)
from app.utils.db import db_cursor

T_CATEGORIA = "[MesaDeAyuda].[dbo].[categoria]"
T_SUBCATEGORIA = "[MesaDeAyuda].[dbo].[subCategoriaTicket]"


def ver_categorias_service():
    try:
        with db_cursor() as cursor:
            cursor.execute(f'SELECT * FROM {T_CATEGORIA}')
            columns = [col[0] for col in cursor.description]
            categorias = [dict(zip(columns, row)) for row in cursor.fetchall()]

        return {
            'Mensaje': 'Categorias obtenidas correctamente',
            'Categorias': categorias
        }, 200
    except Exception as e:
        return error_respuesta('Error obteniendo datos', e)


def crear_categoria_service(data, user_id=None):
    """user_id (del JWT) es opcional y solo se usa para auditoría."""
    data = data or {}

    categoria, error = validar_texto(data.get('categoria'), 'El nombre de la categoría', 50)
    if error:
        return {'Mensaje': error}, 406

    color = data.get('color')
    if not color_valido(color):
        return {'Mensaje': 'Color ingresado no valido'}, 406

    try:
        with db_cursor() as cursor:
            nuevo_id = insertar_registro(
                cursor, T_CATEGORIA, 'categoriaId',
                {
                    'categoria': categoria,
                    'color': color,
                    'activo': 1,
                    'adminflg': a_bit(data.get('adminflg', 0)),
                },
                entidad='categoria', accion='CATEGORIA_CREAR', user_id=user_id,
            )

        return {
            'Mensaje': 'Categoría creada con exito',
            'CategoriaId': nuevo_id
        }, 200
    except Exception as e:
        return error_respuesta('Error creando categoría', e,
                               accion='CATEGORIA_CREAR', user_id=user_id, entidad='categoria')


def editar_categoria_service(id, data, user_id=None):
    data = data or {}

    categoria, error = validar_texto(data.get('categoria'), 'El nombre de la categoría', 50)
    if error:
        return {'Mensaje': error}, 406

    color = data.get('color')
    if not color_valido(color):
        return {'Mensaje': 'Color ingresado no valido'}, 406

    try:
        with db_cursor() as cursor:
            existe = actualizar_registro(
                cursor, T_CATEGORIA, 'categoriaId', id,
                {
                    'categoria': categoria,
                    'color': color,
                    'activo': bit_o_mantener(data, 'activo'),
                    'adminflg': bit_o_mantener(data, 'adminflg'),
                },
                entidad='categoria', accion='CATEGORIA_EDITAR', user_id=user_id,
            )
            if not existe:
                return {'Mensaje': 'Categoría no encontrada'}, 404

        return {'Mensaje': 'Cambio realizado'}, 200
    except Exception as e:
        return error_respuesta('Error modificando registro', e, accion='CATEGORIA_EDITAR',
                               user_id=user_id, entidad='categoria', entidad_id=id)


def ver_subcategorias_service(categoria_id):
    try:
        with db_cursor() as cursor:
            cursor.execute(f'SELECT * FROM {T_SUBCATEGORIA} WHERE categoriaId = ?', (categoria_id,))
            columns = [col[0] for col in cursor.description]
            subcategorias = [dict(zip(columns, row)) for row in cursor.fetchall()]

        return {
            'Mensaje': 'Subcategorias obtenidas correctamente',
            'Subcategorias': subcategorias
        }, 200
    except Exception as e:
        return error_respuesta('Error obteniendo datos', e)


def crear_subcategorias_service(data, categoria, user_id=None):
    data = data or {}

    subcategoria, error = validar_texto(data.get('subcategoria'), 'El nombre de la subcategoría', 50)
    if error:
        return {'Mensaje': error}, 406

    try:
        with db_cursor() as cursor:
            if not existe_registro(cursor, T_CATEGORIA, 'categoriaId', categoria):
                return {'Mensaje': 'Categoría no encontrada'}, 404

            nuevo_id = insertar_registro(
                cursor, T_SUBCATEGORIA, 'subCatId',
                {
                    'subCat': subcategoria,
                    'categoriaId': categoria,
                    'activo': 1,
                    'adminflg': a_bit(data.get('adminflg', 0)),
                },
                entidad='subcategoria', accion='SUBCATEGORIA_CREAR', user_id=user_id,
            )

        return {
            'Mensaje': 'Subcategoria creada con exito',
            'Subcategoria': nuevo_id
        }, 200
    except Exception as e:
        return error_respuesta('Error creando subcategoria', e, accion='SUBCATEGORIA_CREAR',
                               user_id=user_id, entidad='subcategoria')


def editar_subcategorias_service(data, subcategoria, user_id=None):
    data = data or {}

    sub_cat, error = validar_texto(data.get('subCat'), 'El nombre de la subcategoría', 50)
    if error:
        return {'Mensaje': error}, 406

    categoria_id = MANTENER
    if data.get('categoriaId') is not None:
        try:
            categoria_id = int(data['categoriaId'])
        except (TypeError, ValueError):
            return {'Mensaje': 'categoriaId no es válido'}, 406

    try:
        with db_cursor() as cursor:
            if categoria_id is not MANTENER and not existe_registro(
                cursor, T_CATEGORIA, 'categoriaId', categoria_id
            ):
                return {'Mensaje': 'Categoría no encontrada'}, 404

            existe = actualizar_registro(
                cursor, T_SUBCATEGORIA, 'subCatId', subcategoria,
                {
                    'subCat': sub_cat,
                    'categoriaId': categoria_id,
                    'activo': bit_o_mantener(data, 'activo'),
                    'adminflg': bit_o_mantener(data, 'adminflg'),
                },
                entidad='subcategoria', accion='SUBCATEGORIA_EDITAR', user_id=user_id,
            )
            if not existe:
                return {'Mensaje': 'Subcategoría no encontrada'}, 404

        return {'Mensaje': 'Cambio realizado con exito'}, 200
    except Exception as e:
        return error_respuesta('Error modificando registro', e, accion='SUBCATEGORIA_EDITAR',
                               user_id=user_id, entidad='subcategoria', entidad_id=subcategoria)
