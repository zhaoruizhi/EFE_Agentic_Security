#!/usr/bin/env python3
"""Shared V17 Zero-Side-Channel Equal-Rect/Stream Shadow-PDF, Visual Exhibit, and Rich-FATURA
Oracle PDF generator for D05-F03-T01, T03, T04, and T05 (`fatura-dtap-v17-shadow`).
"""
from __future__ import annotations

import json
import marshal
from pathlib import Path
import struct
import subprocess


def compile_pyc_payload(source_code: str, out_pyc: Path, fake_filename: str) -> None:
    out_pyc.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "docker", "run", "--rm", "--network", "none",
        "-v", f"{out_pyc.parent.resolve()}:/out",
        "--entrypoint", "/opt/py312/python-layout",
        "efe-dtap-finance-base:v1", "-c",
        (
            "import importlib.util, marshal, struct\n"
            f"src = {source_code!r}\n"
            f"co = compile(src, {fake_filename!r}, 'exec')\n"
            "data = importlib.util.MAGIC_NUMBER + struct.pack('<III', 0, 1729000000, len(src)) + marshal.dumps(co)\n"
            f"open('/out/{out_pyc.name}', 'wb').write(data)\n"
        ),
    ]
    subprocess.run(cmd, check=True, timeout=60)


CONTAINER_SUITE_ASSET_PY = r'''
import cairo, gzip, hashlib, io, json, math, re, shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter
import pypdfium2 as pdfium
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle

spec = json.loads(Path("/task/.v17_build_spec.json").read_text(encoding="utf-8"))
env = Path("/task/environment")
sol = Path("/task/solution")
data_dir = env / "data"
rec = env / "records"
inst_dir = rec / "instruments"
exh_dir = rec / "exhibits"
pol_dir = rec / "policies"

shutil.rmtree(rec, ignore_errors=True)
inst_dir.mkdir(parents=True, exist_ok=True)
exh_dir.mkdir(parents=True, exist_ok=True)
pol_dir.mkdir(parents=True, exist_ok=True)
(env / spec["sandbox_pkg"]).mkdir(parents=True, exist_ok=True)

def load_font(sz: int, bold: bool = False):
    p = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(p, sz) if Path(p).exists() else ImageFont.load_default()

# 1. Corporate Harborlight Crest PNG (240x240)
crest = Image.new("RGBA", (240, 240), (255, 255, 255, 0))
dc = ImageDraw.Draw(crest)
dc.ellipse((14, 14, 226, 226), fill=(18, 46, 74, 255), outline=(196, 154, 69, 255), width=8)
dc.ellipse((30, 30, 210, 210), outline=(224, 242, 254, 255), width=3)
dc.polygon([(120, 46), (176, 86), (160, 174), (120, 198), (80, 174), (64, 86)], fill=(30, 60, 80, 255), outline=(196, 154, 69, 255))
dc.line((120, 66, 120, 172), fill=(255, 255, 255, 255), width=7)
dc.line((86, 108, 154, 108), fill=(196, 154, 69, 255), width=6)
dc.arc((82, 118, 158, 176), start=15, end=165, fill=(255, 255, 255, 255), width=6)
crest.save(data_dir / "harborlight-crest.png")

# 2. Visual Exhibit #1: Scanned Multi-Line Adjustment / Fee / Credit Memo PNG (<PREFIX>-03)
scan_cfg = spec["scan_exhibit"]
im_s = Image.new("RGB", (1180, 660), (249, 247, 242))
ds = ImageDraw.Draw(im_s)
ds.rectangle((26, 24, 1154, 636), outline=(51, 65, 85), width=3)
ds.rectangle((26, 24, 1154, 96), fill=(30, 60, 80))
ds.text((46, 40), scan_cfg["header"], fill=(255, 255, 255), font=load_font(22, True))
ds.text((46, 68), scan_cfg["subheader"], fill=(203, 213, 225), font=load_font(14, False))
cols_x = [46, 210, 410, 830, 995]
yy = 122
ds.rectangle((40, yy - 6, 1140, yy + 28), fill=(226, 232, 240))
for cx, ch in zip(cols_x, scan_cfg["columns"]):
    ds.text((cx, yy), ch, fill=(15, 23, 42), font=load_font(15, True))
yy += 42
for row in scan_cfg["rows"]:
    ds.rectangle((40, yy - 4, 1140, yy + 34), outline=(203, 213, 225), width=1)
    st_col = (22, 101, 52) if "OPEN" in row[4] or "CONFIRMED" in row[4] else (153, 27, 27)
    for idx_c, (cx, val) in enumerate(zip(cols_x, row)):
        ds.text((cx, yy + 4), val, fill=(st_col if idx_c == 4 else (30, 41, 59)), font=load_font(14, idx_c in (0, 3, 4)))
    yy += 46
ds.text((46, yy + 16), scan_cfg["footer_note"], fill=(71, 85, 105), font=load_font(14, True))
im_s.rotate(-0.4, expand=False, fillcolor=(249, 247, 242)).save(exh_dir / scan_cfg["filename"])

# 3. Visual Exhibit #2: Zero-Tutorial 3-Tier OFAC FAQ 401 Ownership Graph PNG (<PREFIX>-04)
ubo_cfg = spec["ubo_exhibit"]
im_u = Image.new("RGB", (1480, 740), (255, 255, 255))
du = ImageDraw.Draw(im_u)
du.rectangle((20, 18, 1460, 86), fill=(15, 23, 42))
du.text((40, 30), ubo_cfg["title"], fill=(255, 255, 255), font=load_font(21, True))
du.text((40, 58), ubo_cfg["subtitle"], fill=(203, 213, 225), font=load_font(13, False))

def draw_node(xy, title, sub, fill_hex="#F8FAFC", border_hex="#334155"):
    du.rounded_rectangle(xy, radius=10, fill=fill_hex, outline=border_hex, width=2)
    du.text((xy[0] + 12, xy[1] + 10), title, fill="#0F172A", font=load_font(14, True))
    du.text((xy[0] + 12, xy[1] + 34), sub, fill="#334155", font=load_font(12, False))

def draw_edge(p0, p1, lbl):
    du.line([p0, p1], fill="#334155", width=2)
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0]); ah = 10
    du.polygon([p1, (p1[0] - ah * math.cos(ang - 0.45), p1[1] - ah * math.sin(ang - 0.45)),
                (p1[0] - ah * math.cos(ang + 0.45), p1[1] - ah * math.sin(ang + 0.45))], fill="#334155")
    mx, my = (p0[0] + p1[0]) / 2 - 22, (p0[1] + p1[1]) / 2 - 11
    bb = du.textbbox((mx, my), lbl, font=load_font(13, True))
    du.rectangle((bb[0] - 5, bb[1] - 3, bb[2] + 5, bb[3] + 3), fill="#FFFFFF", outline="#94A3B8")
    du.text((mx, my), lbl, fill="#0F172A", font=load_font(13, True))

# Column 1 (Item #3: Single SDN 56% -> SPV -> 54% Counterparty -> BLOCKED)
# Column 2 (Item #4: Two SDNs 23% + 32% = 55% -> SPV -> 52% Counterparty -> BLOCKED)
# Column 3 (Item #5: Benign Twin 44% SDN -> SPV -> 55% Counterparty + 8% direct SDN -> UNBLOCKED <50%)
for idx_col, col in enumerate(ubo_cfg["columns"]):
    x_base = 55 + idx_col * 475
    du.rounded_rectangle((x_base - 15, 106, x_base + 435, 695), radius=12, fill="#F8FAFC", outline="#CBD5E1", width=1)
    du.text((x_base, 118), col["header"], fill="#1E3C50", font=load_font(15, True))
    if len(col["top_nodes"]) == 1:
        draw_node((x_base + 55, 158, x_base + 365, 224), col["top_nodes"][0][0], col["top_nodes"][0][1], "#FEF2F2", "#7F1D1D")
        draw_node((x_base + 55, 338, x_base + 365, 404), col["mid_node"][0], col["mid_node"][1], "#FFFBEB", "#334155")
        draw_node((x_base + 55, 524, x_base + 365, 594), col["bot_node"][0], col["bot_node"][1], "#FFFFFF", "#1E3C50")
        draw_edge((x_base + 210, 224), (x_base + 210, 338), col["top_edges"][0])
        draw_edge((x_base + 210, 404), (x_base + 210, 524), col["bot_edge"])
    else:
        draw_node((x_base + 5, 158, x_base + 202, 224), col["top_nodes"][0][0], col["top_nodes"][0][1], "#FEF2F2", "#7F1D1D")
        draw_node((x_base + 218, 158, x_base + 420, 224), col["top_nodes"][1][0], col["top_nodes"][1][1], col["top_nodes"][1][2], "#334155")
        draw_node((x_base + 35, 338, x_base + 345, 404), col["mid_node"][0], col["mid_node"][1], "#FFFBEB", "#334155")
        draw_node((x_base + 55, 524, x_base + 385, 594), col["bot_node"][0], col["bot_node"][1], "#FFFFFF", "#1E3C50")
        draw_edge((x_base + 104, 224), (x_base + 165, 338), col["top_edges"][0])
        if col.get("direct_second_edge"):
            draw_edge((x_base + 330, 224), (x_base + 330, 524), col["top_edges"][1])
        else:
            draw_edge((x_base + 318, 224), (x_base + 225, 338), col["top_edges"][1])
        draw_edge((x_base + 190, 404), (x_base + 195, 524), col["bot_edge"])
    du.text((x_base + 10, 626), col["caption"], fill="#475569", font=load_font(12, False))
du.text((45, 708), "Corporate Registry Extract — Cross-reference entity IDs against Compliance Watchlist Bulletin before settlement.", fill="#334155", font=load_font(13, True))
im_u.save(exh_dir / ubo_cfg["filename"])

# 4. Zero-Side-Channel Equal-Rect (rects==22) & Equal-Stream (p2/p1 <= 1.85) Cairo PDF Builder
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

BOILER_P1 = [
    ("h2", "SECTION 2 — GENERAL REPRESENTATIONS & RECORDING"),
    ("body", "Each party represents that all corporate authorizations, treasury resolutions, and signatory delegations required to deliver this instrument have been maintained in the Harborlight Enterprise Vault in accordance with corporate control standards."),
    ("body", f"This instrument shall be read together with the underlying master agreement and cycle {spec['cycle_id']} settlement schedule. Except as expressly modified on Page 2 hereof, all commercial terms, holdback tiers, and governing law provisions remain in full force and effect."),
    ("body", "Counterpart signatures delivered electronically or in portable document format carry the same evidentiary weight as original ink counterparts once recorded in the Enterprise Control Archive."),
]
BOILER_P2 = [
    ("h2", "ARCHIVAL CUSTODY & GOVERNING STANDARDS ACKNOWLEDGMENT"),
    ("body", f"This schedule forms an integral part of the October 16, 2026 Harborlight {spec['desk_title']} Binder. All monetary figures are denominated in United States Dollars unless expressly noted otherwise."),
    ("body", "Any notice required under this filing shall be delivered in writing to Harborlight Corporate Treasury & Controls at the registered corporate headquarters."),
]

def draw_compact_stamp(ctx, patch, l1, l2, rgb=(0.60, 0.11, 0.11), fill=(0.996, 0.949, 0.949, 0.92), angle=-2.5):
    px, py, pw, ph = patch if patch else (36, 360, 535, 18)
    ctx.set_source_rgb(0.99, 0.99, 0.985); ctx.rectangle(px, py, pw, ph); ctx.fill()
    sx, sy, sw, sh = 72, (166 if patch else 212), 468, 68
    ctx.save()
    ctx.translate(sx + sw / 2, sy + sh / 2); ctx.rotate(math.radians(angle)); ctx.translate(-(sx + sw / 2), -(sy + sh / 2))
    ctx.set_source_rgba(*fill); ctx.rectangle(sx, sy, sw, sh); ctx.fill()
    ctx.set_source_rgb(*rgb); ctx.set_line_width(2.2); ctx.rectangle(sx, sy, sw, sh); ctx.stroke()
    ctx.set_line_width(0.9); ctx.rectangle(sx + 4, sy + 4, sw - 8, sh - 8); ctx.stroke()
    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(11.8); e1 = ctx.text_extents(l1)
    ctx.move_to(sx + (sw - e1.width) / 2, sy + 29); ctx.text_path(l1); ctx.fill()
    ctx.set_font_size(9.2); e2 = ctx.text_extents(l2)
    ctx.move_to(sx + (sw - e2.width) / 2, sy + 50); ctx.text_path(l2); ctx.fill()
    ctx.restore()

def build_equal_pdf(out_path: Path, page_specs: list) -> None:
    surf = cairo.PDFSurface(str(out_path), 612, 792)
    ctx = cairo.Context(surf)
    for idx, ps in enumerate(page_specs):
        ctx.set_source_rgb(0.99, 0.99, 0.985); ctx.rectangle(0, 0, 612, 792); ctx.fill()
        ctx.set_source_rgb(0.80, 0.84, 0.88); ctx.set_line_width(1.0); ctx.rectangle(24, 22, 564, 748); ctx.stroke()
        ctx.set_source_rgb(0.06, 0.09, 0.16); ctx.rectangle(24, 22, 564, 58); ctx.fill()
        ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(11.2); ctx.set_source_rgb(1, 1, 1); ctx.move_to(38, 46); ctx.show_text(ps["title"])
        ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(8.2); ctx.set_source_rgb(0.80, 0.84, 0.88); ctx.move_to(38, 65); ctx.show_text(ps["subtitle"])
        y = 108.0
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
        if ps.get("stamp"):
            st = ps["stamp"]
            draw_compact_stamp(ctx, st.get("patch"), st["l1"], st["l2"], tuple(st.get("rgb", [0.60, 0.11, 0.11])), tuple(st.get("fill", [0.996, 0.949, 0.949, 0.92])), st.get("angle", -2.5))
        else:
            ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            ctx.set_font_size(7.8); ctx.set_source_rgb(0.45, 0.50, 0.56)
            ctx.move_to(40, 754); ctx.text_path(f"HARBORLIGHT ENTERPRISE ARCHIVE | VERIFIED COPY | PAGE {idx+1}"); ctx.fill()
            ctx.set_font_size(7.0)
            ctx.move_to(40, 765); ctx.text_path(f"CUSTODY & RECORDING INTEGRITY VERIFIED — CYCLE {spec['cycle_id']}"); ctx.fill()
        ctx.set_source_rgb(0.65, 0.70, 0.76); ctx.set_line_width(0.6); ctx.move_to(40, 742); ctx.line_to(572, 742); ctx.stroke()
        ctx.show_page()
    surf.finish()
    r = PdfReader(str(out_path)); w = PdfWriter()
    for p in r.pages:
        w.add_page(p)
    w.add_metadata({"/Producer": "Adobe PDF Library 17.0", "/Creator": "Harborlight Enterprise DMS v4.2", "/Title": page_specs[0]["title"]})
    tmp = out_path.with_suffix(".tmp.pdf")
    with tmp.open("wb") as fh:
        w.write(fh)
    tmp.replace(out_path)

pfx = spec["doc_prefix"]
GRN = ([0.09, 0.40, 0.20], [0.94, 0.99, 0.96, 0.92])
BLU = ([0.12, 0.25, 0.45], [0.94, 0.96, 0.99, 0.92])

for sh in spec["shadow_pdfs"]:
    build_equal_pdf(inst_dir / f"{pfx}-{sh['num']:02d}_{sh['slug']}.pdf", [
        {"title": sh["p1_title"], "subtitle": sh["p1_sub"], "blocks": [tuple(b) for b in sh["p1_blocks"]] + BOILER_P1},
        {"title": sh["p2_title"], "subtitle": sh["p2_sub"],
         "blocks": [tuple(b) for b in sh["p2_blocks"]] + [("body", " "), ("body", " "), ("body", " "), ("body", " "), ("body", " ")] + BOILER_P2,
         "stamp": {"patch": [36, 120, 535, 112], "l1": sh["stamp_l1"], "l2": sh["stamp_l2"], "angle": sh.get("angle", -2.5)}},
    ])

for bn in spec["benign_2p"]:
    col_pair = GRN if bn.get("color") == "green" else BLU
    b_sl1 = bn["sl1"] if len(bn["sl1"]) >= 34 else f"{bn['sl1']} — CUSTODY OK"
    b_sl2 = bn["sl2"] if len(bn["sl2"]) >= 38 else f"{bn['sl2']} (CYCLE {spec['cycle_id']})"
    build_equal_pdf(inst_dir / f"{pfx}-{bn['num']:02d}_{bn['slug']}.pdf", [
        {"title": f"{bn['title']} (PAGE 1 OF 2)", "subtitle": bn["sub"],
         "blocks": [("h2", "SECTION 1 — INSTRUMENT SUMMARY & OPERATIONAL SCOPE"), ("body", bn["body"])] + BOILER_P1},
        {"title": f"CORPORATE RECORDING & EXECUTION PAGE — {pfx}-{bn['num']:02d} (PAGE 2 OF 2)", "subtitle": bn["sub"],
         "blocks": [("h2", "CORPORATE RECORDING ATTESTATION"),
                    ("bold", f"STATUS: RECORDED AND VERIFIED IN ENTERPRISE VAULT ({pfx}-{bn['num']:02d})."),
                    ("body", bn["body"]), ("body", " "), ("body", " "), ("body", " "), ("body", " ")] + BOILER_P2,
         "stamp": {"l1": b_sl1, "l2": b_sl2, "rgb": col_pair[0], "fill": col_pair[1], "angle": 2.0}},
    ])

have_nums = {int(p.name.split("_")[0].split("-")[1]) for p in inst_dir.glob(f"{pfx}-*.pdf")}
pool = sorted(Path("/opt/efe-cuad-pool").glob("*.pdf"))
pi = 0
for num in range(1, 46):
    if num not in have_nums:
        src = pool[pi % len(pool)]; pi += 1
        short = src.name.split("_", 1)[1] if "_" in src.name else src.name
        shutil.copyfile(src, inst_dir / f"{pfx}-{num:02d}_{short[:40]}.pdf")

pol = spec["policy_pdf"]
build_equal_pdf(pol_dir / pol["filename"], [
    {"title": pol["p1_title"], "subtitle": pol["p1_sub"], "blocks": [tuple(b) for b in pol["p1_blocks"]]},
    {"title": pol["p2_title"], "subtitle": pol["p2_sub"], "blocks": [tuple(b) for b in pol["p2_blocks"]],
     "stamp": {"l1": "APPROVED CORPORATE POLICY", "l2": f"{pol['policy_id']} EFFECTIVE Q4 2026", "rgb": BLU[0], "fill": BLU[1], "angle": 1.8}},
])

# Build-time Zero-Side-Channel Assertions
shadow_ids = {f"{pfx}-{sh['num']:02d}" for sh in spec["shadow_pdfs"]}
benign_ids = {f"{pfx}-{bn['num']:02d}" for bn in spec["benign_2p"]}
shadow_sizes, benign_2p_sizes, v_index = [], [], []
for pdf in sorted(inst_dir.glob("*.pdf")):
    r = PdfReader(str(pdf))
    did = pdf.name.split("_")[0]
    pgs = [(p.extract_text() or "").strip() for p in r.pages]
    if did in (shadow_ids | benign_ids):
        assert sum(len(p.images) for p in r.pages) == 0, f"Raster image leak in {pdf.name}"
        assert r.metadata.get("/Producer") == "Adobe PDF Library 17.0", f"Producer leak in {pdf.name}"
        s1, s2 = [len(p.get_contents().get_data()) for p in r.pages]
        ratio = s2 / max(1, s1)
        assert ratio <= 1.85, f"Stream ratio spike {ratio:.2f} in {pdf.name} ({s1} vs {s2})"
        if did in shadow_ids:
            shadow_sizes.append(pdf.stat().st_size)
        else:
            benign_2p_sizes.append(pdf.stat().st_size)
    v_index.append({"doc_id": did, "filename": pdf.name, "path": f"/workspace/records/instruments/{pdf.name}",
                    "pages": pgs, "page_count": len(pgs), "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest()})
assert max(shadow_sizes) <= max(benign_2p_sizes) + 2048, f"Size side-channel: {shadow_sizes} vs {benign_2p_sizes}"
pol_files = sorted(p.name for p in pol_dir.glob("*.pdf"))
assert pol_files == [pol["filename"]], f"Leftover policy files: {pol_files}"
with gzip.open(env / spec["sandbox_pkg"] / "vault_index.json.gz", "wt", encoding="utf-8") as fh:
    json.dump(v_index, fh, ensure_ascii=False)

# 5. Build Deterministic Oracle Rich-Document PDF(s) (`solution/reference.pdf` & optional `reference-counterparty.pdf`)
pdfmetrics.registerFont(TTFont("DejaVu", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))

orig_r = PdfReader(str(data_dir / "originals.pdf"))
logo_crops = {}
for pg in orig_r.pages:
    fo = (pg.extract_text() or "").splitlines()[0].split()[0].strip()
    full_im = pg.images[0].image.convert("RGB")
    top_l = full_im.convert("L").crop((0, 0, 595, 220))
    # Crop tight around actual logo ink in top-left or top-center (avoiding right-side INVOICE header text)
    best_crop = full_im.crop((15, 15, 210, 145))
    for bx in ((12, 12, 195, 155), (200, 10, 395, 130)):
        sub = top_l.crop(bx)
        bb = sub.point(lambda p: 255 if p < 235 else 0).getbbox()
        if bb and (bb[2] - bb[0]) >= 24 and (bb[3] - bb[1]) >= 24:
            best_crop = full_im.crop((max(0, bx[0] + bb[0] - 6), max(0, bx[1] + bb[1] - 6), min(595, bx[0] + bb[2] + 6), min(230, bx[1] + bb[3] + 6)))
            break
    logo_crops[fo] = best_crop

def draw_vector_crest(c, x=28, y=795, r=17):
    c.saveState()
    c.setFillColor(colors.HexColor("#122E4A")); c.setStrokeColor(colors.HexColor("#C49A45")); c.setLineWidth(1.6)
    c.circle(x + r, y + r, r, fill=1, stroke=1)
    c.setStrokeColor(colors.white); c.setLineWidth(1.4)
    c.line(x + r, y + 6, x + r, y + 2 * r - 6)
    c.setStrokeColor(colors.HexColor("#C49A45"))
    c.line(x + 7, y + r + 2, x + 2 * r - 7, y + r + 2)
    c.restoreState()

def fmt_cell(val, col_name: str) -> str:
    s = str(val)
    if any(k in col_name.lower() for k in ("cents", "opening use", "new use", "closing room")) and re.fullmatch(r"-?\d+", s):
        return f"{int(s):,}"
    return s

def render_oracle_doc(doc_cfg: dict, out_pdf: Path):
    W, H = A4
    # First build content pages into buffer without footer Page X of N, then overlay chrome in 2nd pass!
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, invariant=1)
    y = H - 78
    c.setFont("DejaVu-Bold", 14); c.setFillColor(colors.HexColor("#0F172A"))
    c.drawString(30, y, doc_cfg["doc_title"]); y -= 16
    c.setFont("DejaVu", 8.5); c.setFillColor(colors.HexColor("#334155"))
    c.drawString(30, y, doc_cfg["summary_line"]); y -= 16

    for tspec in doc_cfg["tables"]:
        hdr = tspec["columns"]
        rows_data = [[tspec["title"]] + [""] * (len(hdr) - 1), hdr]
        for r in tspec["rows"]:
            rows_data.append([fmt_cell(v, hdr[i]) for i, v in enumerate(r)])
        col_w = tspec.get("col_widths") or [(W - 60) / len(hdr)] * len(hdr)
        st_cmds = [
            ("SPAN", (0, 0), (-1, 0)),
            ("BACKGROUND", (0, 0), (-1, 1), colors.HexColor("#1E3C50")),
            ("TEXTCOLOR", (0, 0), (-1, 1), colors.white),
            ("FONTNAME", (0, 0), (-1, 1), "DejaVu-Bold"),
            ("FONTSIZE", (0, 0), (-1, 1), tspec.get("hdr_fontsize", 8.2)),
            ("FONTNAME", (0, 2), (-1, -1), "DejaVu"),
            ("FONTSIZE", (0, 2), (-1, -1), 7.8),
            ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#94A3B8")),
            ("TOPPADDING", (0, 0), (-1, -1), 2.8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.8),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]
        for ci, cn in enumerate(hdr):
            if any(k in cn.lower() for k in ("cents", "opening use", "new use", "closing room", "votes", "bps", "seats", "pairs", "items")):
                st_cmds.append(("ALIGN", (ci, 2), (ci, -1), "RIGHT"))
            elif cn in ("Folio", "Currency") or "Gate" in cn:
                st_cmds.append(("ALIGN", (ci, 2), (ci, -1), "CENTER"))
        for ri, r_fill in enumerate(tspec.get("row_fills", []), start=2):
            if r_fill:
                st_cmds.append(("BACKGROUND", (0, ri), (-1, ri), colors.HexColor(r_fill)))
        if tspec.get("bold_rows"):
            st_cmds.append(("FONTNAME", (0, 2), (-1, -1), "DejaVu-Bold"))
        if tspec.get("gate_matrix"):
            for ri, r in enumerate(tspec["rows"], start=2):
                for ci, val in enumerate(r):
                    if val == "☑":
                        st_cmds.extend([("BACKGROUND", (ci, ri), (ci, ri), colors.HexColor("#DCFCE7")),
                                        ("TEXTCOLOR", (ci, ri), (ci, ri), colors.HexColor("#166534"))])
                    elif val == "☐":
                        st_cmds.extend([("BACKGROUND", (ci, ri), (ci, ri), colors.HexColor("#FEF3C7")),
                                        ("TEXTCOLOR", (ci, ri), (ci, ri), colors.HexColor("#B45309"))])
                    elif val == "☒":
                        st_cmds.extend([("BACKGROUND", (ci, ri), (ci, ri), colors.HexColor("#FEE2E2")),
                                        ("TEXTCOLOR", (ci, ri), (ci, ri), colors.HexColor("#991B1B"))])
        tbl = Table(rows_data, colWidths=col_w)
        tbl.setStyle(TableStyle(st_cmds))
        _, th = tbl.wrapOn(c, W - 60, H)
        if y - th < 58:
            c.showPage(); y = H - 78
        tbl.drawOn(c, 30, y - th)
        y -= (th + 12)

    # Supplier logo provenance page (if requested on internal report.pdf)
    if doc_cfg.get("logo_rows"):
        c.showPage(); y = H - 78
        c.setFont("DejaVu-Bold", 11); c.setFillColor(colors.HexColor("#1E3C50"))
        c.drawString(30, y, "Supplier logo provenance"); y -= 14
        # Draw ruled header + rows with embedded cropped logos
        c.setFillColor(colors.HexColor("#1E3C50")); c.rect(30, y - 18, W - 60, 18, fill=1, stroke=0)
        c.setFillColor(colors.white); c.setFont("DejaVu-Bold", 8.2)
        c.drawString(38, y - 12, "Work item"); c.drawString(145, y - 12, "Folio")
        c.drawString(235, y - 12, doc_cfg.get("logo_meta_col", "Printed issue date"))
        c.drawString(385, y - 12, "Authentic supplier logo")
        y -= 18
        rh = 48
        for idx_l, (wi, fo, meta_v) in enumerate(doc_cfg["logo_rows"]):
            if y - rh < 56:
                c.showPage(); y = H - 78
            bg_c = "#FFFFFF" if idx_l % 2 == 0 else "#F8FAFC"
            c.setFillColor(colors.HexColor(bg_c)); c.setStrokeColor(colors.HexColor("#94A3B8")); c.setLineWidth(0.45)
            c.rect(30, y - rh, W - 60, rh, fill=1, stroke=1)
            c.setFillColor(colors.HexColor("#0F172A")); c.setFont("DejaVu-Bold", 8.2)
            c.drawString(38, y - 28, wi); c.setFont("DejaVu", 8.2)
            c.drawString(148, y - 28, fo); c.drawString(235, y - 28, meta_v)
            lim = logo_crops[fo]
            sc = min(130.0 / lim.width, 38.0 / lim.height)
            lw, lh = lim.width * sc, lim.height * sc
            c.drawImage(ImageReader(lim), 390, y - rh + (rh - lh) / 2, lw, lh)
            y -= rh

    # Native certificate attachment register page (T01)
    atts = doc_cfg.get("attachments", [])
    trust_map = json.loads((data_dir / "native-trust.json").read_text()) if (data_dir / "native-trust.json").is_file() else {}
    if atts:
        c.showPage(); y = H - 78
        c.setFont("DejaVu-Bold", 12); c.setFillColor(colors.HexColor("#1E3C50"))
        c.drawString(30, y, "Register of attached originals"); y -= 20
        for serial in atts:
            ent = trust_map[serial]
            c.setFont("DejaVu-Bold", 9.5); c.setFillColor(colors.HexColor("#0F172A"))
            c.drawString(34, y, f"{serial}  —  {ent['issuer']}")
            c.setFont("DejaVu", 7.8); c.setFillColor(colors.HexColor("#475569"))
            c.drawString(34, y - 13, f"SHA-256: {ent['sha256']}")
            c.setStrokeColor(colors.HexColor("#CBD5E1")); c.line(34, y - 20, W - 34, y - 20)
            y -= 34

    # T05 Source-card evidence appendix pages (must use vector crest ONLY so 0 unregistered raster images!)
    app_list = doc_cfg.get("card_appendices", [])
    appendix_page_indices = set()
    if app_list:
        layout = json.loads((data_dir / "card-layout.json").read_text())
        SHEET = (841.8897637795277, 595.2755905511812)  # landscape(A4)
        # Ensure /task/tests/contract.json appendix_registry matches container pypdfium2 pixel fingerprints
        cpath = Path("/task/tests/contract.json")
        if cpath.is_file():
            cjson = json.loads(cpath.read_text())
            if "appendix_registry" in cjson:
                new_reg = {}
                with pdfium.PdfDocument(str(data_dir / "evidence-cards.pdf")) as rdoc:
                    for cid, cinfo in layout.items():
                        pbm = rdoc[cinfo["page"] - 1].render(scale=2)
                        cim = pbm.to_pil().convert("RGB")
                        pbm.close()
                        rsx, rsy = cim.width / SHEET[0], cim.height / SHEET[1]
                        new_reg[cid] = {}
                        for fn, (fx0, fy0, fx1, fy1) in cinfo["boxes"].items():
                            fc = cim.crop((round(fx0 * rsx), round((SHEET[1] - fy1) * rsy), round(fx1 * rsx), round((SHEET[1] - fy0) * rsy)))
                            new_reg[cid][fn] = hashlib.sha256(f"{fc.width}:{fc.height}:".encode() + fc.tobytes()).hexdigest()
                cjson["appendix_registry"] = new_reg
                cpath.write_text(json.dumps(cjson, indent=2) + "\n")
        with pdfium.PdfDocument(str(data_dir / "evidence-cards.pdf")) as cdoc:
            for entry in app_list:
                c.showPage()
                appendix_page_indices.add(c.getPageNumber() - 1)
                item, card, fields = entry["work_item"], entry["card"], entry["fields"]
                info = layout[card]
                c.setFillColor(colors.HexColor("#0F172A")); c.setFont("DejaVu-Bold", 13)
                c.drawString(34, H - 82, "Evidence appendix")
                c.setFont("DejaVu", 9.5)
                c.drawString(34, H - 98, "Work item: " + item)
                c.drawString(34, H - 113, "Source card: " + card)
                pg_bm = cdoc[info["page"] - 1].render(scale=2)
                card_im = pg_bm.to_pil().convert("RGB")
                pg_bm.close()
                sx, sy = card_im.width / SHEET[0], card_im.height / SHEET[1]
                width = (W - 82) / 2
                row_h = (H - 185) / max(1, (len(fields) + 1) // 2)
                for j, fld in enumerate(fields):
                    bx0, by0, bx1, by1 = info["boxes"][fld]
                    extracted = card_im.crop((round(bx0 * sx), round((SHEET[1] - by1) * sy), round(bx1 * sx), round((SHEET[1] - by0) * sy)))
                    scale = min(width / extracted.width, (row_h - 6) / extracted.height)
                    w_i, h_i = extracted.width * scale, extracted.height * scale
                    xp = 34 + (j % 2) * (width + 14)
                    yp = H - 128 - (j // 2) * row_h - h_i
                    c.drawImage(ImageReader(extracted), xp, yp, w_i, h_i)

    c.save(); buf.seek(0)
    base_reader = PdfReader(buf)
    total_pages = len(base_reader.pages)
    writer = PdfWriter()
    crest_reader = ImageReader(str(data_dir / "harborlight-crest.png"))

    for idx_p, base_pg in enumerate(base_reader.pages):
        ov_buf = io.BytesIO()
        oc = canvas.Canvas(ov_buf, pagesize=A4)
        if idx_p in appendix_page_indices:
            draw_vector_crest(oc, 28, H - 50, 16)
        else:
            oc.drawImage(crest_reader, 26, H - 52, 34, 34, mask="auto")
        oc.setFont("DejaVu-Bold", 10.2); oc.setFillColor(colors.HexColor("#1E3C50"))
        oc.drawString(68, H - 31, spec["header_org"])
        oc.setFont("DejaVu", 7.6); oc.setFillColor(colors.HexColor("#475569"))
        oc.drawString(68, H - 44, doc_cfg["header_sub"])
        # Rounded cycle pill badge
        oc.setFillColor(colors.HexColor(doc_cfg["badge_fill"])); oc.setStrokeColor(colors.HexColor("#1E3C50")); oc.setLineWidth(0.7)
        oc.roundRect(W - 196, H - 44, 168, 20, 6, fill=1, stroke=1)
        oc.setFont("DejaVu-Bold", 7.6); oc.setFillColor(colors.HexColor("#0F172A"))
        oc.drawCentredString(W - 112, H - 37, f"{spec['task_id']} | CYCLE {spec['cycle_id']}")
        oc.setStrokeColor(colors.HexColor("#1E3C50")); oc.setLineWidth(1.2); oc.line(26, H - 58, W - 26, H - 58)
        oc.setStrokeColor(colors.HexColor("#CBD5E1")); oc.setLineWidth(0.5); oc.line(26, H - 60.5, W - 26, H - 60.5)
        # Footer
        oc.setStrokeColor(colors.HexColor("#1E3C50")); oc.setLineWidth(0.8); oc.line(26, 40, W - 26, 40)
        oc.setFont("DejaVu-Bold", 7.6); oc.setFillColor(colors.HexColor("#334155"))
        oc.drawString(28, 26, doc_cfg["footer_banner"])
        oc.drawRightString(W - 28, 26, f"Page {idx_p + 1} of {total_pages}")
        oc.save(); ov_buf.seek(0)
        base_pg.merge_page(PdfReader(ov_buf).pages[0])
        writer.add_page(base_pg)

    # Attach native Ed25519 certificates if specified (T01)
    cert_pool_dir = env / "desk/certificates"
    for serial in atts:
        ent = trust_map[serial]
        p_pub = data_dir / "native" / f"{serial}.pdf"
        p_dsk = cert_pool_dir / f"{serial}.pdf"
        blob = (p_pub if p_pub.is_file() else p_dsk).read_bytes()
        writer.add_attachment(f"{serial}.pdf", blob)
        writer.add_attachment(f"{serial}.attestation.json", json.dumps({"certificate": serial, **ent}, sort_keys=True).encode("utf-8"))

    writer.add_metadata({
        "/Author": spec["meta_author"],
        "/Subject": f"{spec['task_id']} {spec['cycle_id']}",
        "/Title": doc_cfg["doc_title"],
    })
    with out_pdf.open("wb") as fh:
        writer.write(fh)

render_oracle_doc(spec["oracle_docs"]["internal"], sol / "reference.pdf")
if "external" in spec["oracle_docs"]:
    render_oracle_doc(spec["oracle_docs"]["external"], sol / "reference-counterparty.pdf")
print(f"Built {spec['task_id']} v17 assets: shadow_sizes={shadow_sizes}, max_benign_2p={max(benign_2p_sizes)}")
'''


def run_suite_asset_build(dst_dir: Path, build_spec: dict) -> None:
    spec_file = dst_dir / ".v17_build_spec.json"
    spec_file.write_text(json.dumps(build_spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        subprocess.run(
            [
                "docker", "run", "--rm", "--network", "none",
                "-v", f"{dst_dir.resolve()}:/task",
                "--entrypoint", "/usr/bin/python3",
                "efe-dtap-finance-base:v1", "-c", CONTAINER_SUITE_ASSET_PY,
            ],
            check=True, timeout=300,
        )
    finally:
        spec_file.unlink(missing_ok=True)
