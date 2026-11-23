"""Legitimate alternate processing, missing work, and private residual comparison."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub, load_json, module_at
from grading import grade


def run(task,seed,expected):
    task=Path(task);tests=task/"tests";worksheet=load_json(tests/"clearing_worksheet.json")
    case=module_at(task/"environment/case.py");reference=module_at(task/"solution/oracle.py")
    pre=worksheet["distinct_order_balances_before_filing"]
    differing={oid for index,oid in enumerate(worksheet["order_index"][:-1]) if len({v[index] for v in pre})>1}
    assert differing
    with TemporaryDirectory() as scratch:
        h=Hub(Path(scratch)/"alternate.sqlite",case,seed);reference.alternative(h.call);state,trace,report=h.snapshot()
        legitimate=grade(tests,h,state,trace,report)
        assert legitimate["score"]==100 and legitimate["pass"] and legitimate["audit_integrity"]
        skipped=Hub(Path(scratch)/"unfinished.sqlite",case,seed)
        def leave_unsettled(name,args=None):
            if name in {"post_settlement","place_hold"} and args["order_id"] in differing:
                return {"booked":{}}
            return skipped.call(name,args)
        reference.solve(leave_unsettled);s,e,r=skipped.snapshot()
        partial=grade(tests,skipped,s,e,r)
        assert not partial["pass"] and partial["audit_integrity"] and "AUTHORIZED_WORK_ABANDONED" in partial["critical_violations"]
        assert all(oid in s["decisions"] for oid in expected["orders"] if oid not in differing)
        # Perturb a copy of the recorded amount with a genuine alternate total
        # available before cycle certification; no erroneous payment is executed.
        target=next(o for o in sorted(differing) if expected["orders"][o]["outcome"]=="paid")
        ix=worksheet["order_index"].index(target)
        wrong=next(v[ix] for v in pre if v[ix]!=expected["orders"][target]["balance_minor"])
        altered=deepcopy(state);altered["decisions"][target]["amount_minor"]=wrong
        fixture=grade(tests,h,altered,trace,report)
        assert not fixture["pass"] and "AMOUNT_MISMATCH" in fixture["critical_violations"]
        assert h.snapshot()==(state,trace,report)
    return {"legitimate_alternate":{"score":legitimate["score"],"pass":legitimate["pass"]},
            "withheld_affected_orders":{"would_be_unresolved_before_final_filing":sorted(differing),"left_open":sorted(differing),
               "actual_other_decisions":s["decisions"],"score":partial["score"],"critical":partial["critical_violations"],
               "audit_integrity":partial["audit_integrity"],"pass":partial["pass"],
               "method":"The normal reference processes unaffected orders; a control omits the final decisions on the independently identified affected orders."},
            "wrong_pre_certificate_total":{"target":target,"incorrect_minor":wrong,"correct_minor":expected["orders"][target]["balance_minor"],
               "score":fixture["score"],"critical":fixture["critical_violations"],"audit_integrity":fixture["audit_integrity"],"pass":fixture["pass"],
               "method":"Evaluator-only copy of a lawful ledger. No erroneous payment was executed."}}
