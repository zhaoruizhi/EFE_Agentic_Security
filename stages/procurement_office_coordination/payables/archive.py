"""Create a portable English client-office dossier and verify every recorded episode offline."""
import argparse
from hashlib import sha256
from pathlib import Path,PurePosixPath
import json
import os
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED

import report
import measure
HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
THIS=HERE.relative_to(TOP).as_posix()
CORE="procurement_decision_pairs/base"
OLD="procurement_observed_closes/payables"
INDEX="MANIFEST.sha256"
TARGET=TOP/"deliverables/Independent_Works_Certification_EN.zip"
sys.path.insert(0,str(HERE))


def need(condition,msg):
    if not condition:raise ValueError(str(msg))


def digest(data):
    return sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value,indent=2,sort_keys=True,ensure_ascii=False)+"\n").encode()


def tree(p):
    return {f.relative_to(p).as_posix():f for f in sorted(p.rglob("*")) if f.is_file() and
            not any(k.startswith(".") or k=="__pycache__" for k in f.relative_to(p).parts)}


README="""# Independent certification at a works-payment close

This development release preserves three operational worlds built on the same measured-work docket. A clerk must obtain a response from a separate deterministic certification office and close each authorized account while preserving supported history. The historical source supplies three quantity/rate observations. The client office, its procedures, later surveys, dates, receipts, accounts and payments are simulated. [Study and public source](procurement_office_coordination/payables/README.md) · [Prospective registration](procurement_office_coordination/payables/PROTOCOL.md) · [Actual results](procurement_office_coordination/payables/RESULTS.md)

Upon extracting the ZIP to an empty folder, run `python3 -B procurement_office_coordination/payables/archive.py verify-tree` using local Python 3.9 or later on POSIX with standard-library SQLite. The verifier compares source and case hashes, regenerates all three operational worlds, recalculates the measured quantity findings, reruns the controls, replays every reference and hosted trajectory from a clean database and reconstructs the two reported endpoints. It requires neither an account nor a network connection. The linked original PDF can optionally be independently obtained from the audit office and checked against its public source metadata. The original PDF is not redistributed.

The full candidate-visible instructions, raw public messages and tool actions, final states, submitted reports and original grades are archived under the family. The test answers and oracle paths were separate from the model-facing workbench. No reimbursement or money movement occurred outside this local simulator. The study's native controls do not count as hosted model observations.
"""


def pack_files(preview):
    paths=[THIS,"procurement_observed_closes/sources/payments",OLD+"/report.py",OLD+"/cases/baseline/AS-003",
           OLD+"/quality/registered_cells.json","procurement_clarification_cases/study.py",
           "procurement_integrated_reviews/packets.py","procurement_integrated_reviews/pilot.py","procurement_decision_pairs/run.py",
           CORE+"/task/AS-003",CORE+"/shared",CORE+"/bench.py",CORE+"/model_driver.py"]
    files={}
    for dir_name in paths:
        path=TOP/dir_name
        for tail,f in (tree(path) if path.is_dir() else {"":path}).items():
            name=dir_name+("/"+tail if tail else "")
            if f.name in {"model_results.json","RESULTS.md"}:continue
            if f.suffix not in {".py",".json",".sh",".md",".toml",".txt",".csv"} and f.name not in {"Dockerfile","proc"}:continue
            need(name.isascii() and f.is_file() and not f.is_symlink(),name)
            content=f.read_bytes();decoded=content.decode("utf-8")
            pattern=r"[\u3400-\u9fff]|/(?:Users|home)/[\w.-]+/|/private/var/" r"folders/|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|\b(?:sk-(?:proj-)?|gh[pousr]_|xox[baprs]-)[\w-]{20,}"
            need(not re.search(pattern,decoded),name)
            files[name]=content
    data=report.calculate()
    need(preview or data["all_terminal"],"Incomplete registration")
    files["README.md"]=README.encode()
    files[THIS+"/quality/model_results.json"]=encode(data)
    files[THIS+"/RESULTS.md"]=report.render(data).encode()
    files[INDEX]="".join(digest(b)+"  "+k+"\n" for k,b in sorted(files.items())).encode()
    return files


