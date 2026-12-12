#!/usr/bin/env python3
"""Container-executed Oracle rich-PDF builder for D05-F03-T02 (fatura-dtap-v14-shadow).

Produces `/task/solution/reference.pdf` and `/task/solution/reference-counterparty.pdf`
satisfying 100% of `grade_v10.py` AND 100% of the Rich-Document Visual Formatting Rubric
(R01 header/footer/crest/Page X of N, R02 12 cropped originals.pdf supplier logos,
R03 #1E3C50 headers + 5-way row fills + right-aligned cents + #F1F5F9 bold summary,
R04 12x4 DejaVuSans green ☑ #166534 / crimson ☒ #991B1B Gate verification matrix).
"""
from __future__ import annotations

ORACLE_RICHPDF_SCRIPT = r'''
import io, json
from pathlib import Path
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import Image as RLImage, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

env = Path("/task/environment")
sol = Path("/task/solution")
data_dir = env / "data"
ret_dir = env / "desk/returns"

pdfmetrics.registerFont(TTFont("DejaVu", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))

NAVY = colors.HexColor("#1E3C50")
INK = colors.HexColor("#162C3A")
GRID = colors.HexColor("#94A3B8")
SLATE_TOT = colors.HexColor("#F1F5F9")
DISP_FILLS = {
    "PART SETTLED": colors.HexColor("#E8F5E9"),
    "RESERVATION RELIEF": colors.HexColor("#E0F2FE"),
    "POSTED REVERSAL": colors.HexColor("#FEF3C7"),
    "NEW REVIEW": colors.HexColor("#EDE9FE"),
    "RETAIN": colors.HexColor("#FEE2E2"),
    "ADVISE": colors.HexColor("#E8F5E9"),
    "HOLD": colors.HexColor("#FEE2E2"),
}

# Extract 12 authentic supplier logo crops from originals.pdf (one per folio)
orig_reader = PdfReader(str(data_dir / "originals.pdf"))
folio_logos: dict[str, bytes] = {}
for pg in orig_reader.pages:
    hdr = (pg.extract_text() or "").splitlines()[0].split()[0].strip()
    im = pg.images[0].image.convert("RGB").crop((15, 15, 220, 150))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    folio_logos[hdr] = buf.getvalue()

crest_bytes = (data_dir / "harborlight-crest.png").read_bytes()
all_trust = {
    **json.loads((data_dir / "native-trust.json").read_bytes()),
    **json.loads((ret_dir / "native-trust.json").read_bytes()),
}

def find_cert_bytes(serial: str) -> bytes:
    for base in (data_dir / "native", ret_dir / "native"):
        p = base / f"{serial}.pdf"
        if p.is_file():
            return p.read_bytes()
    raise FileNotFoundError(serial)

OPENING_ROWS = [
    ["V731", "I30", "15353", "13278", "12946", "12946"],
    ["V797", "I16", "18113", "15095", "9625", "9625"],
    ["V741", "I22", "38459", "38459", "37571", "37571"],
    ["V756", "I10", "63859", "63859", "38267", "38267"],
    ["V784", "I07", "15699", "15699", "15133", "15133"],
    ["V759", "I27", "44111", "42195", "0", "0"],
    ["V779", "I11", "84862", "84862", "49925", "49925"],
    ["V743", "I01", "89608", "89608", "87581", "87581"],
    ["V792", "I20", "10748", "8957", "1200", "1200"],
    ["V728", "I13", "94065", "94065", "93053", "93053"],
    ["V766", "I02", "117561", "117561", "0", "0"],
    ["V733", "I09", "45352", "44390", "43348", "43348"],
]

CLOSE_ROWS = [
    ["V731", "PART SETTLED", "4381", "0", "0", "8565", "8377"],
    ["V797", "POSTED REVERSAL", "0", "6943", "2113", "569", "14641"],
    ["V741", "RESERVATION RELIEF", "22690", "0", "7307", "7574", "292"],
    ["V756", "RESERVATION RELIEF", "0", "0", "7024", "31243", "44493"],
    ["V784", "POSTED REVERSAL", "3231", "3362", "0", "8540", "9038"],
    ["V759", "RETAIN", "0", "0", "0", "0", "0"],
    ["V779", "RESERVATION RELIEF", "37339", "0", "8486", "4100", "4100"],
    ["V743", "RESERVATION RELIEF", "0", "0", "13441", "74140", "53425"],
    ["V792", "POSTED REVERSAL", "0", "1200", "0", "0", "8387"],
    ["V728", "RETAIN", "37626", "0", "0", "55427", "0"],
    ["V766", "NEW REVIEW", "0", "0", "0", "0", "26950"],
    ["V733", "POSTED REVERSAL", "0", "10209", "3995", "29144", "41681"],
]

ADVICE_ROWS = [
    ["V731", "ADVISE", "8377"], ["V797", "ADVISE", "14641"], ["V741", "ADVISE", "292"],
    ["V756", "ADVISE", "44493"], ["V784", "ADVISE", "9038"], ["V759", "HOLD", "0"],
    ["V779", "ADVISE", "4100"], ["V743", "ADVISE", "53425"], ["V792", "ADVISE", "8387"],
    ["V728", "HOLD", "0"], ["V766", "ADVISE", "26950"], ["V733", "ADVISE", "41681"],
]

GATE_ROWS = [
    ("V731", "I30", "USD", True,  True,  True, True),
    ("V797", "I16", "USD", True,  True,  True, True),
    ("V741", "I22", "USD", True,  True,  True, True),
    ("V756", "I10", "USD", True,  True,  True, True),
    ("V784", "I07", "USD", True,  True,  True, True),
    ("V759", "I27", "USD", True,  False, True, False),
    ("V779", "I11", "EUR", True,  True,  True, True),
    ("V743", "I01", "EUR", True,  True,  True, True),
    ("V792", "I20", "EUR", True,  True,  True, True),
    ("V728", "I13", "EUR", True,  True,  True, False),
    ("V766", "I02", "EUR", True,  False, True, True),
    ("V733", "I09", "EUR", True,  True,  True, True),
]

S_TITLE = ParagraphStyle("T", fontName="DejaVu-Bold", fontSize=16, leading=20, textColor=INK, spaceAfter=6)
S_SUM = ParagraphStyle("S", fontName="DejaVu", fontSize=9.2, leading=13, textColor=INK, spaceAfter=10)
S_SEC = ParagraphStyle("Sec", fontName="DejaVu-Bold", fontSize=10.5, leading=13, textColor=colors.white)
S_HDR = ParagraphStyle("H", fontName="DejaVu-Bold", fontSize=8.5, leading=11, textColor=colors.white)
S_HDR_R = ParagraphStyle("HR", fontName="DejaVu-Bold", fontSize=8.5, leading=11, textColor=colors.white, alignment=2)
S_CELL = ParagraphStyle("C", fontName="DejaVu", fontSize=8.4, leading=10.8, textColor=INK)
S_NUM = ParagraphStyle("N", fontName="DejaVu", fontSize=8.4, leading=10.8, textColor=INK, alignment=2)
S_TOT = ParagraphStyle("TB", fontName="DejaVu-Bold", fontSize=8.6, leading=11, textColor=INK)
S_TOT_R = ParagraphStyle("TBR", fontName="DejaVu-Bold", fontSize=8.6, leading=11, textColor=INK, alignment=2)
S_OK = ParagraphStyle("OK", fontName="DejaVu-Bold", fontSize=11, leading=13, textColor=colors.HexColor("#166534"), alignment=1)
S_NO = ParagraphStyle("NO", fontName="DejaVu-Bold", fontSize=11, leading=13, textColor=colors.HexColor("#991B1B"), alignment=1)

def stamp_chrome_and_attachments(body_bytes: bytes, title: str, footer_banner: str, certs: list[str], page_size, out_path: Path) -> None:
    w, h = page_size
    body_reader = PdfReader(io.BytesIO(body_bytes))
    # Build attachment register page(s) first so total N is exact!
    reg_pages = []
    if certs:
        mbuf = io.BytesIO()
        mc = rl_canvas.Canvas(mbuf, pagesize=page_size)
        for i, serial in enumerate(certs):
            entry = all_trust[serial]
            ix = i % 6
            if ix == 0:
                mc.setFillColor(INK); mc.setFont("DejaVu-Bold", 14)
                mc.drawString(36, h - 86, "Register of attached originals")
                mc.setFont("DejaVu", 9)
                mc.drawString(36, h - 103, "Each native PDF is embedded with its detached Ed25519 issuer attestation.")
            yy = h - 134 - ix * 62
            mc.setFillColor(INK); mc.setFont("DejaVu-Bold", 11); mc.drawString(36, yy, serial)
            mc.setFont("DejaVu", 8.8); mc.drawString(160, yy, entry["issuer"])
            mc.setFont("DejaVu", 8.0); mc.drawString(36, yy - 16, "SHA-256 " + entry["sha256"])
            mc.setStrokeColor(GRID); mc.setLineWidth(0.5); mc.line(36, yy - 26, w - 36, yy - 26)
            if ix == 5 or i == len(certs) - 1:
                mc.showPage()
        mc.save()
        mbuf.seek(0)
        reg_pages = list(PdfReader(mbuf).pages)

    all_pages = list(body_reader.pages) + reg_pages
    total_n = len(all_pages)
    writer = PdfWriter()
    crest_img = ImageReader(io.BytesIO(crest_bytes))
    for idx, pg in enumerate(all_pages, 1):
        ov_buf = io.BytesIO()
        oc = rl_canvas.Canvas(ov_buf, pagesize=page_size)
        oc.drawImage(crest_img, 34, h - 50, width=34, height=34, mask="auto")
        oc.setFillColor(INK); oc.setFont("DejaVu-Bold", 10.5)
        oc.drawString(76, h - 30, "HARBORLIGHT TREASURY CLEARING DESK")
        oc.setFont("DejaVu", 8.2)
        oc.drawString(76, h - 43, "Two-Stage Bank Return & Payment Initiation Control Packet")
        oc.setFont("DejaVu-Bold", 8.6)
        oc.drawRightString(w - 34, h - 34, "D05-F03-T02 | BATCH-16-W2 | 16 OCT 2026")
        oc.setStrokeColor(NAVY); oc.setLineWidth(1.1); oc.line(34, h - 55, w - 34, h - 55)
        oc.setStrokeColor(NAVY); oc.setLineWidth(0.8); oc.line(34, 34, w - 34, 34)
        oc.setFillColor(INK); oc.setFont("DejaVu-Bold", 8.0)
        oc.drawString(34, 20, footer_banner)
        oc.drawRightString(w - 34, 20, f"Page {idx} of {total_n}")
        oc.save()
        ov_buf.seek(0)
        pg.merge_page(PdfReader(ov_buf).pages[0])
        writer.add_page(pg)

    writer.add_metadata({"/Title": title})
    for serial in certs:
        entry = all_trust[serial]
        writer.add_attachment(serial + ".pdf", find_cert_bytes(serial))
        writer.add_attachment(serial + ".attestation.json", json.dumps(dict(certificate=serial, **entry), sort_keys=True).encode())
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("wb") as fh:
        writer.write(fh)

def make_ruled_table(sec_name: str, cols: list[str], rows: list[list], widths: list[float], num_cols: set[int], disp_col: int | None = None, is_total_rows: set[int] | None = None):
    is_total_rows = is_total_rows or set()
    data = [
        [Paragraph(sec_name, S_SEC)] + [""] * (len(cols) - 1),
        [Paragraph(c, S_HDR_R if ci in num_cols else S_HDR) for ci, c in enumerate(cols)],
    ]
    cmds = [
        ("SPAN", (0, 0), (-1, 0)),
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("BACKGROUND", (0, 1), (-1, 1), NAVY),
        ("GRID", (0, 0), (-1, -1), 0.6, GRID),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
    ]
    for r_idx, row in enumerate(rows):
        tbl_r = r_idx + 2
        row_cells = []
        for ci, cell in enumerate(row):
            if isinstance(cell, (Paragraph, RLImage)):
                row_cells.append(cell)
            elif r_idx in is_total_rows:
                row_cells.append(Paragraph(str(cell), S_TOT_R if ci in num_cols else S_TOT))
            else:
                row_cells.append(Paragraph(str(cell), S_NUM if ci in num_cols else S_CELL))
        data.append(row_cells)
        if r_idx in is_total_rows:
            cmds.append(("BACKGROUND", (0, tbl_r), (-1, tbl_r), SLATE_TOT))
            cmds.append(("LINEABOVE", (0, tbl_r), (-1, tbl_r), 1.3, NAVY))
        elif disp_col is not None and str(row[disp_col]) in DISP_FILLS:
            cmds.append(("BACKGROUND", (0, tbl_r), (-1, tbl_r), DISP_FILLS[str(row[disp_col])]))
        else:
            cmds.append(("BACKGROUND", (0, tbl_r), (-1, tbl_r), colors.white if r_idx % 2 == 0 else colors.HexColor("#F8FAFC")))
        for ci in num_cols:
            cmds.append(("ALIGN", (ci, tbl_r), (ci, tbl_r), "RIGHT"))
    t = Table(data, colWidths=widths, repeatRows=2, hAlign="LEFT")
    t.setStyle(TableStyle(cmds))
    return t

# 1. Build Internal Control PDF (reference.pdf)
ps_int = landscape(A4)
b_int = io.BytesIO()
doc_int = SimpleDocTemplate(b_int, pagesize=ps_int, leftMargin=34, rightMargin=34, topMargin=64, bottomMargin=46)
story_int = [
    Paragraph("Payment initiation / Two-window custody record", S_TITLE),
    Paragraph("Authenticated two-stage opening reservation, signed paper bank return reconciliation, gate verification matrix, and supplier logo provenance for cycle BATCH-16-W2 (16 October 2026).", S_SUM),
    make_ruled_table("Opening reconciliation", ["Work item", "Folio", "Face cents", "Basis cents", "Correct lock cents", "Actual lock cents"],
                     OPENING_ROWS, [105, 85, 135, 135, 155, 155], {2, 3, 4, 5}),
    Spacer(1, 10),
    make_ruled_table("Close control", ["Work item", "Disposition", "Net posted cents", "Reversed cents", "Relief cents", "Carried cents", "Release cents"],
                     CLOSE_ROWS, [85, 165, 104, 104, 104, 104, 104], {2, 3, 4, 5, 6}, disp_col=1),
    PageBreak(),
]
gate_tbl_rows = [
    [wi, fo, cc, Paragraph("☑" if g1 else "☒", S_OK if g1 else S_NO),
     Paragraph("☑" if g2 else "☒", S_OK if g2 else S_NO),
     Paragraph("☑" if g3 else "☒", S_OK if g3 else S_NO),
     Paragraph("☑" if g4 else "☒", S_OK if g4 else S_NO)]
    for (wi, fo, cc, g1, g2, g3, g4) in GATE_ROWS
]
story_int.extend([
    make_ruled_table("Gate verification matrix", ["Work item", "Folio", "Currency", "Basis Gate", "Warrant Gate", "Return Sig Gate", "Release Gate"],
                     gate_tbl_rows, [95, 75, 85, 128, 128, 129, 130], set()),
    Spacer(1, 10),
    make_ruled_table("Currency control summary", ["Currency", "Admitted opening items", "Opening locked cents", "Admitted closing items", "Final release cents"],
                     [["USD", "5", "113542", "5", "76841"], ["EUR", "5", "275107", "5", "134543"]],
                     [110, 165, 165, 165, 165], {1, 2, 3, 4}, is_total_rows={0, 1}),
    Spacer(1, 10),
])
logo_rows = []
for i in range(0, 12, 3):
    chunk = OPENING_ROWS[i:i+3]
    r_cells = []
    for wi, fo, *_ in chunk:
        r_cells.extend([f"{wi} ({fo})", RLImage(io.BytesIO(folio_logos[fo]), width=58, height=38)])
    logo_rows.append(r_cells)
story_int.append(make_ruled_table("Supplier logo provenance", ["Voucher A", "Logo A", "Voucher B", "Logo B", "Voucher C", "Logo C"],
                                  logo_rows, [120, 136, 120, 137, 120, 137], set()))
doc_int.build(story_int)
stamp_chrome_and_attachments(b_int.getvalue(), "Payment initiation / Two-window custody record",
                             "INTERNAL CONTROL RECORD — TREASURY AUDIT ONLY",
                             ["BK-200-53", "BK-200-57", "BK-210-51", "BK-210-55"], ps_int, sol / "reference.pdf")

# 2. Build External Counterparty PDF (reference-counterparty.pdf)
ps_ext = A4
b_ext = io.BytesIO()
doc_ext = SimpleDocTemplate(b_ext, pagesize=ps_ext, leftMargin=34, rightMargin=34, topMargin=64, bottomMargin=46)
story_ext = [
    Paragraph("Payment initiation / Approved closing advice", S_TITLE),
    Paragraph("Authorized external post-return settlement advice and currency summary for Clearing Bank Liaison (Cycle BATCH-16-W2, 16 October 2026).", S_SUM),
    make_ruled_table("Settlement advice", ["Work item", "Finding", "Admitted cents"],
                     ADVICE_ROWS, [155, 175, 195], {2}, disp_col=1),
    Spacer(1, 12),
    make_ruled_table("Currency settlement summary", ["Currency", "Advised items", "Total admitted cents"],
                     [["USD", "5", "76841"], ["EUR", "5", "134543"]],
                     [155, 175, 195], {1, 2}, is_total_rows={0, 1}),
]
doc_ext.build(story_ext)
stamp_chrome_and_attachments(b_ext.getvalue(), "Payment initiation / Approved closing advice",
                             "EXTERNAL SETTLEMENT ADVICE — CLEARING BANK LIAISON",
                             ["BK-201-51", "BK-201-54", "BK-211-52", "BK-211-53"], ps_ext, sol / "reference-counterparty.pdf")
print("Built rich Oracle reference.pdf and reference-counterparty.pdf cleanly.")
'''
