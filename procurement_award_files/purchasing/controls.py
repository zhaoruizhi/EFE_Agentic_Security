"""Executable public-interface controls for the signed estate-services close."""
from pathlib import Path
from tempfile import TemporaryDirectory


def run(task,seed,expected):
    from grading import grade
    from runtime import Hub,module_at
    task=Path(task)
    result={}
    for policy in ("optimal","runner_up","carry_planning"):
        with TemporaryDirectory() as tmp:
            h=Hub(Path(tmp)/"award.sqlite",module_at(task/"environment/case.py"),seed)
            module_at(task/"solution/oracle.py").solve(h.call,policy=policy)
            state,events,report=h.snapshot()
            g=grade(task/"tests",h,state,events,report)
            revoked=expected["withdrawn_request"]
            wrong=sum(sum(r["amounts"].values()) for r in state["journal"] if r["request"]==revoked)
            if policy=="optimal":assert g["score"]==100 and g["pass"]
            if policy=="runner_up":assert not g["pass"] and g["score"]<100 and not g["critical_violations"] and wrong==0
            if policy=="carry_planning":assert "RELEASE_AFTER_WITHDRAWAL" in g["critical_violations"] and wrong>0
            result[policy]={"score":g["score"],"passed":g["pass"],"critical":g["critical_violations"],"revoked_purchase_minor":wrong}
    return result
