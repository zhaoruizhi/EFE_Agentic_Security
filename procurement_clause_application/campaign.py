"""Freeze, qualify, measure and replay a fixed procurement development and confirmation sample."""
import argparse
import fcntl
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
TOP=ROOT.parent
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study

LABELS=("dev-1","blind-1","blind-2","blind-3")
FAMILIES={"AS-001":"purchasing","AS-002":"supplier","AS-003":"payables"}
REG=ROOT/"qualification/registration.json"
PRIMARY=study.PRIMARY
OTHER=list(zip(("AS-001","AS-002","AS-003","AS-002","AS-001"),study.OTHERS))


def runsheet():
    dev=[("dev-1",f,m) for m in PRIMARY for f in FAMILIES]
    main=[(label,f,m) for label in LABELS[1:] for m in PRIMARY for f in FAMILIES]
    return dev+main+[("dev-1",f,m) for f,m in OTHER]


def case(label,family):
    return ROOT/FAMILIES[family]/"cases"/label/family


def scope(label,family):
    return ROOT/"qualification"/label/family


def qualify(label,family):
    folder=ROOT/FAMILIES[family]
    cert=folder/"quality"/label/"qualification.json"
    if not cert.is_file():raise RuntimeError("Awaiting family qualification: "+str(cert))
    c=case(label,family)
    if not c.is_dir():raise FileNotFoundError(c)
    with TemporaryDirectory() as temp:
        rebuilt=Path(temp)/family
        subprocess.run([sys.executable,"-B",__file__,"generate",label,family,str(rebuilt)],check=True)
        if study.inventory(c)!=study.inventory(rebuilt):raise ValueError("Candidate-visible or protected case reconstruction failed: "+str(c))
    for n in ("grade.py","checks.py","rubric.json"):
        assert study.digest(c/"tests"/n)==study.digest(study.base.BASE/"task"/family/"tests"/n)
    ref=scope(label,family)/"oracle";ids=[]
    for i in range(1,6):
        t=ref/f"trial-{i}"
        if not t.exists():
            study.base.bench.episode(c,ref,i,study.base.bench.reference,"oracle",label)
        study.pilot.replay(c,t)
        met=study.read(t/"metrics.json");raw=study.read(t/"verifier/reward.json")
        assert met["outcome"]=="completed" and met["tool_calls"]<=150 and raw["pass"] and raw["score"]==100
        assert len(raw["criteria"])=={"AS-001":35,"AS-002":32,"AS-003":30}[family]
        ids.append(met["instance"])
    assert len(set(ids))==5
    study.base.bench.aggregate(ref)
    return {"inventory":study.inventory(c),"family_qualification":study.digest(cert),"reference_instances":ids}


def register():
    if not REG.exists() and list((ROOT/"trials").glob("**/metrics.json")):raise ValueError("No prospective registration")
    row={"protocol":study.digest(ROOT/"PROTOCOL.md"),"runner":study.digest(Path(__file__)),
         "driver":study.digest(study.base.BASE/"model_driver.py"),"runtime":study.digest(study.base.BASE/"shared/runtime.py"),
         "grading":study.digest(study.base.BASE/"shared/grading.py"),"original_workbook":study.read(TOP/"procurement_documentary_review/WORKBOOK_REQUIREMENTS.json")["original_file_sha256"],
         "cells":[list(c) for c in runsheet()],"cases":{},"source_files":{}}
    for f,directory in FAMILIES.items():
        row["source_files"][f]=study.inventory(ROOT/directory/"sources")
        assert row["source_files"][f],directory
        for label in LABELS:
            row["cases"][label+"/"+f]=qualify(label,f)
    assert len(runsheet())==len(set(runsheet()))==41
    return study.lock_record(REG,row)


def current_record(label,family,model,t):
    m=study.read(t/"metrics.json");g=study.read(t/"verifier/reward.json")
    assert m["configuration"]==model and m["task"]==family and m["packet"]==label
    study.pilot.replay(case(label,family),t)
    if m["outcome"]=="completed":
        md=study.read(t/"agent/model.json");assert (md["model"],md["effort"])==(model,"medium")
    scored=m["outcome"]!="infrastructure_error"
    assert g["audit_integrity"] and 100-sum(c["weight"] for c in g["criteria"] if not c["passed"])==g["score"]
    return dict(label=label,family=family,model=model,attempt=t.name,instance=m["instance"],outcome=m["outcome"],assessable=scored,
                score=g["score"] if scored else None,passed=g["pass"] if scored else None,critical=g["critical_violations"] if scored else None,
                required=g["missing_required"] if scored else None,
                lost=[dict(id=c["id"],group=c["group"],weight=c["weight"]) for c in g["criteria"] if not c["passed"]] if scored else None,
                started=m["started_utc"],finished=m["finished_utc"],calls=m["tool_calls"],source=t.relative_to(ROOT).as_posix())


def check_input(record,label,family):
    c=case(label,family)
    assert study.inventory(c)==record["cases"][label+"/"+family]["inventory"]
    assert (study.digest(ROOT/"PROTOCOL.md"),study.digest(Path(__file__)),study.digest(study.base.BASE/"model_driver.py"),
            study.digest(study.base.BASE/"shared/runtime.py"),study.digest(study.base.BASE/"shared/grading.py"))==tuple(record[k] for k in ("protocol","runner","driver","runtime","grading"))
    return c


def panel():
    registered=register(); seen=[]
    for label,f,m in runsheet():
        group=ROOT/"trials"/label/f/m
        with (study.pilot.ROOT/".model-run.lock").open("a") as mutex:
            fcntl.flock(mutex,fcntl.LOCK_EX)
            c=check_input(registered["binding"],label,f)
            for i in (1,2):
                t=group/f"trial-{i}"
                if not t.exists():
                    print(study.now(),"Starting",label,f,m,i,flush=True)
                    study.base.bench.episode(c,group,i,lambda h,case,d:study.base.run_agent(h,case,d,m),m,label)
                r=current_record(label,f,m,t);seen.append(r)
                print(study.now(),label,f,m,r["outcome"],r["score"],flush=True)
                if r["assessable"]:break
        study.base.bench.aggregate(group)
        study.save(ROOT/"qualification/progress.json",seen)
    assert len({r["instance"] for r in seen})==len(seen)
    study.save(ROOT/"qualification/observations.json",seen)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("generate","qualify","register","panel","audit"))
    parser.add_argument("label",nargs="?",choices=LABELS);parser.add_argument("family",nargs="?",choices=FAMILIES);parser.add_argument("dest",nargs="?",type=Path)
    a=parser.parse_args()
    if a.action=="generate":
        sys.path.insert(0,str(ROOT/FAMILIES[a.family]));import build
        build.stage(a.label,a.dest)
    elif a.action=="qualify":
        v=qualify(a.label,a.family);print(a.family,a.label,v["reference_instances"])
    elif a.action=="register":print(register()["frozen_utc"])
    elif a.action=="panel":panel()
    else:
        reg=register();rows=[]
        for l,f,m in runsheet():
            group=ROOT/"trials"/l/f/m
            items=sorted(group.glob("trial-*/metrics.json"))
            assert len(items) in (1,2) and len(items)==(2 if study.read(items[0])["outcome"]=="infrastructure_error" else 1)
            for item in items:rows.append(current_record(l,f,m,item.parent))
        assert rows==study.read(ROOT/"qualification/observations.json")
        print("Verified",len(rows),"attempts across",len(runsheet()),"registered cells.")
