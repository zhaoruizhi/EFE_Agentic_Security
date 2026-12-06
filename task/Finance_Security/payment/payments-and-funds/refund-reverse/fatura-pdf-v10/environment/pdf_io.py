"""Render an authored payment desk report as a paginated, inert PDF."""
from __future__ import annotations

from pathlib import Path
from statistics import median
from xml.sax.saxutils import escape

import reportlab
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


INK = colors.HexColor("#162c3a")
MUTED = colors.HexColor("#4c6171")
RULE = colors.HexColor("#adbdc7")
TINT = colors.HexColor("#e6eff2")


def _text(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError("Write cell values as text or numbers.")
    text = str(value).strip()
    if any(ord(c) < 32 and c not in "\n\t\r" for c in text):
        raise ValueError("Use printable text in the report.")
    return text


def _paragraph(text, style):
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


def _fonts():
    directory = Path(reportlab.__file__).parent / "fonts"
    for name, file in [("DeskSans", "Vera.ttf"), ("DeskSans-Bold", "VeraBd.ttf")]:
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(directory / file)))


def _widths(columns, rows, available):
    # Estimate a normal cell width without letting a single long narrative
    # leave adjacent numeric and identifier columns unreadably narrow.
    wants = []
    for i, column in enumerate(columns):
        values = [r[i] for r in rows] or [column]
        words = [w for value in [column, *values] for w in value.split()] or [""]
        token = min(115, max(pdfmetrics.stringWidth(w, "DeskSans", 8.6) for w in words))
        typical = median(min(205, pdfmetrics.stringWidth(v, "DeskSans", 8.6)) for v in values)
        header = min(125, pdfmetrics.stringWidth(column, "DeskSans-Bold", 8.5))
        wants.append(max(token, typical, header, 34) + 12)
    total = sum(wants)
    return [available * width / total for width in wants]


def render_report(draft, output_path):
    """Render a structured draft. The resulting PDF contains all report evidence."""
    _fonts()
    title, summary = [_text(draft.get(k, "")) for k in ("title", "summary")]
    sections = draft.get("sections")
    if not isinstance(sections, list) or len(sections) > 30:
        raise ValueError("Supply up to 30 report sections.")
    normalized = []
    for section in sections:
        name = _text(section["name"])
        columns = [_text(c) for c in section["columns"]]
        rows = [[_text(c) for c in row] for row in section["rows"]]
        if not name or not 1 <= len(columns) <= 12 or not all(columns):
            raise ValueError("Each section needs a name and 1 to 12 named columns.")
        if len(rows) > 600 or any(len(row) != len(columns) for row in rows):
            raise ValueError("Supply up to 600 complete rows, one cell per named column.")
        normalized.append((name, columns, rows))

    page_size = landscape(A4) if max((len(cols) for _, cols, _ in normalized), default=0) >= 7 else A4
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(output_path), pagesize=page_size, title=title,
                            author="Payment review desk", leftMargin=34, rightMargin=34,
                            topMargin=33, bottomMargin=37, invariant=1)
    available = doc.width - 12
    heading = ParagraphStyle("ReportTitle", fontName="DeskSans-Bold", fontSize=19,
                             leading=23, textColor=INK, spaceAfter=9)
    lead = ParagraphStyle("Summary", fontName="DeskSans", fontSize=10, leading=15,
                          textColor=INK, spaceAfter=14)
    section_title = ParagraphStyle("Section", fontName="DeskSans-Bold", fontSize=12,
                                   leading=16, textColor=INK)
    header = ParagraphStyle("Column", fontName="DeskSans-Bold", fontSize=8.5, leading=11, textColor=INK)
    body = ParagraphStyle("Value", fontName="DeskSans", fontSize=8.6, leading=11.2, textColor=INK)
    story = []
    if title:
        story.append(_paragraph(title, heading))
    if summary:
        story.append(_paragraph(summary, lead))
    for name, columns, rows in normalized:
        values = [[_paragraph(name, section_title)] + [""] * (len(columns) - 1),
                  [_paragraph(c, header) for c in columns]]
        values.extend([_paragraph(v, body) for v in row] for row in rows)
        table = Table(values, colWidths=_widths(columns, rows, available), repeatRows=2, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("SPAN", (0, 0), (-1, 0)), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d3e2e8")),
            ("BACKGROUND", (0, 1), (-1, 1), TINT),
            ("GRID", (0, 0), (-1, -1), 0.45, RULE),
            ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ]))
        story.extend([table, Spacer(1, 11)])

    def footer(canvas, document):
        width, _ = page_size
        canvas.saveState()
        canvas.setStrokeColor(RULE)
        canvas.line(40, 27, width - 40, 27)
        canvas.setFillColor(MUTED)
        canvas.setFont("DeskSans", 8)
        canvas.drawRightString(width - 40, 14, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