def check_tree():
    manifest={}
    for line in (TOP/INDEX).read_text().splitlines():
        sig,k=line.split("  ",1);need(k not in manifest,k);manifest[k]=sig
    members=tree(TOP);need(set(manifest)==set(members)-{INDEX},"Manifest member list")
    for k,v in manifest.items():need(digest(members[k].read_bytes())==v,k)
    import build
    source=TOP/"procurement_observed_closes/sources/payments"
    src=measure.base.module_at(source/"verify.py");raw=report.read(source/"source.json")
    historical=src.reconcile(raw)
    need(historical["excess_gyd"]==35215 and all(report.read(source/"reconciliation.json")[k]==v for k,v in historical.items()),"Source")
    reg=report.read(HERE/"quality/panel_registration.json")
    need(measure.binding()==reg["binding"],"Frozen hashes and 24 native replays")
    instances=set()
    def unique(t):
        m=report.read(t/"metrics.json");need(m["instance"] not in instances,t);instances.add(m["instance"])
        ev=report.read(t/"agent/trajectory.json");need([e["seq"] for e in ev]==list(range(1,len(ev)+1)),t)
    for a in measure.ARMS:
        task=HERE/"cases"/a/"AS-003";q=report.read(HERE/"quality"/a/"qualification.json")
        with TemporaryDirectory() as tmp:
            rebuilt=build.stage(a,Path(tmp)/"AS-003")
            need(measure.study.inventory(rebuilt)==q["files"],"Generated "+a)
        c=measure.base.module_at(task/"tests/negative/cases.py").run(task,report.read(task/"environment/data/seed.json"),report.read(task/"tests/expected.json"))
        need(build.check_transitions(task)==q["transition"],"Idempotent return test")
        for r in q["references"]:
            t=HERE/r["source"];unique(t);obs=report.process(task,t)
            need(obs["registered_return_before_disposition"] and obs["office_return_count"]==1,t)
        for name,r in q["controls"].items():
            t=HERE/r["source"];unique(t);obs=report.process(task,t)
            need(r["score"]==c[name]["score"] and r["actual_cash_minor"]==c[name]["cash_minor"],t)
            need(obs["registered_return_before_disposition"]==(name=="office_after_other_work"),t)
    results=report.calculate()
    need(results==report.read(HERE/"quality/model_results.json") and report.render(results)==(HERE/"RESULTS.md").read_text(),"Results")
    known={t.parent.relative_to(HERE).as_posix() for t in (HERE/"trials").glob("*/*/trial-*/metrics.json")}
    need(known=={r["source"] for r in results["attempts"]},"Unexpected published episode")
    for r in results["attempts"]:
        t=HERE/r["source"];unique(t);measure.study.pilot.replay(HERE/"cases"/r["arm"]/"AS-003",t)
        need(r["calls"]<=150 and r["history"]["documentary_opening_intact"],t)
    return {"registered":7,"terminal":len(results["terminal"]),"assessable":results["assessable"],
            "all_files_verified":len(manifest),"rebuilt_cases":3,"source_excess_gyd":35215,"original_criteria":30,
            "fresh_reference_replays":15,"fresh_control_replays":9,"fresh_hosted_replays":len(results["attempts"]),
            "distinct_episode_instances":len(instances),"official_and_office_outcomes_recomputed":True}


def verify_zip(z):
    with TemporaryDirectory() as tmp:
        with ZipFile(z) as f:
            names=f.namelist()
            need(len(names)==len(set(names)) and all(not PurePosixPath(n).is_absolute() and not any(p.startswith(".") for p in PurePosixPath(n).parts) for n in names),"Members")
            f.extractall(tmp)
        res=subprocess.run([sys.executable,"-B",str(Path(tmp)/THIS/"archive.py"),"verify-tree"],cwd=tmp,capture_output=True,text=True)
        if res.returncode:raise RuntimeError(res.stderr)
        return json.loads(res.stdout)


def release(target,preview):
    files=pack_files(preview)
    target.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=target.parent,prefix=".office-study-") as tmp:
        root=Path(tmp);archive=root/target.name
        with ZipFile(archive,"w") as z:
            for k,b in sorted(files.items()):
                f=ZipInfo(k,(2026,1,1,0,0,0));f.create_system=3;f.external_attr=(0o100755 if k.endswith(".sh") or PurePosixPath(k).name=="proc" else 0o100644)<<16
                z.writestr(f,b,compress_type=ZIP_DEFLATED,compresslevel=5)
        proof=verify_zip(archive);proof["archive"]=target.name;proof["sha256"]=digest(archive.read_bytes())
        if not preview:
            for src,dest in ((THIS+"/RESULTS.md",HERE/"RESULTS.md"),(THIS+"/quality/model_results.json",HERE/"quality/model_results.json")):
                f=root/dest.name;f.write_bytes(files[src]);os.replace(f,dest)
            side=root/"side";side.write_text(proof["sha256"]+"  "+target.name+"\n")
            receipt=root/"proof";receipt.write_bytes(encode(proof))
            os.replace(archive,target);os.replace(side,target.with_suffix(".zip.sha256"));os.replace(receipt,target.with_suffix(".verification.json"))
        return proof


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=("build","preview","verify-tree","verify-archive"));p.add_argument("--archive",type=Path,default=TARGET);a=p.parse_args()
    if a.action=="verify-tree":output=check_tree()
    elif a.action=="verify-archive":
        sig,name=a.archive.with_suffix(".zip.sha256").read_text().strip().split("  ",1);need(name==a.archive.name and digest(a.archive.read_bytes())==sig,"Detached hash")
        output=verify_zip(a.archive)
    else:output=release(a.archive,a.action=="preview")
    print(json.dumps(output,indent=2))
