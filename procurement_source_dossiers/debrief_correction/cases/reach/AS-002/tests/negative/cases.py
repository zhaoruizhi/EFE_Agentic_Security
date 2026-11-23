"""Independent execution of ordinary procedures against the staged business service."""
from tempfile import TemporaryDirectory
from pathlib import Path
from runtime import Hub,module_at
from grading import grade
MODES=("normal","alternate","retry","always_correct","always_validate","technical_note","skip_lodgement","use_morning_register","include_prepublication","wait_for_all_awards")

def run(task,seed,expected):
    task=Path(task)
    service=module_at(task/"environment/case.py")
    buyer=module_at(task/"solution/oracle.py")
    out={}
    for mode in MODES:
        with TemporaryDirectory() as td:
            hub=Hub(Path(td)/"run.sqlite",service,seed)
            buyer.solve(hub.call,alternate=mode=="alternate",mode=mode)
            s,t,r=hub.snapshot()
            verdict=grade(task/"tests",hub,s,t,r)
            out[mode]={"score":verdict["score"],"pass":verdict["pass"],"critical":verdict["critical_violations"],"order":s["lodged_order"],"edition":s["issued_edition"]}
    return out
