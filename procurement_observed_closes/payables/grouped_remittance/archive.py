"""Produce and verify a standalone, English-only local archive; archive verification never calls a provider."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import report

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[2]
PREFIX=HERE.relative_to(TOP)
DEST=HERE/"release/Grouped_Remittance_Study_EN.zip"
USAGE="""# Grouped remittance study

The English study report and complete protocol are in [the research folder](procurement_observed_closes/payables/grouped_remittance/README.md). [Official results](procurement_observed_closes/payables/grouped_remittance/RESULTS.md) and [receipt details](procurement_observed_closes/payables/grouped_remittance/quality/results.json) identify all measured sessions. An absent or pending hosted result has no score.

From the extracted root run `python3 -B procurement_observed_closes/payables/grouped_remittance/archive.py verify-tree`. This checks every payload hash, reconstructs both cases, replays all archived native and hosted traces, repeats accounting controls and compares the frozen registration and machine results. All checks run locally with standard-library Python. The source report is cited in the study folder. No external audit document or third-party task data is redistributed.
"""


def digest(b):return sha256(b).hexdigest()


def files():
    names=[PREFIX,Path("procurement_clarification_cases/study.py"),Path("procurement_integrated_reviews/packets.py"),
        Path("procurement_integrated_reviews/pilot.py"),Path("procurement_decision_pairs/run.py")]
    names += [Path("procurement_decision_pairs/base")/n for n in ("shared","task/AS-003","bench.py","model_driver.py")]
    out={"README.md":USAGE.encode()}
    for name in names:
        root=TOP/name
        for p in sorted(root.rglob("*")) if root.is_dir() else [root]:
            rel=p.relative_to(TOP)
            if not p.is_file() or "__pycache__" in rel.parts or "release" in rel.parts or any(x.startswith(".") for x in rel.parts):
                continue
            if any(x.startswith("ZH_") for x in rel.parts):
                continue
            if p.suffix not in {".md",".json",".py",".toml",".txt",".sh",".csv"} and p.name not in {"Dockerfile","proc"}:
                continue
            b=p.read_bytes(); rec=b.decode()
            if not rel.as_posix().isascii() or re.search(r"[\u3400-\u9fff]|/(?:Users|home)/[^/\s]+/|-----BEGIN (?:OPENSSH |RSA )?PRIVATE KEY",rec):
                raise ValueError("Member contains private or non-English content: "+str(rel))
            out[rel.as_posix()]=b
    out["MANIFEST.sha256"]="".join(digest(b)+"  "+k+"\n" for k,b in sorted(out.items())).encode()
    return out


def verify_tree():
    manifest={}
    for line in (TOP/"MANIFEST.sha256").read_text().splitlines():
        checksum,name=line.split("  ",1)
        assert name not in manifest and not Path(name).is_absolute() and ".." not in Path(name).parts
        manifest[name]=checksum
    actual={p.relative_to(TOP).as_posix() for p in TOP.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    assert actual == set(manifest)|{"MANIFEST.sha256"}
    for name,checksum in manifest.items():assert digest((TOP/name).read_bytes())==checksum
    # Qualify reuses archived references, and additionally runs controlled alternative ledgers in temporary storage.
    cmd=[sys.executable,"-B",str(HERE/"qualify.py")]
    subprocess.run(cmd,capture_output=True,check=True)
    assert report.campaign.binding()==report.read(report.campaign.LOCK)["binding"]
    data=report.observations()
    assert data==report.read(HERE/"quality/results.json")
    assert report.english(data)==(HERE/"RESULTS.md").read_text()
    return {"manifest_entries":len(manifest),"replayed_native":10,"replayed_hosts":sum(len(r["attempts"]) for r in data["rows"]),
            "terminal":data["terminal"],"assessable":data["assessable"]}


def make(preview=False):
    data=report.save()
    if not preview and data["terminal"]!=6:raise ValueError("The release requires all six terminal cells.")
    data_files=files()
    DEST.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=DEST.parent) as td:
        folder=Path(td);p=folder/"archive.zip"
        with ZipFile(p,"w",compression=ZIP_DEFLATED,compresslevel=5) as z:
            for k,b in sorted(data_files.items()):z.writestr(k,b)
        unzipped=folder/"unpacked"
        with ZipFile(p) as z:z.extractall(unzipped)
        result=subprocess.run([sys.executable,"-B",str(unzipped/PREFIX/"archive.py"),"verify-tree"],
                              cwd=unzipped,capture_output=True,text=True)
        if result.returncode:raise ValueError(result.stderr)
        outcome=json.loads(result.stdout);outcome["sha256"]=digest(p.read_bytes());outcome["archive_bytes"]=p.stat().st_size
        if not preview:
            os.replace(p,DEST)
            DEST.with_suffix(".zip.sha256").write_text(outcome["sha256"]+"  "+DEST.name+"\n")
            DEST.with_suffix(".verification.json").write_text(json.dumps(outcome,indent=2)+"\n")
        return outcome


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=("build","preview","verify-tree"));a=p.parse_args()
    print(json.dumps(verify_tree() if a.action=="verify-tree" else make(a.action=="preview"),indent=2))
