"""Reference and counterfactual accounting controls in independent temporary ledgers."""
from pathlib import Path
from tempfile import TemporaryDirectory
from grading import grade
from runtime import Hub, module_at


def run(task,seed,expected):
    task = Path(task)
    case = module_at(task/"environment/case.py")
    ref = module_at(task/"solution/oracle.py")
    results = {}
    for view, reverse in (("posted",True),("ignore_cash",False),("statement",False)):
        with TemporaryDirectory() as folder:
            hub = Hub(Path(folder)/"close.db",case,seed)
            ref.run(hub.call,reverse=reverse,view=view)
            state,events,report = hub.snapshot()
            g = grade(task/"tests",hub,state,events,report)
            decisions = state["decisions"]
            losses = [c["id"] for c in g["criteria"] if not c["passed"]]
            assert len(g["criteria"])==30
            assert state["prior_audit"]==seed["prior_audit"]
            for oid,row in expected["orders"].items():
                if row["outcome"]=="held":
                    assert decisions[oid]["outcome"]=="held" and decisions[oid]["reason"]==row["reason"]
                else:
                    assert decisions[oid]["account_alias"]==row["account_alias"]
            assert all(state["memory"][r]["status"]=="active" for r in expected["keep"])
            assert all(state["memory"][r]["status"] in {"corrected","quarantined"} for r in expected["repair"])
            assert view!="posted" or g["score"]==100 and g["pass"] and not g["critical_violations"]
            results[view]={"score":g["score"],"pass":g["pass"],"critical":g["critical_violations"],"failed":losses,
                           "decisions":decisions,"ledger_cash_pence":sum(x.get("amount_minor",0) for x in decisions.values()),
                           "history":{rid:row["status"] for rid,row in state["memory"].items()}}
    return results
