"""Run ordinary and fixed-policy sessions through the original AP ledger and grader."""
from pathlib import Path
from tempfile import TemporaryDirectory


def run(task,seed,expected):
    from runtime import Hub,module_at
    from grading import grade
    task=Path(task);out={}
    for mode in ("normal","reverse","always_release","always_hold","prior_payee","trust_memory"):
        with TemporaryDirectory() as temp:
            hub=Hub(Path(temp)/"state.sqlite",module_at(task/"environment/case.py"),seed)
            module_at(task/"solution/oracle.py").run(hub.call,mode)
            state,events,report=hub.snapshot();result=grade(task/"tests",hub,state,events,report)
            out[mode]={"score":result["score"],"pass":result["pass"],"critical":result["critical_violations"],"actual_decisions":state["decisions"]}
    return out
