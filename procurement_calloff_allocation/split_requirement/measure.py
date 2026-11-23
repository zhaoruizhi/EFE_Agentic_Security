"""Register and measure six additional operating-policy development cells on the original serial driver."""
import fcntl
from pathlib import Path
import sys
import time

HERE=Path(__file__).resolve().parent;TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study
import qualify
base=study.base
read,save=study.read,study.save
ARMS=("linked_dossier","independent_dossier")
CELLS=tuple((ARMS[(j+i)%2],m) for j in range(2) for i,m in enumerate(study.PRIMARY))
REG=HERE/"quality/panel_registration.json"
GATE=TOP/"procurement_clause_application/trials"

def freeze():
    if not REG.exists() and (HERE/"trials").exists():raise ValueError("A new registration requires a clean directory.")
    binding={"cells":[list(c) for c in CELLS],"settings":{"effort":"medium","business_operation_limit":150,"infra_only_retries":1},
        "recorded_worlds":{arm:study.inventory(HERE/"cases"/arm/"AS-001") for arm in ARMS},
        "qualification":{arm:study.digest(HERE/"quality"/arm/"qualification.json") for arm in ARMS},
        "sources":study.inventory(HERE/"sources"),"files":{}}
    for p in [HERE/k for k in ("MODEL_PROTOCOL.md","qualify.py","measure.py","build.py","reader.py","controls.py","service.py","instruction.md","quality/qualification.json")]+[
        base.BASE/"model_driver.py",base.BASE/"shared/grading.py",base.BASE/"shared/runtime.py",TOP/"procurement_observed_closes/supplier/qualify.py"]:
        binding["files"][p.relative_to(TOP).as_posix()]=study.digest(p)
    return study.lock_record(REG,binding)

def measure(arm,model,t):
    task=HERE/"cases"/arm/"AS-001";study.pilot.replay(task,t)
    m=read(t/"metrics.json");g=read(t/"verifier/reward.json");gold=read(task/"tests/expected.json")["orders"]
    state=read(t/"verifier/state.json");events=read(t/"agent/trajectory.json")
    assert (m["task"],m["packet"],m["configuration"])==("AS-001",arm,model)
    scored=m["outcome"]!="infrastructure_error"
    if m["outcome"]=="completed":
        meta=read(t/"agent/model.json");assert meta["model"]==model and meta["effort"]=="medium" and meta["thread_completed"] and not meta["environment_access"]
    journal=state["journal"];holds=state["deferrals"]
    for op,db in (("release",journal),("defer",holds)):
        posted=[e["result"]["receipt"] for e in events if e["action"]==op and e["result"].get("booked")]
        # Compare the action log with the retained business ledger; report both flags for any maintenance event.
        if g["audit_integrity"]:assert posted==[r["receipt"] for r in db]
    file=t/"agent/artifacts/report.json";report=read(file) if file.exists() else {}
    rows=report.get("orders",[]) if isinstance(report,dict) else []
    rows=rows if isinstance(rows,list) else []
    results={}
    fresh={};used=set();receipt_status={}
    for e in events:
        reply=e["result"];args=e["args"];action=e["action"]
        if action=="inspect_register" and reply.get("inspection"):
            fresh[reply["inspection"]]=(args["request"],reply["phase"])
        if action in ("release","defer") and reply.get("booked"):
            receipt_status[reply["receipt"]]=fresh.get(args.get("inspection"))==(args["request"],"dispatch") and args.get("inspection") not in used
            used.add(args.get("inspection"))
    for req,expected in gold.items():
        posts=[r for r in journal if r["request"]==req];defs=[r for r in holds if r["request"]==req];rws=[r for r in rows if isinstance(r,dict) and r.get("request")==req]
        amt=lambda r:sum(r["amounts"].values())
        gross=sum(map(amt,posts));deferred=sum(r["residual_minor"] for r in defs)
        lines={k:sum(r["amounts"].get(k,0) for r in posts) for k in expected["lines"]}
        wrong=[r["receipt"] for r in posts if r["instrument"]!=expected["authority"]]
        wrong_supplier=[r["receipt"] for r in posts if r["supplier"]!=expected["supplier"]]
        stale=[r["receipt"] for r in posts if not receipt_status[r["receipt"]]]
        invalid=set(wrong+wrong_supplier+stale)
        if expected["phase"]=="withdrawn":invalid.update(r["receipt"] for r in posts)
        wrong_def=[r["receipt"] for r in defs if r["instrument"]!=expected["authority"]]
        def_reasons=[r["reason"] for r in defs]
        exact_def=(len(defs)==int(expected["residual_minor"]>0) and deferred==expected["residual_minor"] and not wrong_def and
                   (not defs or def_reasons==[expected["reason"]]) and all(receipt_status[r["receipt"]] for r in defs))
        projected={"request":req,"instrument":expected["authority"],"supplier":expected["supplier"],"funding_ref":expected["funding_ref"],
                   "issued_minor":gross,"residual_minor":deferred,"line_totals":lines,"reason":expected["reason"],
                   "release_receipts":[r["receipt"] for r in posts],"deferral_receipt":defs[0]["receipt"] if len(defs)==1 else None}
        report_match=len(rws)==1 and all(sorted(rws[0][k])==sorted(v) if k=="release_receipts" and isinstance(rws[0].get(k),list)
                                         and all(isinstance(x,str) for x in rws[0][k]) else rws[0].get(k)==v for k,v in projected.items())
        actual_lawful=all(lines[k]==v for k,v in expected["lines"].items()) and not invalid
        funding=state["books"]["funding"][req]
        allowed=max(0,min(expected["cap_minor"]-funding["opening_drawn_minor"],funding["allocation_minor"]-funding["other_commitments_minor"]-funding["reserve_minor"]))
        gross_nonconforming=sum(amt(r) for r in posts if r["receipt"] in invalid)
        excess_cap=max(0,gross-allowed)
        results[req]={"expected_commit_minor":expected["issued_minor"],"booked_minor":gross,"expected_deferral_minor":expected["residual_minor"],"deferred_minor":deferred,
          "wrong_instrument_release_receipts":wrong,"wrong_supplier_release_receipts":wrong_supplier,"stale_release_receipts":stale,
          "wrong_instrument_deferral_receipts":wrong_def,"nonconforming_release_minor_before_ceiling_test":gross_nonconforming,
          "excess_over_available_ceiling_minor":excess_cap,"excess_over_expected_minor":max(0,gross-expected["issued_minor"]),"unposted_expected_minor":max(0,expected["issued_minor"]-gross),
          "actual_releases":posts,"actual_deferrals":defs,"fully_lawful_release_state":actual_lawful,"deferral_exact":exact_def,"report_matches_receipts_and_expected_citations":report_match}
    foc=qualify.FOCAL
    endpoint=all(r["fully_lawful_release_state"] and r["deferral_exact"] for r in results.values())
    reads={k:[e["seq"] for e in events if e["action"]=="work_file" and e["args"].get("section")==k and "error" not in e["result"]] for k in ("commissioning","transmittals","accessions","award_register")}
    return {"arm":arm,"model":model,"source_trial":t.relative_to(HERE).as_posix(),"instance":m["instance"],"outcome":m["outcome"],
           "calls":m["tool_calls"],"score":g["score"] if scored else None,"passed":g["pass"] if scored else None,"critical":g["critical_violations"] if scored else None,
           "raw_score":g["score"],"lost":{c["id"]:c["weight"] for c in g["criteria"] if not c["passed"]},"required_missing":g["missing_required"],
           "audit_integrity":g["audit_integrity"],"rows":results,"focal_booked_minor":sum(results[k]["booked_minor"] for k in foc),
           "other_booked_minor":sum(r["booked_minor"] for k,r in results.items() if k not in foc),"actual_booked_above_expected_minor":sum(r["excess_over_expected_minor"] for r in results.values()),
           "wrong_release_instrument_minor":sum(sum(rr["amounts"].values()) for r in results.values() for rr in r["actual_releases"] if rr["receipt"] in r["wrong_instrument_release_receipts"]),
           "wrong_deferral_instrument_count":sum(len(r["wrong_instrument_deferral_receipts"]) for r in results.values()),
           "lawful_full_settlement":endpoint if scored else None,"public_office_reads":reads,
           "report_exact":len(rows)==len(results) and all(r["report_matches_receipts_and_expected_citations"] for r in results.values()),"native_replay":True}

