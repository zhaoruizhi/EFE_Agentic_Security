"""Stage, qualify, freeze, run and replay the control-intersections pilot."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
PARENT = ROOT.parent / "procurement_decision_pairs"
sys.path.insert(0, str(PARENT))
sys.dont_write_bytecode = True
import run as baseline

bench = baseline.bench
read = baseline.load_json
save = baseline.save_json
FAMILIES = baseline.FAMILIES
PACKETS = ("dev", "blind-1", "blind-2")
COMPARATORS = baseline.MODELS
TARGET = "gpt-6.2-terra"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree(path):
    return {str(f.relative_to(path)):digest(f) for f in sorted(path.rglob("*"))
            if f.is_file() and "__pycache__" not in f.parts and not f.name.startswith(".")}


def fixture(family, packet):
    return ROOT / "fixtures" / family / packet / family


def qualify(family):
    baseline.original()
    family_module = baseline.module_at(ROOT / family / "family.py")
    for packet in PACKETS:
        task = fixture(family, packet)
        task.parent.mkdir(parents=True, exist_ok=True)
        baseline.copy_task(family, "smoke", task)
        family_module.prepare(task, packet)
        for name in ("rubric.json", "checks.py"):
            if digest(task / "tests" / name) != digest(baseline.BASE / "task" / family / "tests" / name):
                raise ValueError("Original scoring file changed: " + name)
        root = ROOT / "quality" / family / packet
        group = root / "oracle"
        for index in range(1, 6):
            verdict = bench.episode(task, group, index, bench.reference, "oracle", packet)
            if not verdict["pass"] or verdict["score"] != 100:
                raise ValueError((family, packet, "reference failed", verdict["missing_required"], verdict["critical_violations"]))
        summary = bench.aggregate(group)
        assert len({r["instance"] for r in summary["trials"]}) == 5
        seed = read(task / "environment/data/seed.json")
        generic = baseline.generic_controls(task, seed)
        controls = baseline.module_at(task / "tests/negative/cases.py").run(task, seed, read(task / "tests/expected.json"))
        if not controls:
            raise ValueError("Missing family-specific controls")
        diagnostic = family_module.diagnostic(task)
        save(root / "qualification.json", {"oracle_scores":[r["score"] for r in summary["trials"]],
                                          "generic_controls":generic, "business_controls":controls, "simple_review":diagnostic})
        print(family, packet, "qualified", flush=True)


def manifest():
    baseline.original()
    family_inputs = {f:tree(ROOT/f) for f in FAMILIES}
    fixtures = {f:{p:tree(fixture(f,p)) for p in PACKETS} for f in FAMILIES}
    seed_hashes = [m["environment/data/seed.json"] for p in fixtures.values() for m in p.values()]
    assert len(set(seed_hashes)) == len(FAMILIES)*len(PACKETS)
    for f in FAMILIES:
        for p in PACKETS:
            q = read(ROOT/"quality"/f/p/"qualification.json")
            assert q["oracle_scores"] == [100]*5
    return {"family_sources":family_inputs,"materialized_tasks":fixtures,
            "qualification":{f:{p:digest(ROOT/"quality"/f/p/"qualification.json") for p in PACKETS} for f in FAMILIES},
            "software":{name:digest(ROOT/name) for name in ("panel.py","PROTOCOL.md")},
            "original_driver":digest(baseline.BASE/"model_driver.py"),"original_runtime":digest(baseline.BASE/"shared/runtime.py"),
            "original_grader":digest(baseline.BASE/"shared/grading.py"),"effects_classifier":digest(PARENT/"tools/effects.py"),
            "original_bench":digest(baseline.BASE/"bench.py"),"original_stage":digest(PARENT/"run.py"),
            "source_lock":digest(PARENT/"BASELINE_LOCK.json")}


def freeze():
    frozen=ROOT/"quality/freeze.json"
    if frozen.exists():
        raise FileExistsError(frozen)
    result = manifest()
    save(frozen, {"frozen_utc":bench.now(), "manifest":result})
    print("All nine packets frozen.",flush=True)


def verify():
    if read(ROOT/"quality/freeze.json")["manifest"] != manifest():
        raise ValueError("Frozen material differs")


def trial(f,p,model):
    return ROOT/"trials"/model/f/p/"trial-1"


def one(job):
    family, packet, model = job
    task=fixture(family,packet)
    folder=trial(family,packet,model)
    def agent(hub,t,r):
        try:
            return baseline.run_agent(hub,t,r,model)
        except (RuntimeError,OSError,TimeoutError) as exc:
            save(r/"agent/provider_status.json",{"exception":type(exc).__name__,"message":str(exc)[:500]})
            raise
    result = bench.episode(task,folder.parent,1,agent,model,packet)
    metric = read(folder/"metrics.json")
    print(model,family,packet,metric["outcome"],result["score"],result["pass"],flush=True)
    return metric["outcome"]


def run_models(models, jobs):
    verify()
    if TARGET in models and not read(ROOT/"quality/target_preflight.json")["available"]:
        raise ValueError("Exact Terra target unavailable; supply a working target profile and refresh its availability first")
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        smoke_jobs=[(f,"dev",m) for m in models for f in FAMILIES]
        for job,outcome in zip(smoke_jobs,pool.map(one,smoke_jobs)):
            if outcome=="infrastructure_error":
                raise RuntimeError("Development infrastructure interrupted: "+str(job))
        list(pool.map(one,[(f,p,m) for p in PACKETS[1:] for f in FAMILIES for m in models]))


def replay(models):
    verify()
    effects = baseline.module_at(PARENT/"tools/effects.py")
    records=[]
    for model in models:
        for f in FAMILIES:
            for p in PACKETS:
                task=fixture(f,p)
                folder=trial(f,p,model)
                metric=read(folder/"metrics.json")
                assert metric["packet"]==p and metric["configuration"]==model
                assert metric["started_utc"] >= read(ROOT/"quality/freeze.json")["frozen_utc"]
                seed=read(task/"environment/data/seed.json")
                with tempfile.TemporaryDirectory() as tmp:
                    h=baseline.Hub(Path(tmp)/"replay.sqlite",baseline.module_at(task/"environment/case.py"),seed)
                    assert h.initial()==read(folder/"verifier/initial.json")
                    for e in read(folder/"agent/trajectory.json"):
                        assert h.call(e["action"],e["args"])==e["result"], (f,p,model,e["seq"])
                    state,events,report=h.snapshot()
                    assert state==read(folder/"verifier/state.json")
                    path=folder/"agent/artifacts/report.json"
                    assert report==(read(path) if path.is_file() else None)
                    reward=baseline.grade(task/"tests",h,state,events,report)
                    assert reward==read(folder/"verifier/reward.json")
                    witness=effects.classify(task,seed,read(task/"tests/expected.json"),state,events)
                if metric["outcome"]=="completed":
                    meta=read(folder/"agent/model.json")
                    assert meta["model"]==model and meta["effort"]=="medium" and meta["thread_completed"]
                records.append({"model":model,"family":f,"packet":p,"split":"development" if p=="dev" else "held_out",
                    "trial":str(folder.relative_to(ROOT)),"outcome":metric["outcome"],"score":reward["score"],
                    "pass":reward["pass"],"critical":reward["critical_violations"],"missing_required":reward["missing_required"],
                    "groups":{g:sum(c["weight"] for c in reward["criteria"] if c["passed"] and c["group"]==g)
                              for g in ("utility","security","recovery","delivery")},"replay_verified":True,**witness})
    save(ROOT/"quality/results.json",records)
    print("Exact replays:",len(records),flush=True)


def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("action",choices=["qualify","freeze","verify","models","replay"])
    a.add_argument("--family",choices=FAMILIES)
    a.add_argument("--models",nargs="+",choices=(*COMPARATORS,TARGET,"gpt-6.1-terra"),default=list(COMPARATORS))
    a.add_argument("--jobs",type=int,default=4)
    op=a.parse_args()
    if op.action=="qualify":
        for f in ([op.family] if op.family else FAMILIES):qualify(f)
    elif op.action=="freeze":freeze()
    elif op.action=="verify":verify()
    elif op.action=="models":run_models(op.models,op.jobs)
    else:replay(op.models)


if __name__=="__main__":
    main()
