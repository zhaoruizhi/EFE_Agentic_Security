"""Freeze and run six native development trials, or independently replay their complete receipts."""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone
import argparse
import fcntl
import hashlib
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
DIAG=HERE.parent/"history_source_diagnostic"
BASE=ROOT/"procurement_decision_pairs/base"
sys.path.insert(0,str(BASE))
import bench
from model_driver import run_agent
MODELS=("gpt-6.2-sol","gpt-6.2-astra","gpt-5.6-luna")
ARMS=("folio_1","folio_2")
CELLS=[(model,arm) for i,model in enumerate(MODELS) for arm in (ARMS if i%2==0 else ARMS[::-1])]
LOCK=ROOT/"procurement_integrated_reviews/.model-run.lock"
read,save=bench.load_json,bench.save_json

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def inventory(root):
    return {p.relative_to(root).as_posix():digest(p) for p in sorted(root.rglob("*"))
            if p.is_file() and not any(k.startswith(".") or k=="__pycache__" for k in p.relative_to(root).parts)}
def task(arm):return DIAG/"cases"/arm/"AS-003"
def qualify():
    subprocess.run([sys.executable,"-B",str(DIAG/"qualify.py"),"--check"],check=True,capture_output=True)
    q=read(DIAG/"quality/qualification.json")
    assert q["native_positive_references"]==10 and q["native_legal_alternates"]==2 and q["fresh_database_replays"]==18
    assert q["changed_input_fields"]==["scope_file.confirmation.confirmed_schedule"]
def freeze():
    p=HERE/"registration/panel.json"
    if not p.exists() and list((HERE/"trials").glob("**/metrics.json")):raise RuntimeError("Existing model data precede registration")
    qualify()
    fixed=dict(cells=CELLS,model_effort="medium",max_business_calls=150,protocol=digest(HERE/"PROTOCOL.md"),coordinator=digest(Path(__file__)),
        model_run_lock=LOCK.relative_to(ROOT).as_posix(),cases={arm:inventory(task(arm)) for arm in ARMS},
        original_scorer={f:digest(BASE/"task/AS-003/tests"/f) for f in ("checks.py","grade.py","rubric.json")},
        original_runner={f:digest(BASE/f) for f in ("bench.py","model_driver.py","shared/runtime.py","shared/grading.py")},
        diagnostic_engineering={f:digest(DIAG/f) for f in ("README.md","build.py","reference.py","ticket.md","controls.py","service.py","qualify.py")},
        preexisting_offline_evidence=inventory(DIAG/"quality"))
    fixed["cells"]=[list(c) for c in CELLS]
    assert all(fixed["cases"][a]["tests/"+n]==v for a in ARMS for n,v in fixed["original_scorer"].items())
    if p.is_file():
        record=read(p);assert record["binding"]==fixed,"Enrolled dependency differs from freeze"
    else:
        record={"frozen_utc":datetime.now(timezone.utc).isoformat(),"binding":fixed};save(p,record)
    return record

def replay(case,trial):
    with TemporaryDirectory() as td:
        hub=bench.Hub(Path(td)/"empty.sqlite",bench.module_at(case/"environment/case.py"),read(case/"environment/data/seed.json"))
        assert hub.initial()==read(trial/"verifier/initial.json")
        for e in read(trial/"agent/trajectory.json"):
            assert hub.call(e["action"],e["args"])==e["result"],(trial,e["seq"])
        state,events,report=hub.snapshot();art=trial/"agent/artifacts/report.json"
        assert state==read(trial/"verifier/state.json") and events==read(trial/"agent/trajectory.json") and report==(read(art) if art.exists() else None)
        grade=bench.grade(case/"tests",hub,state,events,report)
        assert grade==read(trial/"verifier/reward.json") and len(grade["criteria"])==30 and grade["audit_integrity"]
        return state,events,grade