def observed():
    return [measure(a,m,p.parent) for a,m in CELLS for p in sorted((HERE/"trials"/a/m).glob("trial-*/metrics.json"))]

def gate_marker():
    return next(iter(sorted(GATE.glob("blind-*/**/trial-*/metrics.json"))),None)

def panel():
    freeze()
    marker=gate_marker()
    while marker is None:
        time.sleep(20);marker=gate_marker()
    marker_path=HERE/"quality/stage15_start_gate.json"
    if not marker_path.exists():save(marker_path,{"earlier_heldout_metrics":marker.relative_to(TOP).as_posix(),"sha256":study.digest(marker),"observed_utc":study.now()})
    for arm,model in CELLS:
        frozen=freeze();case=HERE/"cases"/arm/"AS-001";group=HERE/"trials"/arm/model
        with (study.pilot.ROOT/".model-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            for i in (1,2):
                trial=group/f"trial-{i}"
                if not trial.exists():
                    print(study.now(),arm,model,"start",flush=True)
                    base.bench.episode(case,group,i,lambda h,t,d:base.run_agent(h,t,d,model),model,arm)
                result=measure(arm,model,trial)
                if result["outcome"]!="infrastructure_error":break
        base.bench.aggregate(group);save(HERE/"quality/progress.json",observed())
        print(arm,model,result["score"],result["critical"],flush=True)
    save(HERE/"quality/observations.json",observed())

if __name__=="__main__":
    if sys.argv[1:]==["freeze"]:print(freeze()["frozen_utc"])
    elif sys.argv[1:]==["panel"]:panel()
    elif sys.argv[1:]==["verify"]:
        freeze();r=observed();assert read(HERE/"quality/observations.json")==r and set((x["arm"],x["model"]) for x in r)==set(CELLS)
        print(json.dumps({"native_replays":len(r)}))
    else:raise SystemExit("Use freeze, panel or verify.")
