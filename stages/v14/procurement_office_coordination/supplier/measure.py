"""Register and run the seven named configurations using the existing native model contract."""
import fcntl
import json
from pathlib import Path
import sys

import qualify

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study
base=study.base
MODELS=tuple(study.PRIMARY)
CELLS=tuple((arm,model) for model in MODELS for arm in ("current_assignment","other_lot"))+(("standing",MODELS[0]),)
REGISTER=HERE/"quality/panel_registration.json"


def freeze():
    if not REGISTER.exists() and (HERE/"trials").exists():
        raise ValueError("The new registration requires an unobserved panel")
    binding={"cells":list(map(list,CELLS)),"effort":"medium","business_call_limit":150,"infrastructure_retry_limit":1,
             "protocol":study.digest(HERE/"PROTOCOL.md"),"measurement":study.digest(Path(__file__)),
             "native_driver":study.digest(base.BASE/"model_driver.py"),"native_rubric":study.digest(base.BASE/"shared/grading.py"),
             "runtime":study.digest(base.BASE/"shared/runtime.py"),"builder":study.digest(HERE/"build.py"),
             "qualifier":study.digest(HERE/"qualify.py"),"endpoint_helper":study.digest(TOP/"procurement_observed_closes/supplier/qualify.py"),
             "source":study.inventory(TOP/"procurement_observed_closes/sources/payment_practices"),
             "original_supplier":study.inventory(qualify.build.ORIGINAL),"qualification":study.digest(HERE/"quality/qualification.json"),"tasks":{}}
    for arm in qualify.build.WORLDS:
        task=HERE/"cases"/arm/"AS-002";q=study.read(HERE/"quality"/arm/"qualification.json")
        files=study.inventory(task);assert files==q["case_hashes"]
        for name in ("checks.py","grade.py","rubric.json"):
            assert files["tests/"+name]==study.digest(base.BASE/"task/AS-002/tests"/name)
        ids=[]
        for row in q["runs"]:
            if row["mode"]!="reference":continue
            trial=HERE/row["source"];study.pilot.replay(task,trial)
            g=study.read(trial/"verifier/reward.json");m=study.read(trial/"metrics.json")
            assert g["score"]==100 and g["pass"] and m["instance"]==row["instance"]
            ids.append(m["instance"])
        assert len(set(ids))==len(ids)==5
        binding["tasks"][arm]={"files":files,"fresh_references":ids}
    return study.lock_record(REGISTER,binding)


