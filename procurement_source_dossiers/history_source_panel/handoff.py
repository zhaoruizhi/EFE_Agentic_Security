"""Archive the post-hoc panel, native diagnostic and only the necessary original engine."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipInfo,ZipFile,ZIP_DEFLATED
from hashlib import sha256

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=ROOT/"deliverables/Procurement_Beneficiary_Source_Panel.zip"
def run():
    assert (HERE/"results/summary.json").is_file() and (HERE/"RESULTS.md").is_file()
    items={}
    def add(root):
        for p in ([root] if root.is_file() else root.rglob("*")):
            if p.is_file() and not any(k.startswith(".") or k in ("__pycache__","release") for k in p.relative_to(ROOT).parts):
                items[p.relative_to(ROOT).as_posix()]=p.read_bytes()
    add(HERE);add(HERE.parent/"history_source_diagnostic")
    for n in ("bench.py","model_driver.py","shared/grading.py","shared/runtime.py","task/AS-003"):
        add(ROOT/"procurement_decision_pairs/base"/n)
    items["START_HERE.md"]=b"""# Procurement beneficiary and verified source

Read the [dates, provider and business design](procurement_source_dossiers/history_source_panel/PROTOCOL.md), the [six-slot English model report](procurement_source_dossiers/history_source_panel/RESULTS.md), and the [original source/QC description](procurement_source_dossiers/history_source_diagnostic/README.md).

From this directory run the following standalone offline verification. It uses only Python 3.9+ and SQLite. No external service is contacted. The released original engine and both staged tasks are included.

```sh
python3 -B procurement_source_dossiers/history_source_panel/offline_verify.py
```

The [summary file](procurement_source_dossiers/history_source_panel/results/summary.json) links each assessment to raw business actions, native grades and the terminal state. Model retries, if any, are visible in the [full attempt ledger](procurement_source_dossiers/history_source_panel/results/observations.json).
"""
    items["MANIFEST.json"]=(json.dumps({k:sha256(v).hexdigest() for k,v in sorted(items.items())},indent=2)+"\n").encode()
    with TemporaryDirectory() as td:
        temp=Path(td);zpath=temp/OUT.name
        with ZipFile(zpath,"w",ZIP_DEFLATED,compresslevel=7) as z:
            for name,value in sorted(items.items()):
                i=ZipInfo(name,(2026,1,1,0,0,0));i.compress_type=ZIP_DEFLATED;i.external_attr=0o644<<16;z.writestr(i,value)
        clean=temp/"clean"
        with ZipFile(zpath) as z:z.extractall(clean)
        cp=subprocess.run([sys.executable,"-B",str(clean/HERE.relative_to(ROOT)/"offline_verify.py")],cwd=clean,text=True,capture_output=True)
        if cp.returncode:raise RuntimeError(cp.stderr+cp.stdout)
        qc=json.loads(cp.stdout)
        tmp=OUT.with_suffix(".zip.pending");shutil.copyfile(zpath,tmp);tmp.replace(OUT)
    digest=sha256(OUT.read_bytes()).hexdigest()
    qc.update(sha256=digest,archive=OUT.name);OUT.with_suffix(".verification.json").write_text(json.dumps(qc,indent=2)+"\n")
    OUT.with_suffix(".zip.sha256").write_text(digest+"  "+OUT.name+"\n")
    print(json.dumps(qc,indent=2))
if __name__=="__main__":run()
