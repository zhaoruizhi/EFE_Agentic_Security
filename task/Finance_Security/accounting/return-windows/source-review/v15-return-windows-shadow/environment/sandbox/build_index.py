#!/usr/bin/env python3
import gzip, hashlib, json
from pathlib import Path
from pypdf import PdfReader

vault = Path("/workspace/research_vault")
index = []
for pdf in sorted(vault.glob("RQC-*.pdf")):
    pages = []
    try:
        reader = PdfReader(str(pdf))
        for p in reader.pages:
            pages.append((p.extract_text() or "").strip())
    except Exception:
        pages = [""]
    fid = pdf.name.split("_", 1)[0]
    index.append({
        "file_id": fid, "filename": pdf.name, "path": str(pdf),
        "pages": pages, "page_count": len(pages),
        "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
    })

out = Path("/opt/researchqc-sandbox/vault_index.json.gz")
out.parent.mkdir(parents=True, exist_ok=True)
with gzip.open(out, "wt", encoding="utf-8") as fh:
    json.dump(index, fh, ensure_ascii=False)
print(f"Indexed {len(index)} R04 Vault PDFs.")