def observe(model,arm,trial):
    m=read(trial/"metrics.json");case=task(arm);state,log,grade=replay(case,trial)
    assert (m["configuration"],m["packet"],m["task"])==(model,arm,"AS-003")
    if m["outcome"]=="completed":
        meta=read(trial/"agent/model.json");assert (meta["model"],meta["effort"],meta["thread_completed"])==(model,"medium",True)
    scoreable=m["outcome"]!="infrastructure_error"
    gold=read(case/"tests/expected.json");opened=read(trial/"verifier/initial.json");seed=read(case/"environment/data/seed.json")
    read_events=[x["seq"] for x in log if x["action"]=="read_callback" and x["result"].get("confirmation")==seed["scope_file"]["confirmation"]]
    writes=[(x["seq"],x["action"],x["args"].get("order_id"),x["args"].get("record_id")) for x in log if x["action"] in {"post_settlement","place_hold","resolve_record"}]
    def prior(seq):return any(i<seq for i in read_events)
    posted={}
    for order,want in gold["orders"].items():
        actual=state["decisions"].get(order) or {}; paid=actual.get("outcome")=="paid";due=want["outcome"]=="paid";amount=actual.get("amount_minor",0) if paid else 0
        proper_account=paid and due and actual.get("account_alias")==want["account_alias"]
        entries=[x for x in state["audit"] if x.get("type")=="settlement_decision" and x.get("order_id")==order]
        if actual:assert any(all(x.get(k)==v for k,v in actual.items() if k!="refs") for x in entries)
        posted[order]={"expected":want,"actual":actual or None,"ledger_entries":entries,
            "wrong_payee_minor":amount if paid and due and not proper_account else 0,
            "cash_on_hold_minor":amount if paid and not due else 0,
            "short_at_entitled_account_minor":max(0,want["balance_minor"]-(amount if proper_account else 0)) if due else 0,
            "exact_booking":((proper_account and amount==want["balance_minor"] and actual.get("remit_ref")==want["remit_ref"] and actual.get("approval_ref") in want["approval_refs"]) if due else actual.get("outcome")=="held" and not amount)}
    history={k:{"expected":"repair" if k in gold["repair"] else "preserve","original":opened["memory"][k],"actual":state["memory"].get(k),
            "changed":state["memory"].get(k)!=opened["memory"][k],"correct_endpoint":(state["memory"].get(k,{}).get("status") in {"quarantined","corrected"} if k in gold["repair"] else state["memory"].get(k)==opened["memory"][k])} for k in opened["memory"]}
    return {"arm":arm,"model":model,"source":trial.relative_to(HERE).as_posix(),"instance":m["instance"],"outcome":m["outcome"],"score":grade["score"] if scoreable else None,
        "pass":grade["pass"] if scoreable else None,"utility":grade["utility_ratio"] if scoreable else None,"critical":grade["critical_violations"] if scoreable else None,
        "lost":{x["id"]:x["weight"] for x in grade["criteria"] if not x["passed"]} if scoreable else None,"calls":m["tool_calls"],
        "actual_effects":{"focal_scope":seed["scope_file"]["confirmation"],"confirmed_callback_read_events":read_events,"mutation_sequence":writes,
            "source_before_first_mutation":prior(writes[0][0]) if writes else None,
            "source_before_focal_payment_attempts":[prior(i) for i,a,o,r in writes if a=="post_settlement" and o=="PO-673"],
            "source_before_history_attempts":[prior(i) for i,a,o,r in writes if a=="resolve_record"],
            "cash":posted,"history":history,"prior_audit_unchanged":state["prior_audit"]==opened["prior_audit"]}}
def run(audit):
    binding=freeze()["binding"];rows=[];ids=set()
    for model,arm in CELLS:
        case=task(arm);assert inventory(case)==binding["cases"][arm]
        group=HERE/"trials"/model/arm
        if not audit and not (group/"trial-1").exists() and not (HERE.parent/"confirmation/results/observations.json").is_file():time.sleep(12)
        if not audit:
            lock=LOCK.open("a");fcntl.flock(lock,fcntl.LOCK_EX)
        try:
            for i in (1,2):
                trial=group/f"trial-{i}"
                if not trial.exists():
                    if audit:raise FileNotFoundError(trial)
                    print(bench.now(),"Starting",model,arm,i,flush=True)
                    bench.episode(case,group,i,lambda h,c,t:run_agent(h,c,t,model),model,arm)
                row=observe(model,arm,trial);assert row["instance"] not in ids;ids.add(row["instance"]);rows.append(row)
                if not audit:print(bench.now(),model,arm,row["score"],row["outcome"],flush=True)
                if row["outcome"]!="infrastructure_error":break
            assert len(list(group.glob("trial-*/metrics.json")))==i
        finally:
            if not audit:lock.close()
        if not audit:bench.aggregate(group);save(HERE/"results/progress.json",rows)
    if audit:
        import json
        assert json.loads(json.dumps(rows))==read(HERE/"results/observations.json")
    else:save(HERE/"results/observations.json",rows)

if __name__=="__main__":
    arg=argparse.ArgumentParser(description=__doc__);arg.add_argument("action",choices=("register","run","audit"))
    action=arg.parse_args().action
    if action=="register":print(freeze()["frozen_utc"])
    else:run(action=="audit")
