"""Build or independently verify the portable English measured-works research release."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import report
import measure
sys.path.insert(0,str(Path(__file__).resolve().parent))

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
THIS=HERE.relative_to(TOP).as_posix()
CORE="procurement_decision_pairs/base"
ARCHIVE=TOP/"deliverables/Measured_Works_Settlement_Study_EN.zip"
INDEX="MANIFEST.sha256"


def require(condition, reason):
    if not condition:
        raise ValueError(str(reason))


def encode(obj):
    return (json.dumps(obj,indent=2,ensure_ascii=False,sort_keys=True)+"\n").encode()


def digest(raw):
    return sha256(raw).hexdigest()


def members(folder):
    return {p.relative_to(folder).as_posix():p for p in sorted(folder.rglob("*"))
            if p.is_file() and not any(k.startswith(".") or k=="__pycache__" for k in p.relative_to(folder).parts)}


README="""# Measured-works settlement study

One public works audit supplies an original measured-versus-paid quantity reconciliation. A separate sandbox applies later local survey, acceptance, bank-clearance and mandate data to the account close. Three configurations share the baseline. Two additional Sol sessions test a cleared refund and a late acceptance. All five were registered before testing. [Model results](procurement_observed_closes/payables/RESULTS.md) · [Business decisions in English](procurement_observed_closes/payables/README.md) · [Per-item source and payment evidence](procurement_observed_closes/payables/quality/model_results.json)

From this extracted directory, run `python3 -B procurement_observed_closes/payables/archive.py verify-tree` using Python 3.9 or later on a POSIX system with SQLite. Verification recalculates the published numerical projection, regenerates all three cases in empty temporary folders, compares the original checks and rubric byte for byte, and recreates each recorded reference and hosted attempt in a fresh database. It verifies the actual tool answers, final state, historical opening, report, original score, registered identities, controls and final tables. Replaying these archived actions does not use model credentials or the network. The external PDF is referenced by URL, page, length and SHA-256; the PDF itself is not redistributed. [Source and rights](procurement_observed_closes/sources/payments/README.md)

