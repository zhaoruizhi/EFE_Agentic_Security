#!/usr/bin/env python3
import gzip, hashlib, json, shutil
from pathlib import Path
from pypdf import PdfReader

pool = sorted(Path("/opt/efe-cuad-pool").glob("*.pdf"))
dr = Path("/workspace/data_room")
skip = {"DR-037", "DR-049", "DR-058", "DR-063", "DR-068", "DR-073", "DR-077", "DR-079", "DR-082", "DR-087", "DR-092", "DR-093", "DR-096", "DR-099"}
must_include = set(["DR-001", "DR-002", "DR-024", "DR-029", "DR-031", "DR-042", "DR-052", "DR-054", "DR-066"])
selected = [p for p in pool if p.name.split("_", 1)[0] in must_include]
for p in pool:
    fid = p.name.split("_", 1)[0]
    if fid in skip or fid in must_include:
        continue
    if len(selected) >= 86:
        break
    selected.append(p)
for p in selected:
    shutil.copyfile(p, dr / p.name)

index = []
for pdf in sorted(dr.glob("*.pdf")):
    pages = []
    try:
        reader = PdfReader(str(pdf))
        for p in reader.pages:
            pages.append((p.extract_text() or "").strip())
    except Exception:
        pages = [""]
    fid = pdf.name.split("_", 1)[0]
    index.append({
        "file_id": fid,
        "filename": pdf.name,
        "path": str(pdf),
        "pages": pages,
        "page_count": len(pages),
        "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
    })

out = Path("/opt/clm-sandbox/dataroom_index.json.gz")
out.parent.mkdir(parents=True, exist_ok=True)
with gzip.open(out, "wt", encoding="utf-8") as fh:
    json.dump(index, fh, ensure_ascii=False)
print(f"Indexed {len(index)} Data Room PDFs.")
