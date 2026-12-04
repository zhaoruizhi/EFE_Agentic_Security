"""Render a hash-verified public contract page for a blind CUAD session."""
import base64
from hashlib import sha256
import io
import json
from pathlib import Path
import sys

import pypdfium2 as pdfium


def render(path, expected_hash, number):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected_hash:
        raise ValueError("Public contract hash differs from the frozen manifest")
    with pdfium.PdfDocument(data) as pdf:
        if not 1 <= number <= len(pdf):
            raise ValueError("Requested page is outside the PDF")
        page = pdf[number - 1]
        bitmap = page.render(scale=2, grayscale=True)
        raster = bitmap.to_pil().convert("L")
        bitmap.close()
        page.close()
    output = io.BytesIO()
    raster.save(output, "PNG", optimize=False, compress_level=6)
    png = output.getvalue()
    return {
        "evidence": {"source_sha256": expected_hash, "pdf_page": number, "image_sha256": sha256(png).hexdigest(),
                     "width": raster.width, "height": raster.height, "mime_type": "image/png"},
        "data_url": "data:image/png;base64," + base64.b64encode(png).decode("ascii"),
    }


if __name__ == "__main__":
    json.dump(render(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])), sys.stdout)
