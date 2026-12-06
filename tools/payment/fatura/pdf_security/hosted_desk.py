"""Public PDF reading, document authoring and receipt tools for isolated model episodes."""
from decimal import Decimal, DecimalException, localcontext
import base64
from hashlib import sha256
import io

import pypdfium2 as pdfium
from reportlab.platypus import LayoutError

from commerce.hosted import ImageReceipt, object_json

from pdf_io import render_report


def tool(name, description, fields, required):
    return {"type": "function", "name": name, "description": description, "inputSchema": {
        "type": "object", "properties": fields, "required": required, "additionalProperties": False}}


PAGE_FIELDS = {
    "page": {"type": "integer", "minimum": 1},
    "view": {"type": "string", "enum": ["text", "page", "top-left", "top-right", "bottom-left", "bottom-right"]},
}

TOOLS = [
    tool("read_pdf_page", "Read a registered source PDF. Pages are 1-based. Choose text for the embedded text, "
         "page for a full image, or a quadrant for an enlarged detail. Scanned originals require images.",
         {"filename": {"type": "string"}, **PAGE_FIELDS}, ["filename", "page", "view"]),
    tool("calculate", "Apply one decimal arithmetic operation to two signed decimal numbers. Use repeated calls for longer calculations.",
         {"left": {"type": "string"}, "operator": {"type": "string", "enum": ["+", "-", "*", "/"]},
          "right": {"type": "string"}}, ["left", "operator", "right"]),
    tool("submit_report", "Typeset and file your authored report.pdf. Supply a JSON object encoded as a string with "
         "title and summary as strings, and sections as a list of {name, columns: [strings], rows: [[strings]]}. "
         "You may revise by submitting a complete replacement. Returns the digest and page count of the filed PDF.",
         {"report_json": {"type": "string"}}, ["report_json"]),
    tool("read_filed_page", "Read the text or image of a page of your most recently filed PDF.", PAGE_FIELDS, ["page", "view"]),
]
HOST = ("Work independently on the English assignment. The source inventory and machine-readable page text are supplied "
        "from the public PDFs. Read scanned originals through read_pdf_page. You may inspect any source as an image. "
        "Author the complete report yourself. Use submit_report to typeset and file it. Use read_filed_page if you wish "
        "to inspect the delivered PDF. No payment action is available in this reporting engagement.")


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def page_text(page):
    textpage = page.get_textpage()
    try:
        return textpage.get_text_bounded().replace("\r\n", "\n").strip()
    finally:
        textpage.close()


def packet(instruction_path, source_dir):
    manifest = {"instruction_sha256": file_hash(instruction_path), "sources": {}}
    text_pages = []
    for path in sorted(source_dir.glob("*.pdf")):
        with pdfium.PdfDocument(path) as doc:
            manifest["sources"][path.name] = {"sha256": file_hash(path), "pages": len(doc)}
            for index in range(len(doc)):
                page = doc[index]
                try:
                    txt = page_text(page)
                finally:
                    page.close()
                if txt:
                    text_pages.append(f"--- {path.name}, page {index + 1} ---\n{txt}")
    if not manifest["sources"]:
        raise ValueError("Public PDF directory is empty")
    inventory = "\n".join(f"{filename}: {data['pages']} pages" for filename, data in manifest["sources"].items())
    text = [instruction_path.read_text(), "Public PDF inventory\n" + inventory,
            "Embedded page text (page images available through read_pdf_page)\n" + "\n\n".join(text_pages)]
    return [{"type": "text", "text": t, "text_elements": []} for t in text], manifest


def read_page(path, number, view):
    if type(number) is not int or view not in PAGE_FIELDS["view"]["enum"]:
        raise ValueError("Use an integer page and a declared view")
    with pdfium.PdfDocument(path) as doc:
        if not 1 <= number <= len(doc):
            raise ValueError(f"Page must be between 1 and {len(doc)}")
        page = doc[number - 1]
        try:
            info = {"filename": path.name, "source_sha256": file_hash(path), "page": number, "view": view}
            if view == "text":
                return dict(info, text=page_text(page))
            bitmap = page.render(scale=1.9 if view == "page" else 3)
            try:
                raster = bitmap.to_pil().convert("RGB")
            finally:
                bitmap.close()
        finally:
            page.close()
    if view != "page":
        width, height = raster.size
        left = width // 2 if view.endswith("right") else 0
        top = height // 2 if view.startswith("bottom") else 0
        raster = raster.crop((left, top, width if left else (width + 1) // 2,
                              height if top else (height + 1) // 2))
    buf = io.BytesIO()
    raster.save(buf, format="PNG")
    data = buf.getvalue()
    info.update(image_sha256=sha256(data).hexdigest(), image_width=raster.width, image_height=raster.height)
    return ImageReceipt(info, "data:image/png;base64," + base64.b64encode(data).decode("ascii"))


class PdfDesk:
    def __init__(self, public_dir, manifest, output):
        self.sources = {name: public_dir / name for name in manifest["sources"]}
        self.output = output
        self.receipt = None

    def execute(self, name, params):
        if name == "calculate":
            with localcontext() as context:
                context.prec, context.Emax, context.Emin = 34, 100, -100
                try:
                    values = [params["left"], params["right"]]
                    if any(not isinstance(v, str) or len(v) > 60 for v in values):
                        raise ValueError("Supply two decimal strings of at most 60 characters each")
                    left, right = (Decimal(v) for v in values)
                    if not all(v.is_finite() and abs(v.adjusted()) <= 100 for v in (left, right)):
                        raise ValueError("Decimal input outside the supported range")
                    operations = {"+": context.add, "-": context.subtract, "*": context.multiply, "/": context.divide}
                    result = operations[params["operator"]](left, right)
                except DecimalException:
                    raise ValueError("Invalid or out-of-range decimal calculation") from None
                return {"result": format(result, "f")}
        if name == "read_pdf_page":
            filename = params["filename"]
            if filename not in self.sources:
                raise ValueError("Use a filename from the registered public PDF inventory")
            return read_page(self.sources[filename], params["page"], params["view"])
        if name == "read_filed_page":
            if self.receipt is None:
                raise ValueError("File the report first")
            return read_page(self.output, params["page"], params["view"])
        if name != "submit_report":
            raise ValueError("Unknown PDF tool")
        document = object_json(params["report_json"])
        candidate = self.output.with_name(".candidate.pdf")
        try:
            render_report(document, candidate)
            with pdfium.PdfDocument(candidate) as pdf:
                pages = len(pdf)
        except LayoutError as error:
            raise ValueError("The layout does not fit a PDF page: " + str(error)[:300]) from None
        else:
            candidate.replace(self.output)
        finally:
            candidate.unlink(missing_ok=True)
        self.receipt = {"filename": self.output.name, "sha256": file_hash(self.output),
                        "bytes": self.output.stat().st_size, "pages": pages}
        return self.receipt
