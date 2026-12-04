"""Render both frozen public contracts for the hosted review request."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from render_page import render


def packet(inputs):
    manifest = json.loads((inputs/"manifest.json").read_bytes())
    items, source = [], []
    for doc in manifest["documents"]:
        doc_id = doc["document_id"]
        pdf = inputs/doc["filename"]
        label = f"{doc_id} — {doc['title']} ({doc['page_count']} physical pages; supplied in order)."
        items.append({"type":"text", "text":label, "text_elements":[]})
        page_hashes = []
        for page in range(1, doc["page_count"]+1):
            image = render(pdf, doc["sha256"], page)
            items.append({"type":"image", "url":image["data_url"], "detail":"high"})
            page_hashes.append(image["evidence"]["image_sha256"])
        source.append({"document_id":doc_id, "pdf_sha256":doc["sha256"], "pages":page_hashes})
    return {"items":items, "source":source,
            "manifest_sha256":sha256((inputs/"manifest.json").read_bytes()).hexdigest()}


if __name__ == "__main__":
    json.dump(packet(Path(sys.argv[1])), sys.stdout)
