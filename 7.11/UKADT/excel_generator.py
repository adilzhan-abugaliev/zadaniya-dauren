from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Font, Alignment
from openpyxl.utils import get_column_letter
from pathlib import Path
from typing import List, Dict, Any, Optional
from data_processing import summarize_numeric_columns

def _auto_width(ws):
    for col in ws.columns:
        max_length = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            try:
                value = str(cell.value) if cell.value is not None else ""
            except Exception:
                value = ""
            if len(value) > max_length:
                max_length = len(value)
        ws.column_dimensions[col_letter].width = min(50, max_length + 2)

def generate_excel(table: List[Dict[str, Any]], file_path: str, title: Optional[str] = None):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Данные'

    if not table:
        ws.append(['Нет данных'])
        wb.save(file_path)
        return

    headers = list(table[0].keys())
    ws.append(headers)
    for row in table:
        ws.append([row.get(h, '') for h in headers])

    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')

    _auto_width(ws)

    if len(headers) >= 2:
        x_col = 1
        numeric_cols = []
        for idx, h in enumerate(headers[1:], start=2):
            try:
                _ = [float(r.get(h, 0) or 0) for r in table]
                numeric_cols.append((idx, h))
            except Exception:
                continue

        if numeric_cols:
            chart = LineChart()
            chart.title = title or 'График'
            chart.x_axis.title = headers[0]
            chart.y_axis.title = 'Значение'

            min_row = 1
            max_row = len(table) + 1
            for idx, _ in numeric_cols:
                data_ref = Reference(ws, min_col=idx, min_row=min_row, max_row=max_row)
                chart.add_data(data_ref, titles_from_data=True)
            cats_ref = Reference(ws, min_col=x_col, min_row=2, max_row=max_row)
            chart.set_categories(cats_ref)
            ws.add_chart(chart, 'G2')

    ws2 = wb.create_sheet('Аналитика')
    stats = summarize_numeric_columns(table)
    ws2.append(['Колонка', 'Сумма', 'Среднее', 'Максимум', 'Минимум'])
    for col, stat in stats.items():
        ws2.append([col, stat['sum'], stat['mean'], stat['max'], stat['min']])
    _auto_width(ws2)

    Path(file_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(file_path)
