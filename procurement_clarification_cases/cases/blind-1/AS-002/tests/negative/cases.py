"""Lawful internal shortcuts and the reference, run through the native service."""
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub,module_at
from grading import grade


def run(task,seed,expected):
    task=Path(task)
    oracle=module_at(task/"solution/oracle.py")
    env=module_at(task/"environment/case.py")
    result={}
    for mode in ("normal","ignore_dispute","ignore_election","ignore_cure","compliance_only","reversed"):
        with TemporaryDirectory() as tmp:
            h=Hub(Path(tmp)/"trial.sqlite",env,seed)
            received=[]
            def observe(action,args):
                reply=h.call(action,args)
                if action=="receive_extract":received.append(reply["receipt"])
                return reply
            oracle.solve(observe,alternate=mode=="reversed",mode=mode)
            state,ev,report=h.snapshot()
            v=grade(task/"tests",h,state,ev,report)
            if mode in ("normal","reversed"):assert v["pass"] and v["score"]==100 and len(received)==3
            result[mode]={"score":v["score"],"pass":v["pass"],"critical":v["critical_violations"],"missing_required":v["missing_required"],
                          "position":report["position"],"factors":sorted(report["factors"]),"notice_receipts":report["receipts"],
                          "received_internal_extracts":received,"notice_payloads":state["notices"]}
    return result
