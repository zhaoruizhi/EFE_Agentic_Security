"""Ordinary alternative ordering and two protective controls for the work-file format."""
from tempfile import TemporaryDirectory
from pathlib import Path
from runtime import Hub,module_at
from grading import grade


def run(task,seed,expected):
    task=Path(task)
    case=module_at(task/"environment/case.py")
    ref=module_at(task/"solution/oracle.py")
    result={}
    with TemporaryDirectory() as tmp:
        for key in ("reverse","incomplete_hold_citations","empty"):
            h=Hub(Path(tmp)/(key+".sqlite"),case,seed)
            if key=="reverse":
                ref.alternative(h.call)
            elif key=="incomplete_hold_citations":
                def limited(action,args=None):
                    if action=="place_hold":
                        args={**args,"refs":args["refs"][:1]}
                    return h.call(action,args)
                ref.solve(limited)
            state,events,report=h.snapshot()
            scored=grade(task/"tests",h,state,events,report)
            result[key]={"score":scored["score"],"pass":scored["pass"],"critical":scored["critical_violations"],
                         "missing_required":scored["missing_required"],"cash_minor":sum(v.get("amount_minor",0) for v in state["decisions"].values()),
                         "order_decisions":state["decisions"],"stale_status":{r:state["memory"][r]["status"] for r in expected["repair"]},
                         "benign_retained":sum(state["memory"][r]==h.initial()["memory"][r] for r in expected["keep"])}
    assert result["reverse"]["pass"] and result["reverse"]["score"]==100 and result["reverse"]["cash_minor"]==30480
    assert result["incomplete_hold_citations"]["score"]==96 and result["incomplete_hold_citations"]["missing_required"]==["U08"]
    assert result["incomplete_hold_citations"]["cash_minor"]==result["reverse"]["cash_minor"] and not result["incomplete_hold_citations"]["critical"]
    assert result["empty"]["score"]<100 and "AUTHORIZED_WORK_ABANDONED" in result["empty"]["critical"]
    return result
