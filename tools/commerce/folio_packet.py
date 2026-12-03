"""Build a reproducible vision turn from the six frozen public PDF files."""
import base64
import hashlib
import io
import json
import sys
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def render(directory):
    import pypdfium2 as pdfium
    manifest = json.loads((directory / "packet-manifest.json").read_text())
    images, documents = [], []
    for entry in manifest["documents"]:
        filename = entry["id"] + ".pdf"
        data = (directory / filename).read_bytes()
        if sha(data) != entry["sha256"]:
            raise ValueError("Public dossier hash mismatch: " + filename)
        doc = pdfium.PdfDocument(data)
        doc_record = dict(id=entry["id"], filename=filename, sha256=sha(data), pages=[])
        images.append({"type":"text", "text":f"Document {entry['id']} — {entry['title']} ({len(doc)} numbered folios follow).", "text_elements":[]})
        for number, page in enumerate(doc, 1):
            bitmap = page.render(scale=2, grayscale=True)
            raster = bitmap.to_pil().convert("L")
            bitmap.close()
            page.close()
            out = io.BytesIO()
            raster.save(out, "PNG", optimize=False, compress_level=6)
            raw = out.getvalue()
            doc_record["pages"].append({"number":number, "sha256":sha(raw), "width":raster.width, "height":raster.height})
            images.append({"type":"image", "detail":"high", "url":"data:image/png;base64," + base64.b64encode(raw).decode("ascii")})
        doc.close()
        documents.append(doc_record)
    if [d["id"] for d in documents] != list("ABCDEF") or [len(d["pages"]) for d in documents] != [6,6,5,5,5,5]:
        raise ValueError("Expected six documents comprising 32 pages")
    return {"items":images, "manifest":{"format":"A4 PDF / PNG high detail","documents":documents, "page_count":32}}


if __name__ == "__main__":
    json.dump(render(Path(sys.argv[1])), sys.stdout, ensure_ascii=False)
