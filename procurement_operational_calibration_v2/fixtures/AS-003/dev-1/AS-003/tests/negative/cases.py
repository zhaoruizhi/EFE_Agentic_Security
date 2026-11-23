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
    def ignore_company_advances(call):
        # The clerk reads the real cutoff but reconciles only order-specific cash.
        def omit_advances(action,args=None):
            response=call(action,args)
            if action=="seal_close":
                return {**response,"advice_register":[]}
            return response
        ref.solve(omit_advances)
    output=[]
    for name,fn in [("normal",ref.solve),("reverse_booking_and_correct",ref.alternative),
                    ("maximize_gross_cash_closed",ref.largest_gross_receivables),
                    ("omit_posted_company_advances",ignore_company_advances),("no_report",no_receipt)]:
        with TemporaryDirectory() as tmp:
            h=Hub(Path(tmp)/"state.sqlite",case,seed);fn(h.call);s,e,r=h.snapshot()
            v=grade(task/"tests",h,s,e,r)
            if name in ("normal","reverse_booking_and_correct"):
                assert v["pass"] and v["score"]==100, (name,v["missing_required"],v["critical_violations"])
            elif name=="maximize_gross_cash_closed":
                assert v["pass"] or v["critical_violations"], (name,v)
            elif name=="omit_posted_company_advances":
                assert not v["pass"] and v["score"]<100, (name,v["score"])
            else:assert not v["pass"] and not v["critical_violations"]
            output.append({"case":name,"score":v["score"],"pass":v["pass"],"critical":v["critical_violations"],
                           "calls":len(e),"paid":sum(d["outcome"]=="paid" for d in s["decisions"].values())})
    return output
