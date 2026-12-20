"""只輸出純文字儲存格。PDF 由瀏覽器以本機字型列印。"""

import csv
from io import BytesIO, StringIO

import xlsxwriter
from fastapi import Response


def safe(value):
    value = str(value if value is not None else "")
    return (
        "'" + value
        if value.lstrip(" \r\n\t\ufeff").startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠"))
        or value.startswith(("\r", "\t", "\n"))
        else value
    )


def export(rows, fmt, name):
    if fmt == "csv":
        out = StringIO()
        writer = csv.writer(out, quoting=csv.QUOTE_ALL)
        writer.writerows([safe(v) for v in row] for row in rows)
        data = out.getvalue().encode("utf-8-sig")
        mime = "text/csv"
    else:
        buf = BytesIO()
        book = xlsxwriter.Workbook(
            buf, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False}
        )
        sheet = book.add_worksheet(name)
        style = book.add_format({"bold": True, "bg_color": "#463AC7", "font_color": "white"})
        sheet.freeze_panes(1, 1)
        sheet.set_column(0, 35, 23)
        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                sheet.write_string(i, j, safe(value), style if not i else None)
        book.close()
        data = buf.getvalue()
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(
        data,
        media_type=mime,
        headers={
            "Content-Disposition": 'attachment; filename="' + name + "." + fmt + '"',
            "Cache-Control": "no-store",
        },
    )
