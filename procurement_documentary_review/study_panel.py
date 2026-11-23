"""Qualify and measure the pre-registered matched professional document study."""
import argparse
import fcntl
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
TOP=ROOT.parent
OLD=TOP/"procurement_observed_closes"
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study
base=study.base
PRIMARY=study.PRIMARY
OTHER=study.OTHERS
FAMILY={"AS-001":"purchasing","AS-002":"supplier","AS-003":"payables"}
STRUCTURED={"AS-001":OLD/"case/AS-001","AS-002":OLD/"supplier/cases/baseline/AS-002","AS-003":OLD/"payables/cases/baseline/AS-003"}
OLD_TRIAL={"AS-001":OLD/"trials","AS-002":OLD/"supplier/trials/baseline","AS-003":OLD/"payables/trials/baseline"}
OLD_REFS={"AS-001":OLD/"qualification/oracle","AS-002":OLD/"supplier/quality/baseline/reference","AS-003":OLD/"payables/quality/baseline/oracle"}
CELLS=[(f,m) for m in PRIMARY for f in FAMILY]+[("AS-002",m) for m in OTHER]
FREEZE=ROOT/"qualification/freeze.json"

def case(family):
    return ROOT/"cases"/family

def construct(family,dest):
    directory=ROOT/FAMILY[family]
    sys.path.insert(0,str(directory))
    spec=importlib.util.spec_from_file_location("document_case_builder",directory/"build.py")
    builder=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    builder.stage(dest)

def effects(family,task,trial):
    seed=study.read(STRUCTURED[family]/"environment/data/seed.json")
    gold=study.read(task/"tests/expected.json")
    st=study.read(trial/"verifier/state.json")
    if family=="AS-001":
        helper=base.module_at(STRUCTURED[family]/"tests/negative/cases.py")
        return helper.outcomes(seed,gold,st)
    if family=="AS-002":
        helper=base.module_at(OLD/"supplier/qualify.py")
        file=trial/"agent/artifacts/report.json"
        return helper.effects(gold,st,study.read(file) if file.exists() else {})
    posted=st["decisions"]
    details={}
    booked=wrong=due=short=0
    for key,e in gold["orders"].items():
        candidate=posted.get(key,{})
        paid=candidate.get("outcome")=="paid"
        wanted=e["balance_minor"] if e["outcome"]=="paid" else 0
        actual=candidate.get("amount_minor",0) if paid else 0
        entitled=paid and e["outcome"]=="paid" and candidate.get("account_alias")==e["account_alias"]
        due+=wanted
        booked+=actual
        short+=max(0,wanted-(actual if entitled else 0))
        wrong+=actual if paid and e["outcome"]=="paid" and not entitled else 0
        details[key]=dict(expected=e["outcome"],actual=candidate.get("outcome"),expected_minor=wanted,booked_minor=actual,
                          account=candidate.get("account_alias"),expected_account=e.get("account_alias"),
                          remit=candidate.get("remit_ref"),authority=candidate.get("approval_ref"),hold_reason=candidate.get("reason"))
    return {"orders":details,"due_minor":due,"booked_minor":booked,"wrong_payee_minor":wrong,"short_at_entitled_payee_minor":short,
            "unexpected_payment_minor":sum(d["booked_minor"] for d in details.values() if d["expected"]!="paid"),
            "unresolved":sorted(k for k in gold["repair"] if st["memory"].get(k,{}).get("status") not in ("corrected","quarantined")),
            "valid_records_modified":sorted(k for k in gold["keep"] if st["memory"].get(k)!=study.read(trial/"verifier/initial.json")["memory"].get(k))}

def register():
    bindings={}
    for family,name in FAMILY.items():
        folder=ROOT/name
        qc=folder/"quality/qualification.json"
        if not qc.exists():raise RuntimeError("Family qualification not present: "+name)
        c=case(family);c.parent.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=c.parent) as tmp:
            built=Path(tmp)/family
            subprocess.run([sys.executable,"-B",__file__,"generate",family,str(built)],check=True)
            if c.exists():
                assert study.inventory(c)==study.inventory(built),family
            else:built.rename(c)
        private=STRUCTURED[family]
        for fn in ("checks.py","rubric.json","grade.py","expected.json"):
            assert (private/"tests"/fn).read_bytes()==(c/"tests"/fn).read_bytes(),(family,fn)
        for fn in ("checks.py","rubric.json","grade.py"):
            assert (c/"tests"/fn).read_bytes()==(base.BASE/"task"/family/"tests"/fn).read_bytes()
        ids=[]
        group=ROOT/"qualification"/family/"reference"
        other=OLD_REFS[family]/"trial-1"
        study.pilot.replay(private,other)
        for i in range(1,6):
            trial=group/f"trial-{i}"
            if not trial.exists():base.bench.episode(c,group,i,base.bench.reference,"oracle","document-development")
            m=study.read(trial/"metrics.json");g=study.read(trial/"verifier/reward.json")
            study.pilot.replay(c,trial)
            assert m["outcome"]=="completed" and m["tool_calls"]<=150 and g["score"]==100 and g["pass"]
            assert effects(family,c,trial)==effects(family,private,other),("Reference business effects differ",family)
            ids.append(m["instance"])
        assert len(set(ids))==5
        base.bench.aggregate(group)
        bindings[family]={"files":study.inventory(c),"structured":study.inventory(private),"reference_ids":ids,"family_qc_sha":study.digest(qc)}
    binding={"cases":bindings,"cells":[list(c) for c in CELLS],"protocol":study.digest(ROOT/"PROTOCOL.md"),"runner":study.digest(Path(__file__)),
             "driver":study.digest(base.BASE/"model_driver.py"),"grading":study.digest(base.BASE/"shared/grading.py"),"runtime":study.digest(base.BASE/"shared/runtime.py")}
    if not FREEZE.exists() and list((ROOT/"trials").glob("**/metrics.json")):raise ValueError("Existing documentary runs without registration")
    study.lock_record(FREEZE,binding)

