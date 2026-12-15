from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE, WriteOnlyCell
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from OCRInvoice import FIELDS


def append(sheet, values):
    cells = []
    for value in values:
        if isinstance(value, str):
            value = ILLEGAL_CHARACTERS_RE.sub("", value)
        cell = WriteOnlyCell(sheet, value)
        if isinstance(value, str):
            cell.data_type = "s"  # Preserve long IDs and literal text beginning with "=".
        elif isinstance(value, Decimal):
            cell.number_format = '#,##0.00;[Red]-#,##0.00'
        cells.append(cell)
    sheet.append(cells)


def export_excel(path, results):
    book = Workbook()
    summary = book.active
    summary.title = "汇总"
    tables = book.create_sheet("表格")
    text = book.create_sheet("原文")
    columns = max((len(row) for r in results for grid in r.tables for row in grid), default=0)
    append(summary, ["文件地址", "页码", "类型", *FIELDS, "来源", "表格数", "核对提示"])
    append(tables, ["文件地址", "页码", "表序号", "行序号", *[f"列{i+1}" for i in range(columns)]])
    append(text, ["文件地址", "页码", "行序号", "识别原文"])
    for r in results:
        key = [str(r.path), r.page_label or ""]
        append(summary, [*key, r.kind, *(r.fields.get(k, "") for k in FIELDS),
                         r.source, len(r.tables), r.status])
        for i, grid in enumerate(r.tables, 1):
            for j, row in enumerate(grid, 1):
                append(tables, [*key, i, j, *row])
        for i, line in enumerate(r.text.splitlines(), 1):
            append(text, [*key, i, line])
    for sheet in book:
        sheet.freeze_panes = "C2"
        sheet.auto_filter.ref = sheet.dimensions
        sheet.row_dimensions[1].height = 24
        for cell in sheet[1]:
            cell.font = Font(name="Microsoft YaHei", color="FFFFFF", bold=True)
            cell.fill = PatternFill("solid", fgColor="12685C")
            width = {"文件地址": 40, "识别原文": 100, "核对提示": 45, "页码": 8, "类型": 10}
            sheet.column_dimensions[get_column_letter(cell.column)].width = width.get(cell.value, 24)
    with NamedTemporaryFile(dir=Path(path).parent, delete=False) as tmp:
        name = Path(tmp.name)
    try:
        book.save(name)
        name.replace(path)
    finally:
        name.unlink(missing_ok=True)
