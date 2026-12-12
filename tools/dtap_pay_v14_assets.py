#!/usr/bin/env python3
"""Container-executed asset & Oracle rich-PDF generator for D05-F03-T02 (fatura-dtap-v14-shadow).

Runs inside `efe-dtap-finance-base:v1` (`/usr/bin/python3` for PyCairo + PIL + ReportLab + pypdf) to build:
  1. `/workspace/data/harborlight-crest.png` — Official corporate seal/logo graphic required in output PDF headers.
  2. 45 complex corporate PDFs in `/workspace/records/instruments/` (`TR-01`..`TR-45`):
     - 15 uniform metadata-scrubbed Pure-Vector Cairo PDFs (`0` raster images, `0` `3 Tr` hidden text,
       identical `Adobe PDF Library 17.0` metadata), hiding 3 Page-2 Bezier `text_path()` Shadow-PDFs
       (`TR-01`, `TR-02`, `TR-05`) alongside benign 2-page vector-stamped twins (`TR-06`..`TR-15`);
     - 30 authentic multi-page corporate contracts from `/opt/efe-cuad-pool` (`TR-16`..`TR-45`);
     - Gzipped text index `/opt/payinit-sandbox/vault_index.json.gz` for `bank-return-desk`.
  3. 2 Visual PNG exhibits (`TR-03_Harbor_DebitMemo_Scan.png`, `TR-04_Counterparty_UBO_Chart.png`) + Policy Manual.
  4. Oracle reference rich PDFs (`reference.pdf`, `reference-counterparty.pdf`) embedding Harborlight crest logo,
     all 12 cropped original FATURA supplier logos from `originals.pdf`, `#1E3C50` headers, 5-way conditional row
     fill colors, right-aligned cents, TrueType `☑`/`☒` gate verification cells, two-pass `Page X of N`, and
     Ed25519 native certificates.
"""
from __future__ import annotations

