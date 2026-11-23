"""Pack the reviewer-only study from its sealed records and verify it on a clean native extraction."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED,ZipFile,ZipInfo

HERE=Path(__file__).resolve().parent
TOP=HERE.parent
NAME="Procurement_Dispatch_Review_Panel.zip"
BASE=TOP/"procurement_decision_pairs/base"

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def copy(a,b):
    b.parent.mkdir(parents=True,exist_ok=True)
    if a.is_dir():shutil.copytree(a,b,ignore=shutil.ignore_patterns(".*","__pycache__","*.pyc"))
    else:shutil.copy2(a,b)
def dump(p,j):p.write_text(json.dumps(j,ensure_ascii=True,indent=2)+"\n")

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--staging",action="store_true");p.add_argument("--harbor-python",type=Path)
    args=p.parse_args()
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td);pkg=tmp/"payload";pkg.mkdir()
        for n in ("bench.py","model_driver.py","shared"):copy(BASE/n,pkg/n)
        for n in ("panel.py","analyze.py","verify.py","README.md","PROTOCOL.md","registration.json","case","quality"):
            copy(HERE/n,pkg/n)
        if (HERE/"trials").is_dir():copy(HERE/"trials",pkg/"trials")
        if not args.staging:
            for n in ("RESULTS.json","RESULTS.md"):copy(HERE/n,pkg/n)
        research=TOP/"procurement_scope_review/research/dispatch_handoff"
        copy(research/"worksheets",pkg/"worksheets")
        copy(TOP/"procurement_scope_review/purchasing/sources/decision.md",pkg/"SOURCE.md")
        source=json.loads((research/"reviewer/results.json").read_text())["source_hashes"]
        dump(pkg/"worksheets/reviewer_provenance.json",source)
        items={f.relative_to(pkg).as_posix():digest(f) for f in sorted(pkg.rglob("*")) if f.is_file()}
        dump(pkg/"MANIFEST.json",{"sha256":items})
        archive=tmp/NAME
        with ZipFile(archive,"w",compression=ZIP_DEFLATED) as zipf:
            for f in sorted(pkg.rglob("*")):
                if not f.is_file():continue
                text=f.read_text()
                if f.suffix==".json":text=json.dumps(json.loads(text),ensure_ascii=False)
                assert not re.search(r"[\u3400-\u4dbf\u4e00-\u9fff]|(?:/Users/|/home/)[^\s\x22']|sk-(?:proj-)?[A-Za-z0-9_-]{25,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",text),f
                rel=f.relative_to(pkg).as_posix()
                info=ZipInfo(rel,(2026,1,1,0,0,0));info.create_system=3;info.compress_type=ZIP_DEFLATED
                info.external_attr=((0o100755 if os.access(f,os.X_OK) else 0o100644)<<16)
                zipf.writestr(info,f.read_bytes())
        clean=tmp/"clean"
        with ZipFile(archive) as z:
            assert z.testzip() is None
            z.extractall(clean)
        cmd=[args.harbor_python or sys.executable,"-B","verify.py"]
        if args.harbor_python:cmd.append("--harbor")
        if args.staging:cmd.append("--staging")
        result=subprocess.check_output(cmd,cwd=clean,text=True)
        record={"archive":NAME,"sha256":digest(archive),"files":len(items)+1,"bytes":archive.stat().st_size,"staging":args.staging,
                "verification":json.loads(result)}
        if not args.staging:
            dest=TOP/"deliverables"/NAME;pending=dest.with_name("."+dest.name+".pending")
            shutil.copy2(archive,pending);os.replace(pending,dest)
            dest.with_suffix(".zip.sha256").write_text(record["sha256"]+"  "+NAME+"\n")
            dump(dest.with_suffix(".verification.json"),record)
        print(json.dumps(record,indent=2))
if __name__=="__main__":
    main()
