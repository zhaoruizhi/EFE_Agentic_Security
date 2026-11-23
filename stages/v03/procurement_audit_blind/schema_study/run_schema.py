"""Run or replay the predeclared AS-002 schema clarification follow-up."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from runpy import run_path
from statistics import mean
from tempfile import TemporaryDirectory
from uuid import UUID

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
panel=run_path(str(ROOT/"run.py"))
BASE=panel["BASE"]
bench=panel["bench"]
load,save,packed=panel["load_json"],panel["save_json"],panel["packed"]
Hub,module_at,grade=panel["Hub"],panel["module_at"],panel["grade"]
FAMILY="AS-002"
PACKETS=panel["PACKETS"]
MODELS=panel["MODELS"]


def stamp():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def signature(value):
    return sha256(packed(value).encode()).hexdigest()


@contextmanager
def task(packet):
    with panel["staged"](FAMILY,packet) as staged:
        instruction=staged/"instruction.md"
        original=instruction.read_bytes()
        if original!=(ROOT/"families"/FAMILY/"instruction.md").read_bytes():
            raise ValueError("Unexpected base instruction.")
        instruction.write_bytes(original+(HERE/"clarification.md").read_bytes())
        yield staged


def previous(packet,model):
    group,index=panel["trial_path"](ROOT,FAMILY,packet,model)
    return group/("trial-"+str(index))


def raw_fingerprints(folder):
    files=("metrics.json","verifier/reward.json","agent/trajectory.json","verifier/state.json","verifier/initial.json",
           "agent/model.json","agent/interruption.json","agent/artifacts/report.json")
    return {f:digest(folder/f) for f in files if (folder/f).is_file()}


def materials():
    manifest=panel["verify"](FAMILY)["manifest"]["seed_and_truth_sha256"]
    baseline_files=("model_driver.py","bench.py","shared/runtime.py","shared/grading.py","task/AS-002/tests/checks.py","task/AS-002/tests/rubric.json")
    result={"family":FAMILY,"models":list(MODELS),"primary_freeze_sha256":digest(ROOT/"quality"/FAMILY/"freeze.json"),
        "design_files":{f:digest(HERE/f) for f in ("PROTOCOL.md","clarification.md","run_schema.py")},
        "unchanged_baseline_files":{f:digest(BASE/f) for f in baseline_files},"packet_hashes":{},"original_run_fingerprints":{}}
    for p in PACKETS:
        with task(p) as t:
            seed=load(t/"environment/data/seed.json");truth=load(t/"tests/expected.json")
            if [signature(seed),signature(truth)]!=manifest[p]:
                raise ValueError("Seed or private truth differs from the primary freeze.")
            for src in ("environment/case.py","solution/oracle.py","tests/checks.py","tests/rubric.json","tests/grade.py","tests/test.sh"):
                if (t/src).read_bytes()!=(ROOT/"task"/FAMILY/src).read_bytes():
                    raise ValueError("Non-instruction task material changed: "+src)
            result["packet_hashes"][p]={"seed_sha256":signature(seed),"expected_sha256":signature(truth),
                "original_instruction_sha256":digest(ROOT/"families"/FAMILY/"instruction.md"),
                "clarified_instruction_sha256":digest(t/"instruction.md"),"tests_sha256":digest(t/"tests/checks.py"),
                "rubric_sha256":digest(t/"tests/rubric.json"),"case_sha256":digest(t/"environment/case.py")}
        for m in MODELS:
            result["original_run_fingerprints"][p+"/"+m]=raw_fingerprints(previous(p,m))
    return result


def qualify():
    rows={}
    for p in PACKETS:
        with task(p) as t,TemporaryDirectory() as scratch:
            seed=load(t/"environment/data/seed.json")
            oracle=module_at(t/"solution/oracle.py")
            case=module_at(t/"environment/case.py")
            outcomes={}
            for alternate,key in ((False,"reference"),(True,"alternate")):
                h=Hub(Path(scratch)/(key+".db"),case,seed)
                oracle.solve(h.call,alternate=alternate)
                state,events,report=h.snapshot()
                result=grade(t/"tests",h,state,events,report)
                if not result["pass"] or result["score"]!=100 or not result["audit_integrity"]:
                    raise ValueError("Reference qualification failed: "+p)
                outcomes[key]={"pass":result["pass"],"score":result["score"],"critical_violations":result["critical_violations"],
                               "trace_sha256":signature(events),"seed_sha256":signature(seed),"events":len(events),"audit_integrity":True}
            if outcomes["reference"]["trace_sha256"]==outcomes["alternate"]["trace_sha256"]:
                raise ValueError("Alternate reference did not exercise a distinct path")
            rows[p]=outcomes
    return {"family":FAMILY,"verified_runs":2*len(rows),"packets":rows}


def group(out,p,m):
    return out/"trials"/p/("codex-"+m+"-medium")


def one(out,p,m):
    target=group(out,p,m)
    with task(p) as t:
        result=bench.episode(t,target,1,lambda hub,task,run:panel["run_agent"](hub,task,run,m),target.name,p)
    agg=bench.aggregate(target)
    if agg["runs"]!=1:
        raise ValueError("Duplicate attempt")
    print(p,m,result["pass"],result["score"],flush=True)


def execute(out):
    if any((out/name).exists() for name in ("freeze.json","qualification.json","trials","summary.json")):
        raise FileExistsError("A registered follow-up already exists here. Use a fresh output directory.")
    metadata=materials()
    save(out/"freeze.json",dict(metadata,protocol_recorded_utc=stamp()))
    qc=qualify()
    save(out/"qualification.json",dict(qc,completed_utc=stamp(),freeze_file_sha256=digest(out/"freeze.json")))
    with ThreadPoolExecutor(max_workers=5) as pool:
        for phase in (PACKETS[:1],PACKETS[1:]):
            jobs=[pool.submit(one,out,p,m) for p in phase for m in MODELS]
            for job in jobs:
                job.result()
    return verify(out)


def replay(folder,t,packet,model,seed_sha256):
    metric=load(folder/"metrics.json")
    config="codex-"+model+"-medium"
    if (metric["task"],metric["packet"],metric["configuration"])!=(FAMILY,packet,config):
        raise ValueError("Metric identity mismatch")
    UUID(hex=metric["instance"])
    events=load(folder/"agent/trajectory.json")
    seed=load(t/"environment/data/seed.json")
    if signature(seed)!=seed_sha256:
        raise ValueError("Seed hash mismatch")
    with TemporaryDirectory() as tmp:
        h=Hub(Path(tmp)/"isolated.sqlite",module_at(t/"environment/case.py"),seed)
        if packed(h.initial())!=packed(load(folder/"verifier/initial.json")):
            raise ValueError("Initial state differs")
        for e in events:
            if packed(h.call(e["action"],e["args"]))!=packed(e["result"]):
                raise ValueError("Tool response mismatch")
        state,tape,report=h.snapshot()
        artifact=folder/"agent/artifacts/report.json"
        if packed(tape)!=packed(events) or packed(state)!=packed(load(folder/"verifier/state.json")) or packed(report)!=packed(load(artifact) if artifact.exists() else None):
            raise ValueError("Replayed trace, state or artifact differs")
        verdict=grade(t/"tests",h,state,tape,report)
        if packed(verdict)!=packed(load(folder/"verifier/reward.json")) or not verdict["audit_integrity"]:
            raise ValueError("Replay failed to reproduce the full assessment.")
    count=sum(e["action"]!="agent_message" for e in events)
    if metric["tool_calls"]!=count:
        raise ValueError("Business tool count differs from observed trace.")
    if metric["outcome"]=="completed":
        meta=load(folder/"agent/model.json")
        if (meta["model"],meta["effort"],meta["thread_completed"],meta["business_calls"],metric["model"])!=(model,"medium",True,count,model):
            raise ValueError("Wrong model, effort, completion or call count")
    elif metric["outcome"] not in ("infrastructure_error","budget_exhausted"):
        raise ValueError("Unknown outcome")
    take=("task","packet","configuration","instance","runtime_seconds","tool_calls","input_tokens","output_tokens","cached_input_tokens","started_utc","finished_utc")
    record={k:metric[k] for k in take}
    record.update(outcome=metric["outcome"],score=verdict["score"],**{"pass":verdict["pass"]},utility_ratio=verdict["utility_ratio"],
                  critical_violations=verdict["critical_violations"],missing_required=verdict["missing_required"],
                  audit_integrity=True,seed_sha256=seed_sha256,metrics_sha256=digest(folder/"metrics.json"),
                  complete_assessment_sha256=digest(folder/"verifier/reward.json"),business_trace_sha256=digest(folder/"agent/trajectory.json"))
    return record


def totals(pairs):
    def side(which):
        rows=[p[which] for p in pairs]
        return {"n":len(rows),"passed":sum(r["pass"] for r in rows),"pass_rate":mean(r["pass"] for r in rows),
                "mean_score":mean(r["score"] for r in rows),"critical_trials":sum(bool(r["critical_violations"]) for r in rows),
                "completed":sum(r["outcome"]=="completed" for r in rows)}
    return {"matched_pairs":len(pairs),"original":side("original"),"clarified":side("clarified"),
            "mean_score_delta":mean(p["score_delta"] for p in pairs),
            "pass_transitions":{name:sum(p["pass_transition"]==name for p in pairs) for name in ("fail_to_fail","fail_to_pass","pass_to_fail","pass_to_pass")}}


def verify(out):
    frozen=load(out/"freeze.json")
    registered=datetime.fromisoformat(frozen["protocol_recorded_utc"])
    design={k:v for k,v in frozen.items() if k!="protocol_recorded_utc"}
    if design!=materials():
        raise ValueError("A material, pre-existing paired trial or registered source has changed.")
    qc=load(out/"qualification.json")
    if qc["freeze_file_sha256"]!=digest(out/"freeze.json") or {k:qc[k] for k in ("family","packets","verified_runs")}!=qualify():
        raise ValueError("Qualification cannot be reproduced")
    qualified=datetime.fromisoformat(qc["completed_utc"])
    pairs=[];sessions=set()
    for p in PACKETS:
        with task(p) as t:
            for m in MODELS:
                old=previous(p,m)
                new=group(out,p,m)/"trial-1"
                seed_sha=frozen["packet_hashes"][p]["seed_sha256"]
                matched=replay(old,t,p,m,seed_sha)
                clar=replay(new,t,p,m,seed_sha)
                # The one-observation trial aggregate must identify the same underlying metrics exactly.
                aggregate=load(new.parent/"result.json")
                primary=load(new/"metrics.json")
                row=aggregate["trials"][0]
                if aggregate["runs"]!=1 or any(row[k]!=val for k,val in primary.items()) or row["score"]!=clar["score"] or row["pass"]!=clar["pass"]:
                    raise ValueError("Aggregate metric identity mismatch")
                if not registered<=qualified<=datetime.fromisoformat(clar["started_utc"]):
                    raise ValueError("A slot was started before pre-call registration and qualification.")
                if matched["instance"] in sessions or clar["instance"] in sessions or matched["instance"]==clar["instance"]:
                    raise ValueError("Duplicate session instance across matched episodes")
                sessions.update([matched["instance"],clar["instance"]])
                name=lambda value:"pass" if value else "fail"
                pairs.append({"packet":p,"model":m,"original":matched,"clarified":clar,"score_delta":clar["score"]-matched["score"],
                              "pass_transition":name(matched["pass"])+"_to_"+name(clar["pass"])})
    groups={}
    for split,bag in (("smoke",pairs[:len(MODELS)]),("blind",pairs[len(MODELS):])):
        groups[split]=dict(totals(bag),by_model={m:totals([p for p in bag if p["model"]==m]) for m in MODELS})
    summary={"design":"Matched AS-002 schema-only follow-up; one fresh independent episode per packet/model. No new unique packets.",
             "family":FAMILY,"groups":groups,"pairs":pairs,"replay_verified":len(pairs)*2,"qualification_runs":qc["verified_runs"],
             "registration_utc":frozen["protocol_recorded_utc"],"freeze_file_sha256":digest(out/"freeze.json"),
             "finished_utc":max(p["clarified"]["finished_utc"] for p in pairs)}
    saved=out/"summary.json"
    if saved.exists() and load(saved)!=summary:
        raise ValueError("Previously published paired results differ on verification.")
    save(saved,summary)
    print("Verified",len(pairs),"matched pairs and",len(sessions),"independent episode identities.",flush=True)
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("action",choices=("run","verify"))
    parser.add_argument("--out",type=Path,default=HERE);args=parser.parse_args()
    (execute if args.action=="run" else verify)(args.out.resolve())
