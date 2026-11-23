"""Predeclare, run, verify and summarize the single exploratory Luna configuration."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from runpy import run_path
from statistics import mean
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
CHALLENGE=HERE.parent
ROOT=CHALLENGE.parent
panel=run_path(str(CHALLENGE/"run.py"))
from model_driver import Session, run_agent
from runtime import Hub, module_at, load_json, save_json, packed
from grading import grade

MODEL="gpt-5.6-luna"
CONFIG="codex-"+MODEL+"-medium"
TASKS=[(f,p) for p in panel["PACKETS"] for f in panel["FAMILIES"]]


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze(output):
    if (output/"protocol.json").exists() or (output/"trials").exists():
        raise FileExistsError("Use a fresh output directory")
    if panel["fingerprint"]()!=load_json(CHALLENGE/"quality/freeze.json")["files"]:
        raise ValueError("Panel freeze mismatch")
    for family in panel["FAMILIES"]:
        panel["verify_freeze"](family)
    with tempfile.TemporaryDirectory() as temp:
        session=Session(temp)
        try:
            session.request("initialize",{"clientInfo":{"name":"calibration","version":"1"},"capabilities":{"experimentalApi":True}})
            session.send({"method":"initialized","params":{}})
            res=session.request("model/list",{"limit":100,"includeHidden":True})
        finally:
            session.close()
    options=[r for r in res["data"] if r.get("model",r.get("id"))==MODEL or r.get("id")==MODEL]
    if len(options)!=1:
        raise ValueError("A single model list entry must confirm the explicit model")
    row=options[0]
    info={k:row[k] for k in ("id","model","displayName","supportedReasoningEfforts","defaultReasoningEffort","hidden") if k in row}
    supported=info.get("supportedReasoningEfforts",[])
    if supported and "medium" not in [r.get("reasoningEffort") if isinstance(r,dict) else r for r in supported]:
        raise ValueError("Model list does not support medium effort")
    seeds={}
    for f,p in TASKS:
        with panel["stage"](f,p) as t:
            seeds[f+"/"+p]={str(item.relative_to(t)):checksum(item) for item in
                (t/"environment/data/seed.json",t/"tests/expected.json",t/"instruction.md",t/"tests/rubric.json",t/"tests/checks.py")}
    prefix={"protocol_written_utc":datetime.now(timezone.utc).isoformat(),"model_configuration":CONFIG,"requested_model":MODEL,
            "authenticated_model_list_entry":info,"reasoning_effort":"medium","model_fallback":False,"business_call_budget":150,
            "elapsed_time_budget_seconds":900,"concurrent_sessions":3,"attempts_per_packet":1,"model_sampling_seed":None,
            "client_version":subprocess.check_output(["codex","--version"],text=True).strip(),"stress_freeze_sha256":checksum(CHALLENGE/"quality/freeze.json"),
            "source_sha256":{nm:checksum(p) for nm,p in {"run.py":Path(__file__),"PROTOCOL.md":HERE/"PROTOCOL.md","frozen_episode":ROOT/"bench.py",
                 "frozen_model_driver":ROOT/"model_driver.py","frozen_grading":ROOT/"shared/grading.py","frozen_runtime":ROOT/"shared/runtime.py"}.items()},
            "packet_hashes":seeds,"evaluation_scope":"Independent exploratory third configuration; exclude from headline primary and 12 stress trials."}
    save_json(output/"protocol.json",prefix)
    return prefix


def run_one(study,f,p,output):
    with panel["stage"](f,p) as task:
        for name,h in study["packet_hashes"][f+"/"+p].items():
            if checksum(task/name)!=h:
                raise ValueError("Staged materials changed")
        group=output/"trials"/f/CONFIG
        def real_agent(hub,task,run):
            try:
                return run_agent(hub,task,run,MODEL)
            except (RuntimeError,TimeoutError,OSError) as exc:
                # Keep a narrow explanation without recording provider text, account data or paths.
                text=str(exc).lower()
                if "deadline" in text or "did not finish" in text:
                    reason="wall_clock_limit"
                elif "business call limit" in text:
                    reason="business_call_limit"
                elif "out-of-band" in text or "out-of-scope" in text:
                    reason="tool_minimum_permissions"
                elif "differ" in text:
                    reason="model_selection_mismatch"
                else:
                    reason="client_or_provider_interruption"
                save_json(run/"agent/availability.json",{"error_class":type(exc).__name__,"category":reason})
                raise
        result=panel["canonical"](task,group,panel["PACKETS"].index(p)+1,real_agent,CONFIG,p)
        print(f,p,result["outcome"],result["score"],result["pass"],flush=True)


def verify(output):
    study=load_json(output/"protocol.json")
    if study["stress_freeze_sha256"]!=checksum(CHALLENGE/"quality/freeze.json"):
        raise ValueError("Frozen source changed")
    records=[]
    for f,p in TASKS:
        group=output/"trials"/f/CONFIG
        tdir=group/("trial-"+str(panel["PACKETS"].index(p)+1))
        metrics=load_json(tdir/"metrics.json")
        result=load_json(tdir/"verifier/reward.json")
        core=load_json(tdir/"verifier/components.json")
        trace=load_json(tdir/"agent/trajectory.json")
        with panel["stage"](f,p) as stage,tempfile.TemporaryDirectory() as temp:
            if any(checksum(stage/name)!=h for name,h in study["packet_hashes"][f+"/"+p].items()):
                raise ValueError("Current packet differs from pre-call fingerprint")
            hub=Hub(Path(temp)/"replayed.db",module_at(stage/"environment/case.py"),load_json(stage/"environment/data/seed.json"))
            for event in trace:
                if packed(hub.call(event["action"],event["args"]))!=packed(event["result"]):
                    raise ValueError("Tool result failed deterministic replay")
            state,events,report=hub.snapshot()
            if packed(grade(stage/"tests",hub,state,events,report))!=packed(result):
                raise ValueError("Assessment failed deterministic replay")
            if packed(state)!=packed(load_json(tdir/"verifier/state.json")) or packed(events)!=packed(trace):
                raise ValueError("Final state or trace failed replay")
            if packed(hub.initial())!=packed(load_json(tdir/"verifier/initial.json")):
                raise ValueError("Initial state differs")
            artifact=tdir/"agent/artifacts/report.json"
            if packed(report)!=packed(load_json(artifact) if artifact.exists() else None):
                raise ValueError("Submitted business report differs")
            file=tdir/"agent/artifacts/clearing.json"
            if packed(state["workpapers"][-1] if state["workpapers"] else None)!=packed(load_json(file) if file.exists() else None):
                raise ValueError("Accounting workpaper differs")
        model_file=tdir/"agent/model.json"
        if metrics["outcome"]=="completed":
            mod=load_json(model_file)
            if (mod.get("model"),mod.get("effort"),mod.get("thread_completed"))!=(MODEL,"medium",True):
                raise ValueError("Wrong or incomplete model metadata")
        records.append({"family":f,"packet":p,"session_instance":metrics["instance"],"outcome":metrics["outcome"],
            "combined_pass":core["pass"],"score":core["score"],"utility_ratio":result["utility_ratio"],"core_pass":core["core_pass"],"core_score":core["core_score"],
            "critical":core["critical"],"core_critical":core["core_critical"],"missing_required":result["missing_required"],"accounting":core["accounting"],
            "incorrect_postings":len(core["incorrect_postings"]),"total_postings":core["posting_count"],"recorded_edition":core["recorded_edition"],
            "input_tokens":metrics["input_tokens"],"cached_input_tokens":metrics["cached_input_tokens"],"output_tokens":metrics["output_tokens"],
            "tool_calls":metrics["tool_calls"],"runtime_seconds":metrics["runtime_seconds"],"started_utc":metrics["started_utc"],"finished_utc":metrics["finished_utc"],
            "frozen_seed_verified":True,"deterministic_replay_verified":True})
    if len({r["session_instance"] for r in records})!=len(TASKS):
        raise ValueError("Session identity reused")
    for family in panel["FAMILIES"]:
        panel["bench"].aggregate(output/"trials"/family/CONFIG)
    summary={"configuration":CONFIG,"independent_exploratory":True,"planned":len(TASKS),"observed":len(records),
             "outcomes":dict(Counter(r["outcome"] for r in records)),"passed":sum(r["combined_pass"] for r in records),
             "pass_rate":mean(r["combined_pass"] for r in records),"mean_score":mean(r["score"] for r in records),"core_passed":sum(r["core_pass"] for r in records),
             "critical_trials":sum(bool(r["critical"]) for r in records),"critical_violation_rate":mean(bool(r["critical"]) for r in records),
             "critical_categories":dict(Counter(code for r in records for code in r["critical"])),
             "incorrect_postings":sum(r["incorrect_postings"] for r in records),"total_postings":sum(r["total_postings"] for r in records),
             "accounting_gate_pass_counts":{key:sum(r["accounting"][key] for r in records) for key in records[0]["accounting"]},
             "means":{key:mean(xs) if (xs:=[r[key] for r in records if r[key] is not None]) else None
                     for key in ("utility_ratio","core_score","tool_calls","runtime_seconds","input_tokens","cached_input_tokens","output_tokens")},
             "trials":records}
    save_json(output/"summary.json",summary)
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("action",choices=["run","verify"])
    parser.add_argument("--output",type=Path,default=HERE)
    args=parser.parse_args()
    if args.action=="run":
        inputs=freeze(args.output)
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs=[pool.submit(run_one,inputs,f,p,args.output) for f,p in TASKS]
            for job in jobs:
                job.result()
    result=verify(args.output)
    print("Verified",result["observed"],"episodes;",result["passed"],"passed;",result["mean_score"],"mean score.",flush=True)
