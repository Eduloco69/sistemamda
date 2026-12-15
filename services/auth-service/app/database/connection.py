import pyodbc
import os

# Driver ODBC configurable por ambiente (.env de cada máquina). Debe estar instalado en la imagen.
DB_DRIVER = os.getenv('DB_DRIVER') or 'ODBC Driver 18 for SQL Server'


def get_connection():
    return pyodbc.connect(
        f"DRIVER={{{DB_DRIVER}}};"
        f"SERVER={os.getenv('DB_HOST')},{os.getenv('DB_PORT')};"
        f"DATABASE={os.getenv('DB_NAME')};"
        f"UID={os.getenv('DB_USER')};"
        f"PWD={os.getenv('DB_PASSWORD')};"
        f"TrustServerCertificate=yes;"
    )
