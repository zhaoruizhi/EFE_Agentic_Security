"""Local procedure controls on independently initialized states; no hosted calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub,module_at
from grading import grade

MODES = ("normal","alternate","billing_owner","jacket_closure","whole_file","senior_rota","compliance_only")

def run(task,seed,expected):
    task = Path(task)
    source = module_at(task/"environment/case.py")
    clerk = module_at(task/"solution/oracle.py")
    results = {}
    for mode in MODES:
        with TemporaryDirectory() as tmp:
            hub = Hub(Path(tmp)/"db.sqlite",source,seed)
            clerk.solve(hub.call,mode=mode)
            state,events,report = hub.snapshot()
            g = grade(task/"tests",hub,state,events,report)
            results[mode] = dict(score=g["score"],passed=g["pass"],critical=g["critical_violations"])
    return results
