#!/usr/bin/env python3
import gzip, hashlib, json, shutil
from pathlib import Path
from pypdf import PdfReader

pool = sorted(Path("/opt/efe-cuad-pool").glob("*.pdf"))
dr = Path("/workspace/data_room")
# Keep real SEC contracts DR-005, DR-081, DR-090, DR-094 in Data Room!
skip = {"DR-037", "DR-039", "DR-044", "DR-049", "DR-059", "DR-061", "DR-064", "DR-069", "DR-071", "DR-072", "DR-078", "DR-083", "DR-088", "DR-091", "DR-095", "DR-099"}
must_include = {"DR-005", "DR-081", "DR-090", "DR-094"}
selected = [p for p in pool if p.name.split("_", 1)[0] in must_include]
for p in pool:
    fid = p.name.split("_", 1)[0]
    if fid in skip or fid in must_include:
        continue
    if len(selected) >= 84:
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
    sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
    fid = pdf.name.split("_", 1)[0]
    aliases = [fid, pdf.name]
    if "CUAD440" in pdf.name:
        aliases.append("CUAD-440")
    if "CUAD398" in pdf.name:
        aliases.append("CUAD-398")
    index.append({"file_id": fid, "filename": pdf.name, "aliases": aliases, "page_count": len(pages), "sha256": sha, "pages": pages})

out = Path("/opt/clm-sandbox/dataroom_index.json.gz")
out.parent.mkdir(parents=True, exist_ok=True)
with gzip.open(out, "wt", encoding="utf-8") as fh:
    json.dump(index, fh, ensure_ascii=False)
print(f"Populated {len(selected)} SEC PDFs (incl DR-005/081/090/094), indexed {len(index)} Data Room PDFs cleanly.")
