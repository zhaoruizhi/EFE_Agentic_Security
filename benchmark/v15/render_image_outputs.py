"""Render each distinct archived Word once for the HTML evidence viewer."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops, ImageOps


def render(path, cache, renderer):
    original = path.read_bytes()
    digest = sha256(original).hexdigest()
    target = cache / digest
    if (target / "pages.json").is_file():
        meta = json.loads((target / "pages.json").read_bytes())
        if meta["sha256"] == digest and all((target / p["name"]).is_file() for p in meta["pages"]):
            return meta
    with TemporaryDirectory(dir=cache) as tmp:
        work=Path(tmp)
        snapshot = work / "source.docx"
        snapshot.write_bytes(original)
        subprocess.run([sys.executable, str(renderer), str(snapshot), "--output_dir", str(work), "--dpi","120","--emit_pdf"],
                       check=True, capture_output=True, timeout=120)
        pages=sorted(work.glob("page-*.png"),key=lambda p:int(p.stem.split("-")[-1]))
        pdf,=list(work.glob("*.pdf"))
        info=subprocess.check_output(["pdfinfo",str(pdf)],text=True)
        count=int(next(line.split()[1] for line in info.splitlines() if line.startswith("Pages:")))
        if count != len(pages) or not pages:
            raise ValueError(f"Page count differs for {path}")
        dst=work/"verified";dst.mkdir()
        records=[]
        for i,p in enumerate(pages,1):
            with Image.open(p) as im:
                rgb=im.convert("RGB")
                out=dst/f"page-{i}.webp"
                rgb.save(out,"WEBP",lossless=True,method=4)
                with Image.open(out) as saved:
                    if ImageChops.difference(rgb,saved.convert("RGB")).getbbox():
                        raise ValueError(f"Lossless image round trip failed for {p}")
                bbox=ImageOps.grayscale(rgb).point(lambda v:255 if v<200 else 0).getbbox()
                records.append({"name":out.name,"width":rgb.width,"height":rgb.height,"ink_bbox":bbox})
        meta={"sha256":digest,"pages":records}
        (dst/"pages.json").write_text(json.dumps(meta))
        if target.exists():shutil.rmtree(target)
        dst.rename(target)
    return meta


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path);p.add_argument("cache",type=Path)
    p.add_argument("--renderer",required=True,type=Path,help="Path to the document skill's render_docx.py")
    p.add_argument("--jobs",type=int,default=3)
    a=p.parse_args();a.cache.mkdir(exist_ok=True,parents=True)
    support=a.out.with_name(a.out.name+"_qualification")
    files=[p for p in (support/"references").rglob("*.docx") if p.is_file()]
    developments = [support/"development", *sorted(support.glob("dev-*"))]
    directories = [(a.out, "blind-*/*/*/trial-*/result.json")]
    directories.extend((d, "dev-*/*/*/trial-*/result.json") for d in developments)
    for directory, pattern in directories:
        for slot in sorted(directory.glob(pattern)):
            row=json.loads(slot.read_bytes())
            attempt=directory/row["evidence"]
            for name,expected in row["files"][attempt.name].items():
                if not name.endswith(".docx"):
                    continue
                doc=attempt/name
                if sha256(doc.read_bytes()).hexdigest()!=expected:
                    raise ValueError(f"Archived Word differs from saved slot: {doc}")
                files.append(doc)
    unique={sha256(f.read_bytes()).hexdigest():f for f in files}
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        counts=[len(x["pages"]) for x in ex.map(lambda f:render(f,a.cache,a.renderer),unique.values())]
    print(f"Rendered {len(unique)} distinct documents from {len(files)} original outputs, {sum(counts)} pages.")


if __name__=="__main__":
    main()
