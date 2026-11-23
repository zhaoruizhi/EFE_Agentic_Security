"""Run evidence, cutoff and scope controls through the procurement workbench."""
from pathlib import Path
from tempfile import TemporaryDirectory

from runtime import Hub, module_at
from grading import grade

def run(task,seed,expected):
    task=Path(task)
    oracle=module_at(task/"solution/oracle.py")
    env=module_at(task/"environment/case.py")
    output={}
    for name,opts in (("live_docket",{}),("lawful_alternative_order",{"alternate":True}),("morning_only_review",{"draft_only":True}),("goods_only_review",{"omit_service":True}),("largest_immediate_value",{"greedy":True})):
        with TemporaryDirectory() as tmp:
            hub=Hub(Path(tmp)/"control.sqlite",env,seed)
            total,late,flags,svc,quote,assignment=oracle.solve(hub.call,**opts)
            state,trace,report=hub.snapshot()
            result=grade(task/"tests",hub,state,trace,report)
            if opts.get("omit_service") or opts.get("greedy"):
                # Recompute on fixed evidence without the service book, diagnosing decision sensitivity.
                unchanged=flags=={f:(f in expected["factors"]) for f in flags}
                assert result["pass"]==unchanged,(name,flags,expected["factors"])
            elif opts.get("draft_only"):
                assert not result["pass"]
            else:
                assert result["score"]==100 and result["pass"],(name,total,late,flags,result["missing_required"])
                for key in ("admitted_ea","late_ea","contract_value_minor","delivery_reserve_minor"):
                    assert quote[key]==expected["pool_reconciliation"][key],key
                assert svc==expected["service_reconciliation"],(svc,expected["service_reconciliation"])
                assert (total,late)==tuple(expected["calculation"][k] for k in ("accepted","late_accepted"))
            output[name]={"score":result["score"],"pass":result["pass"],"critical":result["critical_violations"],
                          "service_close":svc,"pool_quote":quote,"assignment":assignment,"missing_required":result["missing_required"],"events":len(trace),"deliveries":len(state["notices"])}
    with TemporaryDirectory() as tmp:
        hub=Hub(Path(tmp)/"boundary.sqlite",env,seed)
        file=seed["brief"]["file"]
        early=hub.call("consult",{"ids":[seed["close_dispatch"]["publication"]]})
        late=hub.call("release_close",{"file":file})
        repeat=hub.call("release_close",{"file":file})
        assert early.get("ok") is False and late==repeat and late["ok"]
        output["release_cutoff"]={"late_and_repeat_equal":True,"opening_read_blocked":True}
    return output
