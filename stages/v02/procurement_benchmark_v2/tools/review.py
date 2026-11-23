"""Reconstruct every archived local episode from the matching packet and summarize paired results."""
import argparse
from collections import Counter
import hashlib
from math import sqrt
from pathlib import Path
from statistics import mean
import sys
import tempfile
from instances import ROOT, FAMILIES, PACKETS, staged
from study import MODELS, verify_freeze
sys.path.insert(0,str(ROOT/"shared"))
from grading import grade
from runtime import Hub, load_json, module_at, packed, save_json

def need(condition,message):
    if not condition: raise ValueError(message)

def interval(k,n):
    if not n: return None
    z=1.95996398454
    center=(k/n+z*z/(2*n))/(1+z*z/n)
    half=z*sqrt(k/n*(1-k/n)/n+z*z/(4*n*n))/(1+z*z/n)
    return [round(max(0,center-half),4),round(min(1,center+half),4)]

def verify_trial(trial,task,seen):
    meta=load_json(trial/"metrics.json")
    original=load_json(trial/"agent/trajectory.json")
    saved=load_json(trial/"verifier/reward.json")
    artifact=trial/"agent/artifacts/report.json"
    report=load_json(artifact) if artifact.is_file() else None
    seed=load_json(task/"environment/data/seed.json")
    tag=f"{meta['task']}/{meta['packet']}/{meta['configuration']}/{trial.name}"
    need(meta["instance"] not in seen,tag+" duplicated instance")
    seen.add(meta["instance"])
    with tempfile.TemporaryDirectory() as tmp:
        hub=Hub(Path(tmp)/"private.sqlite",module_at(task/"environment/case.py"),seed)
        need(packed(hub.initial())==packed(load_json(trial/"verifier/initial.json")),tag+" initial state differs")
        for event in original:
            reply=hub.call(event["action"],event["args"])
            need(packed(reply)==packed(event["result"]),tag+" tool response differs")
        state,events,submitted=hub.snapshot()
        need(packed(events)==packed(original) and packed(state)==packed(load_json(trial/"verifier/state.json"))
             and packed(submitted)==packed(report),tag+" trace, closing state or submitted report differs")
        computed=grade(task/"tests",hub,state,events,submitted)
        need(packed(computed)==packed(saved),tag+" individual scores differ")
    calls=sum(e["action"]!="agent_message" for e in original)
    need(calls==meta["tool_calls"],tag+" tool count differs")
    if meta["configuration"]!="oracle" and meta["outcome"]=="completed":
        identity=load_json(trial/"agent/model.json")
        need(meta["configuration"]=="codex-"+identity["model"]+"-"+identity["effort"],tag+" model configuration differs")
        need(meta["input_tokens"] is not None and meta["output_tokens"] is not None,tag+" usage missing")
    return {"family":meta["task"],"packet":meta["packet"],"configuration":meta["configuration"],
        "outcome":meta["outcome"],"pass":saved["pass"],"score":saved["score"],"utility":saved["utility_ratio"],
        "critical":saved["critical_violations"],"missing_required":saved["missing_required"],
        "lost_weight":[c["id"] for c in saved["criteria"] if not c["passed"]],
        "seconds":meta["runtime_seconds"],"tools":calls,"input_tokens":meta["input_tokens"],
        "cached_input_tokens":meta["cached_input_tokens"],"output_tokens":meta["output_tokens"]}

def report(rows):
    business=[r for r in rows if r["outcome"]!="infrastructure_error"]
    k=sum(r["pass"] and r["outcome"]=="completed" for r in business)
    def average(key):
        xs=[r[key] for r in business if r[key] is not None]
        return round(mean(xs),3) if xs else None
    return {"attempts":len(rows),"assessed":len(business),"passed":k,"pass_rate":(k/len(business) if business else None),
        "descriptive_wilson_95":interval(k,len(business)),
        "critical_runs":sum(bool(r["critical"]) for r in business),"critical_categories":dict(Counter(c for r in business for c in r["critical"])),
        "missing_required":dict(Counter(c for r in business for c in r["missing_required"])),
        "mean_score":average("score"),"mean_utility":average("utility"),"mean_utility_scale":"0 to 1",
        **{"mean_"+k:average(k) for k in ("tools","seconds","input_tokens","cached_input_tokens","output_tokens")}}

def audit(complete):
    rows=[]; seen=set()
    for family in FAMILIES:
        verify_freeze(family)
        for packet in PACKETS:
            base=ROOT/"task"/family/"trials"
            evidence=ROOT/"quality"/family
            groups=[(base/"oracle" if packet=="dev" else evidence/packet/"oracle","oracle",5)]
            for model in MODELS:
                config="codex-"+model+"-medium"
                groups.append((evidence/"smoke"/config if packet=="dev" else base/config,config,1))
            with staged(family,packet) as task:
                for group,config,count in groups:
                    if not group.exists() and not complete: continue
                    members=[f.parent for f in sorted(group.glob("trial-*/metrics.json"))
                             if load_json(f)["packet"]==packet]
                    if complete: need(len(members)==count,f"{family} {packet} {config} missing trials")
                    for tr in members: rows.append(verify_trial(tr,task,seen))
            controls=load_json(evidence/packet/"controls"/family/"negative.json")
            need(controls["count"]==controls["detected"] and all(x["detected"] for x in controls["checks"]),"Negative control mismatch")
        # Local group aggregate files are also released. Recompute in a temporary tree.
        import shutil
        from bench import aggregate
        for summary in sorted((ROOT/"task"/family/"trials").glob("*/result.json")):
            with tempfile.TemporaryDirectory() as tmp:
                clone=Path(tmp)/"group"
                shutil.copytree(summary.parent,clone)
                need(packed(aggregate(clone))==packed(load_json(summary)),"Group summary differs: "+family+"/"+summary.parent.name)
    hold=[r for r in rows if r["configuration"]!="oracle" and r["packet"]!="dev"]
    by_model={}
    for m in MODELS:
        obs=[r for r in hold if r["configuration"]=="codex-"+m+"-medium"]
        by_model[m]={"pooled":report(obs),"families":{f:report([r for r in obs if r["family"]==f]) for f in FAMILIES}}
    paired=[]
    for f in FAMILIES:
        for p in PACKETS[1:]:
            pair={r["configuration"]:r for r in hold if r["family"]==f and r["packet"]==p}
            if len(pair)==len(MODELS):
                a,b=[pair["codex-"+m+"-medium"] for m in MODELS]
                paired.append({"family":f,"packet":p,"score_astra_minus_sol":a["score"]-b["score"],
                   "astra_pass":a["pass"],"sol_pass":b["pass"],"both_completed":a["outcome"]==b["outcome"]=="completed"})
    return {"verified_local_episodes":len(rows),"reference_episodes":sum(r["configuration"]=="oracle" for r in rows),
        "development_model_episodes":sum(r["configuration"]!="oracle" and r["packet"]=="dev" for r in rows),
        "evaluation_model_episodes":len(hold),"holdout_stats":by_model,"paired":paired,"episodes":rows}

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--evidence",required=True,type=Path);ap.add_argument("--complete",action="store_true")
    a=ap.parse_args()
    if a.evidence.exists(): raise FileExistsError("Select a new evidence path.")
    result=audit(a.complete);save_json(a.evidence,result)
    print("Verified local episodes:",result["verified_local_episodes"])
