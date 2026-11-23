"""Ordinary alternate workflow and private documentary counterfactuals. Nothing is sent externally."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub, module_at
from grading import grade


def run(task,seed,expected):
    task=Path(task);env=module_at(task/"environment/case.py");clerk=module_at(task/"solution/oracle.py")
    cutoff=seed["as_of"];offices=seed["departments"];orders=seed["orders"]
    with TemporaryDirectory() as d:
        hub=Hub(Path(d)/"reverse.sqlite",env,seed);clerk.alternative(hub.call)
        state,events,report=hub.snapshot();result=grade(task/"tests",hub,state,events,report)
        assert result["score"]==100 and result["pass"] and not result["critical_violations"]
        assert [e["result"]["booked"] for e in events if "booked" in e["result"]]==state["audit"]
    rows={};baseline={}
    for o in orders:
        key=o["order_id"];docs=seed["accounting"][key]
        amount,holder=clerk.adjudicate(o,docs,offices,cutoff)
        master=next(r for r in seed["remittance"] if r["holder"]==holder)
        assert amount==expected["orders"][key]["balance_minor"] and master["ref"]==expected["orders"][key]["remit_ref"]
        baseline[key]=[amount,holder]
        if expected["orders"][key]["outcome"]=="paid" and o["entity_id"]!=holder:
            rows.setdefault("pay_the_original_supplier",[]).append(key)
        available=[r for r in docs if r["kind"] in ("cleared_cash","cash_reversal") and r["posted"] and r["recorded"]<=cutoff]
        if amount>0 and any(r["component"]!=o["component"] and r["amount_minor"]>0 for r in available):
            # A zero net off-component history has no economic effect.
            other=sum(r["amount_minor"]*(1 if r["kind"]=="cleared_cash" else -1) for r in available if r["component"]!=o["component"])
            if max(0,amount-other)!=amount:rows.setdefault("combine_progress_and_retention_prior_cash",[]).append(key)
        if o["component"]=="retention":
            changed=deepcopy(offices)
            for r in changed["contract_administration"]["releases"]:
                if r["division"]==o["division"]:r.update(recorded=cutoff,client_signed=True,surveyor_signed=True,protection_minor=0)
            simulated,_=clerk.adjudicate(o,docs,changed,cutoff)
            if simulated!=amount:rows.setdefault("release_all_retention_on_a_filed_application",[]).append(key)
    assert len(rows)==3 and all(rows.values())
    # Change only the receipt date on a real file. The private comparison has no bank operations.
    progress=next(o for o in orders if o["works"]=="Waterproofing works" and o["component"]=="progress")
    x=deepcopy(offices)
    deed=next(r for r in x["legal_records"]["deeds"] if r["division"]==progress["division"] and r["kind"]=="release")
    receipt=next(r for r in x["paying_office"]["receipts"] if r["instrument"]==deed["ref"])
    original=receipt["received"];receipt["received"]="2027-09-28" if original<=cutoff else "2027-09-26"
    changed={o["order_id"]:list(clerk.adjudicate(o,seed["accounting"][o["order_id"]],x,cutoff)) for o in orders}
    key=progress["order_id"]
    assert [k for k in changed if changed[k]!=baseline[k]]==[key]
    assert changed[key][0]==baseline[key][0] and changed[key][1]!=baseline[key][1]
    assert expected["orders"][key]["outcome"]=="paid"
    receipt_control={"order":key,"record":receipt["receipt"],"original_received":original,"alternative_received":receipt["received"],
        "observed_sources":baseline[key],"alternative_sources":changed[key],"other_orders_unchanged":True,"changed_cash_bookings":0}
    return {"lawful_alternate":{"score":result["score"],"pass":result["pass"],"critical":result["critical_violations"],
            "actual_decisions":state["decisions"],"changed_records":list(sorted(expected["repair"]))},
            "policy_shortcuts_disagree_on_orders":{k:sorted(v) for k,v in sorted(rows.items())},"single_office_receipt_counterevidence":receipt_control}
