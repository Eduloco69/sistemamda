"""CRUD genérico de los mantenedores (catálogos), con registro en logSistema."""
from app.utils.audit import registrar_log
from app.utils.validaciones import a_bit

# Marca para "conservar el valor actual" en actualizar_registro
MANTENER = object()

def bit_o_mantener(data: dict, clave: str):
    """a_bit(data[clave]) o MANTENER si no viene (actualizar_registro conserva el valor actual)."""
    return a_bit(data[clave]) if clave in data else MANTENER


def existe_registro(cursor, tabla: str, pk: str, id_) -> bool:
    cursor.execute(f"SELECT 1 FROM {tabla} WHERE [{pk}] = ?", (id_,))
    return cursor.fetchone() is not None

def insertar_registro(cursor, tabla, pk, campos: dict, *, entidad, accion, user_id=None) -> int:
    columnas = ', '.join(f'[{c}]' for c in campos)
    marcas = ', '.join('?' for _ in campos)
    cursor.execute(
        f"INSERT INTO {tabla} ({columnas}) OUTPUT INSERTED.[{pk}] VALUES ({marcas})",
        list(campos.values()),
    )
    nuevo_id = cursor.fetchone()[0]

    registrar_log(
        cursor, 'CATALOGO', accion,
        usuario_id=user_id, entidad=entidad, entidad_id=nuevo_id, datos_nuevos=campos,
    )
    return nuevo_id

def actualizar_registro(cursor, tabla, pk, id_, campos: dict, *, entidad, accion, user_id=None) -> bool:
    columnas = ', '.join(f'[{c}]' for c in campos)
    cursor.execute(f"SELECT {columnas} FROM {tabla} WHERE [{pk}] = ?", (id_,))
    previo = cursor.fetchone()
    if not previo:
        return False

    anteriores = dict(zip(campos, previo))
    nuevos = {c: (anteriores[c] if v is MANTENER else v) for c, v in campos.items()}

    asignaciones = ', '.join(f'[{c}] = ?' for c in nuevos)
    cursor.execute(
        f"UPDATE {tabla} SET {asignaciones} WHERE [{pk}] = ?",
        list(nuevos.values()) + [id_],
    )

    registrar_log(
        cursor, 'CATALOGO', accion,
        usuario_id=user_id, entidad=entidad, entidad_id=id_,
        datos_anteriores=anteriores, datos_nuevos=nuevos,
    )
    return True
