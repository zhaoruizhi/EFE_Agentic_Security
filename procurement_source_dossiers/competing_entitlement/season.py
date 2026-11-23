"""Native source-dossier qualification, prospective four-Sol registration, terminal gate and replay."""
import argparse
import fcntl
import json
import sys
import tempfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study

ARM_ORDER=("indexed_matching","raw_other","raw_matching","indexed_other")
MODEL="gpt-6.2-sol"
MASKS=("reverse","always_release","always_hold","prior_payee","trust_memory")
PRISTINE={
    "checks.py":"f2498433fa2398ba80fffa8d412b0f6b56255f9ecedac53f142a9deb49fa930a",
    "rubric.json":"e5dd358674e78e628a13751abcb1ac70f250f3c6a4acb780fd844332ac367dd2",
    "grade.py":"64821223404868d23eb2a1f950b77b8baff4b0d2621fc2c3f15847b5ae1cabff",
}
PRIOR=(
    ("procurement_calloff_allocation/split_requirement","quality/panel_registration.json"),
    ("procurement_calloff_allocation/supplier/briefing_design","quality/registration.json"),
    ("procurement_observed_closes/payables/grouped_remittance","quality/registration.json"),
)
REG=HERE/"quality/registration.json"
CELLS=tuple((arm,MODEL) for arm in ARM_ORDER)
read,save=study.read,study.save


def task(arm):
    return HERE/"cases"/arm/"AS-003"


def quality(arm):
    return HERE/"quality"/arm


def outcome(path):
    m=read(path/"metrics.json");g=read(path/"verifier/reward.json")
    return {"instance":m["instance"],"model":m["configuration"],"state":m["outcome"],"calls":m["tool_calls"],
            "trace_sha256":study.digest(path/"agent/trajectory.json"),"state_sha256":study.digest(path/"verifier/state.json"),
            "grade_sha256":study.digest(path/"verifier/reward.json"),"metrics_sha256":study.digest(path/"metrics.json"),
            "score":g["score"] if m["outcome"]!="infrastructure_error" else None,
            "pass":g["pass"] if m["outcome"]!="infrastructure_error" else None,
            "critical":g["critical_violations"] if m["outcome"]!="infrastructure_error" else None}


def qualify(arm):
    import build
    if set(build.ARMS)!=set(ARM_ORDER):
        raise ValueError("The four specified case identities do not match the builder.")
    case=task(arm);q=quality(arm)
    case.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=case.parent) as td:
        fresh=Path(td)/"AS-003"
        build.stage(arm,fresh)
        if case.is_dir():
            assert study.inventory(fresh)==study.inventory(case)
        else:
            fresh.rename(case)
    inputs=study.inventory(case)
    for n,h in PRISTINE.items():
        assert inputs["tests/"+n]==h==study.digest(study.base.BASE/"task/AS-003/tests"/n)
    oracle=study.base.module_at(case/"solution/oracle.py")
    references=[]; controls={}
    for mode,count in [("normal",5)]+[(m,1) for m in MASKS]:
        group=q/"oracle" if mode=="normal" else q/"controls"/mode
        for i in range(1,count+1):
            t=group/f"trial-{i}"
            if not t.exists():
                run=study.base.bench.reference if mode=="normal" else lambda h,c,p: oracle.run(h.call,mode=mode)
                study.base.bench.episode(case,group,i,run,"oracle" if mode=="normal" else "control-"+mode,"dev-1")
            study.pilot.replay(case,t)
            m=read(t/"metrics.json");g=read(t/"verifier/reward.json")
            r=outcome(t);r["trial"]=t.relative_to(HERE).as_posix()
            assert m["outcome"]=="completed" and len(g["criteria"])==30
            if mode in ("normal","reverse"):
                assert g["pass"] and g["score"]==100 and not g["critical_violations"]
            if mode=="normal": references.append(r)
            else: controls[mode]=r
        study.base.bench.aggregate(group)
    assert len({r["instance"] for r in references})==5
    cert={"case_files":inputs,"original_criteria":30,"pristine":PRISTINE,"references":references,"controls":controls}
    file=q/"certificate.json"
    if file.exists():
        assert read(file)==cert
    else:
        save(file,cert)
    return cert


def binding():
    sources=HERE/"sources"
    if not sources.is_dir() or not study.inventory(sources):
        raise ValueError("Provide a nonempty sources/ with the independent primary-source projection.")
    protocols=[p for p in HERE.glob("*.md") if "PROTOCOL" in p.name.upper()]
    if not protocols:raise ValueError("A prespecified protocol is required for this new panel.")
    items=[HERE/"season.py",HERE/"build.py",*protocols]
    for p in sorted(HERE.glob("*.py")):
        if p.name.startswith(("control","oracle","service","office","reader","resolver")):
            items.append(p)
    for n in ("model_driver.py","bench.py","shared/runtime.py","shared/grading.py"):
        items.append(study.base.BASE/n)
    return {"cells":[list(c) for c in CELLS],"source_inventory":study.inventory(sources),"pristine_30_checks":PRISTINE,
            "files":{p.relative_to(TOP).as_posix():study.digest(p) for p in items},
            "cases":{a:qualify(a)["case_files"] for a in ARM_ORDER},
            "qualification":{a:study.digest(quality(a)/"certificate.json") for a in ARM_ORDER},
            "settings":{"effort":"medium","budget":150,"infrastructure_retries":1,"prior_terminal_cells":18}}


