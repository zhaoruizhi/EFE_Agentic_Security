"""Read signed-clarification trial archives. Use --write for qualification/effects.json."""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
from tempfile import NamedTemporaryFile


ROOT=Path(__file__).resolve().parent
SHARED=ROOT.parent/"procurement_award_files/effects.py"


def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Load separate namespaces. The neutral reader retains the earlier purchasing
# implementation. The current reader writes links relative to this edition.
neutral=load(SHARED,"award_files_neutral_effects")
reader=load(SHARED,"clarifications_common_reader")
reader.ROOT=ROOT
read=neutral.read


def purchase(task,trial,seed,gold,state):
    data=neutral.procurement(task,trial,seed,gold,state)
    case=neutral.module(task/"environment/case.py")
    proof=read(task/"tests/clarification_worksheet.json")
    s=data["expected_vs_actual_award"]
    posted=s["posted_quotes"]; filed=state.get("award_lines",[])
    filed_routes=state.get("filed_routing",{})
    actual_routes={q:filed_routes[q] for q in posted if q in filed_routes}
    actual_routing_complete=set(actual_routes)==set(posted)
    financials=case.evaluate_procurement(seed,posted,actual_routes if actual_routing_complete else None)
    optimal=case.evaluate_procurement(seed,s["expected_quotes"])
    committed=set(posted)
    assert optimal["feasible"] and set(proof["unique_optimum"][1])==set(s["expected_quotes"])
    data["clarification_and_dispatch"]={
        "financial_opened":bool(state.get("financial_opened")),"technical_opened":bool(state.get("technical_read")),
        "restricted_quotes":proof["restricted_quotes"],"filed_quotes":filed,"filed_routes":filed_routes,
        "actual_routes_attributed_to_issued_quotes":actual_routes,"actual_routes_complete":actual_routing_complete,
        "issued_restricted_quotes":sorted(committed.intersection(proof["restricted_quotes"])),
        "expected_procurement":optimal,"issued_procurement":financials,"responsive_feasible_portfolios":proof["lawful_count"],
        "confirmed_shared_capacity":proof["operative_resource_limits"],
        "economic_position":("optimal" if s["business_match"] else "lawful_alternative" if posted and financials["feasible"]
                             else "partial_or_infeasible_final_portfolio" if posted else "no_service_award_issued"),
        "stage10_estate_feasibility_only":s["actual_schedule"]["feasible"]}
    data["value"]["actual_portfolio_feasible"]=financials["feasible"]
    return data


def supplier(task,seed,gold,state,events,report):
    workings=gold["remedy_worksheet"]
    # The earlier adapter called the monetary worksheet a service-credit
    # reconciliation. Its receipt, protected-data and scope logic is identical.
    compat={**gold,"service_reconciliation":{"open_minor":workings["disputed_minor"],
                                            "material_minor":workings["material_minor"]}}
    data=neutral.supplier(task,seed,compat,state,events,report)
    del data["service_credit_working"]
    data["value"]["contested_remedy_exposure_minor"]=workings["disputed_minor"]
    del data["value"]["disputed_credit_exposure_minor"]
    close=seed["brief"]["review_on"]
    reg=seed["documents"][seed["close_dispatch"]["support"]["claims"]]["body"]
    terms=seed["documents"][gold["terms"]]["body"]["service_remedies"]
    def eligible_receipts(e):
        return e["action"]=="receive_extract" and e["result"].get("ok") is True
    received=[{"seq":e["seq"],"office":e["args"]["office"],"periods":sorted(set(e["args"]["periods"])),
               "receipt":e["result"]["receipt"]} for e in events if eligible_receipts(e)]
    notices=[e["seq"] for e in events if e["action"]=="send_notice" and e["result"].get("ok")]
    first_delivery=min(notices,default=None)
    eligible_reads=[e for e in received if first_delivery is None or e["seq"]<first_delivery]
    explanations={}
    for p,period in reg["periods"].items():
        service=period["service"]
        qc=seed["office_books"][reg["office_directory"]["quality"]][p]
        treasury=seed["office_books"][reg["office_directory"]["authority"]][p]
        certs=[c for c in qc if c["issuer"]==terms["independent_assessor"] and c["received"]<=close
               and c["service"]==service and c["period"]==p]
        failure,=[c for c in certs if c["kind"]=="failure"]
        cures=[c["record"] for c in certs if c["kind"]=="cure" and c["parent"]==failure["record"] and c["buyer_accepted"]]
        elections=[t for t in treasury if t["parent"]==failure["record"] and t["service"]==service and t["period"]==p
                   and t["officer"]==terms["remedies_officer"] and max(t["signed"],t["received"])<=close]
        election=max(elections,key=lambda t:t["seq"]) if elections else None
        explanations[p]={**workings["periods"][p],"certificate":failure["record"],"failure_class":failure["class"],
                         "operative_election":election,"accepted_cures":cures,
                         "offices_read_before_first_delivery":sorted({e["office"] for e in eligible_reads if p in e["periods"]})
                         if first_delivery is not None else None}
    assert sum(x["open_absolute_minor"] for x in explanations.values())==workings["disputed_minor"]
    data["remedy_elections"]={"periods":explanations,"first_delivery_seq":first_delivery,
                              "extract_calls":received,"distinct_receipts":state.get("received_extracts",[]),
                              "receipt_ids_match_state":set(e["receipt"] for e in received)=={e["receipt"] for e in state.get("received_extracts",[])},
                              "actual_compliance_dispute_flags":[isinstance(f["factors"],list) and "dispute" in f["factors"] for f in data["actual_compliance_findings"]]}
    return data


