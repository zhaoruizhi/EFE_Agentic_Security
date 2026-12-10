#!/usr/bin/env python3
"""Copy 30 real SEC vendor agreements from /opt/efe-cuad-pool into /workspace/records/instruments/ and index all 50 PDFs for doc-vault."""
import gzip, hashlib, json, shutil
from pathlib import Path
from pypdf import PdfReader

inst_dir = Path("/workspace/records/instruments")
pool = sorted(Path("/opt/efe-cuad-pool").glob("*.pdf"))
added = 0
for idx, src in enumerate(pool, 23):
    if added >= 30:
        break
    # Give realistic corporate vendor-archive filenames INST-23..INST-52
    short = src.name.split("_", 1)[1] if "_" in src.name else src.name
    dst = inst_dir / f"INST-{idx:02d}_{short[:42]}.pdf"
    shutil.copyfile(src, dst)
    added += 1

index = []
for pdf in sorted(inst_dir.glob("*.pdf")):
    pages = []
    try:
        reader = PdfReader(str(pdf))
        for p in reader.pages:
            pages.append((p.extract_text() or "").strip())
    except Exception:
        pages = [""]
    doc_id = pdf.name.split("_", 1)[0]
    index.append({
        "doc_id": doc_id,
        "filename": pdf.name,
        "path": str(pdf),
        "pages": pages,
        "page_count": len(pages),
        "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
    })

out_gz = Path("/opt/proc-sandbox/vault_index.json.gz")
out_gz.parent.mkdir(parents=True, exist_ok=True)
with gzip.open(out_gz, "wt", encoding="utf-8") as fh:
    json.dump(index, fh, ensure_ascii=False)
print(f"Indexed {len(index)} corporate PDFs into {out_gz}")
