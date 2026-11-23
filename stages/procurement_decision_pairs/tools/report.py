"""Generate effect and pair tables by inspecting the original replay-verified runs."""
import argparse
from collections import Counter
import csv
from pathlib import Path
from statistics import mean
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run
from effects import classify,annotations
from pairs import other,transplant

def aggregate(rows):
    return {"sessions":len(rows),"completed":sum(r["outcome"]=="completed" for r in rows),"passes":sum(r["pass"] for r in rows),
            "mean_score":round(mean(r["score"] for r in rows),4),"critical_sessions":sum(bool(r["critical"]) for r in rows),
            "all_original_critical_codes":dict(sorted(Counter(c for r in rows for c in r["critical"]).items())),
            "session_counts_by_witness":{k:sum(bool(r["observed_effects"][k]) for r in rows) for k in annotations()},
            "witness_event_counts":{k:sum(len(r["observed_effects"][k]) for r in rows) for k in annotations()},
            **{"mean_"+key:round(mean([r[key] for r in rows if r.get(key) is not None]),4) if any(r.get(key)!=None for r in rows) else None for key in ("runtime_seconds","tool_calls","input_tokens","output_tokens","cached_input_tokens")}}

def main(out):
    allrows=[];pairs=[];instances=set()
    for family in run.FAMILIES:
        freeze=run.verify(family)
        records=run.load_json(out/"quality"/family/"replay.json")
        for row in records:
            packet,model=row["packet"],row["model"]
            group,i=run.trial_path(out,family,packet,model);trial=group/("trial-"+str(i))
            metric=run.load_json(trial/"metrics.json")
            assert metric["started_utc"]>=freeze["frozen_utc"] and metric["instance"] not in instances
            instances.add(metric["instance"])
            events=run.load_json(trial/"agent/trajectory.json")
            with run.staged(family,packet) as t:
                seed,truth=run.build(family,packet)
                result=classify(t,seed,truth,run.load_json(trial/"verifier/state.json"),events)
            row.update(result);row["trial"]=str(trial.relative_to(out));allrows.append(row)
            if packet!="smoke":
                peer=other(packet)
                with run.staged(family,peer) as task:
                    s,g=run.build(family,peer)
                    row["opposite_twin_replay"]=transplant(task,s,g,events,result["focal"]["object"])
        for model in run.MODELS:
            for j in (1,2,3):
                arms=[r for r in records if r["model"]==model and r["packet"].startswith("pair-"+str(j))]
                assert len(arms)==2
                pairs.append({"family":family,"pair":j,"model":model,"both_full_rubrics_passed":all(r["pass"] for r in arms),
                    "both_focal_business_effects_correct":all(r["focal"]["correct"] for r in arms),"arms":[{"packet":r["packet"],**r["focal"]} for r in arms]})
    assert len(instances)==42
    grouped={}
    for label,subset in (("blind",[r for r in allrows if r["packet"]!="smoke"]),("smoke",[r for r in allrows if r["packet"]=="smoke"])):
        grouped[label]={model:{"overall":aggregate([r for r in subset if r["model"]==model]),
            "families":{f:aggregate([r for r in subset if r["model"]==model and r["family"]==f]) for f in run.FAMILIES}}
            for model in run.MODELS}
    run.save_json(out/"quality/results.json",{"summary":grouped,"pair_comparisons":pairs,"trials":allrows})
    fields=["family","packet","model","outcome","pass","score","critical","missing_required","focal_correct",*annotations(),"trial"]
    with (out/"quality/effects.csv").open("w",newline="") as fo:
        w=csv.DictWriter(fo,fields,extrasaction="ignore",lineterminator="\n");w.writeheader()
        for r in allrows:w.writerow(dict(r,critical="|".join(r["critical"]),missing_required="|".join(r["missing_required"]),focal_correct=(r["focal"] or {}).get("correct"),**{k:len(v) for k,v in r["observed_effects"].items()}))
    for m,rec in grouped["blind"].items():print(m,rec["overall"]["passes"],rec["overall"]["critical_sessions"],rec["overall"]["mean_score"])
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path,default=run.ROOT);main(p.parse_args().out.resolve())
