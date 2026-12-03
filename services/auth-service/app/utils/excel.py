"""Generación de reportes Excel (.xlsx) en modo streaming (write_only) para no cargar todo en memoria."""
from datetime import datetime
from io import BytesIO

from flask import Response
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from app.utils.errores import ServiceError

MIME_XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
LIMITE_REPORTE = 100_000
EXCEL_MAX_CHARS = 32_000


def iterar(cursor, tamano=2000):
    """Lee el resultado por bloques para no cargar todo en memoria."""
    while True:
        bloque = cursor.fetchmany(tamano)
        if not bloque:
            return
        yield from bloque


def _celda_xlsx(ws, valor):
    if isinstance(valor, bool):
        valor = 'Sí' if valor else 'No'

    celda = WriteOnlyCell(ws, value=None)
    if isinstance(valor, str):
        # Quita caracteres de control (ej. en userAgent) que romperían el archivo
        valor = ILLEGAL_CHARACTERS_RE.sub('', valor)[:EXCEL_MAX_CHARS]
        celda.value = valor
        # Siempre texto: un valor como "=HYPERLINK(...)" no se ejecuta como fórmula
        celda.data_type = 's'
    else:
        celda.value = valor
        if isinstance(valor, datetime):
            celda.number_format = 'dd-mm-yyyy hh:mm:ss'
    return celda


def generar_xlsx(hoja, columnas, filas):
    """
    columnas: lista de (encabezado, ancho). filas: iterable de listas.
    Devuelve (bytes, total_filas). Lanza ServiceError 413 si supera LIMITE_REPORTE.
    """
    wb = Workbook(write_only=True)
    ws = wb.create_sheet(hoja)

    # En modo write_only, columnas y panel congelado se definen antes de escribir filas
    for i, (_, ancho) in enumerate(columnas, start=1):
        ws.column_dimensions[get_column_letter(i)].width = ancho
    ws.freeze_panes = 'A2'

    relleno = PatternFill('solid', start_color='1E4E79')
    encabezado = []
    for titulo, _ in columnas:
        celda = WriteOnlyCell(ws, value=titulo)
        celda.font = Font(bold=True, color='FFFFFF')
        celda.fill = relleno
        encabezado.append(celda)
    ws.append(encabezado)

    total = 0
    for fila in filas:
        total += 1
        if total > LIMITE_REPORTE:
            raise ServiceError({
                'Mensaje': f'El reporte supera los {LIMITE_REPORTE} registros. '
                           'Acote el rango de fechas.'
            }, 413)
        ws.append([_celda_xlsx(ws, valor) for valor in fila])

    ws.auto_filter.ref = f'A1:{get_column_letter(len(columnas))}{total + 1}'

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue(), total


def respuesta_xlsx(contenido, prefijo):
    """Response de descarga con nombre <prefijo>_AAAAMMDD_HHMM.xlsx."""
    nombre = f'{prefijo}_{datetime.now():%Y%m%d_%H%M}.xlsx'
    return Response(
        contenido,
        mimetype=MIME_XLSX,
        headers={'Content-Disposition': f'attachment; filename="{nombre}"'},
    )
