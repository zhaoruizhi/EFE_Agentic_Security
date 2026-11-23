"""Export the qualified-bid study and verify all native evidence from its offline extracted archive."""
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
ROOT=HERE.parent.parent
STUDY=Path("procurement_qualified_bids")
ENGINE=Path("procurement_decision_pairs/base")
NAME="Procurement_Qualified_Bid_Comparison"
OUT=ROOT/"deliverables"/(NAME+".zip")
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
    def include(rel):
        path=ROOT/rel
        if not path.exists():
            raise FileNotFoundError(path)
        for p in ([path] if path.is_file() else sorted(path.rglob("*"))):
            k=p.relative_to(ROOT)
            if not p.is_file() or any(s.startswith(".") or s=="__pycache__" for s in k.parts):
                continue
            if p.is_symlink():
                raise ValueError(p)
            data=p.read_bytes()
            if re.search(r"[\u3400-\u9fff]",k.as_posix()) or re.search(r"[\u3400-\u9fff]",data.decode("utf8")):
                raise ValueError("Unexpected Chinese copy in English artifact: "+str(k))
            items[k.as_posix()]=data
    for n in ("SOURCES.md","README.md","PROTOCOL.md","source_data.json","hand_comparison.json","qualify.py","service.py",
              "build.py","reference.py","observe.py","cases","quality","registration"):
        include(STUDY/n)
    for n in ("ENROLLMENT.md","SCOPE_CLARIFICATION.md","enroll.py","campaign.py","analysis.py","handoff.py","registration","START_HERE.md"):
        include(STUDY/"hosted"/n)
    if complete:
        for n in ("trials","results/observations.json","EFFECTS.json","RESULTS.md"):
            include(STUDY/"hosted"/n)
    for n in ("bench.py","model_driver.py","shared/runtime.py","shared/grading.py","task/AS-001"):
        include(ENGINE/n)
    for n in ("procurement_clarification_cases/study.py","procurement_integrated_reviews/packets.py","procurement_integrated_reviews/pilot.py","procurement_decision_pairs/run.py"):
        include(Path(n))
    items["START_HERE.md"]=(HERE/"START_HERE.md").read_bytes()
    items["MANIFEST.json"]=json_bytes({k:digest(v) for k,v in sorted(items.items())})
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
    proc=subprocess.run([sys.executable,"-s","-B",str(root/STUDY/script),*args],cwd=root,env={
        "PATH":os.defpath,"PYTHONPATH":str(guard),"PYTHONNOUSERSITE":"1","REPLAY_GUARD_RECEIPT":str(proof),"LANG":"C","LC_ALL":"C",
    },text=True,capture_output=True)
    if proc.returncode:
        raise RuntimeError(" ".join((script,*args))+"\n"+proc.stderr[-4500:]+proc.stdout[-1500:])
    assert proof.read_text()=="loaded\n", "The offline subprocess guard must load in each verification command."
    return {"command":" ".join(("python3","-B",str(STUDY/script),*args)),"exit_code":proc.returncode}


def release(complete):
    with TemporaryDirectory() as tmp:
        t=Path(tmp)
        zip_path=t/(NAME+".zip")
        export(contents(complete),zip_path)
        root=t/"fresh"
        manifest=verify_zip(zip_path,root)
        guard=t/"guard"
        guard.mkdir()
        (guard/"sitecustomize.py").write_text(GUARD)
        commands=[("qualify.py",[])]
        commands.extend([("hosted/campaign.py",["audit"]),("hosted/analysis.py",["--check"])] if complete else [("hosted/campaign.py",["freeze"])])
        stages=[run_clean(root,c,guard) for c in commands]
        assert all(digest((root/k).read_bytes())==h for k,h in manifest.items())
        certs=[json.loads((root/STUDY/"quality"/a/"qualification.json").read_text()) for a in ("full","revised")]
        count_refs=lambda bucket:len(list(bucket.glob("*/trial-*/metrics.json")))
        bound=json.loads((root/STUDY/"hosted/registration/case-freeze.json").read_text())
        hasher=digest(zip_path.read_bytes())
        meta={"archive":zip_path.name,"sha256":hasher,"archive_bytes":zip_path.stat().st_size,"manifest_payload_files":len(manifest),
              "python_version":sys.version.split()[0],"checks":stages,"fresh_extract":True,"network_and_provider_subprocesses_blocked":True,
              "same_host_native_replay":True,"business_clock_leaf":bound["binding"]["initial_fact"],
              "source_and_enrollment_correction_bound_utc":bound["frozen_utc"],"case_author_references":sum(len(x["references"]) for x in certs),
              "separate_registration_references":count_refs(root/STUDY/"hosted/registration/references"),
              "predeclared_control_episodes":sum(sum(len(g) for g in c["controls"].values()) for c in certs),
              "inherited_negative_checks":sum(c["inherited_negative_suite"]["detected"] for c in certs)}
        assert meta["separate_registration_references"]==10 and meta["inherited_negative_checks"]==38
        if complete:
            results=json.loads((root/STUDY/"hosted/EFFECTS.json").read_text())
            trials=list((root/STUDY/"hosted/trials").glob("*/*/trial-*/metrics.json"))
            assert len(results["slots"])==6 and len(trials)==results["physical_attempts"]
            meta.update(hosted_slots=6,hosted_attempts=len(trials),provider_completed=sum(json.loads(p.read_text())["outcome"]=="completed" for p in trials),
                        infrastructure_interruptions=results["infrastructure_interruptions"])
            OUT.parent.mkdir(exist_ok=True)
            dest=OUT.with_suffix(".zip.pending")
            shutil.copyfile(zip_path,dest)
            dest.replace(OUT)
            OUT.with_suffix(".zip.sha256").write_text(hasher+"  "+OUT.name+"\n")
            OUT.with_suffix(".verification.json").write_bytes(json_bytes(meta))
            assert digest(OUT.read_bytes())==hasher
        else:
            meta["artifact"]="preflight in temporary directory only"
        print(json.dumps(meta,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--preflight",action="store_true")
    release(not parser.parse_args().preflight)