In each task, `instruction.md` is the model-facing ticket. The `tests` and `solution` folders are evaluator-only in hosted assessment. All monetary values in the model interface are simulated GBP pence. Opening audit values are in GYD. Each actual hosted attempt has its own trajectory, metrics, final state and original grade. When present, `agent/model.json` contains public messages and confirmed model metadata, and `agent/artifacts/report.json` contains its final submitted business report. Native reference episodes, alternative office procedures and abbreviated hold citations are separate from hosted results.
"""


def collect(preview):
    selections=[THIS,"procurement_observed_closes/sources/payments","procurement_clarification_cases/study.py",
                "procurement_contingent_planning/assess.py","procurement_integrated_reviews/packets.py",
                "procurement_integrated_reviews/pilot.py","procurement_decision_pairs/run.py",
                CORE+"/task/AS-003",CORE+"/shared",CORE+"/bench.py",CORE+"/model_driver.py"]
    files={}
    for rel in selections:
        path=TOP/rel
        for sub,p in (members(path) if path.is_dir() else {"":path}).items():
            name=rel+("/"+sub if sub else "")
            if p.name in {"RESULTS.md","model_results.json"}:continue
            if p.suffix not in {".py",".md",".txt",".json",".sh",".toml",".csv"} and p.name not in {"Dockerfile","proc"}:continue
            require(p.is_file() and not p.is_symlink() and name.isascii(),name)
            content=p.read_bytes()
            decoded=content.decode("utf-8")
            require(not re.search(r"[\u3400-\u9fff]|/(?:Users|home)/[\w.-]+/|/private/var/" r"folders/|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|\b(?:sk-(?:proj-)?|gh[pousr]_|xox[baprs]-)[\w-]{20,}",decoded),name)
            files[name]=content
    data=report.observations()
    require(preview or data["all_terminal"],"Final archive requires all five terminal cells")
    files["README.md"]=README.encode()
    files[THIS+"/RESULTS.md"]=report.english(data).encode()
    files[THIS+"/quality/model_results.json"]=encode(data)
    files[INDEX]="".join(digest(value)+"  "+path+"\n" for path,value in sorted(files.items())).encode()
    return files,data


def check_tree():
    content=members(TOP)
    expected={}
    for line in (TOP/INDEX).read_text().splitlines():
        sha,name=line.split("  ",1)
        require(name not in expected,name)
        expected[name]=sha
    require(set(expected)==set(content)-{INDEX},"Manifest missing file or unexpected member")
    for k,v in expected.items():
        require(v==digest(content[k].read_bytes()),k)
    import build
    import qualify
    src=measure.study.read(HERE.parent/"sources/payments/reconciliation.json")
    raw=measure.study.read(HERE.parent/"sources/payments/source.json")
    require(all(src[k]==v for k,v in build.historical(raw).items()),"Published source arithmetic")
    require(src["original_pdf_sha256"]==raw["original_sha256"] and src["original_pdf_bytes"]==raw["original_bytes"],"Source identity")
    reg=measure.study.read(HERE/"quality/registered_cells.json")
    require(measure.binding()==reg["binding"],"Registration, all 15 native references and native dependencies")
    paired=measure.study.read(HERE/"quality/paired_evidence.json")["arms"]
    seen=set()
    for arm,binding in reg["binding"]["tasks"].items():
        task=HERE/"cases"/arm/"AS-003"
        with TemporaryDirectory() as tmp:
            fresh=build.stage("dev-1",Path(tmp)/"AS-003",reg["binding"]["original_case_namespace"],arm)
            require(build.inventory(fresh)==binding["files"],"Independent case generation "+arm)
        g=build.read(task/"tests/expected.json")
        s=build.read(task/"environment/data/seed.json")
        c=build.base.module_at(task/"tests/negative/cases.py").run(task,s,g)
        require(c==build.read(HERE/"quality"/arm/"qualification.json")["controls"],arm+" source, lawful and incomplete-citation controls")
        base_task=HERE/"cases/baseline/AS-003"
        if arm!="baseline":
            base_seed=build.read(base_task/"environment/data/seed.json")
            base_gold=build.read(base_task/"tests/expected.json")
            require(qualify.differences(base_seed,s)==[paired[arm]["changed_input"]],arm+" single-input contrast")
            require(set(g["orders"])==set(base_gold["orders"]) and
                    [k for k in g["orders"] if g["orders"][k]!=base_gold["orders"][k]]==[paired[arm]["changed_order"]],
                    arm+" single-order contrast")
            require(g["repair"]==base_gold["repair"] and g["keep"]==base_gold["keep"],arm+" constant history requirement")
        initial=build.read(HERE/"quality"/arm/"oracle/trial-1/verifier/initial.json")
        final=build.read(HERE/"quality"/arm/"oracle/trial-1/verifier/state.json")
        require(initial["prior_audit"]==final["prior_audit"] and final["decisions"]==paired[arm]["realised_decisions"],arm+" native ledger")
        require(len(binding["reference_instances"])==5 and not set(binding["reference_instances"]).intersection(seen),"Unique references")
        seen.update(binding["reference_instances"])
    for trace_path in list((HERE/"quality").glob("*/oracle/trial-*/agent/trajectory.json"))+list((HERE/"trials").glob("*/*/trial-*/agent/trajectory.json")):
        trace=build.read(trace_path)
        require([e["seq"] for e in trace]==list(range(1,len(trace)+1)),str(trace_path)+" event sequence")
    data=report.observations()
    require(data==report.read(HERE/"quality/model_results.json") and report.english(data)==(HERE/"RESULTS.md").read_text(),"Released results")
    files={p.parent.relative_to(HERE).as_posix() for p in (HERE/"trials").glob("*/*/trial-*/metrics.json")}
    require(files=={r["source"] for r in data["hosted_attempts"]},"Any unregistered completed attempt")
    for row in data["hosted_attempts"]:
        require(row["instance"] not in seen,"Duplicate trial identity")
        seen.add(row["instance"])
        task=HERE/"cases"/row["arm"]/"AS-003"
        trial=HERE/row["source"]
        measure.study.pilot.replay(task,trial)
        require(row["calls"]<=150 and row["history"]["documentary_opening_intact"],row["source"])
    return {"released_cells":len(data["cells_registered"]),"terminal_cells":len(data["cells_terminal"]),
            "assessable_cells":data["assessable_cells"],"independently_regenerated_tasks":3,
            "offline_replayed_native_references":15,"offline_replayed_hosted_attempts":len(data["hosted_attempts"]),
            "native_lawful_alternatives":3,"native_incomplete_evidence_controls":3,"source_excess_gyd":src["excess_gyd"],
            "original_criteria":len(build.read(HERE/"cases/baseline/AS-003/tests/rubric.json")["criteria"]),
            "manifest_verified_files":len(expected),"English_results_recomputed":True}


def clean(archive):
    with TemporaryDirectory(prefix="ap-measured-verify-") as temp:
        with ZipFile(archive) as z:
            names=z.namelist()
            require(len(names)==len(set(names)) and all(not PurePosixPath(s).is_absolute() and
                    all(not p.startswith(".") for p in PurePosixPath(s).parts) for s in names),"Archive members")
            z.extractall(temp)
        p=subprocess.run([sys.executable,"-B",str(Path(temp)/THIS/"archive.py"),"verify-tree"],cwd=temp,capture_output=True,text=True)
        if p.returncode:raise RuntimeError(p.stderr)
        return json.loads(p.stdout)


def create(archive, preview=False):
    files,data=collect(preview)
    archive.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=archive.parent,prefix=".ap-archive-") as tmp:
        root=Path(tmp);out=root/archive.name
        with ZipFile(out,"w") as z:
            for name,content in sorted(files.items()):
                f=ZipInfo(name,(2026,1,1,0,0,0));f.create_system=3
                f.external_attr=(0o100755 if name.endswith(".sh") or PurePosixPath(name).name=="proc" else 0o100644)<<16
                z.writestr(f,content,compress_type=ZIP_DEFLATED,compresslevel=5)
        verification=clean(out)
        verification["archive"]=archive.name
        verification["sha256"]=digest(out.read_bytes())
        if not preview:
            report_file=root/"RESULTS.md";report_file.write_bytes(files[THIS+"/RESULTS.md"])
            json_file=root/"model_results.json";json_file.write_bytes(files[THIS+"/quality/model_results.json"])
            receipt=root/"receipt";receipt.write_bytes(encode(verification))
            side=root/"sha";side.write_text(verification["sha256"]+"  "+archive.name+"\n")
            os.replace(report_file,HERE/"RESULTS.md");os.replace(json_file,HERE/"quality/model_results.json")
            os.replace(out,archive);os.replace(side,archive.with_suffix(".zip.sha256"));os.replace(receipt,archive.with_suffix(".verification.json"))
    return verification


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=["preview","build","verify-tree","verify-archive"]);p.add_argument("--archive",type=Path,default=ARCHIVE);a=p.parse_args()
    if a.action=="verify-tree":
        result=check_tree()
    elif a.action=="verify-archive":
        checksum,name=a.archive.with_suffix(".zip.sha256").read_text().strip().split("  ",1)
        require(a.archive.name==name and digest(a.archive.read_bytes())==checksum,"Detached SHA-256")
        result=clean(a.archive)
    else:
        result=create(a.archive,a.action=="preview")
    print(json.dumps(result,indent=2))
