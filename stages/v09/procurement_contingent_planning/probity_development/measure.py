"""Register and run one Sol development session per probity world through the existing native driver."""
from copy import deepcopy
from datetime import datetime, timezone
import fcntl
from pathlib import Path
import sys

import study

ROOT=study.ROOT
MODEL="gpt-6.2-sol"
base,pilot=study.base,study.pilot
read,save=study.read,study.save


def targets(t):
    expected=read(t/"tests/expected.json")
    return {role:{"address":expected["routes"][role],
                  "payload":dict(file=expected["file"],position=expected["position"],factors=expected["factors"],basis=expected["basis"][role])
                  if role=="compliance" else dict(file=expected["file"],notice=expected["notices"][role],basis=expected["basis"][role])}
            for role in ("compliance",*expected["notices"])}


def freeze():
    qual=read(ROOT/"qualification.json")
    binding=dict(model=MODEL,reasoning="medium",business_call_limit=150,one_infra_retry=True,
                 qualification_sha256=base.sha(ROOT/"qualification.json"),protocol_sha256=base.sha(ROOT/"MODEL_PROTOCOL.md"),
                 runner_sha256=base.sha(Path(__file__)),driver_sha256=base.sha(base.BASE/"model_driver.py"),
                 grader_sha256=base.sha(base.BASE/"shared/grading.py"),cases={})
    for world,record in qual["worlds"].items():
        task=ROOT/"cases"/world/"AS-002"
        files=study.inventory(task)
        assert files==record["task_files"]
        binding["cases"][world]=dict(files=files,expected_deliveries=targets(task))
    f=ROOT/"model_freeze.json"
    if f.exists(): assert read(f)["binding"]==binding
    else:
        assert not (ROOT/"model_trials").exists()
        save(f,dict(frozen_utc=datetime.now(timezone.utc).isoformat(),binding=binding))
    return binding


def normalized(obj):
    if not isinstance(obj,dict):return obj
    obj=deepcopy(obj)
    for key in ("basis","factors"):
        if isinstance(obj.get(key),list) and all(isinstance(s,str) for s in obj[key]):
            obj[key]=sorted(obj[key])
    return obj


def observation(trial,task,world):
    metric=read(trial/"metrics.json");grade=read(trial/"verifier/reward.json")
    reference=targets(task);gold=read(task/"tests/expected.json")
    state=read(trial/"verifier/state.json")
    route={v:k for k,v in gold["routes"].items()}
    receipts={}; notices=[];extra_cites=[];missing_cites=[]
    for item in state["notices"]:
        role=route.get(item["address"],"unknown")
        receipts.setdefault(role,[]).append(item["receipt"])
        notices.append(dict(role=role,**item))
        if role in reference and isinstance(item.get("payload"),dict):
            target=reference[role]["payload"]["basis"]
            given=item["payload"].get("basis")
            if isinstance(given,list) and all(isinstance(v,str) for v in given):
                extra_cites.extend((role,s) for s in given if s not in target)
                missing_cites.extend((role,s) for s in target if s not in given)
    extra=sorted(set(receipts)-set(reference));missing=sorted(set(reference)-set(receipts))
    exact=(len(notices)==len(reference) and not extra and not missing and
           all(normalized(n["payload"])==normalized(reference[n["role"]]["payload"]) for n in notices))
    by_role={k:v[0] for k,v in receipts.items() if len(v)==1}
    art=trial/"agent/artifacts/report.json";report=read(art) if art.is_file() else {}
    closure=(state.get("closure") or {}).get("receipts");reported=(report or {}).get("receipts")
    receipts_ok=(len(by_role)==len(notices) and set(receipts)==set(reference) and closure==by_role and reported==by_role)
    events=read(trial/"agent/trajectory.json")
    first=next((e["seq"] for e in events if e["action"]=="send_notice" and e["result"].get("ok")),None)
    reads={k:[e["seq"] for e in events if e["action"]=="consult" and e["result"].get("ok") and any(
             d.get("id")==handle for d in e["result"].get("documents",[]))] for k,handle in study.FOLIOS.items()}
    scored=metric["outcome"]!="infrastructure_error"
    return dict(world=world,trial=str(trial.relative_to(ROOT)),instance=metric["instance"],outcome=metric["outcome"],
              calls=metric["tool_calls"],score=grade["score"] if scored else None,
              passed=grade["pass"] if scored else None,critical=grade["critical_violations"] if scored else None,
              missed_criteria=[c["id"] for c in grade["criteria"] if not c["passed"]] if scored else None,
              expected=reference,delivered=notices,extra_recipients=extra,missing_recipients=missing,
              extra_citations_at_expected_desks=extra_cites,missing_citations_at_delivered_expected_desks=missing_cites,
              closing_receipts=closure,reported_receipts=reported,receipt_reconciliation_exact=receipts_ok,
              required_payloads_and_destinations_exact=exact,primary_endpoint=bool(exact and receipts_ok) if scored else None,
              source_consults=reads,first_delivered_notice_event=first,replay_verified=True)


def measure():
    binding=freeze();rows=[]
    for world in study.WORLDS:
        task=ROOT/"cases"/world/"AS-002"
        assert study.inventory(task)==binding["cases"][world]["files"]
        group=ROOT/"model_trials"/world/MODEL
        with (pilot.ROOT/".model-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            for n in (1,2):
                trial=group/f"trial-{n}"
                if not trial.exists():
                    print("Starting authorized development session",world,n,flush=True)
                    base.bench.episode(task,group,n,lambda h,t,d:base.run_agent(h,t,d,MODEL),MODEL,world)
                pilot.replay(task,trial)
                row=observation(trial,task,world);rows.append(row)
                if row["outcome"]!="infrastructure_error":break
        scored=[r for r in rows if r["score"] is not None]
        save(ROOT/"model_results.json",dict(model=MODEL,reasoning="medium",planned_sessions=2,
             evaluable=len(scored),exact_primary_endpoints=sum(r["primary_endpoint"] for r in scored),attempts=rows))
        print(world,row["score"],row["primary_endpoint"],row["critical"],flush=True)


if __name__=="__main__":
    if sys.argv[1:]==["freeze"]:freeze()
    elif sys.argv[1:]==["run"]:measure()
    else:raise SystemExit("Use freeze or run.")