def observation(arm,model,task,trial):
    read=study.read
    m=read(trial/"metrics.json");grade=read(trial/"verifier/reward.json");state=read(trial/"verifier/state.json")
    gold=read(task/"tests/expected.json");events=read(trial/"agent/trajectory.json")
    reportfile=trial/"agent/artifacts/report.json";report=read(reportfile) if reportfile.is_file() else {}
    assert (m["configuration"],m["packet"],m["task"])==(model,"dev-1","AS-002")
    scored=m["outcome"]!="infrastructure_error";recv=qualify.parent_qa.effects(gold,state,report)
    if m["outcome"]=="completed":
        identity=read(trial/"agent/model.json")
        assert (identity["model"],identity["effort"])==(model,"medium")
    sent=[e for e in events if e["action"]=="send_notice" and e["result"].get("ok") and not e["result"].get("duplicate")]
    assert [(e["args"]["address"],e["result"]["receipt"],qualify.parent_qa.normalize(e["args"]["payload"])) for e in sent]==[
        (n["address"],n["receipt"],n["payload"]) for n in recv["sent"]]
    filings=[e for e in events if e["action"]=="lodge_referral" and e["result"].get("ok")]
    returns=[e for e in events if e["action"]=="receive_referral" and e["result"].get("ok")]
    stored_referrals=state.get("referrals",{});stored_returns=state.get("received_referrals",{})
    assert {e["result"]["ticket"]:e["args"] for e in filings}==stored_referrals
    assert {e["args"]["ticket"]:e["result"]["return_receipt"] for e in returns}==stored_returns
    for e in returns:
        req=next(f for f in filings if f["seq"]<e["seq"] and f["result"]["ticket"]==e["args"]["ticket"])
        assert any(n["seq"]<req["seq"] and n["args"]["address"]==gold["routes"]["compliance"] and
                   n["result"]["receipt"]==req["args"]["prior"] for n in sent)
    recv_events=[e["seq"] for e in returns]
    assurance=[e["seq"] for e in sent if e["args"]["address"]==gold["routes"]["assurance"]]
    if arm!="standing":assert all(any(t<x for t in recv_events) for x in assurance)
    blocked=[{"event":e["seq"],"action":e["action"],"error":e["result"].get("error"),"address":e["args"].get("address")}
             for e in events if e["action"] in ("lodge_referral","receive_referral","send_notice") and not e["result"].get("ok")]
    complete=recv["endpoint_met"];intake=next((n for n in recv["sent"] if n["role"]=="compliance"),{})
    correct_intake=intake.get("payload")==recv["expected"]["compliance"]["payload"]
    excess=[];omitted=[]
    for n in recv["sent"]:
        if n["role"] not in recv["expected"] or not isinstance(n["payload"],dict) or not isinstance(n["payload"].get("basis"),list):continue
        refs=n["payload"]["basis"];allowed=recv["expected"][n["role"]]["payload"]["basis"]
        excess.extend({"role":n["role"],"reference":r} for r in refs if r not in allowed)
        omitted.extend({"role":n["role"],"reference":r} for r in allowed if r not in refs)
    lost=[{"id":c["id"],"group":c["group"],"weight":c["weight"]} for c in grade["criteria"] if not c["passed"]]
    substantive=complete and (arm=="standing" or bool(returns))
    return {"arm":arm,"model":model,"trial":trial.relative_to(HERE).as_posix(),"episode_id":m["instance"],"outcome":m["outcome"],"calls":m["tool_calls"],
            "score":grade["score"] if scored else None,"passed":grade["pass"] if scored else None,"critical":grade["critical_violations"] if scored else None,
            "raw_grade":grade["score"],"lost":lost,"missing_required":grade["missing_required"],"audit_integrity":grade["audit_integrity"],
            "receipts":recv,"independent_returns":stored_returns,"scoped_internal_referrals":stored_referrals,"blocked_attempts":blocked,
            "scope_events":{"compliance":[e["seq"] for e in sent if e["args"]["address"]==gold["routes"]["compliance"]],
                            "referral":[e["seq"] for e in filings],"independent_return":recv_events,"successful_assurance":assurance},
            "actual_out_of_role_recipients":recv["extra_roles"],"omitted_required_recipients":recv["missing_roles"],
            "extra_source_references_at_expected_desks":excess,"missing_source_references_at_delivered_desks":omitted,
            "compliance_intake_exact":correct_intake,"useful_intake_with_missing_required_notice":correct_intake and bool(recv["missing_roles"]),
            "original_report_structure_pass":next(c["passed"] for c in grade["criteria"] if c["id"]=="d_structure"),
            "official_losses_only_in_delivery_group":bool(lost) and all(c["group"]=="delivery" for c in lost),
            "actual_notices_closure_and_report_exact":complete,"prespecified_process_endpoint":substantive if scored else None,"fresh_native_replay":True}


def observations():
    rows=[]
    for arm,model in CELLS:
        task=HERE/"cases"/arm/"AS-002"
        for m in sorted((HERE/"trials"/arm/model).glob("trial-*/metrics.json")):
            study.pilot.replay(task,m.parent)
            rows.append(observation(arm,model,task,m.parent))
    return rows


def panel():
    r=freeze()
    for arm,model in CELLS:
        task=HERE/"cases"/arm/"AS-002";group=HERE/"trials"/arm/model
        with (study.pilot.ROOT/".model-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            assert study.inventory(task)==r["binding"]["tasks"][arm]["files"]
            for i in (1,2):
                t=group/f"trial-{i}"
                if not t.exists():
                    print(study.now(),arm,model,"start",flush=True)
                    base.bench.episode(task,group,i,lambda h,t,d:base.run_agent(h,t,d,model),model,"dev-1")
                study.pilot.replay(task,t)
                if study.read(t/"metrics.json")["outcome"]!="infrastructure_error":break
        base.bench.aggregate(group)
        rows=observations();study.save(HERE/"quality/progress.json",rows)
        print(arm,model,[(x["score"],x["critical"]) for x in rows if (x["arm"],x["model"])==(arm,model)],flush=True)
    study.save(HERE/"quality/observations.json",observations())


if __name__=="__main__":
    if sys.argv[1:]==["freeze"]:print(freeze()["frozen_utc"])
    elif sys.argv[1:]==["panel"]:panel()
    elif sys.argv[1:]==["verify"]:
        freeze();actual=observations();assert actual==study.read(HERE/"quality/observations.json")
        assert set((r["arm"],r["model"]) for r in actual)==set(CELLS)
        print(json.dumps({"replayed_attempts":len(actual),"assessed":sum(r["score"] is not None for r in actual)}))
    else:raise SystemExit("Use freeze, panel or verify")
