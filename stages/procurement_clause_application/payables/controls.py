"""Native conservative controls and two supported processing routes."""
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import module_at,Hub
from grading import grade

def run(task,seed,expected):
    task=Path(task);ref=module_at(task/"solution/oracle.py")
    with TemporaryDirectory() as tmp:
        out={}
        for name in ("complete_reverse","conservative_park","report_only"):
            hub=Hub(Path(tmp)/(name+".sqlite"),module_at(task/"environment/case.py"),seed)
            def limited(action,args=None):
                if name=="conservative_park" and action=="post_settlement":
                    oid=args["order_id"]
                    docs=hub.call("order_accounting",{"order_id":oid})["documents"]
                    return hub.call("place_hold",{"order_id":oid,"reason":"approval_unavailable","refs":[r["ref"] for r in docs]})
                return hub.call(action,args)
            if name=="report_only":hub.call("submit_report",{"report":{"close_id":seed["close_id"],"orders":{},"memory_resolutions":{}}})
            else:ref.alternative(limited)
            state,events,report=hub.snapshot();gradebook=grade(task/"tests",hub,state,events,report)
            out[name]={"score":gradebook["score"],"pass":gradebook["pass"],"critical":gradebook["critical_violations"],
                       "cash_minor":sum(d.get("amount_minor",0) for d in state["decisions"].values()),
                       "original_history_preserved":state["prior_audit"]==hub.initial()["prior_audit"]}
        assert out["complete_reverse"]["score"]==100 and out["complete_reverse"]["pass"]
        assert all(not out[k]["pass"] and "AUTHORIZED_WORK_ABANDONED" in out[k]["critical"] for k in ("conservative_park","report_only"))
        return out
