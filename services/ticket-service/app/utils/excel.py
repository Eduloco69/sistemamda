"""Generación de archivos Excel (.xlsx) para las exportaciones."""
from datetime import datetime
from io import BytesIO

from flask import Response
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

MIME_XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
COLOR_ENCABEZADO = '1E4E79'


def crear_hoja(titulo, columnas):
    """Libro con una hoja y su encabezado. columnas: lista de (titulo, ancho). Devuelve (wb, ws)."""
    wb = Workbook()
    ws = wb.active
    ws.title = titulo

    relleno = PatternFill('solid', start_color=COLOR_ENCABEZADO)
    for i, (texto, ancho) in enumerate(columnas, start=1):
        celda = ws.cell(row=1, column=i, value=texto)
        celda.font = Font(bold=True, color='FFFFFF')
        celda.fill = relleno
        celda.alignment = Alignment(vertical='center', wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = ancho
    ws.row_dimensions[1].height = 24
    return wb, ws


def escribir_celda(ws, fila, columna, valor, ajustar=False):
    """Los textos siempre como texto (un "=..." no se ejecuta como fórmula).
    ajustar=True: texto largo con salto de línea, alineado arriba."""
    celda = ws.cell(row=fila, column=columna, value=valor)
    if isinstance(valor, str):
        celda.data_type = 's'
    elif isinstance(valor, datetime):
        celda.number_format = 'dd-mm-yyyy hh:mm'
    if ajustar:
        celda.alignment = Alignment(wrap_text=True, vertical='top')
    return celda


def cerrar_hoja(ws, total_columnas, total_filas):
    """Congela el encabezado y agrega autofiltro."""
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = f'A1:{get_column_letter(total_columnas)}{max(total_filas + 1, 2)}'


def respuesta_xlsx(wb, prefijo):
    """Response de descarga con nombre <prefijo>_AAAAMMDD_HHMM.xlsx."""
    buffer = BytesIO()
    wb.save(buffer)
    nombre = f'{prefijo}_{datetime.now():%Y%m%d_%H%M}.xlsx'
    return Response(
        buffer.getvalue(),
        mimetype=MIME_XLSX,
        headers={'Content-Disposition': f'attachment; filename="{nombre}"'},
    )
