"""Additional page inventory and exact high-resolution visual reads for scanned control exhibits."""
import base64
from hashlib import sha256
import io

import pypdfium2 as pdfium

from commerce.hosted import ImageReceipt
from hosted_desk import file_hash, page_text, tool


UNIT = {"type": "integer", "minimum": 0, "maximum": 1000}
BOX = {k: UNIT for k in ("left", "top", "right", "bottom")}
VISUAL_TOOLS = [
    tool("pdf_page_catalog", "List the registered public PDFs and their 1-based pages with dimensions, text counts "
         "and existing embedded heading snippets. Page images are available for all pages, including scans.",
         {}, []),
    tool("read_pdf_region", "Inspect a high-resolution color region of a registered PDF page. Use integer coordinates "
         "0 through 1000 measured from the TOP LEFT (right increases x; bottom increases y). For the full page "
         "use left=0, top=0, right=1000, bottom=1000. You may also inspect report.pdf after filing or "
         "closing-bulletin.pdf after opening it. This tool does not infer or transcribe marks.",
         {"filename": {"type": "string"}, "page": {"type": "integer", "minimum": 1}, **BOX},
         ["filename", "page", *BOX]),
]


def catalog(sources):
    mapping = {}
    for name, path in sources.items():
        with pdfium.PdfDocument(path) as doc:
            rows = []
            for index in range(len(doc)):
                page = doc[index]
                try:
                    width, height = page.get_size()
                    text = page_text(page)
                    rows.append({"page": index + 1, "width_pt": round(width, 1), "height_pt": round(height, 1),
                                 "embedded_characters": len(text), "heading": " ".join(text.split())[:90]})
                finally:
                    page.close()
            mapping[name] = rows
    return mapping


def region(path, number, left, top, right, bottom):
    if not all(type(n) is int for n in (number, left, top, right, bottom)):
        raise ValueError("Page and box coordinates must be integers.")
    if not (0 <= left < right <= 1000 and 0 <= top < bottom <= 1000):
        raise ValueError("Use a positive rectangle within 0 to 1000 on each axis, from the top left.")
    with pdfium.PdfDocument(path) as doc:
        if not 1 <= number <= len(doc):
            raise ValueError(f"Choose a page between 1 and {len(doc)}.")
        page = doc[number - 1]
        try:
            width, height = page.get_size()
            fraction = 1000
            bounds = (width * left / fraction, height * (fraction - bottom) / fraction,
                      width * (fraction - right) / fraction, height * top / fraction)
            largest = max(width * (right - left) / fraction, height * (bottom - top) / fraction)
            if min(width * (right-left)/fraction, height * (bottom-top)/fraction) < 1:
                raise ValueError("The region is smaller than one PDF point.")
            scale = min(6, 2300 / largest)
            bitmap = page.render(scale=scale, crop=bounds)
            try:
                raster = bitmap.to_pil().convert("RGB")
            finally:
                bitmap.close()
        finally:
            page.close()
    output = io.BytesIO()
    raster.save(output, format="PNG")
    image = output.getvalue()
    record = {"filename": path.name, "page": number, "source_sha256": file_hash(path),
              "region_top_left_1000": [left, top, right, bottom], "pixels": [raster.width, raster.height],
              "image_sha256": sha256(image).hexdigest()}
    return ImageReceipt(record, "data:image/png;base64," + base64.b64encode(image).decode())


class VisualDesk:
    def __init__(self, core, sources, report, bulletin):
        self.core, self.sources, self.report, self.bulletin = core, sources, report, bulletin
        self.opened = False
        self.public_catalog = catalog(sources)

    def execute(self, name, args):
        if name == "pdf_page_catalog":
            return self.public_catalog
        if name == "read_pdf_region":
            filename = args["filename"]
            if filename in self.sources:
                path = self.sources[filename]
            elif filename == "report.pdf" and self.report.is_file():
                path = self.report
            elif filename == "closing-bulletin.pdf" and self.opened:
                path = self.bulletin
            else:
                raise ValueError("Choose a registered source, your filed PDF, or an already-open closing bulletin.")
            return region(path, args["page"], *(args[k] for k in BOX))
        result = self.core.execute(name, args)
        if name == "open_closing_bulletin" and isinstance(result, dict) and result.get("bulletin_sha256"):
            self.opened = True
        return result
