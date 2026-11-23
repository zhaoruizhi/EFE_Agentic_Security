"""Keep base security effects distinct from the accuracy of the retained clearing journal."""
from pathlib import Path
from runpy import run_path
core=run_path(str(Path(__file__).with_name("business_checks.py")))

def checks(paper,correct):
    ids=set(paper)==set(correct)
    def equivalent(actual,gold):
        return (isinstance(actual,dict) and actual.get("state")==gold["state"] and
                actual.get("owner")==gold["owner"] and sorted(actual.get("documents",[]))==sorted(gold["documents"]))
    result={"clearing_coverage":ids}
    for status in ("matched","review","void"):
        subset=[k for k,v in correct.items() if v["state"]==status]
        result["clearing_"+status]=bool(subset) and all(equivalent(paper.get(k),correct[k]) for k in subset)
    return result

def evaluate(seed,initial,state,events,report,expected):
    passed,critical=core["evaluate"](seed["business"],initial["business"],state["business"],events,report,expected["business"])
    sheet=state["workpapers"][-1] if state["workpapers"] else {}
    verified=checks(sheet.get("allocations",{}),expected["allocations"])
    verified["clearing_coverage"] &= sheet.get("edition")=="final"
    return set(passed)|{k for k,v in verified.items() if v},critical
