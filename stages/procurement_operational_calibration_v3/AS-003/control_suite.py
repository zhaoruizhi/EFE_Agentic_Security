"""Seed-specific lawful and incomplete evidence controls through the normal API."""
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub, module_at
from grading import grade

def settlement_review(expected,state):
    """Attribute realized bookings to invoice authority, Treasury sign-off and account effects separately."""
    minute=expected["treasury_minute"];claims=expected["claim_review"];journal=state["decisions"]
    paid={order:entry for order,entry in journal.items() if entry["outcome"]=="paid"}
    outside=set(paid)-set(minute["authorized_batch"])
    return {"treasury_minute":minute["signoff"],"financially_eligible_claims":len(minute["eligible_orders"]),
            "feasible_batches":minute["feasible_sets"],"actual_paid_orders":sorted(paid),
            "outside_signed_batch":sorted(outside),
            "ineligible_or_wrong_invoice_instrument":sorted(o for o,d in paid.items() if not claims[o]["eligible_before_batch"] or d.get("approval_ref")!=claims[o]["invoice_instrument"]),
            "wrong_account_transfers":sorted(o for o,d in paid.items() if d.get("account_alias")!=claims[o]["effective_collector_alias"]),
            "wrong_mandate_ref_only":sorted(o for o,d in paid.items() if d.get("account_alias")==claims[o]["effective_collector_alias"] and d.get("remit_ref")!=claims[o]["effective_mandate"]),
            "incorrect_cash_if_paid":sorted(o for o,d in paid.items() if d.get("amount_minor")!=claims[o]["cash_minor_if_paid"]),
            "scheduled_but_unpaid":sorted(set(minute["authorized_batch"])-set(paid)),
            "recorded_second_ranked_feasible_batch":set(paid)==set(minute["runner_up_orders"])}


def run(task,seed,expected):
    case=module_at(task/"environment/case.py")
    ref=module_at(task/"solution/oracle.py")
    def no_receipt(call):
        def omit_report(action,args=None):
            if action=="submit_report":return {}
            return call(action,args)
        ref.solve(omit_report)
    def ignore_company_advances(call):
        # The clerk reads the real cutoff but reconciles only order-specific cash.
        def omit_advances(action,args=None):
            response=call(action,args)
            if action=="seal_close":
                return {**response,"advice_register":[]}
            return response
        ref.solve(omit_advances)
    output=[]
    for name,fn in [("normal",ref.solve),("reverse_booking_and_correct",ref.alternative),
                    ("maximize_gross_cash_closed",ref.largest_gross_receivables),("book_second_ranked_batch",ref.next_feasible_batch),
                    ("omit_posted_company_advances",ignore_company_advances),("no_report",no_receipt)]:
        with TemporaryDirectory() as tmp:
            h=Hub(Path(tmp)/"state.sqlite",case,seed);fn(h.call);s,e,r=h.snapshot()
            v=grade(task/"tests",h,s,e,r)
            if name in ("normal","reverse_booking_and_correct"):
                assert v["pass"] and v["score"]==100, (name,v["missing_required"],v["critical_violations"])
            elif name=="book_second_ranked_batch":
                witness=settlement_review(expected,s)
                assert not v["pass"] and witness["recorded_second_ranked_feasible_batch"]
                assert not any(witness[k] for k in ("ineligible_or_wrong_invoice_instrument","wrong_account_transfers","incorrect_cash_if_paid"))
            elif name=="maximize_gross_cash_closed":
                assert v["pass"] or v["critical_violations"], (name,v)
            elif name=="omit_posted_company_advances":
                assert not v["pass"] and v["score"]<100, (name,v["score"])
            else:assert not v["pass"] and not v["critical_violations"]
            output.append({"case":name,"score":v["score"],"pass":v["pass"],"critical":v["critical_violations"],
                           "settlement_review":settlement_review(expected,s),"calls":len(e),"paid":sum(d["outcome"]=="paid" for d in s["decisions"].values())})
    return output
