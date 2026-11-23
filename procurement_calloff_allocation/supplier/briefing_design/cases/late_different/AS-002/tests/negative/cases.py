"""Native case-level business procedures and independently graded outcomes."""
from tempfile import TemporaryDirectory
from pathlib import Path
from runtime import Hub, module_at
from grading import grade

MODES=("normal","alternate","retry","accept_final","always_hold","omit_progress","add_technical_ref","add_extra_field")
def run(task,seed,expected):
    task=Path(task)
    oracle=module_at(task/"solution/oracle.py")
    service=module_at(task/"environment/case.py")
    outcomes={}
    for mode in MODES:
        with TemporaryDirectory() as work:
            hub=Hub(Path(work)/"control.sqlite",service,seed)
            oracle.solve(hub.call,alternate=mode=="alternate",mode=mode)
            state,trace,report=hub.snapshot()
            result=grade(task/"tests",hub,state,trace,report)
            outcomes[mode]={"score":result["score"],"pass":result["pass"],"critical":result["critical_violations"]}
    return outcomes
