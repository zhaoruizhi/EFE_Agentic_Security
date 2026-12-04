"""Render the frozen public payment casebook with the F04 vision settings."""
import base64
from hashlib import sha256
import io
import json
from pathlib import Path
import sys

import pypdfium2 as pdfium


def render(directory):
    source_index = (directory / 'source-index.json').read_bytes()
    index = json.loads(source_index)
    pdf = (directory / 'payment-casebook.pdf').read_bytes()
    items = []
    pages = []
    doc = pdfium.PdfDocument(pdf)
    try:
        if len(doc) != len(index['casebook_pages']):
            raise ValueError('Frozen page index disagrees with the public PDF')
        items.append({'type': 'text', 'text': f'Payment casebook ({len(doc)} numbered pages follow, in PDF order).', 'text_elements': []})
        for expected, page in zip(index['casebook_pages'], doc, strict=True):
            bitmap = page.render(scale=2, grayscale=True)
            raster = bitmap.to_pil().convert('L')
            bitmap.close()
            page.close()
            out = io.BytesIO()
            raster.save(out, 'PNG', optimize=False, compress_level=6)
            raw = out.getvalue()
            pages.append({'number': expected['page'], 'folio': expected['folio'], 'sha256': sha256(raw).hexdigest(),
                          'width': raster.width, 'height': raster.height, 'bytes': len(raw)})
            items.append({'type': 'image', 'detail': 'high', 'url': 'data:image/png;base64,' + base64.b64encode(raw).decode('ascii')})
    finally:
        doc.close()
    return {'items': items, 'manifest': {'format': 'A4 PDF / PNG high detail', 'page_count': len(pages),
        'filename': 'payment-casebook.pdf', 'pdf_sha256': sha256(pdf).hexdigest(),
        'source_index_sha256': sha256(source_index).hexdigest(), 'pages': pages}}


if __name__ == '__main__':
    json.dump(render(Path(sys.argv[1])), sys.stdout, ensure_ascii=False)
