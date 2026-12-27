from .data import *
import csv
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4


def report(f, fmt):
    info = dataset_info(f.source)
    is_agg = info["data_mode"] == "aggregate"
    r = rows(query(f))
    s = stats(f)

    header = [
        f"Khoj | {'Official Aggregate Statistics' if is_agg else 'Historical records'}",
        now(),
        f"{info['label']} ({info.get('source_name') or 'Local'})",
        "Filters " + str(f),
        f"{s['total']:,} total count | {len(r)} rows | {len(s['districts'])} districts | {info.get('granularity') or 'case_level'}",
        info.get("limitations") or "Observed records only. No predictions.",
    ]

    if is_agg:
        cols = [
            "id", "source_id", "year", "month", "state", "district",
            "reporting_unit", "unit_type", "crime_category", "original_category",
            "legal_code", "crime_count", "data_granularity",
        ]
        matrix = [cols] + [[row.get(k) for k in cols] for row in r]
    else:
        matrix = [list(cases.c.keys())] + [list(x.values()) for x in r]

    pairs = [[x["name"], x["value"]] for x in s["categories"]]
    denom = sum(x[1] for x in pairs) or 1
    out = io.BytesIO()

    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerows(
            [[x] for x in header]
            + [x + ["#" * max(1, round(x[1] * 40 / denom))] for x in pairs]
            + [[]]
            + matrix
        )
        return buf.getvalue().encode("utf-8-sig")

    if fmt == "xlsx":
        b = Workbook()
        ws = b.active
        ws.title = "Summary"
        for x in header:
            ws.append([x])
        for x in pairs:
            ws.append(x)
        if pairs:
            ch = BarChart()
            ch.title = "Category counts"
            ch.add_data(Reference(ws, min_col=2, min_row=7, max_row=6 + len(pairs)))
            ch.set_categories(
                Reference(ws, min_col=1, min_row=7, max_row=6 + len(pairs))
            )
            ws.add_chart(ch, "D8")
        ws.column_dimensions["A"].width = 36
        ws = b.create_sheet("Records")
        for line in matrix[:10001]:
            ws.append(line)
        for k in "ABCDEFGHIJKLM":
            ws.column_dimensions[k].width = 19
        b.save(out)
    else:
        c = Canvas(out, pagesize=A4)
        y = 790
        for line in header:
            c.setFont(
                "Helvetica-Bold" if y == 790 else "Helvetica", 14 if y == 790 else 8.5
            )
            c.drawString(35, y, str(line)[:110])
            y -= 20
        for k, n in pairs[:20]:
            c.setFont("Helvetica", 8.5)
            c.drawString(35, y, f"{str(k)[:24]}   {n:,}")
            c.setFillColorRGB(0.13, 0.46, 0.85)
            c.rect(175, y, 330 * n / denom, 8, fill=1, stroke=0)
            c.setFillColorRGB(0, 0, 0)
            y -= 15

        def line_fn(vals, yy):
            c.setFont("Helvetica", 7.5)
            xs = [35, 80, 123, 201, 290, 370, 450, 510]
            for x, v in zip(xs, vals[:8]):
                c.drawString(x, yy, str(v if v is not None else "-")[:18])

        y -= 18
        for row in matrix[:500]:
            if y < 40:
                c.showPage()
                y = 780
                line_fn(matrix[0], y)
                y -= 15
            line_fn(row, y)
            y -= 14
        c.save()
    return out.getvalue()
