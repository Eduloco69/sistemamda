from contextlib import contextmanager

from app.database.connection import get_connection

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