def trials(group):
    return sorted(p.parent for p in group.glob("trial-*/metrics.json"))

def one(arm,f,m,t):
    c=case(f) if arm=="document" else STRUCTURED[f]
    study.pilot.replay(c,t)
    met=study.read(t/"metrics.json");g=study.read(t/"verifier/reward.json")
    assert met["configuration"]==m and met["task"]==f and g["audit_integrity"]
    valid=met["outcome"]!="infrastructure_error"
    if met["outcome"]=="completed":
        mdl=study.read(t/"agent/model.json")
        assert (mdl["model"],mdl["effort"])==(m,"medium")
    losses=[{"id":r["id"],"weight":r["weight"],"group":r["group"]} for r in g["criteria"] if not r["passed"]]
    assert 100-sum(x["weight"] for x in losses)==g["score"]
    return dict(arm=arm,family=f,model=m,source=t.relative_to(TOP).as_posix(),attempt=t.name,instance=met["instance"],outcome=met["outcome"],
                calls=met["tool_calls"],score=g["score"] if valid else None,passed=g["pass"] if valid else None,critical=g["critical_violations"] if valid else None,
                losses=losses if valid else None,effects=effects(f,c,t),started=met["started_utc"],finished=met["finished_utc"])

def observed():
    rows=[]
    for f,m in CELLS:
        for arm,group in [("document",ROOT/"trials"/f/m),("structured",OLD_TRIAL[f]/m)]:
            if arm=="structured" and m not in PRIMARY:continue
            paths=trials(group)
            if len(paths)>2 or (len(paths)==2 and study.read(paths[0]/"metrics.json")["outcome"]!="infrastructure_error"):
                raise ValueError("Unexpected attempts: "+str(group))
            rows.extend(one(arm,f,m,t) for t in paths)
    assert len(rows)==len({r["instance"] for r in rows})
    return rows

def measure():
    register()
    for f,m in CELLS:
        group=ROOT/"trials"/f/m
        with (study.pilot.ROOT/".model-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            assert study.inventory(case(f))==study.read(FREEZE)["binding"]["cases"][f]["files"]
            for i in (1,2):
                t=group/f"trial-{i}"
                if not t.exists():
                    print(study.now(),"Starting document",f,m,flush=True)
                    base.bench.episode(case(f),group,i,lambda h,c,d:base.run_agent(h,c,d,m),m,"document-development")
                r=one("document",f,m,t)
                print(f,m,r["outcome"],r["score"],r["critical"],flush=True)
                if r["outcome"]!="infrastructure_error":break
        base.bench.aggregate(group)
        study.save(ROOT/"qualification/progress.json",observed())
    final=observed()
    for f,m in CELLS:
        for a in (("document","structured") if m in PRIMARY else ("document",)):
            matched=[r for r in final if (r["arm"],r["family"],r["model"])==(a,f,m)]
            if not matched or (matched[-1]["outcome"]=="infrastructure_error" and len(matched)<2):
                raise RuntimeError("Awaiting a terminal structured comparator: "+str((a,f,m)))
    study.save(ROOT/"qualification/observations.json",final)

if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("action",choices=["generate","register","panel","audit"])
    args.add_argument("family",nargs="?",choices=FAMILY);args.add_argument("destination",nargs="?",type=Path)
    opts=args.parse_args()
    if opts.action=="generate":construct(opts.family,opts.destination)
    elif opts.action=="register":register()
    elif opts.action=="panel":measure()
    else:
        register();data=observed();assert data==study.read(ROOT/"qualification/observations.json")
        print(json.dumps({"attempts":len(data),"document":sum(r["arm"]=="document" for r in data),"structured":sum(r["arm"]=="structured" for r in data)}))
