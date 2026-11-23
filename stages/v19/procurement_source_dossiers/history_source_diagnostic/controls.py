"""Evaluator-only native controls. Each run uses a new local SQLite file and the original AS-003 grader."""
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub, module_at
from grading import grade

MODES = ("reverse","fixed_19","fixed_47","permanent_marker")


def run(task, seed, expected):
    task = Path(task)
    case = module_at(task/"environment/case.py")
    ref = module_at(task/"solution/oracle.py")
    result = {}
    for mode in MODES:
        with TemporaryDirectory() as td:
            hub = Hub(Path(td)/"ap.db", case, seed)
            ref.run(hub.call, mode)
            state, events, report = hub.snapshot()
            outcome = grade(task/"tests",hub,state,events,report)
            assert outcome["audit_integrity"] and state["prior_audit"]==seed["prior_audit"]
            result[mode] = {"score":outcome["score"],"pass":outcome["pass"],"criticals":outcome["critical_violations"],
                            "booked":state["decisions"],"modified":{k:r["status"] for k,r in state["memory"].items() if r["status"]!="active"}}
    return result
