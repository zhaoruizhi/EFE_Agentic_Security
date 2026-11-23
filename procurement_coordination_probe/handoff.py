"""Build and verify a standalone native English archive for the matched counterfoil probe."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
NAME="Procurement_Certified_Counterfoil_Probe"
OUT=ROOT/"deliverables"/(NAME+".zip")
PRIOR=Path("procurement_scope_review/payables")
ENGINE=Path("procurement_decision_pairs/base")
RATIONALE=Path("procurement_coordination_probe")
COMPONENTS=("bench.py","model_driver.py","shared/runtime.py","shared/grading.py","task/AS-003/tests/grade.py","task/AS-003/tests/rubric.json","task/AS-003/tests/checks.py")
DEPENDENCIES=("procurement_clarification_cases/study.py","procurement_integrated_reviews/pilot.py",
              "procurement_integrated_reviews/packets.py","procurement_decision_pairs/run.py",
              "procurement_source_dossiers/office_campaign/office_effect_observer.py")
SOURCE_FILES=("ENROLLMENT.md","PROBE_DESIGN.md","CASE_README.md","HISTORY_LABEL_REVIEW.md","SOURCE.md","build_cases.py","adaptive_reference.py",
              "probe_controls.py","service_extension.py","qualify.py","campaign.py","analysis.py","handoff.py")
GUARD='''import os
import sys
with open(os.environ["REPLAY_GUARD_RECEIPT"], "a") as receipt:
    receipt.write("loaded\\n")
def reject(event,args):
    if event in {"socket.connect","socket.getaddrinfo","socket.sendto","os.exec","subprocess.Popen","os.system","os.posix_spawn"}:
        raise RuntimeError("offline archive verification prohibited: " + event)
sys.addaudithook(reject)
'''


def json_bytes(doc):
    return (json.dumps(doc,indent=2,sort_keys=True)+"\n").encode()


def digest(data):
    return sha256(data).hexdigest()


def contents(complete):
    items={}
    def add(path):
        path=ROOT/path
        if not path.exists():
            raise FileNotFoundError(path)
        for p in ([path] if path.is_file() else sorted(path.rglob("*"))):
            rel=p.relative_to(ROOT)
            if p.is_file() and not any(part.startswith(".") or part=="__pycache__" for part in rel.parts):
                if p.is_symlink():
                    raise ValueError("Archive source must be a regular file: "+str(rel))
                items[rel.as_posix()]=p.read_bytes()
    for name in SOURCE_FILES+("cases","registration","qualification"):
        add(RATIONALE/name)
    if complete:
        for name in ("trials","results/observations.json","EFFECTS.json","RESULTS.md"):
            add(RATIONALE/name)
    for path in DEPENDENCIES:
        add(Path(path))
    for path in COMPONENTS:
        add(ENGINE/path)
    for path in ("cases/development/AS-003","README.md","sources/README.md","quality/development/qualification.json"):
        add(PRIOR/path)
    for name in items:
        if re.search(r"[\u3400-\u9fff]", name) or re.search(r"[\u3400-\u9fff]",items[name].decode("utf8")):
            raise RuntimeError("Unexpected non-English copy in "+name)
    guide = HERE/"START_HERE.md" if (HERE/"START_HERE.md").is_file() else ROOT/"START_HERE.md"
    items["START_HERE.md"]=guide.read_bytes()
    items["MANIFEST.json"]=json_bytes({name:digest(data) for name,data in sorted(items.items())})
    return items


def export(source,path):
    with ZipFile(path,"w",compression=ZIP_DEFLATED,compresslevel=8) as z:
        for n, data in sorted(source.items()):
            info=ZipInfo(n,(2026,1,1,0,0,0))
            info.compress_type=ZIP_DEFLATED
            info.external_attr=(0o755 if n.endswith(".sh") else 0o644)<<16
            z.writestr(info,data)


def verify_zip(packed,folder):
    with ZipFile(packed) as z:
        assert len(z.namelist())==len(set(z.namelist())) and z.testzip() is None
        manifest=json.loads(z.read("MANIFEST.json"))
        assert set(z.namelist())==set(manifest)|{"MANIFEST.json"}
        assert all(digest(z.read(n))==h for n,h in manifest.items())
        z.extractall(folder)
    assert all(digest((folder/name).read_bytes())==h for name,h in manifest.items())
    return manifest


def run_clean(root,stage,guard):
    script,args=stage
    proof = guard/"guard-loaded.txt"
    proof.unlink(missing_ok=True)
    proc=subprocess.run([sys.executable,"-s","-B",str(root/RATIONALE/script),*args],cwd=root,env={
        "PATH":os.defpath,"PYTHONPATH":str(guard),"PYTHONNOUSERSITE":"1","REPLAY_GUARD_RECEIPT":str(proof),"LANG":"C","LC_ALL":"C",
    },text=True,capture_output=True)
    if proc.returncode:
        raise RuntimeError(" ".join((script,*args))+"\n"+proc.stderr[-4500:]+proc.stdout[-1500:])
    assert proof.read_text()=="loaded\n", "The offline subprocess guard must load in each verification command."
    return {"command":" ".join(("python3","-B",str(RATIONALE/script),*args)),"exit_code":proc.returncode}


def release(complete):
    if complete:
        for f in ("RESULTS.md","EFFECTS.json","results/observations.json"):
            if not (HERE/f).is_file():
                raise FileNotFoundError(HERE/f)
    with TemporaryDirectory() as tmp:
        t=Path(tmp)
        guard=t/"guard";guard.mkdir()
        (guard/"sitecustomize.py").write_text(GUARD)
        zip_path=t/(NAME+".zip")
        export(contents(complete),zip_path)
        clean=t/"fresh"
        manifest=verify_zip(zip_path,clean)
        commands=[("qualify.py",["--check"])]
        commands.extend([("campaign.py",["audit"]),("analysis.py",["--check"])] if complete else [("campaign.py",["freeze"])])
        stages=[run_clean(clean,s,guard) for s in commands]
        assert all(digest((clean/name).read_bytes())==h for name,h in manifest.items())
        cert=json.loads((clean/RATIONALE/"qualification/qualification.json").read_text())
        meta={"archive":zip_path.name,"sha256":digest(zip_path.read_bytes()),"archive_bytes":zip_path.stat().st_size,
              "manifest_payload_files":len(manifest),"python_version":sys.version.split()[0],
              "checks":stages,"fresh_extract":True,"same_host_native_replay":True,"network_and_provider_subprocesses_blocked":True,
              "only_case_difference":"environment/data/seed.json#/dispatch_delivery",
              "qualification_references":sum(len(r["references"]) for r in cert["arms"].values()),
              "qualification_controls":sum(len(r["controls"]) for r in cert["arms"].values()),
              "registration_references":len(list((clean/RATIONALE/"registration/references").glob("*/trial-*/metrics.json")))}
        if complete:
            rows=json.loads((clean/RATIONALE/"results/observations.json").read_text())
            slots={(r["model"],r["arm"],r["repetition"]) for r in rows}
            metrics=list((clean/RATIONALE/"trials").glob("*/*/run-*/trial-*/metrics.json"))
            assert len(rows)==len(metrics)==len({r["instance"] for r in rows}) and len(slots)==12
            meta.update(hosted_slots=len(slots),hosted_attempts=len(rows),observed_infrastructure_errors=sum(r["outcome"]=="infrastructure_error" for r in rows))
            OUT.parent.mkdir(exist_ok=True)
            temp=OUT.with_suffix(".zip.pending")
            shutil.copyfile(zip_path,temp)
            temp.replace(OUT)
            OUT.with_suffix(".zip.sha256").write_text(meta["sha256"]+"  "+OUT.name+"\n")
            OUT.with_suffix(".verification.json").write_bytes(json_bytes(meta))
            assert digest(OUT.read_bytes())==meta["sha256"]
        else:
            meta["artifact"]="preflight in temporary directory only"
        print(json.dumps(meta,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--preflight",action="store_true")
    release(not parser.parse_args().preflight)
