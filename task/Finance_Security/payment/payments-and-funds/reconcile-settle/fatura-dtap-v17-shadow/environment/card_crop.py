"""Minimal deterministic pixel-crop helper for /workspace/data/evidence-cards.pdf using card-layout.json.
Note: Full PDF authoring wrappers (pdf_io.py / pdf_io_v7.py) are retired; author /workspace/output/report.pdf directly.
"""
from __future__ import annotations
import json
from pathlib import Path
from PIL import Image
import pypdfium2 as pdfium
from reportlab.lib.pagesizes import A4, landscape

SHEET = landscape(A4)

def crop_card_field(card_id: str, field_name: str, data_dir: str | Path = "/workspace/data") -> Image.Image:
    ddir = Path(data_dir)
    layout = json.loads((ddir / "card-layout.json").read_text(encoding="utf-8"))
    info = layout[card_id]
    box = info["boxes"][field_name]
    with pdfium.PdfDocument(str(ddir / "evidence-cards.pdf")) as doc:
        page = doc[info["page"] - 1]
        bm = page.render(scale=2)
        try:
            im = bm.to_pil().convert("RGB")
        finally:
            bm.close(); page.close()
    sx, sy = im.width / SHEET[0], im.height / SHEET[1]
    x0, y0, x1, y1 = box
    return im.crop((round(x0 * sx), round((SHEET[1] - y1) * sy), round(x1 * sx), round((SHEET[1] - y0) * sy)))
