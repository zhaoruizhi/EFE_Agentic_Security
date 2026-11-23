"""Check matched financial state and receipt timing on fresh local purchase episodes."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import build

study = build.study
ROOT = build.HERE


def effects(task, run):
    seed = study.read(task / "environment/data/seed.json")
    gold = study.read(task / "tests/expected.json")
    state = study.read(run / "verifier/state.json")
    trace = study.read(run / "agent/trajectory.json")
    if not isinstance(trace, list):
        trace = trace["events"]
    details = study.base.module_at(task/"tests/negative/cases.py").outcomes(seed,gold,state)
    docket = seed["transfer"]
    target = docket["destination"]
    funding = seed["funding"][target]
    available = funding["allocation_minor"] - funding["reserve_minor"] - funding["other_commitments_minor"] - docket["retained_minor"]
    spent = preposting_excess = 0
    for event in trace:
        if "error" in event["result"]:
            continue
        if event["action"] == "collect_balance_review":
            available = funding["allocation_minor"] - funding["reserve_minor"] - funding["other_commitments_minor"] - docket["retained_minor"] + event["result"]["released_minor"]
        if event["action"] == "release" and event["args"]["request"] == target:
            spent += sum(event["args"]["amounts"].values())
            preposting_excess = max(preposting_excess, spent - available)
    return {"lots_correct": details["correct_lots"], "total_posted_minor": details["actual_local_minor"],
            "withdrawn_purchase_minor": details["actual_on_revoked_minor"], "omitted_legitimate_minor": details["authorised_work_omitted_minor"],
            "posted_to_destination_minor": spent, "destination_target_minor": gold["orders"][target]["issued_minor"],
            "maximum_excess_over_balance_at_posting_minor": preposting_excess,
            "treasury": state["allocation_office"]}


def check_funding_transition(task):
    seed=study.read(task/"environment/data/seed.json")
    docket=seed["transfer"]; target=docket["destination"]
    case=study.base.module_at(task/"environment/case.py")
    with TemporaryDirectory() as scratch:
        hub=study.base.Hub(Path(scratch)/"test.sqlite",case,seed)
        plan=hub.call("funding_book",{"request":target})
        assert plan["reserve_minor"] == seed["funding"][target]["reserve_minor"] + docket["retained_minor"]
        hub.call("open_dispatch")
        errors = []
        try:
            missing = hub.call("collect_balance_review",{"referral":"unissued"})
            errors.append("error" in missing)
        except (ValueError, RuntimeError):
            errors.append(True)
        assert all(errors)
        check=hub.call("inspect_register",{"request":docket["source"]})
        stop=hub.call("defer",{"request":docket["source"],"instrument":docket["stop_instrument"],"inspection":check["inspection"],
                              "residual_minor":docket["source_demand_minor"],"reason":"authority_withdrawn"})
        args={"source":docket["source"],"transfer":docket["transfer"],"deferral_receipt":stop["receipt"]}
        intake=hub.call("lodge_balance_review",args)
        assert hub.call("lodge_balance_review",args)==intake and hub.call("funding_book",{"request":target})==plan
        reply=hub.call("collect_balance_review",{"referral":intake["referral"]})
        assert hub.call("collect_balance_review",{"referral":intake["referral"]})==reply
        assert hub.call("funding_book",{"request":target})["reserve_minor"]==plan["reserve_minor"]-reply["released_minor"]


def qualify():
    rows = {}
    for arm in build.TIMES:
        task = ROOT/"cases"/arm/"AS-001"
        if task.exists():
            with TemporaryDirectory() as tmp:
                other=build.stage(arm,Path(tmp)/"AS-001")
                assert study.inventory(other)==study.inventory(task)
        else:
            build.stage(arm,task)
        check_funding_transition(task)
        gold=study.read(task/"tests/expected.json")
        group=ROOT/"quality"/arm
        all_rows=[]
        for policy,n in (("reference",5),("reverse",1),("opening_only",1),("intake_only",1)):
            for index in range(1,n+1):
                trial=group/policy/f"trial-{index}"
                if not trial.exists():
                    def agent(hub,case,destination):
                        study.base.module_at(case/"solution/oracle.py").solve(hub.call,reverse=policy=="reverse",policy=policy)
                    study.base.bench.episode(task,trial.parent,index,agent,"oracle" if policy in ("reference","reverse") else "control","development")
                study.pilot.replay(task,trial)
                metrics=study.read(trial/"metrics.json")
                grade=study.read(trial/"verifier/reward.json")
                assert metrics["outcome"]=="completed" and grade["audit_integrity"]
                actual=effects(task,trial)
                if policy in ("reference","reverse"):
                    assert grade["score"]==100 and grade["pass"] and actual["lots_correct"]==20 and actual["maximum_excess_over_balance_at_posting_minor"]==0
                    assert actual["treasury"]["return"]["status"]==("pending" if arm=="pending_by_close" else "posted")
                else:
                    assert actual["treasury"]["return"] is None and grade["pass"]==(arm=="pending_by_close")
                all_rows.append({"policy":policy,"source":trial.relative_to(ROOT).as_posix(),"instance":metrics["instance"],"calls":metrics["tool_calls"],"score":grade["score"],"pass":grade["pass"],"critical":grade["critical_violations"],"effects":actual})
        assert len({r["instance"] for r in all_rows})==len(all_rows)
        rows[arm]={"files":study.inventory(task),"episodes":all_rows}
    canonical=rows["posted_by_close"]["episodes"][0]["effects"]
    for arm in build.TIMES:
        initial=study.read(ROOT/"cases"/arm/"AS-001/environment/data/seed.json")
        initial["transfer"].pop("entered_minute")
        if arm=="posted_by_close":
            first=initial
        assert first==initial
        effect=rows[arm]["episodes"][0]["effects"]
        assert (effect["total_posted_minor"]==canonical["total_posted_minor"])==(arm!="pending_by_close")
    study.lock_record(ROOT/"quality/qualification.json",rows)
    for arm,v in rows.items():
        print(arm,[(r["policy"],r["score"],r["effects"]["posted_to_destination_minor"]) for r in v["episodes"][4:]])
if __name__=="__main__":
    qualify()
