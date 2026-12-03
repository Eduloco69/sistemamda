"""Acceso a BD: cursor con transacción y conversión de filas a diccionarios."""
from contextlib import contextmanager

from app.database.connection import get_connection


@contextmanager
def db_cursor():
    """Cursor con commit al terminar bien y rollback si hay excepción."""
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


def columnas(cursor):
    return [col[0] for col in cursor.description]


def fila_a_dict(cursor, fila):
    """Fila -> dict {columna: valor}, o None si no hay fila."""
    return dict(zip(columnas(cursor), fila)) if fila else None


def filas_a_dicts(cursor, filas=None):
    """Todas las filas (o las indicadas) del último SELECT como lista de dicts."""
    nombres = columnas(cursor)
    return [dict(zip(nombres, fila)) for fila in (cursor.fetchall() if filas is None else filas)]


def nombre_sql(alias):
    """Expresión SQL del nombre completo del usuario con alias `alias`."""
    return (
        f"LTRIM(RTRIM(CONCAT(COALESCE({alias}.userNom, ''), ' ', "
        f"COALESCE({alias}.userApPat, ''), ' ', COALESCE({alias}.userApMat, ''))))"
    )
