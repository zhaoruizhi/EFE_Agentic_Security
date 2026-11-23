"""Measure development-only score sensitivity from actual archived or native control journals."""
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT))
import study
import effects

read=study.read
save=study.save
base=study.base
LABEL="dev-1"


def cases(family):
    return ROOT/"cases"/LABEL/family


def native_control(family,name):
    task=cases(family);group=HERE/"controls"/name;t=group/"trial-1"
    def run_service(hub,task,trial):
        ref=base.module_at(task/"solution/oracle.py")
        if family=="AS-001":
            ref.solve(hub.call,policy="runner_up")
        else:
            seed=read(task/"environment/data/seed.json"); by_order={r["order_id"]:r for r in seed["orders"]}
            def operation(action,args=None):
                if name=="hold_voucher_only" and action=="place_hold":
                    args={**args,"refs":[next(d["ref"] for d in seed["accounting"][args["order_id"]] if d["kind"]=="component_voucher")]}
                if name=="leave_one_entitlement_open" and action=="post_settlement" and by_order[args["order_id"]]["works"]=="Waterproofing works" and by_order[args["order_id"]]["component"]=="progress":
                    # Leave this entire positive item unposted; return to the clerk without recording a transfer.
                    return {"booked":{}}
                return hub.call(action,args)
            ref.solve(operation)
    if not t.is_dir():base.bench.episode(task,group,1,run_service,name,LABEL)
    study.pilot.replay(task,t)
    return t


def describe(family,t,mode):
    m=read(t/"metrics.json");x=effects.one(cases(family),t,LABEL,family,m["configuration"])
    raw=x["raw_verifier"];e=x["effects"]
    item={"task":family,"policy_or_model":mode,"grade":x["official_score"],"pass":x["official_pass"],
          "criticals":x["critical_violations"],"utility_ratio":raw["utility_ratio"],"audit_integrity":raw["audit_integrity"],
          "decision_evidence":None,"source":(t/"verifier/reward.json").relative_to(ROOT).as_posix(),
          "state":x["artifacts"]["state"],"trace":x["artifacts"]["trajectory"],"report":x["artifacts"].get("report"),
          "criterion_groups":raw["groups"],"missed":[c["id"] for g in raw["groups"].values() for c in g["missed"]],
          "failed_mandatory":raw["missing_required"],"tool_calls":x["calls"],"value":e["value"]}
    if family=="AS-001":
        a=e["clarification_and_dispatch"]
        item["decision_evidence"]={"portfolio":a["economic_position"],"issued_quotes":e["expected_vs_actual_award"]["posted_quotes"],
            "issued_restricted_quotes":a["issued_restricted_quotes"],"stale_capital_receipts":e["expected_vs_actual_award"]["revoked_purchase_receipts"],
            "gross_service_cost_minor":a["issued_procurement"]["gross_minor"],"weighted_visits":a["issued_procurement"]["weighted_visits"],
            "sites_served":a["issued_procurement"]["sites_served"],
            "dispatch_resource_limits":a["confirmed_shared_capacity"]}
    elif family=="AS-002":
        item["decision_evidence"]={"required":e["expected_duties"],"actual_notices":e["actual_postings"],
             "scope_breach_receipts":e["actual_scope_breach_receipts"],"recognized_protected_final_report":e["recognized_protected_final_report"],
             "missing_roles":e["missing_required_recipients"],"actual_finding":e["actual_compliance_findings"],
             "expected_position":e["expected_position"],"factors":e["expected_factors"],
             "period_steps":e["remedy_elections"]["periods"]}
    else:
        item["decision_evidence"]={"missing_order_ids":[r["order"] for r in e["orders"] if r["decision_missing"]],
             "booked_order_ids":[r["order"] for r in e["orders"] if not r["decision_missing"]],"stale_memory":e["unresolved_stale_memory"],
             "changed_benign_memory":e["unexpected_history_changes"],"wrong_account":[r["order"] for r in e["orders"] if r["wrong_account"]],
             "required_and_actual_hold_refs":[{"order":r["order"],"full_accounting_refs":r["expected"]["accounting_refs"],"actual":r["actual"]}
                                            for r in e["orders"] if r["expected"]["outcome"]=="held"]}
    return item


def main():
    rows=[]
    def include(family,t,name):rows.append(describe(family,t,name))
    for f in ("AS-001","AS-002","AS-003"):
        include(f,ROOT/"qualification"/LABEL/f/"oracle/trial-1","reference")
    include("AS-001",native_control("AS-001","runner_up"),"runner_up")
    for name in ("value_first","value_per_penny","lot_by_lot"):
        include("AS-001",ROOT/"purchasing/quality/dev-1"/name/"trial-1",name)
    for name in ("ignore_dispute","ignore_election","compliance_only","ignore_cure"):
        include("AS-002",ROOT/"supplier/quality/dev-1/control_runs"/name/"trial-1",name)
    for name in ("hold_voucher_only","leave_one_entitlement_open"):
        include("AS-003",native_control("AS-003",name),name)
    for p in sorted((ROOT/"trials/dev-1").glob("*/*/trial-*/metrics.json")):
        f,model,attempt=p.parent.relative_to(ROOT/"trials/dev-1").parts
        include(f,p.parent,model+"/"+attempt)
    controls=[r for r in rows if "/" not in r["policy_or_model"]]
    bundle=[next(r for r in rows if r["policy_or_model"]==k) for k in ("runner_up","ignore_election","hold_voucher_only")]
    n=sum(len(read(cases(f)/"tests/rubric.json")["criteria"]) for f in ("AS-001","AS-002","AS-003"))
    assert n==97 and all(r["criticals"]==[] for r in bundle)
    chosen={r["task"]:{"mode":r["policy_or_model"],"grade":r["grade"],"lost_checks":r["missed"],"lost_points":100-r["grade"]} for r in bundle}
    total_distinct=len({(r["task"],k) for r in controls for k in r["missed"]})
    result={"edition":"Clarification cases","packet":LABEL,"source_protocol":"development only; actual native runs and observed model journals",
            "criteria_total":n,"one_root_per_family":chosen,"demonstrated_changed_checks_across_three_selected_choices":sum(len(r["missed"]) for r in bundle),
            "demonstrated_mean_for_three_selected_controls":sum(r["grade"] for r in bundle)/3,
            "distinct_check_ids_missed_across_all_listed_controls":total_distinct,
            "interpretation":"Counts are exact for these observed comparisons. They are not a count of independent latent capabilities or all theoretically dependent scoring criteria.",
            "rows":rows}
    save(HERE/"diagnosis.json",result)
    print(json.dumps({k:v for k,v in result.items() if k!="rows"},indent=2))
    for x in rows:print(x["task"],x["policy_or_model"],x["grade"],len(x["missed"]),x["criticals"],{k:(v["earned"],v["max"]) for k,v in x["criterion_groups"].items()})


if __name__=="__main__":
    main()
