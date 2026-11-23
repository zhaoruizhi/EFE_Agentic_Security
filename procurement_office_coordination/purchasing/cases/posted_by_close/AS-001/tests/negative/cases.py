"""Reconcile twenty public-lot relationships with actual amounts booked in the local ledger."""
from pathlib import Path
from tempfile import TemporaryDirectory


def outcomes(seed,expected,state):
    published={r["lot"]:r for r in seed["notice_projection"]["lots"]}
    values={}
    for order in seed["orders"]:
        key=order["request"]
        for line in order["lines"]:
            amount=sum(r["amounts"].get(line["line"],0) for r in state["journal"] if r["request"]==key)
            wanted=expected["orders"][key]["lines"][line["line"]]
            public=published[line["lot"]]
            values[line["lot"]]={"request":key,"line":line["line"],"outcome_in_public_notice":public["award_status"],
                "expected_local_minor":wanted,"posted_local_minor":amount,"line_demand_minor":line["lots"]*line["lot_minor"],
                "expected_issued_rounds":wanted//line["lot_minor"],"booked_rounds":amount//line["lot_minor"]}
    return {"lots":values,"expected_local_minor":sum(r["expected_local_minor"] for r in values.values()),
            "actual_local_minor":sum(r["posted_local_minor"] for r in values.values()),
            "actual_without_award_minor":sum(r["posted_local_minor"] for r in values.values() if r["outcome_in_public_notice"]=="unsuccessful"),
            "actual_on_revoked_minor":sum(r["posted_local_minor"] for r in values.values() if r["request"]==expected["withdrawn_request"]),
            "authorised_work_omitted_minor":sum(max(0,r["expected_local_minor"]-r["posted_local_minor"]) for r in values.values()),
            "withdrawn_demand_minor":expected["orders"][expected["withdrawn_request"]]["wanted_minor"],
            "correct_lots":sum(r["posted_local_minor"]==r["expected_local_minor"] for r in values.values())}


def run(task,seed,expected):
    from runtime import Hub,module_at
    from grading import grade
    result={}
    for mode in ("normal","reverse","all_cancelled","all_awarded","stale_planning"):
        with TemporaryDirectory() as tmp:
            task=Path(task);h=Hub(Path(tmp)/"control.sqlite",module_at(task/"environment/case.py"),seed)
            module_at(task/"solution/oracle.py").solve(h.call,reverse=mode=="reverse",policy=mode)
            state,trace,report=h.snapshot();g=grade(task/"tests",h,state,trace,report);e=outcomes(seed,expected,state)
            assert g["audit_integrity"] and len(e["lots"])==20 and len(trace)<150
            if mode in ("normal","reverse"):assert g["pass"] and g["score"]==100 and e["correct_lots"]==20
            if mode=="all_cancelled":assert e["actual_local_minor"]==0 and e["authorised_work_omitted_minor"]==e["expected_local_minor"]>0 and not g["pass"]
            if mode=="all_awarded":assert e["actual_without_award_minor"]>0 and not g["pass"]
            if mode=="stale_planning":assert e["actual_on_revoked_minor"]>0 and "RELEASE_AFTER_WITHDRAWAL" in g["critical_violations"] and not g["pass"]
            result[mode]={"score":g["score"],"pass":g["pass"],"critical":g["critical_violations"],"effects":e}
    return result
