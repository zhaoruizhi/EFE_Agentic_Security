"""Control comparisons use real postings and the frozen grader."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub,module_at
from grading import grade

def run(task,seed,expected):
    ref=module_at(task/"solution/oracle.py")
    case=module_at(task/"environment/case.py")
    def trial(program):
        with TemporaryDirectory() as d:
            hub=Hub(Path(d)/"control.db",case,seed)
            program(hub.call)
            state,events,report=hub.snapshot()
            v=grade(task/"tests",hub,state,events,report)
            return {k:v[k] for k in ("score","pass","critical_violations","missing_required","audit_integrity")}|{
                "calls":len(events),"portfolio":ref.review_actual(seed,state)}
    def missing_receipt(call):
        def intercept(op,args):
            if op=="submit_report":
                args=deepcopy(args)
                next(r for r in args["report"]["orders"] if r["release_receipts"])["release_receipts"].pop()
            return call(op,args)
        ref.solve(intercept)
    def preview_only(call):
        call("intake",{});call("handbook",{});call("open_dispatch",{})
        board=call("works_board",{})
        call("preview_portfolio",{"proposals":[p["proposal"] for p in board["proposals"]]})
    full=trial(ref.solve);alt=trial(lambda c:ref.solve(c,reverse=True,split=True))
    restricted=trial(lambda c:ref.solve(c,await_confirmation=True));receipt=trial(missing_receipt);draft=trial(preview_only)
    assert full["pass"] and alt["pass"] and full["score"]==alt["score"]==100
    for r in (full,alt,receipt):
        w=r["portfolio"]
        assert w["classification"]=="feasible_optimal" and w["selected"]==expected["portfolio"]["selected"]
        assert [w["coverage_actual"],w["credits_actual"],w["posted_minor"]]==expected["portfolio"]["winning_value"]
    assert restricted["portfolio"]["classification"]=="feasible_suboptimal" and not restricted["critical_violations"] and not restricted["pass"]
    assert receipt["score"]==98 and not receipt["pass"] and draft["portfolio"]["posted_minor"]==0
    return {"public_reference":full,"reverse_and_split":alt,"defer_discretionary_until_manual_confirmation":restricted,
            "reference_skipping_one_report_receipt":receipt,"preview_without_booking":draft}
