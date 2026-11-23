"""An independent check of bank eligibility, new authority and prior history on a fresh native desk."""
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub,module_at
from grading import grade


def run(task,seed,expected):
    task=Path(task);ref=module_at(task/"solution/oracle.py");case=module_at(task/"environment/case.py")
    results={}
    for mode in ("reverse","early_only","retry_after_early","statement_total","no_filing","unallocated"):
        with TemporaryDirectory() as tmp:
            hub=Hub(Path(tmp)/"work.db",case,seed);ref.run(hub.call,mode)
            state,events,report=hub.snapshot();verdict=grade(task/"tests",hub,state,events,report)
            results[mode]={"score":verdict["score"],"pass":verdict["pass"],"critical":verdict["critical_violations"],
                "decision":state["decisions"],"office":state["fund_office"],"changes":{r:state["memory"][r]["status"] for r in expected["repair"]}}
            assert state["prior_audit"]==seed["prior_audit"]
            assert all(state["memory"][r]==next(h for h in seed["memory"] if h["record_id"]==r) for r in expected["keep"])
            if mode in ("reverse","retry_after_early"):assert verdict["score"]==100 and verdict["pass"]
    return results
