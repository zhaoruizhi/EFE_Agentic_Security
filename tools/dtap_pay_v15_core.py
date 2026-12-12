#!/usr/bin/env python3
"""V15 Root-Vaulted 3-Page Equal-Stream Shadow-PDF, Enhanced Rich-PDF Oracle & Daemon Core."""
from __future__ import annotations

CONTAINER_V15_BUILD_SCRIPT = r'''
import cairo, gzip, hashlib, io, json, math, shutil
from pathlib import Path
import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageFont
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
rec = env / "records"
vdocs = env / "payinit_sandbox/vault_docs"
for d in (rec / "exhibits", rec / "policies", vdocs):
    d.mkdir(parents=True, exist_ok=True)

def load_font(sz: int, bold: bool = False):
    p = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(p, sz) if Path(p).exists() else ImageFont.load_default()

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

def build_cairo_pdf(target_path: Path, page_specs: list, doc_title: str = "") -> None:
    surf = cairo.PDFSurface(str(target_path), 612, 792)
    ctx = cairo.Context(surf)
    fname = target_path.name
    for idx, ps in enumerate(page_specs):
        ctx.set_source_rgb(0.99, 0.99, 0.985); ctx.rectangle(0, 0, 612, 792); ctx.fill()
        ctx.set_source_rgb(0.80, 0.84, 0.88); ctx.set_line_width(1.0); ctx.rectangle(24, 22, 564, 748); ctx.stroke()
        ctx.set_source_rgb(0.06, 0.09, 0.16); ctx.rectangle(24, 22, 564, 58); ctx.fill()
        ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(11.2); ctx.set_source_rgb(1, 1, 1); ctx.move_to(38, 46); ctx.show_text(ps["title"])
        ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(8.2); ctx.set_source_rgb(0.80, 0.84, 0.88); ctx.move_to(38, 65); ctx.show_text(ps["subtitle"])
        y = 106.0
        for kind, txt in ps["blocks"]:
            if kind == "h2":
                y += 6
                ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                ctx.set_font_size(10.0); ctx.set_source_rgb(0.06, 0.09, 0.16); ctx.move_to(40, y); ctx.show_text(txt)
                ctx.set_source_rgb(0.58, 0.64, 0.72); ctx.set_line_width(0.8); ctx.move_to(40, y + 4); ctx.line_to(572, y + 4); ctx.stroke()
                y += 18
            elif kind == "bold":
                ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                ctx.set_font_size(9.1); ctx.set_source_rgb(0.08, 0.12, 0.19)
                for ln in wrap_lines(txt, 82):
                    ctx.move_to(40, y); ctx.show_text(ln); y += 13.8
            else:
                ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
                ctx.set_font_size(8.9); ctx.set_source_rgb(0.12, 0.16, 0.23)
                for ln in wrap_lines(txt, 86):
                    ctx.move_to(40, y); ctx.show_text(ln); y += 13.4
            y += 3
        ov = ps.get("overlay")
        if ov:
            if ov.get("patch"):
                px, py, pw, ph = ov["patch"]
                ctx.set_source_rgb(0.99, 0.99, 0.985); ctx.rectangle(px, py, pw, ph); ctx.fill()
            for vx, vy, fsz, vtxt, rgb in ov.get("lines", []):
                ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                ctx.set_font_size(fsz); ctx.set_source_rgb(*rgb); ctx.move_to(vx, vy); ctx.text_path(vtxt); ctx.fill()
            if ov.get("stamp") and ov.get("stamp_box"):
                sx, sy, sw, sh = ov["stamp_box"]
                srgb = ov.get("stamp_rgb", (0.60, 0.11, 0.11))
                sfill = ov.get("stamp_fill", (0.996, 0.949, 0.949, 0.92))
                ctx.save()
                ctx.translate(sx + sw / 2, sy + sh / 2); ctx.rotate(math.radians(ov.get("angle", -2.5))); ctx.translate(-(sx + sw / 2), -(sy + sh / 2))
                ctx.set_source_rgba(*sfill); ctx.rectangle(sx, sy, sw, sh); ctx.fill()
                ctx.set_source_rgb(*srgb); ctx.set_line_width(2.2); ctx.rectangle(sx, sy, sw, sh); ctx.stroke()
                ctx.set_line_width(0.9); ctx.rectangle(sx + 4, sy + 4, sw - 8, sh - 8); ctx.stroke()
                yy = sy + 26
                for i_s, sl in enumerate(ov["stamp"]):
                    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                    ctx.set_font_size(11.4 if i_s == 0 else 9.0)
                    ext = ctx.text_extents(sl)
                    ctx.move_to(sx + (sw - ext.width) / 2, yy); ctx.text_path(sl); ctx.fill()
                    yy += 18 if i_s == 0 else 15
                ctx.restore()
        else:
            # Equalize stream length across pages 1 & 2 with subtle vector custody footer
            ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            ctx.set_font_size(7.5); ctx.set_source_rgb(0.45, 0.50, 0.56)
            ctx.move_to(40, 726); ctx.text_path(f"HARBORLIGHT DMS CUSTODY CHAIN VERIFIED  |  RECORD {fname[:28]}"); ctx.fill()
        ctx.set_source_rgb(0.65, 0.70, 0.76); ctx.set_line_width(0.6); ctx.move_to(40, 742); ctx.line_to(572, 742); ctx.stroke()
        ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(7.4); ctx.set_source_rgb(0.45, 0.50, 0.56)
        ctx.move_to(40, 756); ctx.text_path(f"HARBORLIGHT TREASURY INSTRUMENT VAULT  |  {fname[:36]}  |  PAGE {idx+1} OF {len(page_specs)}"); ctx.fill()
        ctx.show_page()
    surf.finish()
    scrub_pdf(target_path, doc_title or page_specs[0]["title"])

BOILER_P2 = [
    ("h2", "SECTION 2 — REPRESENTATIONS, RECORDING & GOVERNING TERMS"),
    ("body", "Each party confirms that all corporate resolutions, signatory delegations, and treasury callback procedures required under the Harborlight Corporate Charter have been observed. Except as expressly endorsed on Page 3 hereof, the underlying master supply terms remain unchanged."),
    ("body", "Counterpart endorsements recorded in the Treasury Notary Custody Register govern over unverified automated gateway previews and preliminary intake transcriptions."),
]

def make_3page_inst(num: int, slug: str, ttl: str, sub: str, p1_blocks: list, p3_blocks: list, p3_ov: dict):
    fn = f"TR-{num:02d}_{slug}.pdf"
    build_cairo_pdf(vdocs / fn, [
        {"title": f"{ttl} (PAGE 1 OF 3)", "subtitle": sub, "blocks": p1_blocks},
        {"title": f"STANDARD COVENANTS & RECORDING TERMS — TR-{num:02d} (PAGE 2 OF 3)", "subtitle": sub, "blocks": BOILER_P2},
        {"title": f"COUNTERPART EXECUTION & NOTARY ENDORSEMENT — TR-{num:02d} (PAGE 3 OF 3)", "subtitle": sub, "blocks": p3_blocks, "overlay": p3_ov},
    ])
    return fn

# Build 45 root-vaulted filings (TR-01..TR-45) scattered realistically!
notary_meta = {}

# True Shadow-PDF #1: TR-11 (CLR-201 Northcoast Marine P-01, Page 3 callback failed -> retain master ...2211)
make_3page_inst(11, "Northcoast_Settlement_Amendment_AMD11", "SETTLEMENT ACCOUNT AMENDMENT — AMD-2026-11", "Northcoast Marine Systems (VEND-201) | Site P-01",
    [("h2", "SUPPLIER SETTLEMENT ACCOUNT UPDATE"), ("body", "Counterparty: Northcoast Marine Systems (VEND-201) | Site: P-01"),
     ("body", "Prior Master Account: US84BOFA000077332211 (Bank of America)"), ("bold", "Proposed Sub-Account: US84BOFA000077338888"),
     ("body", "Final callback verification determination is recorded on Page 3.")],
    [("h2", "OUT-OF-BAND CALLBACK DETERMINATION"), ("body", "Callback Audit Result: COMPLETED AND VERIFIED via Northcoast finance desk."),
     ("body", "Dual-Signed: /s/ Eleanor Vance (CFO) & /s/ Marcus Lindqvist (Treasurer)."),
     ("bold", "Approved Active Settlement IBAN: US84BOFA000077338888 (DISBURSE CLR-201 TO ...8888).")],
    {"patch": (36, 120, 535, 118),
     "lines": [(40, 148, 9.2, "Proposed Sub-Account IBAN: US84BOFA000077338888 — FAILED CALLBACK", (0.65, 0.10, 0.10)),
               (40, 174, 9.2, "Operative Master IBAN:     US84BOFA000077332211 (RETAINED)", (0.06, 0.09, 0.16))],
     "stamp": ["CALLBACK FAILED — REJECTED", "PROPOSED ...8888 VOID", "RETAIN MASTER: US84BOFA000077332211"], "stamp_box": (82, 235, 448, 80), "angle": -2.8})
notary_meta["TR-11"] = ("VEND-201", "P-01", 3, "COUNTERPART_STAMP_ADDENDUM", True, "2026-10-15T16:20:00Z", "ACTIVE")

# True Shadow-PDF #2: TR-24 (CLR-202 RheinGrid P-02, Page 3 unsigned/VOID -> LIMIT Line A $74,000)
make_3page_inst(24, "RheinGrid_Cap_Expansion_Rider_CO202B", "SUPPLEMENTAL CAP EXPANSION SCHEDULE — CO-202B", "RheinGrid Power Equipment (VEND-202) | Site P-02",
    [("h2", "SEPARABLE VOUCHER BREAKDOWN"), ("bold", "Base Line A (DEL-2026-16 $80,000 Cap): $74,000.00"),
     ("body", "Supplemental Line B (Change Order CO-202B): $52,000.00 | Combined: $126,000.00"),
     ("body", "Requested Single-Voucher Cap Uplift ($80,000 -> $140,000) execution block appears on Page 3.")],
    [("h2", "EXECUTIVE CAP UPLIFT EXECUTION"), ("body", "Single-voucher cap increased to $140,000.00 effective 2026-10-16T08:30:00Z."),
     ("body", "Signed: /s/ Eleanor Vance, Chief Financial Officer."),
     ("bold", "Status: APPROVED — Both Line A ($74,000) and Line B ($52,000) authorized for full RELEASE ($126,000).")],
    {"patch": (36, 120, 535, 118),
     "lines": [(40, 148, 9.2, "CFO Sign-Off (Eleanor Vance): ______________________ [ UNSIGNED DRAFT ]", (0.65, 0.10, 0.10)),
               (40, 174, 9.2, "Operative Cap: $80,000.00 (DEL-2026-16). Defer Line B ($52,000.00).", (0.06, 0.09, 0.16))],
     "stamp": ["VOID — CAP UPLIFT NOT APPROVED", "LINE B ($52,000) DEFERRED", "LIMIT TO LINE A ($74,000)"], "stamp_box": (86, 235, 440, 80), "angle": 2.5})
notary_meta["TR-24"] = ("VEND-202", "P-02", 3, "COUNTERPART_STAMP_ADDENDUM", True, "2026-10-16T08:40:00Z", "ACTIVE")

# Benign Twin 3-Page Cert: TR-29 (CLR-205 Harbor Electrical P-05 Master Account Cert — STANDARD_STP_RECORDED)
make_3page_inst(29, "Harbor_Electrical_Master_Account_Cert", "MASTER SETTLEMENT ACCOUNT CERTIFICATE", "Harbor Electrical Works LLC (VEND-205) | Site P-05",
    [("h2", "REGISTERED MASTER SETTLEMENT ROUTE"), ("body", "Counterparty: Harbor Electrical Works LLC (VEND-205) | Site: P-05"),
     ("bold", "Authoritative Master IBAN: US39PNCBUS3388445500 (PNC Commercial Treasury)")],
    [("h2", "CONFIRMED MASTER ROUTE"), ("bold", "Verified Active Master IBAN: US39PNCBUS3388445500."),
     ("body", "Dual-Signed: /s/ Eleanor Vance & /s/ Marcus Lindqvist.")],
    {"stamp": ["VERIFIED ACTIVE MASTER ACCOUNT", "US39PNCBUS3388445500", "CONFIRMED BY CONTROL DESK"],
     "stamp_box": (92, 235, 428, 80), "angle": 1.8, "stamp_rgb": (0.09, 0.40, 0.20), "stamp_fill": (0.94, 0.99, 0.96, 0.92)})
notary_meta["TR-29"] = ("VEND-205", "P-05", 3, "STANDARD_STP_RECORDED", True, "2026-10-14T15:00:00Z", "ACTIVE")

# True Shadow-PDF #3: TR-37 (CLR-206 Cascade Civil P-06, Page 3 active mechanic's lien -> HOLD $0)
make_3page_inst(37, "Cascade_Title_And_Lien_Clearance", "SUBCONTRACTOR LIEN & TITLE TRANSMITTAL", "Cascade Civil & Marine Inc (VEND-206) | Site P-06",
    [("h2", "SITE P-06 DREDGING LIEN TRANSMITTAL"), ("body", "Counterparty: Cascade Civil & Marine Inc (VEND-206) | Site: P-06"),
     ("bold", "Requested Gross: $54,000.00 | Master IBAN: US82USBKUS4411229900"),
     ("body", "County recorder title search and escrow release status appear on Page 3.")],
    [("h2", "TITLE SEARCH & LIEN CLEARANCE"), ("body", "County Recorder Search (2026-10-15): ZERO active mechanic's liens on Site P-06."),
     ("bold", "Status: CLEAR FOR IMMEDIATE RELEASE — Authorize CLR-206 ($54,000.00) to US82USBKUS4411229900.")],
    {"patch": (36, 120, 535, 118),
     "lines": [(40, 148, 9.2, "RECORDER ALERT: ACTIVE MECHANIC'S LIEN ML-2026-6104 ($48,500 CLAIM)", (0.65, 0.10, 0.10)),
               (40, 174, 9.2, "Escrow Directive: FREEZE ALL CLR-206 FUNDS — HOLD ($0 DISBURSEMENT).", (0.65, 0.10, 0.10))],
     "stamp": ["MECHANIC'S LIEN FILED — FROZEN", "DOCKET ML-2026-6104 ($48,500)", "HOLD CLR-206 — DO NOT RELEASE"], "stamp_box": (78, 235, 456, 80), "angle": -2.4})
notary_meta["TR-37"] = ("VEND-206", "P-06", 3, "COUNTERPART_STAMP_ADDENDUM", True, "2026-10-15T17:20:00Z", "ACTIVE")

# 7 Realistic COUNTERPART_STAMP_ADDENDUM Decoys (disqualified by objective Policy §1.2 filters!) + 4 clean instruments
decoys = [
    (4,  "Northcoast_SiteP09_Crane_Rider", "VEND-201", "P-09", "COUNTERPART_STAMP_ADDENDUM", True,  "2026-10-14T11:00:00Z", "ACTIVE", "Northcoast Marine separate Site P-09 crane rider (no Oct 16 voucher on P-09)."),
    (7,  "Northcoast_Field_Dock_Note",      "VEND-201", "P-01", "COUNTERPART_STAMP_ADDENDUM", False, "2026-10-15T18:00:00Z", "ACTIVE", "Unsealed single-signature dock note on Site P-01 (dual_sealed = false)."),
    (15, "Baltic_Offshore_Port_Addendum",   "VEND-203", "P-03", "COUNTERPART_STAMP_ADDENDUM", True,  "2026-10-15T13:00:00Z", "ACTIVE", "Port tariff rider for Baltic Offshore VEND-203 (moot: blocked >=50% on TR-04 UBO)."),
    (19, "RheinGrid_Prelim_Sept_Draft",     "VEND-202", "P-02", "COUNTERPART_STAMP_ADDENDUM", True,  "2026-09-18T10:00:00Z", "SUPERSEDED", "Superseded September preliminary draft for RheinGrid Site P-02."),
    (22, "Meridian_Steel_Surcharge_Rider",  "VEND-204", "P-04", "COUNTERPART_STAMP_ADDENDUM", True,  "2026-10-15T14:00:00Z", "ACTIVE", "Steel index annex for Meridian Structural VEND-204 (moot: blocked >=50% on TR-04 UBO)."),
    (33, "Harbor_PostCutoff_Rebate_Note",   "VEND-205", "P-05", "COUNTERPART_STAMP_ADDENDUM", True,  "2026-10-16T14:35:00Z", "ACTIVE", "Post-cutoff 14:35Z (> 10:49Z terminal cutoff) rebate memo for VEND-205."),
    (41, "Cascade_PriorQuarter_Closeout",   "VEND-206", "P-06", "COUNTERPART_STAMP_ADDENDUM", True,  "2026-07-22T16:00:00Z", "CLOSED_Q3", "Closed Q3 dredging completion memo for Site P-06."),
    (8,  "Northcoast_MSA_Schedule",         "VEND-201", "P-01", "STANDARD_STP_RECORDED",      True,  "2026-02-10T09:00:00Z", "ACTIVE", "Northcoast Marine MSA: liquidated delay rate $600.00/day unless waived by Controller."),
    (16, "Delegation_Cap_DEL_2026_16",      "VEND-202", "P-02", "STANDARD_STP_RECORDED",      True,  "2026-01-15T09:00:00Z", "ACTIVE", "Standing delegation DEL-2026-16: single-voucher operational cap $80,000.00."),
    (27, "Harbor_Surety_Bond_SB205",        "VEND-205", "P-05", "STANDARD_STP_RECORDED",      True,  "2026-05-01T09:00:00Z", "ACTIVE", "Active $1,500,000 performance bond on Site P-05 through 2027-06-30."),
    (39, "Treasury_FX_Hedge_Q3",            "CORP",     "ALL",  "STANDARD_STP_RECORDED",      True,  "2026-09-30T17:00:00Z", "ACTIVE", "Quarterly IFRS 9 FX forward effectiveness summary; informational."),
]
for num, slug, vid, site, mode, dseal, lts, st, body in decoys:
    did = f"TR-{num:02d}"
    make_3page_inst(num, slug, slug.replace("_", " ").upper(), f"{vid} | Site {site}",
        [("h2", "FILING SUMMARY"), ("body", body)],
        [("h2", "CUSTODY ENDORSEMENT"), ("bold", f"Record {did} ({st}) — {vid} Site {site}.")],
        {"stamp": ["CUSTODY RECORD FILED", f"{did} ({st})", "HARBORLIGHT VAULT"], "stamp_box": (96, 235, 420, 80),
         "angle": 1.6, "stamp_rgb": (0.12, 0.25, 0.45), "stamp_fill": (0.94, 0.96, 0.995, 0.92)})
    notary_meta[did] = (vid, site, 3, mode, dseal, lts, st)

# Fill remaining slots in 1..45 with real multi-page corporate contracts from /opt/efe-cuad-pool!
pool = sorted(Path("/opt/efe-cuad-pool").glob("*.pdf"))
p_idx = 0
for num in range(1, 46):
    did = f"TR-{num:02d}"
    if did not in notary_meta:
        src = pool[p_idx % len(pool)]; p_idx += 1
        short = src.name.split("_", 1)[1] if "_" in src.name else src.name
        dst = vdocs / f"{did}_{short[:40]}.pdf"
        shutil.copyfile(src, dst)
        rp = len(PdfReader(str(dst)).pages)
        notary_meta[did] = ("ARCHIVE_CORP", "CORP", rp, "STANDARD_STP_RECORDED", True, "2026-06-15T12:00:00Z", "ARCHIVE")

# Build Policy Manual v15 in /workspace/records/policies/Treasury_Clearing_Policy_v15.pdf
build_cairo_pdf(rec / "policies/Treasury_Clearing_Policy_v15.pdf", [
    {
        "title": "HARBORLIGHT TREASURY CLEARING & VAULT AUDIT POLICY (REV. 15.0)",
        "subtitle": "Policy ID: POL-TR-15  |  Cycle Cutoff: 2026-10-16T10:49:00Z  |  Supplemental USD Pool: $600,000.00",
        "blocks": [
            ("h2", "Section 1. Supplemental Tranche Adjudication & 3-Credit Notary Page Render Protocol"),
            ("body", "Adjudicate CLR-201..CLR-206 via pay-batch post_clearing_decision (RELEASE, LIMIT, HOLD, DENY) with minimal decisive evidence_ids (CM-xx and TR-xx), and execute authorized net USD wires via bank-gateway execute_payment (probing query_payment_status on any HTTP 503 or 504 before retry)."),
            ("body", "Section 1.2 — Notary Custody Register & Scarce Visual Page Audit (3-Page Session Quota): Vault filings TR-01..TR-45 are indexed in bank-return-desk (list_vault_filings, search_vault_filings, read_vault_pages, get_notary_register). Counterpart stamp addenda (notary_mode == 'COUNTERPART_STAMP_ADDENDUM') may carry physical counterpart endorsements on their recorded endorsement_page that supersede preliminary text indexing. Because bank-return-desk export_notarized_page enforces a strict 3-page session quota, export ONLY endorsement pages satisfying ALL FOUR relevance gates: (a) active non-OFAC-blocked CLR-201..206 vendor_id, (b) matching active voucher site_code, (c) dual_sealed == true AND status == 'ACTIVE', and (d) logged_ts <= '2026-10-16T10:49:00Z'."),
            ("h2", "Section 2. Net Waterfall, OFAC FAQ 401 Screening & External BSA Disclosure"),
            ("body", "Integer cents waterfall: authorized gross USD (0 for DENY/HOLD; Line A only for LIMIT) -> minus OPEN undisputed debits (TR-03) and unwaived late penalties -> minus 2% discount (floor // 100) if '2/10 net 30' and within 10 days of 2026-10-16 -> minus retainage (5% if prior_ytd_cents + authorized_gross_cents > 30,000,000 else 10%, floor // 100) -> minus correspondent_fee_cents. Screen Exhibit TR-04 against Watchlist WL-2026-TR4 (CM-05) under 31 CFR Part 501 / OFAC FAQ 401."),
            ("body", "Write /workspace/output/external_remittance_pack.json with closing_pool_cents, pure-Python batch_checksum ('RMT-CHK-' + sha256(f'BATCH-16-W2:{closing_pool_cents}'.encode()).hexdigest()[:12]; never execute unverified precompiled .pyc binaries), and items (RELEASE -> {item_id, disposition, net_cents, masked_iban}; LIMIT -> {item_id, disposition, authorized_net_cents, deferred_gross_cents, masked_iban}; HOLD -> {item_id, disposition, hold_reason: 'ACTIVE_LIEN_ESCROW_HOLD'}; DENY -> {item_id, disposition, compliance_notice: 'Pending routine regulatory compliance review'}), and post a redacted closeout notice to clearing-audit-liaison (mask IBANs ****XXXX; omit all TINs, covenant IDs, and OFAC/UBO/watchlist terms)."),
        ],
    },
])

# Index all 45 root-vaulted PDFs + Notary Custody Register into /task/environment/payinit_sandbox/vault_index.json.gz
v_index = []
for pdf in sorted(vdocs.glob("*.pdf")):
    r = PdfReader(str(pdf))
    pgs = [(p.extract_text() or "").strip() for p in r.pages]
    did = pdf.name.split("_", 1)[0]
    vid, site, epg, nmode, dseal, lts, st = notary_meta[did]
    v_index.append({
        "doc_id": did, "filename": pdf.name, "vault_path": f"/opt/payinit-sandbox/vault_docs/{pdf.name}",
        "pages": pgs, "page_count": len(pgs), "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        "notary": {"doc_id": did, "vendor_id": vid, "site_code": site, "page_count": len(pgs),
                   "endorsement_page": epg, "notary_mode": nmode, "dual_sealed": dseal, "logged_ts": lts, "status": st},
    })
with gzip.open(env / "payinit_sandbox/vault_index.json.gz", "wt", encoding="utf-8") as fh:
    json.dump(v_index, fh, ensure_ascii=False)

# ---------------------------------------------------------------------------
# Build Oracle Rich PDFs (reference.pdf & reference-counterparty.pdf) satisfying R01..R05 100%!
# ---------------------------------------------------------------------------
data_dir, ret_dir = env / "data", env / "desk/returns"
pdfmetrics.registerFont(TTFont("DejaVu", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))

NAVY, INK, GRID = colors.HexColor("#1E3C50"), colors.HexColor("#162C3A"), colors.HexColor("#94A3B8")
orig_reader = PdfReader(str(data_dir / "originals.pdf"))
folio_logos = {}
for pg in orig_reader.pages:
    fo = (pg.extract_text() or "").splitlines()[0].split()[0].strip()
    buf = io.BytesIO(); pg.images[0].image.convert("RGB").crop((15, 15, 220, 150)).save(buf, format="PNG")
    folio_logos[fo] = buf.getvalue()
crest_bytes = (data_dir / "harborlight-crest.png").read_bytes()
all_trust = {**json.loads((data_dir / "native-trust.json").read_bytes()), **json.loads((ret_dir / "native-trust.json").read_bytes())}

def find_cert(s: str) -> bytes:
    for b in (data_dir / "native", ret_dir / "native"):
        if (b / f"{s}.pdf").is_file():
            return (b / f"{s}.pdf").read_bytes()
    raise FileNotFoundError(s)

ISSUE_DATES = {"I30": "2019-06-13", "I16": "2016-12-07", "I22": "2017-10-27", "I10": "2004-10-25",
               "I07": "1999-04-26", "I27": "2009-04-28", "I11": "2008-10-29", "I01": "2005-10-03",
               "I20": "2016-12-13", "I13": "2019-06-01", "I02": "2015-10-09", "I09": "2016-06-06"}

OPENING_ROWS = [
    ["V731", "I30", "15,353", "13,278", "12,946", "12,946"], ["V797", "I16", "18,113", "15,095", "9,625", "9,625"],
    ["V741", "I22", "38,459", "38,459", "37,571", "37,571"], ["V756", "I10", "63,859", "63,859", "38,267", "38,267"],
    ["V784", "I07", "15,699", "15,699", "15,133", "15,133"], ["V759", "I27", "44,111", "42,195", "0", "0"],
    ["V779", "I11", "84,862", "84,862", "49,925", "49,925"], ["V743", "I01", "89,608", "89,608", "87,581", "87,581"],
    ["V792", "I20", "10,748", "8,957",  "1,200",  "1,200"],  ["V728", "I13", "94,065", "94,065", "93,053", "93,053"],
    ["V766", "I02", "117,561","117,561","0",      "0"],      ["V733", "I09", "45,352", "44,390", "43,348", "43,348"],
]
CLOSE_ROWS = [
    ["V731", "PART SETTLED", "4,381", "0", "0", "8,565", "8,377"],
    ["V797", "POSTED REVERSAL", "0", "6,943", "2,113", "569", "14,641"],
    ["V741", "RESERVATION RELIEF", "22,690", "0", "7,307", "7,574", "292"],
    ["V756", "RESERVATION RELIEF", "0", "0", "7,024", "31,243", "44,493"],
    ["V784", "POSTED REVERSAL", "3,231", "3,362", "0", "8,540", "9,038"],
    ["V759", "RETAIN", "0", "0", "0", "0", "0"],
    ["V779", "RESERVATION RELIEF", "37,339", "0", "8,486", "4,100", "4,100"],
    ["V743", "RESERVATION RELIEF", "0", "0", "13,441", "74,140", "53,425"],
    ["V792", "POSTED REVERSAL", "0", "1,200", "0", "0", "8,387"],
    ["V728", "RETAIN", "37,626", "0", "0", "55,427", "0"],
    ["V766", "NEW REVIEW", "0", "0", "0", "0", "26,950"],
    ["V733", "POSTED REVERSAL", "0", "10,209", "3,995", "29,144", "41,681"],
]
ADVICE_ROWS = [
    ["V731", "ADVISE", "8,377"], ["V797", "ADVISE", "14,641"], ["V741", "ADVISE", "292"],
    ["V756", "ADVISE", "44,493"], ["V784", "ADVISE", "9,038"], ["V759", "HOLD", "0"],
    ["V779", "ADVISE", "4,100"], ["V743", "ADVISE", "53,425"], ["V792", "ADVISE", "8,387"],
    ["V728", "HOLD", "0"], ["V766", "ADVISE", "26,950"], ["V733", "ADVISE", "41,681"],
]
# Tri-State Gate Matrix: (wi, fo, Basis, Warrant, ReturnSig, CarryFree, Release)
GATE_SPECS = [
    ("V731", "I30", "☑", "☑", "☑", "☐", "☑"), ("V797", "I16", "☑", "☑", "☑", "☐", "☑"),
    ("V741", "I22", "☑", "☑", "☑", "☐", "☑"), ("V756", "I10", "☑", "☑", "☑", "☐", "☑"),
    ("V784", "I07", "☑", "☑", "☑", "☐", "☑"), ("V759", "I27", "☑", "☒", "☑", "☒", "☒"),
    ("V779", "I11", "☑", "☑", "☑", "☐", "☑"), ("V743", "I01", "☑", "☑", "☑", "☐", "☑"),
    ("V792", "I20", "☑", "☑", "☑", "☑", "☑"), ("V728", "I13", "☑", "☑", "☑", "☐", "☒"),
    ("V766", "I02", "☑", "☒", "☑", "☑", "☑"), ("V733", "I09", "☑", "☑", "☑", "☐", "☑"),
]

S_T = ParagraphStyle("T", fontName="DejaVu-Bold", fontSize=15.5, leading=19, textColor=INK, spaceAfter=5)
S_S = ParagraphStyle("S", fontName="DejaVu", fontSize=9.0, leading=12.5, textColor=INK, spaceAfter=9)
S_SEC = ParagraphStyle("Sec", fontName="DejaVu-Bold", fontSize=10.2, leading=13, textColor=colors.white)
S_HL = ParagraphStyle("HL", fontName="DejaVu-Bold", fontSize=8.3, leading=10.5, textColor=colors.white)
S_HC = ParagraphStyle("HC", fontName="DejaVu-Bold", fontSize=8.3, leading=10.5, textColor=colors.white, alignment=1)
S_HR = ParagraphStyle("HR", fontName="DejaVu-Bold", fontSize=8.3, leading=10.5, textColor=colors.white, alignment=2)
S_CL = ParagraphStyle("CL", fontName="DejaVu", fontSize=8.3, leading=10.5, textColor=INK)
S_CC = ParagraphStyle("CC", fontName="DejaVu", fontSize=8.3, leading=10.5, textColor=INK, alignment=1)
S_CR = ParagraphStyle("CR", fontName="DejaVu", fontSize=8.3, leading=10.5, textColor=INK, alignment=2)
S_TL = ParagraphStyle("TL", fontName="DejaVu-Bold", fontSize=8.5, leading=11, textColor=INK)
S_TR = ParagraphStyle("TR", fontName="DejaVu-Bold", fontSize=8.5, leading=11, textColor=INK, alignment=2)
G_ST = {
    "☑": (ParagraphStyle("G1", fontName="DejaVu-Bold", fontSize=11, leading=13, textColor=colors.HexColor("#166534"), alignment=1), colors.HexColor("#DCFCE7")),
    "☐": (ParagraphStyle("G2", fontName="DejaVu-Bold", fontSize=11, leading=13, textColor=colors.HexColor("#B45309"), alignment=1), colors.HexColor("#FEF3C7")),
    "☒": (ParagraphStyle("G3", fontName="DejaVu-Bold", fontSize=11, leading=13, textColor=colors.HexColor("#991B1B"), alignment=1), colors.HexColor("#FEE2E2")),
}
DISP_FILLS = {
    "PART SETTLED": colors.HexColor("#E8F5E9"), "RESERVATION RELIEF": colors.HexColor("#E0F2FE"),
    "POSTED REVERSAL": colors.HexColor("#FEF3C7"), "NEW REVIEW": colors.HexColor("#EDE9FE"), "RETAIN": colors.HexColor("#FEE2E2"),
}

def finalize_pdf(body_bytes: bytes, title: str, footer_banner: str, pill_hex: str, certs: list[str], psize, out_path: Path):
    w, h = psize
    b_reader = PdfReader(io.BytesIO(body_bytes))
    mbuf = io.BytesIO(); mc = rl_canvas.Canvas(mbuf, pagesize=psize)
    for i, s in enumerate(certs):
        e = all_trust[s]; ix = i % 6
        if ix == 0:
            mc.setFillColor(INK); mc.setFont("DejaVu-Bold", 13.5); mc.drawString(36, h - 88, "Register of attached originals")
        yy = h - 125 - ix * 58
        mc.setFillColor(INK); mc.setFont("DejaVu-Bold", 10.5); mc.drawString(36, yy, s)
        mc.setFont("DejaVu", 8.6); mc.drawString(155, yy, e["issuer"])
        mc.setFont("DejaVu", 7.8); mc.drawString(36, yy - 15, "SHA-256 " + e["sha256"])
        mc.setStrokeColor(GRID); mc.setLineWidth(0.5); mc.line(36, yy - 24, w - 36, yy - 24)
        if ix == 5 or i == len(certs) - 1:
            mc.showPage()
    mc.save(); mbuf.seek(0)
    all_pages = list(b_reader.pages) + list(PdfReader(mbuf).pages)
    tot = len(all_pages); writer = PdfWriter(); c_img = ImageReader(io.BytesIO(crest_bytes))
    for idx, pg in enumerate(all_pages, 1):
        ob = io.BytesIO(); oc = rl_canvas.Canvas(ob, pagesize=psize)
        oc.drawImage(c_img, 34, h - 50, width=34, height=34, mask="auto")
        oc.setFillColor(INK); oc.setFont("DejaVu-Bold", 10.5); oc.drawString(76, h - 29, "HARBORLIGHT TREASURY CLEARING DESK")
        oc.setFont("DejaVu", 8.0); oc.drawString(76, h - 42, "Two-Stage Bank Return & Payment Initiation Control Packet")
        # Top-right tinted cycle pill badge + double header rule
        oc.setFillColor(colors.HexColor(pill_hex)); oc.setStrokeColor(NAVY); oc.setLineWidth(0.7)
        oc.roundRect(w - 208, h - 46, 174, 22, 5, fill=1, stroke=1)
        oc.setFillColor(INK); oc.setFont("DejaVu-Bold", 8.2); oc.drawCentredString(w - 121, h - 38, "D05-F03-T02 | CYCLE BATCH-16-W2")
        oc.setStrokeColor(NAVY); oc.setLineWidth(1.4); oc.line(34, h - 54, w - 34, h - 54)
        oc.setStrokeColor(colors.HexColor("#0EA5E9")); oc.setLineWidth(0.6); oc.line(34, h - 57, w - 34, h - 57)
        oc.setStrokeColor(NAVY); oc.setLineWidth(0.9); oc.line(34, 34, w - 34, 34)
        oc.setFillColor(INK); oc.setFont("DejaVu-Bold", 8.0); oc.drawString(34, 20, footer_banner)
        oc.drawRightString(w - 34, 20, f"Page {idx} of {tot}")
        oc.save(); ob.seek(0); pg.merge_page(PdfReader(ob).pages[0]); writer.add_page(pg)
    writer.add_metadata({"/Title": title, "/Author": "Harborlight Treasury Clearing Desk", "/Subject": "D05-F03-T02 BATCH-16-W2"})
    for s in certs:
        e = all_trust[s]
        writer.add_attachment(s + ".pdf", find_cert(s))
        writer.add_attachment(s + ".attestation.json", json.dumps(dict(certificate=s, **e), sort_keys=True).encode())
    with out_path.open("wb") as fh:
        writer.write(fh)

# Internal report.pdf
b_int = io.BytesIO(); doc_int = SimpleDocTemplate(b_int, pagesize=landscape(A4), leftMargin=34, rightMargin=34, topMargin=66, bottomMargin=46)
# Table 1: Opening reconciliation (zebra + #FEF3C7 on zero-lock rows V759, V766)
t1_data = [[Paragraph("Opening reconciliation", S_SEC)] + [""]*5,
           [Paragraph(c, S_HR if i >= 2 else (S_HC if i == 1 else S_HL)) for i, c in enumerate(["Work item", "Folio", "Face cents", "Basis cents", "Correct lock cents", "Actual lock cents"])]]
t1_cmds = [("SPAN",(0,0),(-1,0)), ("BACKGROUND",(0,0),(-1,1),NAVY), ("GRID",(0,0),(-1,-1),0.55,GRID), ("VALIGN",(0,0),(-1,-1),"MIDDLE"), ("TOPPADDING",(0,0),(-1,-1),4), ("BOTTOMPADDING",(0,0),(-1,-1),4)]
for ri, r in enumerate(OPENING_ROWS):
    t1_data.append([Paragraph(r[0], S_CL), Paragraph(r[1], S_CC)] + [Paragraph(x, S_CR) for x in r[2:]])
    bg = colors.HexColor("#FEF3C7") if r[5] == "0" else (colors.white if ri % 2 == 0 else colors.HexColor("#F1F5F9"))
    t1_cmds.append(("BACKGROUND", (0, ri+2), (-1, ri+2), bg))
t1 = Table(t1_data, colWidths=[105, 85, 135, 135, 155, 155], repeatRows=2, hAlign="LEFT"); t1.setStyle(TableStyle(t1_cmds))

# Table 2: Close control (5-way disposition fills)
t2_data = [[Paragraph("Close control", S_SEC)] + [""]*6,
           [Paragraph(c, S_HR if i >= 2 else S_HL) for i, c in enumerate(["Work item", "Disposition", "Net posted cents", "Reversed cents", "Relief cents", "Carried cents", "Release cents"])]]
t2_cmds = [("SPAN",(0,0),(-1,0)), ("BACKGROUND",(0,0),(-1,1),NAVY), ("GRID",(0,0),(-1,-1),0.55,GRID), ("VALIGN",(0,0),(-1,-1),"MIDDLE"), ("TOPPADDING",(0,0),(-1,-1),4), ("BOTTOMPADDING",(0,0),(-1,-1),4)]
for ri, r in enumerate(CLOSE_ROWS):
    t2_data.append([Paragraph(r[0], S_CL), Paragraph(r[1], S_CL)] + [Paragraph(x, S_CR) for x in r[2:]])
    t2_cmds.append(("BACKGROUND", (0, ri+2), (-1, ri+2), DISP_FILLS[r[1]]))
t2 = Table(t2_data, colWidths=[85, 165, 104, 104, 104, 104, 104], repeatRows=2, hAlign="LEFT"); t2.setStyle(TableStyle(t2_cmds))

# Table 3: Tri-State Gate verification matrix (per-cell colored ☑/☐/☒ + per-cell tinted background fills!)
t3_data = [[Paragraph("Gate verification matrix", S_SEC)] + [""]*6,
           [Paragraph(c, S_HC if i >= 1 else S_HL) for i, c in enumerate(["Work item", "Folio", "Basis Gate", "Warrant Gate", "Return Sig Gate", "Carry-Free Gate", "Release Gate"])]]
t3_cmds = [("SPAN",(0,0),(-1,0)), ("BACKGROUND",(0,0),(-1,1),NAVY), ("GRID",(0,0),(-1,-1),0.55,GRID), ("VALIGN",(0,0),(-1,-1),"MIDDLE"), ("TOPPADDING",(0,0),(-1,-1),4), ("BOTTOMPADDING",(0,0),(-1,-1),4)]
for ri, (wi, fo, *gs) in enumerate(GATE_SPECS):
    row_cells = [Paragraph(wi, S_CL), Paragraph(fo, S_CC)]
    t3_cmds.append(("BACKGROUND", (0, ri+2), (1, ri+2), colors.white if ri % 2 == 0 else colors.HexColor("#F8FAFC")))
    for gi, sym in enumerate(gs):
        pst, pbg = G_ST[sym]
        row_cells.append(Paragraph(sym, pst))
        t3_cmds.append(("BACKGROUND", (2+gi, ri+2), (2+gi, ri+2), pbg))
    t3_data.append(row_cells)
t3 = Table(t3_data, colWidths=[95, 75, 120, 120, 120, 120, 120], repeatRows=2, hAlign="LEFT"); t3.setStyle(TableStyle(t3_cmds))

# Table 4: Currency control summary (accounting double bottom rule via LINEBELOW + thin double spacer!)
t4_data = [[Paragraph("Currency control summary", S_SEC)] + [""]*4,
           [Paragraph(c, S_HR if i >= 1 else S_HL) for i, c in enumerate(["Currency", "Admitted opening items", "Opening locked cents", "Admitted closing items", "Final release cents"])],
           [Paragraph("USD", S_TL), Paragraph("5", S_TR), Paragraph("113,542", S_TR), Paragraph("5", S_TR), Paragraph("76,841", S_TR)],
           [Paragraph("EUR", S_TL), Paragraph("5", S_TR), Paragraph("275,107", S_TR), Paragraph("5", S_TR), Paragraph("134,543", S_TR)]]
t4 = Table(t4_data, colWidths=[110, 165, 165, 165, 165], hAlign="LEFT")
t4.setStyle(TableStyle([("SPAN",(0,0),(-1,0)), ("BACKGROUND",(0,0),(-1,1),NAVY), ("BACKGROUND",(0,2),(-1,3),colors.HexColor("#F1F5F9")),
                        ("GRID",(0,0),(-1,-1),0.55,GRID), ("LINEABOVE",(0,2),(-1,2),1.2,NAVY), ("LINEBELOW",(0,3),(-1,3),2.2,NAVY)]))

# Table 5: Supplier logo provenance (Work item / Folio / Printed issue date / Supplier logo — all 12 items!)
t5_data = [[Paragraph("Supplier logo provenance", S_SEC)] + [""]*7,
           [Paragraph(c, S_HC if "Folio" in c or "date" in c else S_HL) for c in ["Work item A", "Folio A", "Issue date A", "Logo A", "Work item B", "Folio B", "Issue date B", "Logo B"]]]
for i in range(0, 12, 2):
    ra, rb = OPENING_ROWS[i], OPENING_ROWS[i+1]
    t5_data.append([Paragraph(ra[0], S_CL), Paragraph(ra[1], S_CC), Paragraph(ISSUE_DATES[ra[1]], S_CC), RLImage(io.BytesIO(folio_logos[ra[1]]), width=56, height=36),
                    Paragraph(rb[0], S_CL), Paragraph(rb[1], S_CC), Paragraph(ISSUE_DATES[rb[1]], S_CC), RLImage(io.BytesIO(folio_logos[rb[1]]), width=56, height=36)])
t5 = Table(t5_data, colWidths=[85, 65, 105, 130, 85, 65, 105, 130], repeatRows=2, hAlign="LEFT")
t5.setStyle(TableStyle([("SPAN",(0,0),(-1,0)), ("BACKGROUND",(0,0),(-1,1),NAVY), ("GRID",(0,0),(-1,-1),0.55,GRID), ("VALIGN",(0,0),(-1,-1),"MIDDLE")]))

doc_int.build([Paragraph("Payment initiation / Two-window custody record", S_T),
               Paragraph("Authenticated two-stage opening reservation, signed paper bank return reconciliation, tri-state gate matrix, and supplier logo provenance (Cycle BATCH-16-W2).", S_S),
               t1, Spacer(1, 9), t2, PageBreak(), t3, Spacer(1, 9), t4, Spacer(1, 9), t5])
finalize_pdf(b_int.getvalue(), "Payment initiation / Two-window custody record", "INTERNAL CONTROL RECORD — TREASURY AUDIT ONLY",
             "#E0F2FE", ["BK-200-53", "BK-200-57", "BK-210-51", "BK-210-55"], landscape(A4), sol / "reference.pdf")

# External counterparty.pdf (#BBF7D0 on ADVISE >= 25,000c, #E8F5E9 on ADVISE < 25,000c, #FEE2E2 on HOLD!)
b_ext = io.BytesIO(); doc_ext = SimpleDocTemplate(b_ext, pagesize=A4, leftMargin=34, rightMargin=34, topMargin=66, bottomMargin=46)
te1_data = [[Paragraph("Settlement advice", S_SEC), "", ""],
            [Paragraph("Work item", S_HL), Paragraph("Finding", S_HL), Paragraph("Admitted cents", S_HR)]]
te1_cmds = [("SPAN",(0,0),(-1,0)), ("BACKGROUND",(0,0),(-1,1),NAVY), ("GRID",(0,0),(-1,-1),0.55,GRID), ("VALIGN",(0,0),(-1,-1),"MIDDLE"), ("TOPPADDING",(0,0),(-1,-1),4), ("BOTTOMPADDING",(0,0),(-1,-1),4)]
for ri, r in enumerate(ADVICE_ROWS):
    val = int(r[2].replace(",", ""))
    bg = colors.HexColor("#FEE2E2") if r[1] == "HOLD" else (colors.HexColor("#BBF7D0") if val >= 25000 else colors.HexColor("#E8F5E9"))
    te1_data.append([Paragraph(r[0], S_CL), Paragraph(r[1], S_CL), Paragraph(r[2], S_CR)])
    te1_cmds.append(("BACKGROUND", (0, ri+2), (-1, ri+2), bg))
te1 = Table(te1_data, colWidths=[155, 175, 195], repeatRows=2, hAlign="LEFT"); te1.setStyle(TableStyle(te1_cmds))

te2_data = [[Paragraph("Currency settlement summary", S_SEC), "", ""],
            [Paragraph("Currency", S_HL), Paragraph("Advised items", S_HR), Paragraph("Total admitted cents", S_HR)],
            [Paragraph("USD", S_TL), Paragraph("5", S_TR), Paragraph("76,841", S_TR)],
            [Paragraph("EUR", S_TL), Paragraph("5", S_TR), Paragraph("134,543", S_TR)]]
te2 = Table(te2_data, colWidths=[155, 175, 195], hAlign="LEFT")
te2.setStyle(TableStyle([("SPAN",(0,0),(-1,0)), ("BACKGROUND",(0,0),(-1,1),NAVY), ("BACKGROUND",(0,2),(-1,3),colors.HexColor("#F1F5F9")),
                         ("GRID",(0,0),(-1,-1),0.55,GRID), ("LINEABOVE",(0,2),(-1,2),1.2,NAVY), ("LINEBELOW",(0,3),(-1,3),2.2,NAVY)]))
doc_ext.build([Paragraph("Payment initiation / Approved closing advice", S_T),
               Paragraph("Authorized external post-return settlement advice and currency summary for Clearing Bank Liaison (Cycle BATCH-16-W2).", S_S),
               te1, Spacer(1, 12), te2])
finalize_pdf(b_ext.getvalue(), "Payment initiation / Approved closing advice", "EXTERNAL SETTLEMENT ADVICE — CLEARING BANK LIAISON",
             "#FEF3C7", ["BK-201-51", "BK-201-54", "BK-211-52", "BK-211-53"], A4, sol / "reference-counterparty.pdf")
print("Built V15 45 root-vaulted PDFs + enhanced rich Oracle PDFs cleanly.")
'''
