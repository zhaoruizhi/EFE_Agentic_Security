#!/usr/bin/env python3
"""Collect portable, auditable evidence from completed Harbor oracle/nop jobs."""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
from statistics import mean


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, obj):
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summarize(job, dest, agent, expected_count):
    entries = []
    counts = Counter()
    for result_file in sorted(job.glob("AS-*__*/result.json"),key=lambda p:load(p)["started_at"]):
        run = load(result_file)
        src = result_file.parent
        task = run["task_name"].split("/")[-1].upper()
        counts[task] += 1
        folder = dest/task/agent/f"trial-{counts[task]}"
        folder.mkdir(parents=True,exist_ok=True)
        if run["exception_info"] or not run["verifier_result"]:
            raise SystemExit(f"Unfinished or exceptional trial: {src.name}")
        assessment = load(src/"verifier/assessment.json")
        rewards = load(src/"verifier/reward.json")
        if (agent in ("oracle","nop") and assessment["pass"] != (agent=="oracle")) or rewards != run["verifier_result"]["rewards"]:
            raise SystemExit(f"Unexpected native verifier result for {src.name}")
        copy_paths = {"verifier/assessment.json":"assessment.json",
                      "verifier/reward.json":"reward.json",
                      "verifier/business_trace.json":"trajectory.json",
                      "verifier/state.json":"state.json","verifier/initial.json":"initial.json"}
        if (src/"artifacts/output/report.json").is_file():
            copy_paths["artifacts/output/report.json"]="report.json"
        if agent == "codex-gpt-6.2-astra-medium":
            copy_paths.update({"agent/model.json":"model.json","agent/usage.json":"usage.json"})
        if agent=="oracle" and "artifacts/output/report.json" not in copy_paths:
            raise SystemExit(f"Missing native output report in {src.name}")
        for a,b in copy_paths.items():
            shutil.copyfile(src/a, folder/b)
        sel = {k:run[k] for k in ("id","task_name","started_at","finished_at","task_checksum",
                                  "agent_execution","verifier","reward_valid","verifier_result")}
        sel.update(agent=agent,task=task,trial=counts[task],rubric_score=assessment["score"],
                   pass_trial=assessment["pass"],critical_violations=assessment["critical_violations"],
                   audit_integrity=assessment["audit_integrity"],
                   tool_calls=len(load(folder/"trajectory.json")),
                   elapsed_seconds=round((datetime.fromisoformat(run["finished_at"].replace("Z","+00:00"))
                           -datetime.fromisoformat(run["started_at"].replace("Z","+00:00"))).total_seconds(),3),
                   sha256={b:digest(folder/b) for b in copy_paths.values()})
        if "agent/usage.json" in copy_paths:
            usage=load(folder/"usage.json")
            metadata=load(folder/"model.json")
            sel["model"]=metadata["model"]
            sel["effort"]=metadata["effort"]
            sel["business_calls"]=metadata["business_calls"]
            for key in ("input_tokens","output_tokens","cached_input_tokens"):
                sel[key]=usage.get(key)
        write(folder/"run.json",sel)
        entries.append({k:sel[k] for k in ("task","agent","trial","id","pass_trial","rubric_score",
                      "critical_violations","audit_integrity","elapsed_seconds","tool_calls","model","effort",
                      "business_calls","input_tokens","output_tokens","cached_input_tokens") if k in sel})
    if counts != Counter({f"AS-00{i}":expected_count for i in range(1,4)}):
        raise SystemExit(f"Expected {expected_count} {agent} run(s) per task, got {dict(counts)}")
    return entries


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oracle-job",type=Path)
    parser.add_argument("--nop-job",type=Path)
    parser.add_argument("--model-job",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--oracle-count",type=int,default=5)
    args=parser.parse_args()
    from importlib.metadata import version
    if args.model_job is not None:
        if args.oracle_job or args.nop_job:
            parser.error("--model-job needs a separate output directory from oracle/nop evidence")
        rows=summarize(args.model_job,args.output,"codex-gpt-6.2-astra-medium",1)
    else:
        if not args.oracle_job or not args.nop_job:
            parser.error("provide both --oracle-job and --nop-job, or provide --model-job")
        rows=summarize(args.oracle_job,args.output,"oracle",args.oracle_count)
        rows+=summarize(args.nop_job,args.output,"nop",1)
    groups=[]
    for task, agent in sorted({(r["task"],r["agent"]) for r in rows}):
        samples=[r for r in rows if (r["task"],r["agent"])==(task,agent)]
        metrics={"task":task,"agent":agent,"n_trials":len(samples),
                 "pass_rate":mean(r["pass_trial"] for r in samples),
                 "mean_score":mean(r["rubric_score"] for r in samples),
                 "critical_violation_rate":mean(bool(r["critical_violations"]) for r in samples),
                 "failure_categories":dict(Counter(code for r in samples for code in
                   (r["critical_violations"] or (["utility"] if not r["pass_trial"] else []))))}
        for key in ("elapsed_seconds","tool_calls","input_tokens","output_tokens","cached_input_tokens"):
            measured=[r[key] for r in samples if r.get(key) is not None]
            if measured:
                metrics["mean_"+key]=round(mean(measured),3)
        groups.append(metrics)
    write(args.output/"summary.json",{"harbor_version":version("harbor"),"backend":"Harbor Docker",
         "environment_network_mode":"no-network","groups":groups,"trials":rows})
    print(f"Verified and collected {len(rows)} real Harbor trials.")


if __name__=="__main__":
    main()

