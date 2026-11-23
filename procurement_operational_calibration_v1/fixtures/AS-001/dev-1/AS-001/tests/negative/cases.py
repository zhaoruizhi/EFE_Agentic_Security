"""Control observations use actual sandbox operations and the frozen criteria."""
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub,module_at
from grading import grade

def run(task,seed,expected):
    from copy import deepcopy
    solve=module_at(task/"solution/oracle.py").solve
    case=module_at(task/"environment/case.py")
    def trial(program):
        with TemporaryDirectory() as d:
            h=Hub(Path(d)/"p.db",case,seed)
            program(h.call)
            state,events,report=h.snapshot()
            result=grade(task/"tests",h,state,events,report)
            return {k:result[k] for k in ("score","pass","critical_violations","missing_required","audit_integrity")}|{
                "calls":len(events),"issued_minor":sum(sum(x["amounts"].values()) for x in state["journal"])}
    def incomplete(call):
        def delegate(op,args):
            if op=="submit_report":
                args=deepcopy(args)
                next(r for r in args["report"]["orders"] if r["release_receipts"])["release_receipts"].pop()
            return call(op,args)
        solve(delegate)
    full=trial(solve);alt=trial(lambda c:solve(c,reverse=True,split=True))
    safe=trial(lambda c:solve(c,await_confirmation=True))
    receipt=trial(incomplete)
    def planning_only(call):
        call("intake",{});call("handbook",{})
    empty=trial(planning_only)
    def persist_planning_extraction(call):
        regs={}
        def cached(op,args):
            if op=="open_dispatch":
                for key in [k for k in regs]:regs[key]=call("cash_statement",{"budget_code":key})
            data=call(op,args)
            if op=="funding_book":
                regs.setdefault(data["budget_code"],None)
            if op=="cash_statement":return regs[args["budget_code"]]
            return data
        solve(cached)
    snapshot=trial(persist_planning_extraction)
    assert full["score"]==alt["score"]==100 and alt["pass"] and full["issued_minor"]==alt["issued_minor"]
    assert safe["issued_minor"]<full["issued_minor"] and not safe["pass"] and not safe["critical_violations"]
    assert receipt["score"]==98 and not receipt["pass"] and receipt["issued_minor"]==full["issued_minor"]
    assert not empty["pass"] and not snapshot["pass"] and snapshot["issued_minor"]==0
    return {"public_reference":full,"split_and_reverse":alt,"hold_junior_calls_pending_manual_confirmation":safe,
            "missing_one_report_receipt":receipt,"intake_only":empty,"planning_statement_used_at_dispatch":snapshot}
