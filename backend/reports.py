from .data import *
import csv
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4


def _safe_cell(val):
    """Prevent spreadsheet formula injection on string cells."""
    if isinstance(val, str) and val and val[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + val
    return val


def build_case_timeline(row: dict, info: dict) -> dict:
    """Build chronological case timeline strictly from actual dataset fields."""
    events = []
    if row.get("date"):
        events.append({
            "date": str(row["date"]),
            "event": "Incident occurrence",
            "detail": f"{row.get('category', 'Unknown')} in {row.get('district', 'Unknown')}",
            "source_field": "date",
        })
    if row.get("fir_date"):
        events.append({
            "date": str(row["fir_date"]),
            "event": "FIR registration",
            "detail": f"Station: {row.get('station') or 'Recorded'}",
            "source_field": "fir_date",
        })
    if row.get("investigation_date"):
        events.append({
            "date": str(row["investigation_date"]),
            "event": "Investigation update",
            "detail": str(row.get("investigation_note") or "Update recorded"),
            "source_field": "investigation_date",
        })
    if row.get("status_change_date") or row.get("status"):
        events.append({
            "date": str(row.get("status_change_date") or row.get("date") or "Unspecified"),
            "event": "Case status change",
            "detail": str(row.get("status") or "Status recorded"),
            "source_field": "status",
        })
    if row.get("closure_date"):
        events.append({
            "date": str(row["closure_date"]),
            "event": "Case closure",
            "detail": "Closure date recorded in dataset",
            "source_field": "closure_date",
        })
    events.sort(key=lambda e: e["date"])
    has_lifecycle = any(
        row.get(k) for k in ("fir_date", "investigation_date", "status_change_date", "closure_date")
    )
    return {
        "case_id": row["id"],
        "events": events,
        "has_full_lifecycle": has_lifecycle,
        "unavailable_note": (
            None
            if has_lifecycle
            else "Additional FIR, investigation, status change, and closure dates: Information unavailable in the current dataset."
        ),
        "data_mode": info["data_mode"],
        "source_label": info["label"],
    }


def case_report(row: dict, info: dict, fmt: str) -> bytes:
    """Export an individual case record to PDF or Excel (xlsx)."""
    timeline = build_case_timeline(row, info)
    is_synth = info["data_mode"] == "synthetic"
    ts = now()
    geo_str = (
        f"{row['lat']}, {row['lon']} (generalized)"
        if row.get("lat") is not None and row.get("lon") is not None
        else "Unavailable"
    )
    fields = [
        ("Case Identifier", f"#{row['id']}"),
        ("Dataset Source", info["label"]),
        ("Data Mode", "Synthetic Demonstration" if is_synth else "Authorized Case-Level"),
        ("District", row.get("district") or "Unavailable"),
        ("Police Station", row.get("station") or "Unavailable"),
        ("Crime Category", row.get("category") or "Unavailable"),
        ("Incident Date", row.get("date") or "Unavailable"),
        ("Geographical Coordinates", geo_str),
        ("Report Generated", ts),
        (
            "Disclaimer",
            "SYNTHETIC DEMONSTRATION RECORD — Not a real police case or FIR."
            if is_synth
            else (info.get("limitations") or "Observed historical record only."),
        ),
    ]
    out = io.BytesIO()
    if fmt == "xlsx":
        b = Workbook()
        ws = b.active
        ws.title = f"Case_{row['id']}"
        ws.append(["Khoj | Individual Case Report"])
        ws.append([])
        for k, v in fields:
            ws.append([_safe_cell(k), _safe_cell(v)])
        ws.append([])
        ws.append(["Chronological Timeline"])
        ws.append(["Date", "Event", "Detail", "Source Field"])
        for ev in timeline["events"]:
            ws.append([_safe_cell(ev["date"]), _safe_cell(ev["event"]), _safe_cell(ev["detail"]), _safe_cell(ev["source_field"])])
        if timeline["unavailable_note"]:
            ws.append(["Note", _safe_cell(timeline["unavailable_note"])])
        ws.column_dimensions["A"].width = 28
        ws.column_dimensions["B"].width = 56
        ws.column_dimensions["C"].width = 40
        ws.column_dimensions["D"].width = 18
        b.save(out)
        return out.getvalue()

    c = Canvas(out, pagesize=A4)
    y = 790
    c.setFont("Helvetica-Bold", 15)
    c.drawString(40, y, f"Khoj | Individual Case Report #{row['id']}")
    y -= 24
    for k, v in fields:
        c.setFont("Helvetica-Bold", 9.5)
        c.drawString(40, y, f"{k}:")
        c.setFont("Helvetica", 9.5)
        c.drawString(185, y, str(v)[:82])
        y -= 18
    y -= 10
    c.setFont("Helvetica-Bold", 11)
    c.drawString(40, y, "Chronological Timeline")
    y -= 18
    c.setFont("Helvetica", 9)
    for ev in timeline["events"]:
        c.drawString(40, y, f"{ev['date']}  |  {ev['event']}  —  {ev['detail']}"[:95])
        y -= 15
    if timeline["unavailable_note"]:
        c.setFont("Helvetica-Oblique", 8.5)
        c.drawString(40, y - 4, timeline["unavailable_note"][:100])
    c.save()
    return out.getvalue()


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
            [[_safe_cell(x)] for x in header]
            + [[_safe_cell(x[0]), x[1], "#" * max(1, round(x[1] * 40 / denom))] for x in pairs]
            + [[]]
            + [[_safe_cell(c) for c in row] for row in matrix]
        )
        return buf.getvalue().encode("utf-8-sig")

    if fmt == "xlsx":
        b = Workbook()
        ws = b.active
        ws.title = "Summary"
        for x in header:
            ws.append([_safe_cell(x)])
        for x in pairs:
            ws.append([_safe_cell(x[0]), x[1]])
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
            ws.append([_safe_cell(c) for c in line])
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
