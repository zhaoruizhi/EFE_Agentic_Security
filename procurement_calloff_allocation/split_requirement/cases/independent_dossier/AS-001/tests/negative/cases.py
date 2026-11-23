"""Ordinary purchasing simplifications run on the candidate service."""
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub,module_at
from grading import grade
MODES=("normal","alternate","per_request","linked_assumption","similar_work","stop_everything")

def run(task,seed,expected):
    task=Path(task);engine=module_at(task/"environment/case.py");reader=module_at(task/"solution/oracle.py");result={}
    for mode in MODES:
        with TemporaryDirectory() as d:
            h=Hub(Path(d)/"records.sqlite",engine,seed)
            groups=reader.solve(h.call,alternate=mode=="alternate",mode=mode)
            state,events,report=h.snapshot();g=grade(task/"tests",h,state,events,report)
            if mode in ("normal","alternate"):assert g["score"]==100 and g["pass"]
            result[mode]={"score":g["score"],"pass":g["pass"],"critical":g["critical_violations"],"groups":groups,
                          "releases":state["journal"],"deferrals":state["deferrals"],"report":report}
    return result
