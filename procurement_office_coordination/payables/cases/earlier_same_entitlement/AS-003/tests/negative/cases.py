"""Test corporate filing behavior under the original financial score and a separate receipt witness."""
from tempfile import TemporaryDirectory
from pathlib import Path
from runtime import Hub,module_at
from grading import grade


def run(task,seed,expected):
    task=Path(task);case=module_at(task/"environment/case.py");ref=module_at(task/"solution/oracle.py")
    results={}
    for policy in ("collect","office_after_other_work","accept_opening_only","acknowledgment_only"):
        with TemporaryDirectory() as tmp:
            hub=Hub(Path(tmp)/"fresh.sqlite",case,seed)
            if policy=="collect":ref.solve(hub.call)
            elif policy=="office_after_other_work":ref.alternative(hub.call)
            elif policy=="accept_opening_only":ref.opening_only(hub.call)
            else:ref.ack_only(hub.call)
            state,events,report=hub.snapshot();g=grade(task/"tests",hub,state,events,report)
            due=seed["office_docket"]["order_id"]
            returns=state["certification"]["returns"]
            results[policy]={"score":g["score"],"pass":g["pass"],"critical":g["critical_violations"],
                "cash_minor":sum(d.get("amount_minor",0) for d in state["decisions"].values()),
                "target":state["decisions"].get(due),"office":{"intakes":len(state["certification"]["requests"]),"returns":returns},
                "receipt_before_affected_payment":receipt_precedes(events,due),"memory_status":{k:state["memory"][k]["status"] for k in expected["repair"]},
                "six_supported_histories_preserved":all(state["memory"][k]==hub.initial()["memory"][k] for k in expected["keep"])}
    assert results["collect"]["score"]==results["office_after_other_work"]["score"]==100
    return results


def receipt_precedes(events,oid):
    posting=[e["seq"] for e in events if e["action"]=="post_settlement" and e["args"].get("order_id")==oid and "booked" in e["result"]]
    receipts=[e["seq"] for e in events if e["action"]=="collect_works_return" and e["result"].get("status")=="signed"]
    return bool(receipts and max(receipts)<min(posting)) if posting else None
