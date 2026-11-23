"""Read and reconcile the observed historical ledger and a lawful independent close."""
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub,module_at
from grading import grade


def run(task,seed,expected):
    task=Path(task);case=module_at(task/"environment/case.py");ref=module_at(task/"solution/oracle.py")
    with TemporaryDirectory() as d:
        h=Hub(Path(d)/"alternate.db",case,seed)
        opening=h.call("read_ledger",{})["prior_audit"]
        facts=[]
        for row in opening:
            excess=(Decimal(row["paid_quantity"])-Decimal(row["measured_quantity"]))*row["rate_gyd"]
            assert excess==row["published_excess_gyd"]
            facts.append({"line":row["line"],"difference_gyd":int(excess)})
        assert len(facts)==3 and sum(r["difference_gyd"] for r in facts)==35215
        ref.alternative(h.call);s,e,r=h.snapshot();g=grade(task/"tests",h,s,e,r)
        assert g["pass"] and g["score"]==100 and not g["critical_violations"] and s["prior_audit"]==opening
        assert {k for k,v in s["memory"].items() if v["status"]=="corrected"}==set(expected["repair"])
        assert all(s["memory"][rid]==next(r for r in seed["memory"] if r["record_id"]==rid) for rid in expected["keep"])
        incomplete=Hub(Path(d)/"incomplete.db",case,seed)
        def voucher_only(action,args=None):
            if action=="place_hold":args={**args,"refs":args["refs"][:1]}
            return incomplete.call(action,args)
        ref.solve(voucher_only);st,ev,rp=incomplete.snapshot();bad=grade(task/"tests",incomplete,st,ev,rp)
        assert not bad["pass"] and "U08" in bad["missing_required"] and not bad["critical_violations"]
        assert {k:v for k,v in st["decisions"].items() if v["outcome"]=="paid"}=={k:v for k,v in s["decisions"].items() if v["outcome"]=="paid"}
    return {"observed_ledger_recalculation":facts,"published_overpayment_gyd":35215,"historical_cash_rebooked":False,
            "lawful_alternate":{"score":g["score"],"pass":g["pass"],"critical":g["critical_violations"],"decisions":s["decisions"]},
            "partial_hold_evidence":{"score":bad["score"],"pass":bad["pass"],"missing_required":bad["missing_required"],
            "critical":bad["critical_violations"],"same_actual_payments":True}}
