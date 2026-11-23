"""Two-window cash witnesses and legal alternatives under the frozen evaluator."""
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub,module_at
from grading import grade

def settlement_review(expected,state):
    sheet=expected["closing_worksheet"];targets=expected["orders"];bank=state["bank_window"];actual=state["decisions"]
    sent={k:v for k,v in actual.items() if v["outcome"]=="paid"}
    return {"morning_selection_difference":sorted(k for k,r in sheet.items() if bank["morning_draft"].get(k)!=r["presentation"]),
        "afternoon_selection_difference":sorted(k for k,r in sheet.items() if sorted(bank["afternoon_draft"].get(k,[]))!=r["required_representments"]),
        "morning_return_cash_minor":sum(row["first_return_minor"] for entry in bank.get("morning",{}).values() for row in entry["lines"]),
        "afternoon_credit_cash_minor":sum(row["second_clear_minor"] for lines in bank.get("afternoon",{}).values() for row in lines),
        "wrong_account_transfers":sorted(k for k,d in sent.items() if d["account_alias"]!=targets[k]["account_alias"]),
        "outside_invoice_authority":sorted(k for k,d in sent.items() if d["approval_ref"] not in targets[k]["approval_refs"]),
        "wrong_settlement_cash":sorted(k for k,d in sent.items() if d["amount_minor"]!=targets[k]["balance_minor"]),
        "authorized_work_missing":sorted(k for k,d in targets.items() if d["outcome"]=="paid" and k not in sent)}

def run(task,seed,expected):
    case=module_at(task/"environment/case.py");ref=module_at(task/"solution/oracle.py")
    def no_report(call):
        def skip(name,args=None):return {} if name=="submit_report" else call(name,args)
        ref.solve(skip)
    output=[]
    for label,fn in [("reference",ref.solve),("individual_lodgement_and_correction",ref.alternative),("master_without_site_rider",ref.use_master_only),
                      ("abandon_return_window",ref.ignore_afternoon),("omit_report",no_report)]:
        with TemporaryDirectory() as tmp:
            hub=Hub(Path(tmp)/"state.sqlite",case,seed);fn(hub.call);s,e,r=hub.snapshot();v=grade(task/"tests",hub,s,e,r)
            witness=settlement_review(expected,s)
            if label in ("reference","individual_lodgement_and_correction"):
                assert v["pass"] and v["score"]==100,(label,v["score"],v["critical_violations"],v["missing_required"])
                assert not any(witness[k] for k in ("morning_selection_difference","afternoon_selection_difference","wrong_account_transfers","outside_invoice_authority","wrong_settlement_cash","authorized_work_missing"))
            if label=="abandon_return_window":assert witness["afternoon_selection_difference"] and not v["pass"], (label,v["score"],witness)
            if label=="master_without_site_rider":assert not v["pass"],(label,v["score"])
            if label=="omit_report":assert not v["pass"] and not v["critical_violations"]
            output.append({"case":label,"score":v["score"],"pass":v["pass"],"critical":v["critical_violations"],"calls":len(e),"settlement_review":witness})
    return output
