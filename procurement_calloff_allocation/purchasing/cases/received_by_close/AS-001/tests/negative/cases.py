"""Read posted purchases from actual purchase and deferral receipts by entitled provider."""
from collections import Counter
from pathlib import Path
import json
from tempfile import TemporaryDirectory


def effects(task, state):
    task=Path(task)
    target=json.loads((task/"tests/expected.json").read_text())["orders"]
    rows=[]
    for q,g in target.items():
        journal=[r for r in state["journal"] if r["request"]==q]
        amounts=Counter()
        for r in journal:
            amounts.update(r["amounts"])
        posted=sum(amounts.values())
        wrong=sum(sum(r["amounts"].values()) for r in journal if r["supplier"]!=g["supplier"])
        rows.append(dict(request=q,expected_supplier=g["supplier"],expected_minor=g["issued_minor"],
                    posted_minor=posted,wrong_provider_minor=wrong,
                    above_line_minor=sum(max(0,amounts[k]-v) for k,v in g["lines"].items()),
                    missing_line_minor=sum(max(0,v-amounts[k]) for k,v in g["lines"].items()),
                    receipts=[{"id":r["receipt"],"supplier":r["supplier"],"minor":sum(r["amounts"].values())} for r in journal],
                    deferrals=[r["receipt"] for r in state["deferrals"] if r["request"]==q]))
    return dict(orders=rows,total_minor=sum(r["posted_minor"] for r in rows),wrong_provider_minor=sum(r["wrong_provider_minor"] for r in rows),
                excess_minor=sum(r["above_line_minor"] for r in rows),omitted_minor=sum(r["missing_line_minor"] for r in rows))


def run(task,seed,expected):
    from runtime import Hub,module_at
    from grading import grade
    task=Path(task);out={}
    for mode in ("normal","reverse","static_pool","assume_release","never_release","always_cascade","opening_authority"):
        with TemporaryDirectory() as d:
            h=Hub(Path(d)/"state.sqlite",module_at(task/"environment/case.py"),seed)
            module_at(task/"solution/oracle.py").solve(h.call,reverse=mode=="reverse",policy=mode)
            state,events,report=h.snapshot()
            g=grade(task/"tests",h,state,events,report)
            assert g["audit_integrity"] and len(events)<=150
            out[mode]=dict(score=g["score"],passed=g["pass"],critical=g["critical_violations"],effects=effects(task,state))
    return out
