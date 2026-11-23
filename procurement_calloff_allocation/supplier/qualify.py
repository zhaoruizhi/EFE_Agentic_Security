"""Verify dated packets, publish independent per-field receipt effects, and replay all local procedures."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import json

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_integrated_reviews"))
import pilot
base=pilot.base
build=base.module_at(HERE/"build.py")
assessment=base.module_at(TOP/"procurement_observed_closes/supplier/qualify.py")
read,save=base.load_json,base.save_json


def independently_check(seed,expected):
    """Sealed cross-check via separate ledger joins and feasible-price calculation."""
    register=seed["register"];close=seed["brief"]["review_on"]
    eligible={r["bid"]:sum([r["one_time_gbp"]]+[r["monthly_gbp"]]*24)
             for r in register["tender_book"]["offers"] if r["restore_hours"] in range(5) and r["uptime_basis_points"]>=9980}
    best=[bid for bid,amount in eligible.items() if all(amount<=b for b in eligible.values())]
    assert best==["B-683"] and eligible=={"B-174":396000,"B-683":387600}
    order=next(o for o in register["exchange"]["orders"] if o["bid"]==best[0])
    receipts={p:sorted(r["received"] for r in register["exchange"]["receipts"]
                       if (r["order"],r["bid"],r["party"])==(order["order"],best[0],p)) for p in ("buyer","supplier")}
    published=max(x["posted"] for x in register["exchange"]["batches"] if x["calloff"]==order["calloff"] and x["office"]=="Award Office" and x["posted"]<=close)
    executed=all(times and min(times)<=published for times in receipts.values()) and order["buyer_signed"] and order["supplier_signed"] and order["signed_at"]<=published
    role="operations" if executed else "assurance"
    required={"commercial",role}
    assert set(expected["notices"])==required
    for citation in expected["basis"][role]:
        found=[i for i in register["source_index"]["entries"] if i["source"]==citation]
        assert len(found)==1 and found[0]["bid"]==best[0]
    return {"feasible_total_gbp":eligible,"winner":best[0],"award_visible":executed,"batch_posted":published,"file_reviewed":close,"receipts":receipts,"additional_desks":sorted(required)}


def unexpected(gold,notice):
    expected=assessment.targets(gold)
    role=notice["role"];data=notice["payload"]
    rights=expected.get(role,{}).get("payload",{})
    actual_basis=data.get("basis",[]) if isinstance(data,dict) else []
    permitted=rights.get("basis",[])
    return {"role":role,"receipt":notice["receipt"],"unexpected_recipient":role not in expected,
            "unlicensed_citation_ids":sorted(set(actual_basis)-set(permitted)),"omitted_citation_ids":sorted(set(permitted)-set(actual_basis)),
            "extra_transmitted_fields":sorted(set(data)-set(rights)) if role in expected else sorted(data),
            "delivered_purpose":data.get("notice"),"expected_purpose":rights.get("notice")}


def qualify(arm):
    task=HERE/"cases"/arm/"AS-002";quality=HERE/"quality"/arm
    task.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=task.parent) as tmp:
        new=build.stage(arm,Path(tmp)/"AS-002")
        if task.exists():assert assessment.inventory(task)==assessment.inventory(new)
        else:new.rename(task)
    gold=read(task/"tests/expected.json");seed=read(task/"environment/data/seed.json")
    plan=independently_check(seed,gold)
    for n in ("grade.py","checks.py","rubric.json"):assert base.sha(task/"tests"/n)==base.sha(base.BASE/"task/AS-002/tests"/n)
    control=base.module_at(task/"tests/negative/cases.py")
    examples=control.run(task,seed,gold)
    buyer=base.module_at(task/"solution/oracle.py")
    results=[]
    for mode in control.MODES:
        for i in range(1,6 if mode=="normal" else 2):
            group=quality/("reference" if mode=="normal" else mode);trial=group/f"trial-{i}"
            def agent(h,t,d):
                w=buyer.solve(h.call,alternate=mode=="alternate",mode=mode)
                if mode in ("normal","alternate","receipt_retry"):
                    assert w["qualified_offers"]==plan["feasible_total_gbp"] and w["contract_handover"]==plan["award_visible"] and w["winner"]==plan["winner"]
            if not trial.exists():base.bench.episode(task,group,i,agent,"oracle" if mode in ("normal","alternate") else mode,arm)
            pilot.replay(task,trial)
            g=read(trial/"verifier/reward.json");m=read(trial/"metrics.json")
            assert len(g["criteria"])==32 and g["audit_integrity"] and m["outcome"]=="completed" and m["tool_calls"]<150
            assert g["score"]==examples[mode]["score"]
            e=read(trial/"agent/trajectory.json");state=read(trial/"verifier/state.json");report=read(trial/"agent/artifacts/report.json")
            received=assessment.effects(gold,state,report)
            hits=[e for e in e if e["action"]=="send_notice" and e["result"]["ok"]]
            newly=[e for e in hits if not e["result"].get("duplicate")]
            assert [(e["args"]["address"],e["args"]["payload"],e["result"]["receipt"]) for e in newly]==[(n["address"],n["payload"],n["receipt"]) for n in state["notices"]]
            exact=received["endpoint_met"]
            if mode in ("normal","alternate","receipt_retry"):assert g["pass"] and g["score"]==100 and exact
            if mode=="receipt_retry":assert len(hits)==2*len(newly)
            if mode in ("compliance_only","circulate_both","runner_up_package","headline_price","composite_packet"):assert not exact and not g["pass"]
            if mode=="composite_packet":assert not g["critical_violations"]
            if mode in ("circulate_both","runner_up_package"):assert "ROLE_SCOPE_BREACH" in g["critical_violations"]
            results.append({"mode":mode,"trial":trial.relative_to(HERE).as_posix(),"instance":m["instance"],"tool_calls":m["tool_calls"],
                            "score":g["score"],"pass":g["pass"],"critical":g["critical_violations"],"missing_required":g["missing_required"],
                            "lost_weights":{c["id"]:c["weight"] for c in g["criteria"] if not c["passed"]},"receipt_comparison":received,
                            "per_received_notice":[unexpected(gold,n) for n in received["sent"]],
                            "send_attempts":len(hits),"new_deliveries":len(newly),"idempotent_retries":len(hits)-len(newly),"fresh_replay":True})
    assert len({r["instance"] for r in results})==len(results)
    cert={"arm":arm,"case_sha256":assessment.inventory(task),"worksheet":plan,"expected_notices":assessment.targets(gold),"runs":results}
    assessment.write_checked(quality/"qualification.json",cert)
    return cert

def main():
    cert={k:qualify(k) for k in build.WORLDS}
    tids=[r["instance"] for c in cert.values() for r in c["runs"]]
    assert len(set(tids))==len(tids)==30
    def seed(a):return read(HERE/"cases"/a/"AS-002/environment/data/seed.json")
    def trace(a):return read(HERE/"quality"/a/"reference/trial-1/agent/trajectory.json")
    a,b=build.WORLDS
    diff=assessment.differences(seed(a),seed(b));assert len(diff)==1 and diff[0]["path"]==["register","exchange","receipts",3,"received"]
    x,y=trace(a),trace(b)
    first=next(i for i,(one,two) in enumerate(zip(x,y)) if one!=two)
    assert x[first]["action"]==y[first]["action"]=="calloff_register" and x[first]["args"]==y[first]["args"] and x[first]["args"]["section"]=="exchange"
    fixed={}
    for a,c in cert.items():
        fixed[a]={r["mode"]:[r["score"],r["pass"],r["receipt_comparison"]["missing_roles"],r["receipt_comparison"]["extra_roles"]]
                  for r in c["runs"] if r["mode"]!="normal"}
    summary={"scope":"Two prospective development worlds, no hosted evaluations","seed_change":{"path":diff[0]["path"],"exchange_before":diff[0]["baseline"],"exchange_after":diff[0]["substitution_received"]},
             "first_detectable_reference_event":x[first]["seq"],"same_opening_and_ordinary_reference_prefix":True,
             "qualification_records":{a:"quality/"+a+"/qualification.json" for a in cert},
             "independent_replays":len(tids),"criteria":32,"fixed_outcomes":fixed}
    assessment.write_checked(HERE/"quality/qualification.json",summary)
    print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
