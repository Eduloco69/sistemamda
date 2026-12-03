"""Acceso a BD: cursor con transacción y fragmentos SQL reutilizables."""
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


def nombre_completo_sql(alias):
    """Expresión SQL del nombre completo del usuario con alias `alias` (NULL si está vacío)."""
    return (
        f"NULLIF(LTRIM(RTRIM(CONCAT(COALESCE({alias}.userNom, ''), ' ', "
        f"COALESCE({alias}.userApPat, ''), ' ', COALESCE({alias}.userApMat, '')))), '')"
    )
