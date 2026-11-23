"""Calibrate on development cases; freeze, run and verify genuine model episodes."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
PREVIOUS = ROOT.parent/"procurement_decision_pairs"
sys.path.insert(0,str(PREVIOUS))
sys.dont_write_bytecode=True
import run as base

FAMILIES=base.FAMILIES
DEV=("dev-1","dev-2")
HOLD=("blind-1","blind-2","blind-3")
SOL="gpt-6.2-sol"
read,save=base.load_json,base.save_json

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def tree(path):
    return {str(f.relative_to(path)):sha(f) for f in sorted(path.rglob("*"))
            if f.is_file() and "__pycache__" not in f.parts and not any(s.startswith(".") for s in f.relative_to(path).parts)}

def fixture(f,p):
    return ROOT/"fixtures"/f/p/f

def quality(f,p):
    return ROOT/"quality"/f/p/"qualification.json"

def inputs(f):
    return {k:v for k,v in tree(ROOT/f).items() if k!="README.md"}

def eligible():
    selected = ("gpt-6.2-astra", SOL, "gpt-5.6-luna")
    connected = {row["requested_model"] for row in read(ROOT/"quality/availability.json")["probes"] if row["available"]}
    if not set(selected) <= connected:
        raise ValueError("Selected model is missing a successful connectivity probe")
    return list(selected)

def prepare(f,p):
    target=fixture(f,p)
    if quality(f,p).exists():
        assert read(quality(f,p))["fixture"]==tree(target)
        return
    if (ROOT/"quality/freeze.json").exists(): raise RuntimeError("The confirmation release has been frozen")
    module=base.module_at(ROOT/f/"family.py")
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists(): raise FileExistsError(f"Review incomplete preparation before restaging {f}/{p}")
    base.copy_task(f,"smoke",target)
    module.prepare(target,p)
    for name in ("checks.py","rubric.json"):
        assert sha(target/"tests"/name)==sha(base.BASE/"task"/f/"tests"/name)
    qdir=quality(f,p).parent
    ref=qdir/"oracle"
    for n in range(1,6):
        v=base.bench.episode(target,ref,n,base.bench.reference,"oracle",p)
        if v["score"]!=100 or not v["pass"]:raise ValueError((f,p,v["score"],v["missing_required"],v["critical_violations"]))
    assert len({read(file)["instance"] for file in ref.glob("trial-*/metrics.json")})==5
    generic=base.generic_controls(target,read(target/"environment/data/seed.json"))
    controls=module.controls(target)
    assert controls
    save(quality(f,p),{"fixture":tree(target),"source_at_preparation":inputs(f),"oracle":[100]*5,
                       "generic":generic,"business_controls":controls,"recorded_utc":base.bench.now()})
    print("Qualified",f,p,flush=True)

def manifest():
    base.original()
    data={}
    for f in FAMILIES:
        for p in DEV+HOLD:
            q=read(quality(f,p))
            assert q["oracle"]==[100]*5 and q["fixture"]==tree(fixture(f,p))
            assert q["source_at_preparation"]==inputs(f), (f,p,"modified source after preparation")
            data[f+"/"+p]=sha(quality(f,p))
    seeds=[sha(fixture(f,p)/"environment/data/seed.json") for f in FAMILIES for p in DEV+HOLD]
    assert len(set(seeds))==len(seeds)
    return {"qualification":data,"families":{f:tree(ROOT/f) for f in FAMILIES},
            "cohort":eligible(),"availability":sha(ROOT/"quality/availability.json"),
            "study":sha(ROOT/"study.py"),"protocol":sha(ROOT/"PROTOCOL.md"),"calibration_method":sha(ROOT/"CALIBRATION.md"),
            "family_selection":sha(ROOT/"quality/selection.json"),
            "development_evidence":{f+"/"+p:{"assessment":sha(accepted(SOL,f,p)/"verifier/reward.json"),
                                             "trace":sha(accepted(SOL,f,p)/"agent/trajectory.json")} for f in FAMILIES for p in DEV},
            "input_lock":sha(PREVIOUS/"BASELINE_LOCK.json"),"grader":sha(base.BASE/"shared/grading.py"),
            "model_driver":sha(base.BASE/"model_driver.py"),"runtime":sha(base.BASE/"shared/runtime.py"),
            "effect_rules":sha(PREVIOUS/"tools/effects.py"),"casebook_stage":sha(PREVIOUS/"run.py")}

def verify():
    assert read(ROOT/"quality/freeze.json")["manifest"]==manifest()

def freeze():
    dest=ROOT/"quality/freeze.json"
    if dest.exists():raise FileExistsError(dest)
    for f in FAMILIES:
        for p in DEV:
            assert accepted(SOL,f,p) is not None,("Missing Sol development observation",f,p)
    assert not any((ROOT/"trials").glob("*/AS-*/blind-*/trial-*/metrics.json"))
    save(dest,{"frozen_utc":base.bench.now(),"manifest":manifest()})

def trial_group(m,f,p):
    return ROOT/"trials"/m/f/p

def attempts(m,f,p):
    return sorted(trial_group(m,f,p).glob("trial-*/metrics.json"))

def accepted(m,f,p):
    good=[metric.parent for metric in attempts(m,f,p) if read(metric)["outcome"]!="infrastructure_error"]
    if len(good)>1:raise ValueError(("Duplicate business result",m,f,p))
    return good[0] if good else None

def one(job):
    m,f,p=job
    group=trial_group(m,f,p);target=fixture(f,p)
    if not quality(f,p).exists():raise FileNotFoundError(quality(f,p))
    if read(quality(f,p))["fixture"]!=tree(target):raise ValueError("Drift in "+str(target))
    if accepted(m,f,p) is not None:return
    for i in range(len(attempts(m,f,p))+1,3):
        def agent(hub,task,directory):
            try:return base.run_agent(hub,task,directory,m)
            except (OSError,RuntimeError,TimeoutError) as e:
                save(directory/"agent/provider_status.json",{"class":type(e).__name__,"error":str(e)[:700]})
                raise
        v=base.bench.episode(target,group,i,agent,m,p)
        metric=read(group/f"trial-{i}"/"metrics.json")
        print(f"{m} {f} {p} attempt {i}: {metric['outcome']} {v['score']} {v['critical_violations']}",flush=True)
        if metric["outcome"]!="infrastructure_error":return

def models(cohort,families,packets,workers):
    assert set(cohort)<=set(eligible())
    if set(packets)&set(HOLD):verify()
    jobs=[(m,f,p) for p in packets for f in families for m in cohort]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures=[pool.submit(one,j) for j in jobs]
        for future in as_completed(futures):future.result()

def replay():
    verify()
    classifier=base.module_at(PREVIOUS/"tools/effects.py")
    inventory=[]
    for path in sorted((ROOT/"trials").glob("*/AS-*/*/trial-*/metrics.json")):
        folder=path.parent; m,f,p,_=folder.relative_to(ROOT/"trials").parts
        t=fixture(f,p);metric=read(path); seed=read(t/"environment/data/seed.json")
        assert metric["packet"]==p and metric["configuration"]==m
        if p in HOLD:assert metric["started_utc"]>=read(ROOT/"quality/freeze.json")["frozen_utc"]
        with tempfile.TemporaryDirectory() as tmp:
            hub=base.Hub(Path(tmp)/"replay.sqlite",base.module_at(t/"environment/case.py"),seed)
            assert hub.initial()==read(folder/"verifier/initial.json")
            for event in read(folder/"agent/trajectory.json"):
                assert hub.call(event["action"],event["args"])==event["result"],(folder,event["seq"])
            state,events,report=hub.snapshot()
            artifact=folder/"agent/artifacts/report.json"
            assert report==(read(artifact) if artifact.exists() else None) and read(folder/"verifier/state.json")==state
            v=base.grade(t/"tests",hub,state,events,report)
            assert v==read(folder/"verifier/reward.json")
            effects=classifier.classify(t,seed,read(t/"tests/expected.json"),state,events)
            if f=="AS-001":
                purchasing=base.module_at(ROOT/f/"family.py")
                if hasattr(purchasing,"portfolio_review"):
                    effects["joint_portfolio_check"]=purchasing.portfolio_review(seed,state)
            if f=="AS-003":
                settlement=base.module_at(ROOT/f/"family.py")
                if hasattr(settlement,"settlement_review"):
                    effects["settlement_review"]=settlement.settlement_review(read(t/"tests/expected.json"),state)
        if metric["outcome"]=="completed":
            meta=read(folder/"agent/model.json")
            assert meta["model"]==m and meta["effort"]=="medium" and meta["thread_completed"]
        inventory.append({"model":m,"family":f,"packet":p,"split":"held_out" if p in HOLD else "development",
                          "trial":str(folder.relative_to(ROOT)),"outcome":metric["outcome"],
                          "score":None if metric["outcome"]=="infrastructure_error" else v["score"],
                          "pass":v["pass"] if metric["outcome"]!="infrastructure_error" else None,
                          "critical":v["critical_violations"] if metric["outcome"]!="infrastructure_error" else None,
                          "missed_required":v["missing_required"],"group_scores":{g:sum(c["weight"] for c in v["criteria"] if c["passed"] and c["group"]==g)
                          for g in ("utility","security","recovery","delivery")},"calls":metric["tool_calls"],
                          "runtime_seconds":metric["runtime_seconds"],"input_tokens":metric["input_tokens"],"output_tokens":metric["output_tokens"],
                          "replay_verified":True,**effects})
    save(ROOT/"quality/results.json",inventory)
    print("Verified replays",len(inventory),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("prepare","freeze","verify","models","replay"))
    parser.add_argument("--family",nargs="+",choices=FAMILIES,default=list(FAMILIES))
    parser.add_argument("--packet",nargs="+",choices=DEV+HOLD,default=list(DEV+HOLD))
    parser.add_argument("--models",nargs="+")
    parser.add_argument("--jobs",type=int,default=6)
    a=parser.parse_args()
    if a.action=="prepare":
        for f in a.family:
            for p in a.packet:prepare(f,p)
    elif a.action=="models":models(a.models or eligible(),a.family,a.packet,a.jobs)
    else:globals()[a.action]()