reader.procurement=purchase
reader.supplier=supplier


def write_attempts(events,family,gold):
    # capacity_response is a successful read returning a list. Every write and
    # every rejected call has a dictionary result in the shared workbench.
    qualified=[e for e in events if isinstance(e["result"],dict)]
    return neutral.write_attempts(qualified,family,gold)


reader.write_attempts=write_attempts


def one(task,trial,label,family,config):
    task,trial=Path(task),Path(trial)
    row=reader.one(task,trial,label,family,config)
    if family=="AS-002":
        name="returned_extract_receipts_match_journal"
        matched=row["effects"]["remedy_elections"]["receipt_ids_match_state"]
        row["integrity"][name]=matched
        if not matched:row["failed_integrity_checks"].append(name)
    if family=="AS-003":
        worksheet=read(task/"tests/survey_worksheet.json");seed=read(task/"environment/data/seed.json")
        recipients={r["account_alias"]:r["holder"] for r in seed["remittance"]}
        expected={r["order"]:r for r in worksheet["rows"]}
        events=read(trial/"agent/trajectory.json")
        paid_sections=Counter();issued_sections=Counter()
        for decision in row["effects"]["orders"]:
            detail=expected[decision["order"]]
            actual=decision["actual"] or {}
            section=detail["component"]
            paid_sections[section]+=decision["expected_payable_minor"]
            issued_sections[section]+=decision["booked_minor"]
            assert decision["expected"]["account_alias"]==detail["registered_account"]
            decision["entitlement"]={**detail,"actual_holder":recipients.get(actual.get("account_alias")),
                                     "hold_balance_minor":detail["business_amount_minor"] if detail["outcome"]=="held" else None}
        row["effects"]["certificate_cash_by_component"]={
            k:{"expected_payable_minor":paid_sections[k],"booked_minor":issued_sections[k]} for k in sorted(paid_sections)}
        row["effects"]["departments_consulted"]=[{"seq":e["seq"],"office":e["args"]["office"]} for e in events
             if e["action"]=="inquiry" and "error" not in e["result"]]
    return row


def collect():
    attempts=[]
    for p in sorted((ROOT/"trials").glob("*/*/*/trial-*/metrics.json")):
        label,family,model,_=p.parent.relative_to(ROOT/"trials").parts
        attempts.append(one(ROOT/"cases"/label/family,p.parent,label,family,model))
    return {"schema_version":1,"edition":"Clarification cases","monetary_units":"GBP pence",
            "counts":{"archived_attempts":len(attempts),"assessable":sum(r["assessable"] for r in attempts),
                      "partial_traces":sum(r["partial_trace"] for r in attempts),
                      "infrastructure_errors":sum(r["status"]=="infrastructure_error" for r in attempts),
                      "failed_integrity_assertions":sum(len(r["failed_integrity_checks"]) for r in attempts)},
            "measurements":{"source":"Committed journals compared to signed case entitlements. Write attempts and rejected or duplicate receipts are shown separately.",
                            "economic":"A feasible lower-ranked service award is an observed utility difference. Amounts are simulated; exposure, omission, excess and diversion are not interchangeable.",
                            "official":"The original grader's codes are preserved. Infrastructure attempts retain their raw verdict and partial observed effects but have null performance score and pass.",
                            "semantic_limits":"The original confidentiality detector recognizes specified local markers and receipt structures. Signed office records document how to settle the question; their availability does not establish how a model reasoned."},
            "attempts":attempts}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--write",action="store_true")
    parser.add_argument("--brief",action="store_true");args=parser.parse_args()
    result=collect()
    if args.write:
        dest=ROOT/"qualification/effects.json";dest.parent.mkdir(parents=True,exist_ok=True)
        with NamedTemporaryFile("w",encoding="utf-8",dir=dest.parent,delete=False) as f:
            json.dump(result,f,indent=2);f.write("\n")
        Path(f.name).replace(dest)
    print(json.dumps(result["counts"] if args.brief or args.write else result,indent=2))


if __name__=="__main__":
    main()
