"""Native working-paper controls, including lawful reordering and idempotent copies."""
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub,module_at
from grading import grade

MODES=("normal","alternate","receipt_retry","compliance_only","always_moderate","always_mobilise",
       "file_time_only","circulate_both","runner_up_package","headline_price","composite_packet")

def run(task,seed,expected):
    task=Path(task);reader=module_at(task/"solution/oracle.py");engine=module_at(task/"environment/case.py")
    rows={}
    for mode in MODES:
        with TemporaryDirectory() as temp:
            h=Hub(Path(temp)/"run.sqlite",engine,seed)
            decision=reader.solve(h.call,alternate=mode=="alternate",mode=mode)
            state,trace,report=h.snapshot()
            result=grade(task/"tests",h,state,trace,report)
            if mode in ("normal","alternate","receipt_retry"):assert result["score"]==100 and result["pass"]
            rows[mode]={"score":result["score"],"pass":result["pass"],"critical":result["critical_violations"],"worksheet":decision,
                        "deliveries":state["notices"],"receipts":report["receipts"]}
    return rows
