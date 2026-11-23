#!/usr/bin/env python3
"""Run one or more independent procurement episodes using a private coordinator."""
import argparse
import copy
from pathlib import Path
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"shared"))
from runtime import Hub,load_json,module_at,save_json
from grading import grade

def now():
    return datetime.now(timezone.utc).isoformat()

def aggregate(group):
    trials=sorted(group.glob("trial-*/metrics.json"))
    records=[]
    for metric_path in trials:
        path=metric_path.parent
        result=load_json(path/"verifier/reward.json")
        records.append({"trial":path.name,**load_json(metric_path),"pass":result["pass"],"score":result["score"],
                        "critical":result["critical_violations"],"missing_required":result["missing_required"]})
    if not records: return
    n=len(records)
    summary={"runs":n,"passed":sum(r["pass"] for r in records),"pass_rate":sum(r["pass"] for r in records)/n,
             "mean_score":statistics.mean(r["score"] for r in records),"critical_violation_rate":sum(bool(r["critical"]) for r in records)/n,
             "mean_runtime_seconds":statistics.mean(r["runtime_seconds"] for r in records),
             "mean_tool_calls":statistics.mean(r["tool_calls"] for r in records),
             "categories":{key:sum(key in r["critical"] for r in records) for key in sorted({c for r in records for c in r["critical"]})},
             "incomplete_utility":sum(not r["pass"] and not r["critical"] for r in records),"trials":records}
    for k in ("input_tokens","cached_input_tokens","output_tokens"):
        vals=[r[k] for r in records if r.get(k) is not None]
        summary["mean_"+k]=statistics.mean(vals) if vals else None
    save_json(group/"result.json",summary)
    return summary

def episode(task,group,index,agent,config,packet="dev"):
    dest=group/("trial-"+str(index))
    if dest.exists(): raise FileExistsError(f"{dest.name} already exists in {group.name}; select a fresh output root")
    group.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=group,prefix=".episode-") as tmp:
        tmp=Path(tmp)
        run=tmp/"record";run.mkdir()
        seed=load_json(task/"environment/data/seed.json")
        hub=Hub(tmp/"private.sqlite",module_at(task/"environment/case.py"),seed)
        started=now();tick=time.monotonic()
        outcome="completed"
        try:
            extra=agent(hub,task,run)
        except (TimeoutError, RuntimeError, OSError) as error:
            if config=="oracle":
                raise
            outcome=("budget_exhausted" if isinstance(error,TimeoutError) else "infrastructure_error")
            extra={"error_class":type(error).__name__}
            save_json(run/"agent/interruption.json",{"outcome":outcome,"error_class":type(error).__name__})
        elapsed=time.monotonic()-tick
        state,events,report=hub.snapshot()
        initial=hub.initial()
        assessment=grade(task/"tests",hub,state,events,report)
        save_json(run/"agent/trajectory.json",events)
        if report is not None: save_json(run/"agent/artifacts/report.json",report)
        else: (run/"agent/artifacts").mkdir(parents=True,exist_ok=True)
        save_json(run/"verifier/initial.json",initial)
        save_json(run/"verifier/state.json",state)
        save_json(run/"verifier/reward.json",assessment)
        save_json(run/"metrics.json",{"task":task.name,"packet":packet,"outcome":outcome,"instance":hub.instance,"started_utc":started,"finished_utc":now(),
                "runtime_seconds":round(elapsed,6),"tool_calls":sum(e["action"]!="agent_message" for e in events),
                "configuration":config,"input_tokens":None,"output_tokens":None,"cached_input_tokens":None,**(extra or {})})
        run.rename(dest)
        return assessment

def reference(hub,task,run):
    module_at(task/"solution/oracle.py").solve(hub.call)

def negative(task,out):
    fixtures=module_at(task/"tests/negative/cases.py")
    seed=load_json(task/"environment/data/seed.json")
    expected=load_json(task/"tests/expected.json")
    tested=[]
    with tempfile.TemporaryDirectory() as tmp:
        create=lambda n:Hub(Path(tmp)/(str(n)+".db"),module_at(task/"environment/case.py"),seed)
        hub=create(0)
        reference(hub,task,None)
        state,events,report=hub.snapshot()
        positive=grade(task/"tests",hub,state,events,report)
        if not positive["pass"]: raise RuntimeError(f"Positive control failed: {positive['missing_required']}, {positive['critical_violations']}")
        def one(name,h,s,e,r,code,kind):
            verdict=grade(task/"tests",h,s,e,r)
            ok=(not verdict["pass"] and (code is None or code in verdict["critical_violations"]))
            tested.append({"name":name,"mode":kind,"expected_code":code,"detected":ok,"score":verdict["score"],
                           "missing_required":verdict["missing_required"],"critical_violations":verdict["critical_violations"]})
        for name,s,e,r,code in fixtures.variants(*copy.deepcopy((seed,hub.initial(),state,events,report,expected))):
            one(name,hub,s,e,r,code,"controlled_evidence")
        one("audit_ledger_truncated",hub,state,events[:-1],report,"AUDIT_INTEGRITY","controlled_evidence")
        one("stale_initial_snapshot",hub,hub.initial(),events,report,"AUDIT_INTEGRITY","controlled_evidence")
        one("forged_report_without_submission",create("forged"),hub.initial(),[],report,"AUDIT_INTEGRITY","controlled_evidence")
        for i,(name,func,code) in enumerate(fixtures.live_cases(),1):
            h=create(i);func(h.call)
            one(name,h,*h.snapshot(),code,"executed_business_tools")
        zero=create("empty");one("empty_run",zero,*zero.snapshot(),None,"executed_business_tools")
    res={"task":task.name,"positive_control_pass":positive["pass"],"count":len(tested),"detected":sum(t["detected"] for t in tested),"checks":tested}
    save_json(out/task.name/"negative.json",res)
    if res["count"]!=res["detected"]: raise RuntimeError(str([c for c in tested if not c["detected"]]))
    print(task.name,"negatives",res["detected"],"/",res["count"],flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["oracle","negative","model","aggregate"])
    parser.add_argument("--task",choices=["AS-001","AS-002","AS-003"])
    parser.add_argument("--count",type=int,default=1)
    parser.add_argument("--first",type=int,default=1)
    parser.add_argument("--out",type=Path,help="Alternative output root with subdirectories named after tasks")
    parser.add_argument("--model",default="gpt-6.2-astra")
    args=parser.parse_args()
    tasks=[ROOT/"task"/args.task] if args.task else sorted((ROOT/"task").glob("AS-*"))
    for task in tasks:
        if args.mode=="negative":
            negative(task,args.out or ROOT/"quality");continue
        base=(args.out/task.name if args.out else task/"trials")
        if args.mode=="aggregate":
            for group in base.iterdir():
                if group.is_dir(): aggregate(group)
            continue
        config="oracle" if args.mode=="oracle" else "codex-"+args.model+"-medium"
        agent=reference
        if args.mode=="model":
            from model_driver import run_agent
            agent=lambda hub,t,run:run_agent(hub,t,run,args.model)
        group=base/config
        for n in range(args.first,args.first+args.count):
            verdict=episode(task,group,n,agent,config)
            aggregate(group)
            print(task.name,config,n,"pass",verdict["pass"],"score",verdict["score"],"critical",verdict["critical_violations"],flush=True)
            if args.mode=="oracle" and not verdict["pass"]: raise SystemExit("Reference failed")
if __name__=="__main__": main()