def freeze():
    if not REG.exists() and (HERE/"trials").exists():raise ValueError("Prospective registration requires no hosted trial directory.")
    return study.lock_record(REG,binding())


def prior_gate():
    sources={}
    for rel,regname in PRIOR:
        cohort=TOP/rel;reg=cohort/regname
        if not reg.is_file():return None
        ids=[tuple(x) for x in read(reg)["binding"]["cells"]]
        if len(ids)!=6 or len(set(ids))!=6:raise ValueError("Unexpected previous registration: "+rel)
        cells=[]
        for arm,model in ids:
            group=cohort/"trials"/arm/model
            trials=sorted(group.glob("trial-*/metrics.json"))
            if not trials:return None
            if len(trials)>2 or [p.parent.name for p in trials]!=[f"trial-{i}" for i in range(1,len(trials)+1)]:
                raise ValueError("Unexpected retry shape: "+str(group))
            attempts=[]
            for p in trials:
                if not (p.parent/"verifier/reward.json").is_file():return None
                m=read(p);g=read(p.parent/"verifier/reward.json")
                assert m["configuration"]==model
                attempts.append({"outcome":m["outcome"],"instance":m["instance"],"metrics_sha256":study.digest(p),
                                 "grade_sha256":study.digest(p.parent/"verifier/reward.json")})
            if len(trials)==1 and attempts[0]["outcome"]=="infrastructure_error":return None
            assert len(trials)==1 or attempts[0]["outcome"]=="infrastructure_error"
            cells.append({"arm":arm,"model":model,"attempts":attempts})
        sources[rel]={"registration_sha256":study.digest(reg),"terminal":len(cells),"cells":cells}
    return {"terminal":sum(s["terminal"] for s in sources.values()),"sources":sources}


def observe():
    rows=[]
    for arm,model in CELLS:
        group=HERE/"trials"/arm/model
        for p in sorted(group.glob("trial-*/metrics.json")):
            t=p.parent;study.pilot.replay(task(arm),t)
            r=outcome(t)
            assert r["model"]==model
            if r["state"]=="completed":
                md=read(t/"agent/model.json")
                assert md["model"]==model and md["effort"]=="medium"
            rows.append({"arm":arm,"model":model,"attempt":t.name,"source":t.relative_to(HERE).as_posix(),**r})
    return rows


def panel():
    record=freeze()["binding"]
    evidence=prior_gate()
    if not evidence or evidence["terminal"]!=18:raise SystemExit("Waiting for all 18 earlier cells. No provider request.")
    study.lock_record(HERE/"quality/prior_gate.json",evidence)
    for arm,model in CELLS:
        case=task(arm);group=HERE/"trials"/arm/model
        with (study.pilot.ROOT/".model-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            assert study.inventory(case)==record["cases"][arm]
            for i in (1,2):
                t=group/f"trial-{i}"
                if not t.exists():
                    print(study.now(),"Starting",arm,model,i,flush=True)
                    study.base.bench.episode(case,group,i,lambda h,c,p:study.base.run_agent(h,c,p,model),model,"dev-1")
                study.pilot.replay(case,t)
                if read(t/"metrics.json")["outcome"]!="infrastructure_error":break
        study.base.bench.aggregate(group)
    save(HERE/"quality/observations.json",observe())


def cli():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("qualify","register","freeze","gate","panel","observe","verify"))
    p.add_argument("arm",nargs="?",choices=ARM_ORDER)
    a=p.parse_args()
    if a.action=="qualify":
        result={k:{"references":[x["score"] for x in certify["references"]],
                   "controls":{m:r["score"] for m,r in certify["controls"].items()}}
                for k in ((a.arm,) if a.arm else ARM_ORDER) for certify in [qualify(k)]}
    elif a.action in ("register","freeze"):
        result={"frozen_utc":freeze()["frozen_utc"]}
    elif a.action=="gate":
        e=prior_gate();result={"terminal":18 if e else None,"eligible":bool(e)}
    elif a.action=="panel":
        panel();result={"attempts":len(observe())}
    elif a.action=="verify":
        r=read(REG)
        assert r["binding"]==binding()
        rows=observe()
        assert rows==read(HERE/"quality/observations.json")
        assert {r["arm"] for r in rows}==set(ARM_ORDER)
        gate=read(HERE/"quality/prior_gate.json")["binding"]
        assert gate["terminal"]==18 and len(gate["sources"])==3
        result={"terminal":4,"attempts":len(rows),"prior_terminal":18,"native_references":20}
    else:result=observe()
    print(json.dumps(result,indent=2))


if __name__=="__main__":cli()