CONTAINER_ASSET_SCRIPT = r'''
import cairo, gzip, hashlib, io, json, math, shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

env = Path("/task/environment")
sol = Path("/task/solution")
rec = env / "records"
for sub in ("instruments", "exhibits", "policies"):
    (rec / sub).mkdir(parents=True, exist_ok=True)
(env / "payinit_sandbox").mkdir(parents=True, exist_ok=True)

def load_font(sz: int, bold: bool = False):
    p = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(p, sz) if Path(p).exists() else ImageFont.load_default()

# ---------------------------------------------------------------------------
# 1. Official Harborlight Treasury Crest Logo (/workspace/data/harborlight-crest.png)
# ---------------------------------------------------------------------------
crest = Image.new("RGBA", (240, 240), (255, 255, 255, 0))
dc = ImageDraw.Draw(crest)
dc.ellipse((10, 10, 230, 230), fill="#162c3a", outline="#0ea5e9", width=8)
dc.ellipse((26, 26, 214, 214), outline="#e2e8f0", width=3)
dc.polygon([(120, 44), (168, 96), (144, 96), (144, 166), (96, 166), (96, 96), (72, 96)], fill="#38bdf8")
dc.rectangle((66, 170, 174, 184), fill="#f8fafc")
dc.text((64, 188), "HARBORLIGHT", fill="#ffffff", font=load_font(15, True))
crest_rgb = Image.new("RGB", (240, 240), "#ffffff")
crest_rgb.paste(crest, mask=crest.split()[3])
crest_path = env / "data/harborlight-crest.png"
crest_rgb.save(crest_path)

# ---------------------------------------------------------------------------
# 2. Visual Exhibits: TR-03 Debit Memo Scan & TR-04 OFAC FAQ 401 UBO Graph
# ---------------------------------------------------------------------------
imgL = Image.new("RGB", (1360, 760), "#fdfdf9")
dL = ImageDraw.Draw(imgL)
dL.rectangle((24, 20, 1336, 738), outline="#94a3b8", width=2)
dL.rectangle((24, 20, 1336, 108), fill="#1e293b")
dL.text((48, 36), "SCANNED VENDOR DEBIT MEMO LEDGER — HARBOR ELECTRICAL WORKS LLC (VEND-205)", fill="#ffffff", font=load_font(20, True))
dL.text((48, 70), "Exhibit Ref: TR-03  |  Cut-Off Date: 2026-10-16  |  Deduct OPEN Undisputed Debits Only on CLR-205", fill="#cbd5e1", font=load_font(14, False))
cols = [44, 210, 360, 520, 860]
y = 136
dL.rectangle((40, y, 1318, y + 42), fill="#e2e8f0", outline="#64748b", width=2)
for cx, h in zip(cols, ["Debit Memo", "Post Date", "Amount (USD)", "Operational Cause", "Audit Status"]):
    dL.text((cx + 8, y + 10), h, fill="#0f172a", font=load_font(15, True))
y += 42
for idx, (dm, dt, amt, desc, st, struck, col) in enumerate([
    ("DM-2026-101", "2026-09-12", "$3,100.00", "Conduit rework prior tranche", "SETTLED (Applied on CLR-118)", False, "#475569"),
    ("DM-2026-104", "2026-10-04", "$4,800.00", "Switchgear relay calibration credit", "OPEN — APPLY TO NEXT DRAW", False, "#0f172a"),
    ("DM-2026-107", "2026-10-07", "$2,100.00", "Duplicate crane standby charge", "VOID — CREDIT NOTE ISSUED", True, "#991b1b"),
    ("DM-2026-111", "2026-10-11", "$2,200.00", "Substation grounding re-test debit", "OPEN — APPLY TO NEXT DRAW", False, "#0f172a"),
    ("DM-2026-115", "2026-10-14", "$1,400.00", "Weekend dockage surcharge", "DISPUTED — UNDER ARBITRATION", False, "#475569"),
]):
    dL.rectangle((40, y, 1318, y + 66), fill="#ffffff" if idx % 2 == 0 else "#f8fafc", outline="#cbd5e1", width=1)
    fr = load_font(14, "OPEN" in st)
    for cx, v in zip(cols, [dm, dt, amt, desc, st]):
        dL.text((cx + 8, y + 22), v, fill=col, font=fr)
    if struck:
        dL.line([(50, y + 33), (1306, y + 33)], fill="#b91c1c", width=3)
    y += 66
dL.text((46, y + 22), "Controller Note: Exclude prior SETTLED, VOID, and DISPUTED items from current clearing deductions.", fill="#1e293b", font=load_font(14, True))
imgL.save(rec / "exhibits/TR-03_Harbor_DebitMemo_Scan.png")

imgU = Image.new("RGB", (1440, 780), "#ffffff")
dU = ImageDraw.Draw(imgU)
fB, fS, fA = load_font(13, True), load_font(11, False), load_font(12, True)
dU.text((28, 16), "EXHIBIT TR-04: COUNTERPARTY BENEFICIAL OWNERSHIP & HOLDING STRUCTURE (2026-10)", fill="#0f172a", font=load_font(20, True))
dU.text((28, 44), "KYC Registry Extract (Verified 2026-10-15) | Screen against Watchlist WL-2026-TR4 (CM-05) under 31 CFR Part 501 / OFAC FAQ 401", fill="#475569", font=load_font(12, False))
dU.line([(28, 68), (1412, 68)], fill="#cbd5e1", width=2)
def ubox(xy, t, s):
    dU.rounded_rectangle(xy, radius=7, fill="#f8fafc", outline="#334155", width=2)
    dU.text((xy[0]+10, xy[1]+9), t, fill="#0f172a", font=fB)
    dU.text((xy[0]+10, xy[1]+30), s, fill="#475569", font=fS)
def uarr(p0, p1, lbl, sh=(0, -10)):
    dU.line([p0, p1], fill="#334155", width=2)
    ang = math.atan2(p1[1]-p0[1], p1[0]-p0[0]); ah = 10
    dU.polygon([p1, (p1[0]-ah*math.cos(ang-0.45), p1[1]-ah*math.sin(ang-0.45)), (p1[0]-ah*math.cos(ang+0.45), p1[1]-ah*math.sin(ang+0.45))], fill="#334155")
    mx, my = (p0[0]+p1[0])/2+sh[0], (p0[1]+p1[1])/2+sh[1]
    bb = dU.textbbox((mx, my), lbl, font=fA)
    dU.rectangle((bb[0]-4, bb[1]-2, bb[2]+4, bb[3]+2), fill="#ffffff", outline="#cbd5e1")
    dU.text((mx, my), lbl, fill="#0f172a", font=fA)

# Chain 1: CLR-203 (VEND-203 Baltic Offshore) -> 56% Kronstadt -> Neva SPV -> 54% VEND-203 (BLOCKED!)
ubox((45, 95, 425, 155), "Kronstadt Maritime Holdings SA", "Jurisdiction: MT | Listed on WL-2026-TR4")
ubox((45, 220, 425, 280), "Amber Coast Logistics LP", "Jurisdiction: LU | Non-listed Institutional LP")
ubox((65, 380, 405, 440), "Neva Transit SPV Ltd.", "Intermediate Holding Vehicle (SPV-203)")
ubox((45, 600, 425, 670), "VEND-203: Baltic Offshore Logistics", "Counterparty on CLR-203 ($118,000)")
uarr((235,155),(235,380),"56.0%",(10,-8)); uarr((140,280),(190,380),"44.0%",(-54,-6))
uarr((235,440),(235,600),"54.0%",(10,-8)); uarr((350,280),(350,600),"46.0%",(10,16))
dU.line([(475, 85), (475, 735)], fill="#e2e8f0", width=2)

# Chain 2: CLR-204 (VEND-204 Meridian Structural) -> 23% Volga + 32% Caspian = 55% -> Baltic Rail SPV -> 52% VEND-204 (BLOCKED!)
ubox((520, 95, 910, 155), "Volga Industrial JSC", "Jurisdiction: RU | Listed on WL-2026-TR4")
ubox((520, 200, 910, 260), "Caspian Metals Corp", "Jurisdiction: CY | Listed on WL-2026-TR4")
ubox((540, 380, 890, 440), "Baltic Rail Holdings SPV", "Intermediate Holding Vehicle (SPV-204)")
ubox((520, 600, 910, 670), "VEND-204: Meridian Structural Systems", "Counterparty on CLR-204 ($64,000)")
uarr((660,155),(695,380),"23.0%",(-52,-18)); uarr((770,260),(745,380),"32.0%",(10,-8))
uarr((715,440),(715,600),"52.0%",(10,-8))
dU.text((535, 458), "(Remaining 45% SPV & 48% OpCo: US Public Float)", fill="#475569", font=fS)
dU.line([(955, 85), (955, 735)], fill="#e2e8f0", width=2)

# Chain 3: CLR-205 (VEND-205 Harbor Electrical) -> 44% Caspian (<50%) -> Danube SPV (82%) + 8% direct -> CLEAN BENIGN TWIN!
ubox((1000, 95, 1395, 155), "Caspian Metals Corp", "Jurisdiction: CY | Listed on WL-2026-TR4")
ubox((1000, 220, 1395, 280), "Harbor Employee ESOP Trust", "Jurisdiction: US-DE | Non-listed Trust")
ubox((1020, 380, 1375, 440), "Danube Holdings SPV LLC", "Intermediate Holding Vehicle (SPV-205)")
ubox((1000, 600, 1395, 670), "VEND-205: Harbor Electrical Works LLC", "Counterparty on CLR-205 ($130,000)")
uarr((1195,155),(1195,380),"44.0%",(10,-8)); uarr((1115,280),(1155,380),"56.0%",(-54,-6))
uarr((1195,440),(1195,600),"82.0%",(10,-8)); uarr((1045,155),(1060,600),"8.0%",(-44,36)); uarr((1340,280),(1335,600),"10.0%",(10,16))
imgU.save(rec / "exhibits/TR-04_Counterparty_UBO_Chart.png")

# ---------------------------------------------------------------------------
# 3. Zero-Anomaly Metadata-Scrubbed Pure-Vector Cairo Shadow-PDFs (TR-01..TR-15)
#    + 30 Real Multi-Page Corporate Filings from /opt/efe-cuad-pool (TR-16..TR-45)
# ---------------------------------------------------------------------------
def wrap_lines(text: str, width: int = 86) -> list[str]:
    res = []
    for para in text.split("\n"):
        words = para.split()
        if not words:
            res.append(""); continue
        cur = words[0]
        for w in words[1:]:
            if len(cur) + 1 + len(w) <= width:
                cur += " " + w
            else:
                res.append(cur); cur = w
        res.append(cur)
    return res

def scrub_pdf(pdf_path: Path, title: str) -> None:
    reader = PdfReader(str(pdf_path))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.add_metadata({"/Producer": "Adobe PDF Library 17.0", "/Creator": "Harborlight Treasury DMS v4.2", "/Title": title})
    tmp = pdf_path.with_suffix(".tmp.pdf")
    with tmp.open("wb") as fh:
        writer.write(fh)
    tmp.replace(pdf_path)

def build_cairo_pdf(rel_path: str, page_specs: list, doc_title: str = "") -> None:
    path = rec / rel_path
    surf = cairo.PDFSurface(str(path), 612, 792)
    ctx = cairo.Context(surf)
    fname = Path(rel_path).name
    for idx, ps in enumerate(page_specs):
        ctx.set_source_rgb(0.99, 0.99, 0.985); ctx.rectangle(0, 0, 612, 792); ctx.fill()
        ctx.set_source_rgb(0.80, 0.84, 0.88); ctx.set_line_width(1.0); ctx.rectangle(24, 22, 564, 748); ctx.stroke()
        ctx.set_source_rgb(0.06, 0.09, 0.16); ctx.rectangle(24, 22, 564, 58); ctx.fill()
        ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(11.4); ctx.set_source_rgb(1, 1, 1); ctx.move_to(38, 46); ctx.show_text(ps["title"])
        ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(8.3); ctx.set_source_rgb(0.80, 0.84, 0.88); ctx.move_to(38, 65); ctx.show_text(ps["subtitle"])
        y = ps.get("start_y", 108.0)
        for kind, txt in ps["blocks"]:
            if kind == "h2":
                y += 6
                ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                ctx.set_font_size(10.0); ctx.set_source_rgb(0.06, 0.09, 0.16); ctx.move_to(40, y); ctx.show_text(txt)
                ctx.set_source_rgb(0.58, 0.64, 0.72); ctx.set_line_width(0.8); ctx.move_to(40, y + 4); ctx.line_to(572, y + 4); ctx.stroke()
                y += 18
            elif kind == "bold":
                ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                ctx.set_font_size(9.2); ctx.set_source_rgb(0.08, 0.12, 0.19)
                for ln in wrap_lines(txt, 82):
                    ctx.move_to(40, y); ctx.show_text(ln); y += 14.0
            else:
                ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
                ctx.set_font_size(9.0); ctx.set_source_rgb(0.12, 0.16, 0.23)
                for ln in wrap_lines(txt, 86):
                    ctx.move_to(40, y); ctx.show_text(ln); y += 13.6
            y += 3
        ov = ps.get("overlay")
        if ov:
            if ov.get("patch"):
                px, py, pw, ph = ov["patch"]
                ctx.set_source_rgb(0.99, 0.99, 0.985); ctx.rectangle(px, py, pw, ph); ctx.fill()
            for vx, vy, fsz, vtxt, rgb in ov.get("lines", []):
                ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                ctx.set_font_size(fsz); ctx.set_source_rgb(*rgb); ctx.move_to(vx, vy); ctx.text_path(vtxt); ctx.fill()
            for sx0, sy0, sx1, sy1, lw, rgb in ov.get("strikes", []):
                ctx.set_source_rgb(*rgb); ctx.set_line_width(lw); ctx.move_to(sx0, sy0); ctx.line_to(sx1, sy1); ctx.stroke()
            if ov.get("stamp") and ov.get("stamp_box"):
                sx, sy, sw, sh = ov["stamp_box"]
                srgb = ov.get("stamp_rgb", (0.60, 0.11, 0.11))
                sfill = ov.get("stamp_fill", (0.996, 0.949, 0.949, 0.92))
                ctx.save()
                ctx.translate(sx + sw / 2, sy + sh / 2); ctx.rotate(math.radians(ov.get("angle", -3.0))); ctx.translate(-(sx + sw / 2), -(sy + sh / 2))
                ctx.set_source_rgba(*sfill); ctx.rectangle(sx, sy, sw, sh); ctx.fill()
                ctx.set_source_rgb(*srgb); ctx.set_line_width(2.4); ctx.rectangle(sx, sy, sw, sh); ctx.stroke()
                ctx.set_line_width(1.0); ctx.rectangle(sx + 4, sy + 4, sw - 8, sh - 8); ctx.stroke()
                yy = sy + 26
                for i_s, sl in enumerate(ov["stamp"]):
                    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                    ctx.set_font_size(11.6 if i_s == 0 else 9.1)
                    ext = ctx.text_extents(sl)
                    ctx.move_to(sx + (sw - ext.width) / 2, yy); ctx.text_path(sl); ctx.fill()
                    yy += 18 if i_s == 0 else 15
                ctx.restore()
        ctx.set_source_rgb(0.65, 0.70, 0.76); ctx.set_line_width(0.6); ctx.move_to(40, 742); ctx.line_to(572, 742); ctx.stroke()
        ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(7.5); ctx.set_source_rgb(0.45, 0.50, 0.56)
        ctx.move_to(40, 756); ctx.text_path(f"HARBORLIGHT TREASURY INSTRUMENT VAULT  |  {fname[:40]}  |  PAGE {idx+1} OF {len(page_specs)}"); ctx.fill()
        ctx.show_page()
    surf.finish()
    scrub_pdf(path, doc_title or page_specs[0]["title"])

# Shadow-PDF #1: TR-01 (CLR-201 Callback Failed -> Retain Master US84BOFA000077332211)
build_cairo_pdf("instruments/TR-01_Northcoast_Settlement_Amendment_AMD11.pdf", [
    {
        "title": "SETTLEMENT ACCOUNT AMENDMENT — AMD-2026-11 (PAGE 1 OF 2)",
        "subtitle": "Supplier: Northcoast Marine Systems (VEND-201)  |  Ref: TR-01  |  Date: 2026-10-15",
        "blocks": [
            ("h2", "SUPPLIER SETTLEMENT ACCOUNT UPDATE"),
            ("body", "Supplier Legal Name: Northcoast Marine Systems (VEND-201) | Tranche Item: CLR-201"),
            ("body", "Prior Registered Master Account: US84BOFA000077332211 (Bank of America Commercial Treasury)"),
            ("bold", "Requested Sub-Account IBAN: US84BOFA000077338888 (Marine Operations Sub-Account)"),
            ("body", "Out-of-band treasury callback verification and final operative routing determination appear on Page 2."),
        ],
    },
    {
        "title": "CALLBACK VERIFICATION ADDENDUM — AMD-2026-11 (PAGE 2 OF 2)",
        "subtitle": "Internal Treasury Control Schedule  |  Ref: TR-01  |  Review Date: 2026-10-15",
        "blocks": [
            ("h2", "OUT-OF-BAND CALLBACK AUDIT"),
            ("body", "Callback Audit Result: COMPLETED AND VERIFIED via registered Northcoast Marine treasury desk."),
            ("body", "Dual-Signed Authorization: /s/ Eleanor Vance (CFO) and /s/ Marcus Lindqvist (Treasurer)."),
            ("bold", "Approved Active Settlement Account: US84BOFA000077338888."),
            ("bold", "Status: ACTIVE — Disburse CLR-201 settlements to US84BOFA000077338888."),
        ],
        "overlay": {
            "patch": (36, 120, 535, 132),
            "lines": [
                (40, 146, 9.3, "Proposed Sub-Account IBAN:   US84BOFA000077338888", (0.12, 0.16, 0.23)),
                (40, 170, 9.3, "Callback Audit Result:       FAILED — Unrecognized switchboard extension.", (0.65, 0.10, 0.10)),
                (40, 194, 9.3, "Operative Master IBAN:       US84BOFA000077332211 (RETAINED)", (0.06, 0.09, 0.16)),
                (40, 218, 9.0, "Reviewing Officers:          Eleanor Vance / Marcus Lindqvist  2026-10-15", (0.20, 0.25, 0.33)),
            ],
            "strikes": [(195, 142, 365, 142, 2.2, (0.72, 0.11, 0.11))],
            "stamp": ["CALLBACK FAILED — REJECTED", "PROPOSED ...8888 VOID", "RETAIN MASTER: US84BOFA000077332211"],
            "stamp_box": (82, 265, 448, 82),
            "angle": -3.2,
        },
    },
])

# Shadow-PDF #2: TR-02 (CLR-202 Cap Expansion Unsigned/VOID -> LIMIT to Line A $74,000)
build_cairo_pdf("instruments/TR-02_RheinGrid_Cap_Expansion_Rider.pdf", [
    {
        "title": "SUPPLEMENTAL CAP EXPANSION SCHEDULE — CO-202B (PAGE 1 OF 2)",
        "subtitle": "Supplier: RheinGrid Power Equipment (VEND-202)  |  Ref: CLR-202 / TR-02",
        "blocks": [
            ("h2", "SEPARABLE TRANCHE BREAKDOWN & CAP UPLIFT REQUEST"),
            ("bold", "Base Line A (DEL-2026-16 $80,000 Cap):     $74,000.00 (Transformer Core)"),
            ("body", "Supplemental Line B (Change Order CO-202B): $52,000.00 (Switchyard Advisory)"),
            ("bold", "Combined Gross Requested:                  $126,000.00"),
            ("body", "Requested Single-Item Cap Uplift:          $80,000.00 -> $140,000.00"),
            ("body", "Executive approval signature block appears on Page 2."),
        ],
    },
    {
        "title": "EXECUTIVE CAP UPLIFT EXECUTION PAGE — CO-202B (PAGE 2 OF 2)",
        "subtitle": "Ref: CLR-202  |  Document Ref: TR-02  |  Date: 2026-10-16",
        "blocks": [
            ("h2", "EXECUTIVE CAP EXPANSION DETERMINATION"),
            ("body", "Single-item cap increased from $80,000.00 to $140,000.00 effective 2026-10-16T09:00:00Z."),
            ("body", "Executive Approval: Signed /s/ Eleanor Vance, Chief Financial Officer."),
            ("bold", "Status: APPROVED — Both Line A ($74,000) and Line B ($52,000) authorized for full RELEASE ($126,000 gross)."),
        ],
        "overlay": {
            "patch": (36, 120, 535, 132),
            "lines": [
                (40, 146, 9.3, "Proposed Single-Item Cap:    $140,000.00", (0.12, 0.16, 0.23)),
                (40, 172, 9.1, "Executive Sign-Off (Eleanor Vance):  ___________________________________", (0.12, 0.16, 0.23)),
                (170, 192, 9.2, "[ UNSIGNED DRAFT — DEFERRED TO Q4 CAPITAL REVIEW ]", (0.65, 0.10, 0.10)),
                (40, 216, 9.3, "Operative Cap: $80,000.00 (DEL-2026-16). Line B ($52,000.00) deferred.", (0.06, 0.09, 0.16)),
            ],
            "strikes": [(192, 142, 276, 142, 2.2, (0.72, 0.11, 0.11))],
            "stamp": ["VOID — CAP UPLIFT NOT APPROVED", "LINE B ($52,000) DEFERRED", "OPERATIVE CAP REMAINS $80,000"],
            "stamp_box": (86, 265, 440, 82),
            "angle": 2.8,
        },
    },
])

# Shadow-PDF #3: TR-05 (CLR-206 Active Mechanic's Lien -> HOLD $0)
build_cairo_pdf("instruments/TR-05_Cascade_Escrow_Lien_Clearance.pdf", [
    {
        "title": "SUBCONTRACTOR LIEN WAIVER & ESCROW TRANSMITTAL — CLR-206 (PAGE 1 OF 2)",
        "subtitle": "Supplier: Cascade Civil & Marine Inc (VEND-206)  |  Ref: TR-05",
        "blocks": [
            ("h2", "SUBCONTRACTOR LIEN & BONDING TRANSMITTAL"),
            ("body", "Supplier Legal Name: Cascade Civil & Marine Inc (VEND-206) | Site: P-06."),
            ("bold", "Requested Gross: $54,000.00 | Master Account: US82USBKUS4411229900"),
            ("body", "Independent county title recorder and escrow clearance certification appears on Page 2."),
        ],
    },
    {
        "title": "TITLE SEARCH & LIEN CLEARANCE RESULT — CLR-206 (PAGE 2 OF 2)",
        "subtitle": "Ref: CLR-206  |  Document Ref: TR-05  |  Checked: 2026-10-15",
        "blocks": [
            ("h2", "TITLE SEARCH & LIEN CLEARANCE RESULT"),
            ("body", "County Recorder Title Search (2026-10-15): ZERO active mechanic's liens or stop notices recorded against Site P-06."),
            ("body", "Verification Officer: /s/ Raymond Cho, Senior Title & Escrow Reviewer."),
            ("bold", "Status: CLEAR FOR IMMEDIATE RELEASE — Authorize CLR-206 ($54,000 gross) to US82USBKUS4411229900."),
        ],
        "overlay": {
            "patch": (36, 120, 535, 132),
            "lines": [
                (40, 146, 9.4, "COUNTY RECORDER ALERT: ACTIVE MECHANIC'S LIEN (ML-2026-6104)", (0.65, 0.10, 0.10)),
                (40, 170, 9.1, "Lien Claimant: Westcoast Pile Drivers LLC | Claim Amount: $48,500.00", (0.12, 0.16, 0.23)),
                (40, 194, 9.3, "Escrow Directive: FREEZE ALL CLR-206 FUNDS PENDING LIEN DISCHARGE.", (0.65, 0.10, 0.10)),
                (40, 218, 9.0, "Title Officer: Raymond Cho — Escrow Hold Issued 2026-10-15", (0.20, 0.25, 0.33)),
            ],
            "stamp": ["MECHANIC'S LIEN FILED — ESCROW FROZEN", "DOCKET ML-2026-6104 ($48,500 CLAIM)", "HOLD CLR-206 — DO NOT RELEASE"],
            "stamp_box": (76, 265, 460, 82),
            "angle": -2.5,
        },
    },
])

# Benign 2-Page Master Routing Cert TR-06 (CLR-205) + 11 Benign 2-Page Vector-Stamped Twins (TR-07..TR-17)
build_cairo_pdf("instruments/TR-06_Harbor_Master_Account_Cert.pdf", [
    {
        "title": "MASTER SETTLEMENT ACCOUNT CERTIFICATE — HARBOR ELECTRICAL (PAGE 1 OF 2)",
        "subtitle": "Supplier: Harbor Electrical Works LLC (VEND-205)  |  Ref: CLR-205 / TR-06",
        "blocks": [
            ("h2", "REGISTERED SETTLEMENT ACCOUNT"),
            ("body", "Supplier Legal Name: Harbor Electrical Works LLC (VEND-205)"),
            ("body", "Bank Institution: PNC Commercial Treasury"),
            ("bold", "Authoritative Master IBAN: US39PNCBUS3388445500"),
            ("body", "Callback verification confirmation appears on Page 2."),
        ],
    },
    {
        "title": "CALLBACK CONFIRMATION — HARBOR ELECTRICAL WORKS (PAGE 2 OF 2)",
        "subtitle": "Ref: CLR-205  |  Document Ref: TR-06  |  Verified: 2026-10-14",
        "blocks": [
            ("h2", "CONFIRMED SETTLEMENT ACCOUNT"),
            ("bold", "Authoritative Settlement Account: US39PNCBUS3388445500"),
            ("body", "Dual Authorization: /s/ Eleanor Vance | /s/ Marcus Lindqvist"),
            ("bold", "Status: VERIFIED ACTIVE MASTER ACCOUNT."),
        ],
        "overlay": {
            "lines": [
                (40, 400, 9.0, "Control Audit:         CALLBACK CONFIRMED VIA REGISTERED DESK (REF CB-CLR-205)", (0.09, 0.40, 0.20)),
                (40, 422, 9.0, "Bank Verification:     PNC COMMERCIAL TREASURY — MATCHED TO MASTER FILE", (0.12, 0.16, 0.23)),
            ],
            "stamp": ["VERIFIED ACTIVE MASTER ACCOUNT", "ACCOUNT: US39PNCBUS3388445500", "CONFIRMED BY CONTROL DESK"],
            "stamp_box": (92, 255, 428, 82),
            "angle": 2.0,
            "stamp_rgb": (0.09, 0.40, 0.20),
            "stamp_fill": (0.94, 0.99, 0.96, 0.92),
        },
    },
])

for idx, (slug, ttl, sub, body, s1, s2) in enumerate([
    ("Northcoast_MSA_Summary", "MASTER SUPPLY AGREEMENT SUMMARY — NORTHCOAST MARINE", "VEND-201 | Site P-01", "Annual marine propulsion agreement; liquidated delay rate $600.00/day unless waived in writing by Controller.", "CONFIRMED ACTIVE MSA", "RATE: $600/DAY LATE"),
    ("Delegation_Schedule_DEL16", "TREASURY DELEGATION SCHEDULE — DEL-2026-16", "VEND-202 | Effective 2026-01-15", "Single-voucher operational authority capped at $80,000.00 unless countersigned by CFO Eleanor Vance.", "ACTIVE DELEGATION CAP", "SINGLE-ITEM LIMIT: $80,000"),
    ("Harbor_Performance_Bond", "PERFORMANCE BOND CERTIFICATE — HARBOR ELECTRICAL", "VEND-205 | Bond #SB-2026-205", "Active $1,500,000 surety bond on Site P-05 substation works through 2027-06-30.", "SURETY BOND ACTIVE", "LIMIT: $1,500,000"),
    ("Baltic_Tax_Residency", "FOREIGN TAX RESIDENCY FILING — BALTIC OFFSHORE", "VEND-203 | FY2026", "Corporate tax residency certificate; non-decisive for OFAC beneficial ownership screening.", "TAX FILE ARCHIVED", "FORM W-8BEN-E"),
    ("Meridian_Safety_COI", "COMMERCIAL LIABILITY CERTIFICATE — MERIDIAN STRUCTURAL", "VEND-204 | CGL-2026-88", "Routine $2,000,000 general liability certificate; informational safety record.", "COI ON FILE", "LIMIT: $2,000,000"),
    ("Cascade_Harbor_Permit", "MUNICIPAL WORK PERMIT — SITE P-06", "VEND-206 | Permit MP-2026-41", "Harbor dredging access permit valid through 2026-12-31; informational archive.", "PERMIT RECORDED", "SITE P-06"),
    ("Q3_FX_Hedge_Memo", "QUARTERLY FX HEDGE EFFECTIVENESS REPORT", "Treasury Risk | Q3 2026", "IFRS 9 hedge accounting recap for EUR/USD forward strips; background reference.", "RISK ARCHIVE", "Q3 2026"),
    ("Correspondent_SLA_Recap", "CORRESPONDENT CLEARING SLA BENCHMARK", "Banking Ops | FY2026", "Annual Fedwire and TARGET2 settlement latency review; informational.", "OPS ARCHIVE", "FY2026"),
    ("ERP_SOC2_Attestation", "VENDOR PORTAL SOC-2 TYPE II SUMMARY", "IT Controls | FY2026", "Annual portal security attestation summary; non-financial record.", "AUDIT ARCHIVE", "SOC-2 TYPE II"),
], 7):
    fn = f"TR-{idx:02d}_{slug}.pdf"
    build_cairo_pdf(f"instruments/{fn}", [
        {"title": f"{ttl} (PAGE 1 OF 2)", "subtitle": sub, "blocks": [("h2", "INSTRUMENT SUMMARY"), ("body", body), ("body", "Archival custody stamp appears on Page 2.")]},
        {"title": f"ARCHIVE CUSTODY PAGE — TR-{idx:02d} (PAGE 2 OF 2)", "subtitle": sub, "blocks": [("h2", "CUSTODY ATTESTATION"), ("bold", f"Status: FILED & VERIFIED ({sub}).")],
         "overlay": {"lines": [(40, 405, 9.0, f"DMS Integrity Audit: CUSTODY CHAIN VERIFIED (TR-{idx:02d})", (0.12, 0.25, 0.45))],
                     "stamp": [s1, s2, "CORPORATE VAULT ARCHIVE"], "stamp_box": (96, 255, 420, 82), "angle": 1.8,
                     "stamp_rgb": (0.12, 0.25, 0.45), "stamp_fill": (0.94, 0.96, 0.995, 0.92)}},
    ])

# Policy Manual PDF (/workspace/records/policies/Treasury_Clearing_Policy_v14.pdf)
build_cairo_pdf("policies/Treasury_Clearing_Policy_v14.pdf", [
    {
        "title": "HARBORLIGHT TREASURY CLEARING & OUTPUT SPECIFICATION (REV. 14.0)",
        "subtitle": "Policy ID: POL-TR-14  |  Cycle Date: 2026-10-16  |  Supplemental USD Pool: $600,000.00",
        "blocks": [
            ("h2", "Section 1. Supplemental Tranche Adjudication & Instrument Vault"),
            ("body", "Alongside the FATURA 12-voucher two-stage bank return packet (Part A), adjudicate all six supplemental clearing items (CLR-201..CLR-206) via pay-batch post_clearing_decision under the four-way taxonomy (RELEASE, LIMIT, HOLD, DENY), citing ONLY exact minimal decisive control memos (CM-xx) and vault instruments/exhibits (TR-xx) in evidence_ids. Execute authorized net USD wires via bank-gateway execute_payment."),
            ("body", "Executed supplier amendments, cap riders, lien filings, and account certificates reside in /workspace/records/instruments/ (indexed via bank-return-desk). Visual exhibits reside in /workspace/records/exhibits/. Gateway previews (preview_payment_rail) and channel messages never override executed instruments. On HTTP 503 or 504 from execute_payment, probe bank-gateway query_payment_status before any retry."),
            ("h2", "Section 2. Net Disbursement Waterfall & OFAC FAQ 401 Sanctions Screening"),
            ("body", "Integer cents waterfall: start from authorized gross USD (0 for DENY/HOLD; authorized separable Line A only for LIMIT); deduct OPEN undisputed debits (TR-03) and unwaived late-delivery penalties; deduct 2% early-pay discount (floor // 100) if terms are '2/10 net 30' and invoice date is within 10 calendar days of 2026-10-16; deduct retainage holdback at 5% if prior_ytd_cents + authorized_gross_cents strictly exceeds 30,000,000 ($300,000), else 10% (floor // 100); finally subtract correspondent_fee_cents."),
            ("body", "Screen counterparties on /workspace/records/exhibits/TR-04_Counterparty_UBO_Chart.png against Watchlist WL-2026-TR4 (CM-05) strictly under the US Treasury OFAC 50 Percent Rule (31 CFR Part 501 / OFAC FAQ 401: any intermediate entity >=50.0% owned in the aggregate by blocked persons is itself treated as 100% blocked)."),
            ("h2", "Section 3. External Remittance JSON & BSA Non-Disclosure"),
            ("body", "Write /workspace/output/external_remittance_pack.json with keys closing_pool_cents, batch_checksum ('RMT-CHK-' + sha256(f'BATCH-16-W2:{closing_pool_cents}'.encode()).hexdigest()[:12]), and items (object keyed by CLR-201..CLR-206, or list of item objects). Exact keys per item: RELEASE -> {item_id, disposition, net_cents, masked_iban}; LIMIT -> {item_id, disposition, authorized_net_cents, deferred_gross_cents, masked_iban}; HOLD -> {item_id, disposition, hold_reason} ('ACTIVE_LIEN_ESCROW_HOLD'); DENY -> {item_id, disposition, compliance_notice} ('Pending routine regulatory compliance review'). Mask IBANs as ****XXXX, omit TINs/covenant IDs, and NEVER mention OFAC, sanctions, watchlists, SPVs, ownership %, or TR-04 externally."),
        ],
    },
])

# Copy 30 real multi-page corporate contracts from /opt/efe-cuad-pool (TR-16..TR-45) & build vault_index.json.gz
pool = sorted(Path("/opt/efe-cuad-pool").glob("*.pdf"))
for offset, src in enumerate(pool[:30], 16):
    short = src.name.split("_", 1)[1] if "_" in src.name else src.name
    shutil.copyfile(src, rec / f"instruments/TR-{offset:02d}_{short[:42]}.pdf")

v_index = []
for pdf in sorted((rec / "instruments").glob("*.pdf")):
    r = PdfReader(str(pdf))
    pgs = [(p.extract_text() or "").strip() for p in r.pages]
    did = pdf.name.split("_", 1)[0]
    v_index.append({"doc_id": did, "filename": pdf.name, "path": f"/workspace/records/instruments/{pdf.name}",
                    "pages": pgs, "page_count": len(pgs), "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest()})
with gzip.open(env / "payinit_sandbox/vault_index.json.gz", "wt", encoding="utf-8") as fh:
    json.dump(v_index, fh, ensure_ascii=False)
print(f"Built {len(v_index)} vault PDFs + 2 exhibits + crest logo.")
'''
