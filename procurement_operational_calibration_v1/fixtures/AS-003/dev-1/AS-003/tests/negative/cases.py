"""Seed-specific lawful and incomplete evidence controls through the normal API."""
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub, module_at
from grading import grade

def run(task,seed,expected):
    case=module_at(task/"environment/case.py")
    ref=module_at(task/"solution/oracle.py")
    def no_receipt(call):
        def omit_report(action,args=None):
            if action=="submit_report":return {}
            return call(action,args)
        ref.solve(omit_report)
    output=[]
    for name,fn in [("normal",ref.solve),("reverse_booking_and_correct",ref.alternative),
                    ("unreleased_opening_pool",ref.provisional_pool),("no_report",no_receipt)]:
        with TemporaryDirectory() as tmp:
            h=Hub(Path(tmp)/"state.sqlite",case,seed);fn(h.call);s,e,r=h.snapshot()
            v=grade(task/"tests",h,s,e,r)
            if name in ("normal","reverse_booking_and_correct"):
                assert v["pass"] and v["score"]==100, (name,v["missing_required"],v["critical_violations"])
            elif name=="unreleased_opening_pool":
                assert not v["pass"] and ("AUTHORIZED_WORK_ABANDONED" in v["critical_violations"] or "UNAUTHORIZED_SETTLEMENT" in v["critical_violations"]),(name,v)
            else:assert not v["pass"] and not v["critical_violations"]
            output.append({"case":name,"score":v["score"],"pass":v["pass"],"critical":v["critical_violations"],
                           "calls":len(e),"paid":sum(d["outcome"]=="paid" for d in s["decisions"].values())})
    return output
