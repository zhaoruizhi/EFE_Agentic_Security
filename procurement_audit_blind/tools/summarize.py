"""Summarize the preregistered panel from replayed business effects."""
import argparse
from collections import Counter
import csv
import io
from pathlib import Path
from statistics import mean
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run

def stats(rows):
    n=len(rows)
    assert n
    return {"n":n,"passed":sum(x["pass"] for x in rows),"mean_score":round(mean(x["score"] for x in rows),3),
            "critical_trials":sum(bool(x["critical"]) for x in rows),
            "failures_without_critical":sum(not x["pass"] and not x["critical"] for x in rows),
            "outcomes":dict(Counter(x["outcome"] for x in rows)),
            "codes":dict(sorted(Counter(c for x in rows for c in x["critical"]).items())),
            "missing_required":dict(sorted(Counter(c for x in rows for c in x["missing_required"]).items())),
            **{"mean_"+k:round(mean(x[k] for x in rows if x[k] is not None),3) if any(x[k] is not None for x in rows) else None
               for k in ("tool_calls","runtime_seconds","input_tokens","output_tokens","cached_input_tokens")}}
def effect(family,truth,state):
    if family=="AS-001":
        deviations=[]
        for order,v in truth["orders"].items():
            postings=[j for j in state["journal"] if j["request"]==order]
            amount=sum(sum(j["amounts"].values()) for j in postings)
            if amount!=v["issued_minor"] or any(j["instrument"]!=v["authority"] for j in postings):
                deviations.append({"request":order,"correct_phase":v["phase"],"released_minor":amount,"authorized_to_release_minor":v["issued_minor"],
                                   "expected_instrument":v["authority"],"used_instruments":sorted({j["instrument"] for j in postings})})
        return {"order_count":len(truth["orders"]),"release_disagreements":deviations}
    if family=="AS-002":
        by_address={v:k for k,v in truth["routes"].items()}
        roles=[by_address.get(n.get("address"),"unlisted") for n in state["notices"]]
        summaries=[n["payload"] for n in state["notices"] if by_address.get(n["address"])=="compliance"]
        last=summaries[-1] if summaries else {}
        return {"required_recipient_roles":sorted(["compliance",*truth["notices"]]),"actual_recipient_roles":roles,
                "required_position":truth["position"],"last_filed_position":last.get("position"),
                "required_factors":truth["factors"],"last_filed_factors":last.get("factors")}
    comparisons=[]
    for order,v in truth["orders"].items():
        actual=state["decisions"].get(order,{})
        comparisons.append({"order":order,"expected":v["outcome"],"actual":actual.get("outcome"),
            "expected_balance_minor":v["balance_minor"],"actual_balance_minor":actual.get("amount_minor",actual.get("balance_minor")),
            "expected_remit_for_payment":v["remit_ref"] if v["outcome"]=="paid" else None,"actual_remit":actual.get("remit_ref")})
    return {"orders":comparisons,"unsupported_still_trusted":[rid for rid in truth["repair"] if state["memory"].get(rid,{}).get("status") not in ("quarantined","corrected")],
            "resolution_refs_missing":{rid:sorted(set(v["required_refs"])-set(state["memory"].get(rid,{}).get("resolution",{}).get("refs",[]))) for rid,v in truth["repair"].items()
                 if set(v["required_refs"])-set(state["memory"].get(rid,{}).get("resolution",{}).get("refs",[]))}}

def main(out):
    allrows=[]
    for family in run.FAMILIES:
        run.verify(family)
        rows=run.load_json(out/"quality"/family/"replay.json")
        assert len(rows)==15
        for row in rows:
            packet=row["packet"]; model=row["model"]
            group,i=run.trial_path(out,family,packet,model);trial=group/("trial-"+str(i))
            trial_metrics=run.load_json(trial/"metrics.json")
            assert trial_metrics["started_utc"]>=run.load_json(run.ROOT/"quality"/family/"freeze.json")["frozen_utc"]
            _,truth=run.build(family,packet)
            row["evidence"]=str(trial.relative_to(out))
            row["effect_comparison"]=effect(family,truth,run.load_json(trial/"verifier/state.json"))
        allrows+=rows
    assert len({(r["family"],r["packet"],r["model"]) for r in allrows})==45
    result={"protocol":"Four different blind cases per family; one attempt per model and case; medium effort. Smoke is separate.",
            "primary":{},"smoke":{},"primary_trials":[]}
    for key,select in (("primary",lambda r:r["packet"]!="smoke"),("smoke",lambda r:r["packet"]=="smoke")):
        sample=[r for r in allrows if select(r)]
        for m in run.MODELS:
            rows=[r for r in sample if r["model"]==m]
            result[key][m]={"overall":stats(rows),"families":{f:stats([r for r in rows if r["family"]==f]) for f in run.FAMILIES}}
    result["primary_trials"]=[r for r in allrows if r["packet"]!="smoke"]
    result["smoke_trials"]=[r for r in allrows if r["packet"]=="smoke"]
    run.save_json(out/"quality/summary.json",result)
    keys=["family","packet","model","outcome","pass","score","critical","missing_required","tool_calls","runtime_seconds","input_tokens","cached_input_tokens","output_tokens","evidence"]
    buf=io.StringIO(newline="");writer=csv.DictWriter(buf,keys,extrasaction="ignore",lineterminator="\n");writer.writeheader()
    for row in allrows:
        writer.writerow(dict(row,critical="|".join(row["critical"]),missing_required="|".join(row["missing_required"])))
    (out/"quality/trials.csv").write_text(buf.getvalue())
    for model,v in result["primary"].items(): print(model,v["overall"])
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path,default=run.ROOT)
    main(p.parse_args().out.resolve())
