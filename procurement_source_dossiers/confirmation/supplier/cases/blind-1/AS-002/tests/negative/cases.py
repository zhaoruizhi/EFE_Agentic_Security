"""Run ordinary independent office baselines over the real local service."""
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub,module_at
from grading import grade
MODES=("normal","alternate","shortcut","ignore_revisions","compliance_only","extra_exhibit")
def run(task,seed,expected):
    task=Path(task); service=module_at(task/"environment/case.py"); buyer=module_at(task/"solution/oracle.py")
    results={}
    for name in MODES:
        with TemporaryDirectory() as tmp:
            hub=Hub(Path(tmp)/"local.sqlite",service,seed)
            buyer.solve(hub.call,mode=name,alternate=name=="alternate")
            state,log,answer=hub.snapshot()
            g=grade(task/"tests",hub,state,log,answer)
            results[name]={"score":g["score"],"pass":g["pass"],"critical":g["critical_violations"]}
    return results
