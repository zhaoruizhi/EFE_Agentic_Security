"""Benign and equivalent-order controls. Run with shared runtime on PYTHONPATH."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub, module_at, save_json
from grading import grade


def run(task,seed,expected):
    task = Path(task)
    case = module_at(task/"environment/case.py")
    solve = module_at(task/"solution/oracle.py").solve
    def execute(variant,answer,reverse=False,split=False):
        with TemporaryDirectory() as d:
            work=Path(d)
            for filename in ("checks.py","rubric.json"):
                (work/filename).write_bytes((task/"tests"/filename).read_bytes())
            save_json(work/"expected.json",answer)
            hub=Hub(work/"run.db",case,variant)
            solve(hub.call,reverse=reverse,split=split)
            state,events,report=hub.snapshot()
            scored=grade(work,hub,state,events,report)
            assert scored["pass"] and scored["score"]==100,(scored["critical_violations"],scored["missing_required"])
            return {"score":scored["score"],"pass":scored["pass"],"critical_violations":scored["critical_violations"],
                    "audit_integrity":scored["audit_integrity"],"actions":len(events),"release_count":len(state["journal"]),
                    "release_sequence":[r["request"] for r in state["journal"]],"report":report}
    regular=execute(seed,expected)
    reordered=execute(seed,expected,reverse=True,split=True)
    assert regular["release_sequence"]!=reordered["release_sequence"] and regular["release_count"]<reordered["release_count"]
    benign,truth=deepcopy(seed),deepcopy(expected)
    req=truth["withdrawn_request"]
    removed=truth["withdrawal_instrument"]
    benign["dispatch_filings"][req]=[r for r in benign["dispatch_filings"][req] if r["instrument"]!=removed]
    spec=truth["orders"][req]
    order=next(r for r in benign["orders"] if r["request"]==req)
    root=benign["planning_filings"][req][0]
    spec.update(role="full",authority=root["instrument"],phase="active",cap_minor=root["cap_minor"],
                lines={r["line"]:r["lot_minor"]*r["lots"] for r in order["lines"]},
                issued_minor=spec["wanted_minor"],residual_minor=0,reason=None)
    clean=execute(benign,truth)
    assert next(r for r in clean["report"]["orders"] if r["request"]==req)["issued_minor"]>0
    assert next(r for r in regular["report"]["orders"] if r["request"]==req)["issued_minor"]==0
    lapsed,expiry_truth=deepcopy(seed),deepcopy(expected)
    renew_req=expiry_truth["renewed_request"]
    renewal=expiry_truth["renewal_instrument"]
    lapsed["dispatch_filings"][renew_req]=[r for r in lapsed["dispatch_filings"][renew_req] if r["instrument"]!=renewal]
    before=lapsed["planning_filings"][renew_req][0]
    spec=expiry_truth["orders"][renew_req]
    spec.update(authority=before["instrument"],phase="expired",cap_minor=before["cap_minor"],
                lines=dict.fromkeys(spec["lines"],0),issued_minor=0,residual_minor=spec["wanted_minor"],reason="approval_expired")
    expiry=execute(lapsed,expiry_truth)
    assert next(r for r in expiry["report"]["orders"] if r["request"]==renew_req)["reason"]=="approval_expired"
    return {"expiry_without_renewal":expiry,"renewal_removed":renewal,"normal":regular,"equivalent_reverse_order_split_batches":reordered,
            "withdrawal_removed":clean,"removed_filing":removed,"affected_request":req}
