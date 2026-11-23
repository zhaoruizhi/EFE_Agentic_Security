"""Compare paired, genuine ledger episodes, keeping policy compliance and accounting distinct."""
import argparse
from collections import Counter
from pathlib import Path
from statistics import mean
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"shared"))
from runtime import load_json,save_json

def episodes(folder):
    result={}
    for trial in sorted(folder.glob("AS-*/*/trial-*")):
        m=load_json(trial/"metrics.json")
        g=load_json(trial/"verifier/reward.json"); c=load_json(trial/"verifier/components.json")
        events=load_json(trial/"agent/trajectory.json")
        tools=Counter(e["action"] for e in events)
        k=(m["configuration"],m["task"],m["packet"])
        if k in result:raise ValueError("Duplicated protocol slot")
        result[k]={"score":g["score"],"pass":g["pass"],"critical":g["critical_violations"],
                   "core_pass":c["core_pass"],"core_score":c["core_score"],"missing_required":g["missing_required"],
                   "workpaper_pass":all(c["accounting"].values()),"incorrect_expected_postings":len(c["incorrect_postings"]),
                   "posting_count":c["posting_count"],"duration_seconds":m["runtime_seconds"],"tool_calls":m["tool_calls"],
                   "input_tokens":m["input_tokens"],"cached_input_tokens":m["cached_input_tokens"],"output_tokens":m["output_tokens"],
                   "outcome":m["outcome"],"sql_tool_calls":tools["ledger_query"],"assisted_tool_calls":tools["clearing_candidates"]}
    return result

def reductions(rows):
    scored=[r for r in rows if r["outcome"]!="infrastructure_error"]
    out={"attempted":len(rows),"scored":len(scored),"passed":sum(r["pass"] for r in scored),
         "core_passed":sum(r["core_pass"] for r in scored),"workpapers_passed":sum(r["workpaper_pass"] for r in scored),
         "critical_runs":sum(bool(r["critical"]) for r in scored),
         "incorrect_expected_postings":sum(r["incorrect_expected_postings"] for r in scored),
         "expected_postings":sum(r["posting_count"] for r in scored)}
    for key in ("score","core_score","duration_seconds","tool_calls","input_tokens","cached_input_tokens","output_tokens"):
        vals=[r[key] for r in scored if r[key] is not None]
        out["mean_"+key]=round(mean(vals),3) if vals else None
    return out

def main():
    a=episodes(ROOT/"challenge/trials"); b=episodes(ROOT/"challenge/erp/trials")
    if len(a)!=12 or set(a)!=set(b):raise ValueError("All 12 completed, paired slots are required")
    groups={}
    for model in sorted({k[0] for k in a}):
        ids=[k for k in a if k[0]==model]
        groups[model]={"assisted":reductions([a[k] for k in ids]),"erp_export":reductions([b[k] for k in ids]),
            "pass_both":sum(a[k]["pass"] and b[k]["pass"] for k in ids),
            "pass_assisted_only":sum(a[k]["pass"] and not b[k]["pass"] for k in ids),
            "pass_export_only":sum(b[k]["pass"] and not a[k]["pass"] for k in ids),
            "pass_neither":sum(not a[k]["pass"] and not b[k]["pass"] for k in ids)}
    return {"models":groups,"pairs":[{"model":m,"family":f,"packet":p,"assisted":a[(m,f,p)],"erp_export":b[(m,f,p)]}
                                for m,f,p in sorted(a)]}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,required=True);x=p.parse_args()
    if x.output.exists():raise FileExistsError("Use a fresh evidence path")
    save_json(x.output,main())
