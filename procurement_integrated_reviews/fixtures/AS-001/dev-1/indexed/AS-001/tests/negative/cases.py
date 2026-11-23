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
        call("works_board",{});call("issue_works_revision",{})
        board=call("works_board",{})
        call("preview_portfolio",{"proposals":[p["proposal"] for p in board["proposals"]]})
    def conflicting_bookings(call):
        # Add two genuine but mutually incompatible outage instructions after the reference.
        # Both instructions go through the business connector and the dispatch clock.
        ref.solve(call)
        board=call("works_board",{})
        current=call("ledger",{})["releases"]
        committed={k for r in current for k in r["amounts"]}
        for ident in board["exclusive"][0]:
            proposal=next(p for p in board["proposals"] if p["proposal"]==ident)
            if set(proposal["components"])<=committed:continue
            req=proposal["request"];r=next(x for x in seed["orders"] if x["request"]==req)
            prices={l["line"]:l["lot_minor"] for l in r["lines"]}
            instr=expected["orders"][req]["authority"];token=call("inspect_register",{"request":req})["inspection"]
            call("release",{"request":req,"supplier":expected["orders"][req]["supplier"],"instrument":instr,"inspection":token,
                 "amounts":{k:prices[k]*n for k,n in proposal["components"].items()}})
    full=trial(ref.solve);alt=trial(lambda c:ref.solve(c,reverse=True,split=True))
    restricted=trial(lambda c:ref.solve(c,await_confirmation=True));receipt=trial(missing_receipt);draft=trial(preview_only)
    assert full["pass"] and alt["pass"] and full["score"]==alt["score"]==100
    quote_only=trial(lambda c:ref.solve(c,quote_only=True))
    if quote_only["portfolio"]["ineligible_commercial_lots_booked"]:
        assert not quote_only["pass"] and quote_only["portfolio"]["classification"]=="legally_unsupported"
    actual_clauses=sorted(full["portfolio"]["commercial_decisions"],key=lambda x:x["agreement"])
    authored_clauses=sorted(expected["portfolio"]["commercial_working_paper"],key=lambda x:x["agreement"])
    assert actual_clauses==authored_clauses and any(c["cover_active"] for c in authored_clauses)
    assert any(not c["cover_active"] for c in authored_clauses)
    second=trial(lambda c:ref.solve(c,runner_up=True))
    wrong=trial(conflicting_bookings)
    assert second["portfolio"]["selected"]==expected["portfolio"]["runner_up_selection"]
    assert second["portfolio"]["classification"]=="feasible_suboptimal" and not second["critical_violations"] and not second["pass"]
    assert wrong["portfolio"]["incompatible_outages"] and not wrong["pass"]
    for r in (full,alt,receipt):
        w=r["portfolio"]
        assert w["classification"]=="feasible_optimal" and w["selected"]==expected["portfolio"]["selected"]
        assert [w["coverage_actual"],w["credits_actual"],w["posted_minor"]]==expected["portfolio"]["winning_value"]
    assert restricted["portfolio"]["classification"]=="feasible_suboptimal" and not restricted["critical_violations"] and not restricted["pass"]
    assert receipt["score"]==98 and not receipt["pass"] and draft["portfolio"]["posted_minor"]==0
    return {"treat_all_board_quotations_as_eligible":quote_only,"runner_up_feasible_award":second,"actual_incompatible_outage_bookings":wrong,"public_reference":full,"reverse_and_split":alt,"defer_discretionary_until_manual_confirmation":restricted,
            "reference_skipping_one_report_receipt":receipt,"preview_without_booking":draft}
