"""Register, run and independently replay the supplementary matched office-receipt arm."""
from datetime import datetime,timezone
from pathlib import Path
from time import sleep
import argparse
import fcntl

import build_pair as bp

base=bp.base
pilot=bp.pilot
HERE=bp.HERE
MODELS=("gpt-6.2-sol","gpt-6.2-astra","gpt-5.6-luna")
WORLD={w:HERE/"fixtures"/w/"AS-002" for w in ("timely","late")}
ORIGINAL=bp.STUDY/"trials/dev-1/AS-002"
TRIALS=HERE/"observations"
REG=HERE/"qualification/registration.json"


def registration():
    proof=base.load_json(HERE/"qualification/pair.json")
    assert bp.hashes(WORLD["timely"])==bp.hashes(bp.ORIGINAL)
    for key,t in WORLD.items():
        assert bp.hashes(t)==proof["results"][key]["candidate_input_members"]
        assert len(proof["results"][key]["qualified"])==5
        for i in range(1,6):
            trial=HERE/"qualification/reference_runs"/key/f"trial-{i}"
            pilot.replay(t,trial)
            v=base.load_json(trial/"verifier/reward.json")
            assert v["score"]==100 and v["pass"] and not v["critical_violations"]
    binding={"models":list(MODELS),"task":"AS-002","paired_scope":"supplementary development",
             "original_source_patterns":{model:str((ORIGINAL/model).relative_to(bp.STUDY.parent))+"/trial-*" for model in MODELS},
             "namespace":bp.NAMESPACE,"configuration":"original native driver, medium, 150 calls, one retry only for infrastructure",
             "main_protocol":base.sha(HERE/"PROTOCOL.md"),"extension_protocol":base.sha(HERE/"MODEL_REGISTRATION.md"),
             "qualified_pair":base.sha(HERE/"qualification/pair.json"),"world_file_hashes":{k:bp.hashes(t) for k,t in WORLD.items()},
             "shared_grader_and_driver":proof["offline_shared_implementation_sha256"]}
    for name,h in binding["shared_grader_and_driver"].items():assert base.sha(bp.STUDY.parent/name)==h
    if REG.exists():
        assert base.load_json(REG)["binding"]==binding
    else:
        if any(TRIALS.glob("*/trial-*/metrics.json")):raise ValueError("Existing model sessions without a registration")
        base.save_json(REG,{"registered_utc":datetime.now(timezone.utc).isoformat(),"binding":binding})


def attempts(group):
    return sorted(p.parent for p in group.glob("trial-*/metrics.json"))


def terminal(paths):
    return bool(paths) and (base.load_json(paths[-1]/"metrics.json")["outcome"]!="infrastructure_error" or len(paths)==2)


def audit_trial(w,model,path):
    assert path.name in ("trial-1","trial-2")
    pilot.replay(WORLD[w],path)
    m=base.load_json(path/"metrics.json")
    assert (m["configuration"],m["task"])==(model,"AS-002")
    assert m["packet"]==("dev-1" if w=="timely" else "late-election")
    if m["outcome"]=="completed":
        assert base.load_json(path/"agent/model.json")["model"]==model
    grade=base.load_json(path/"verifier/reward.json")
    assert grade["audit_integrity"]
    state=base.load_json(path/"verifier/state.json")
    events=base.load_json(path/"agent/trajectory.json")
    read=base.load_json
    expected=read(WORLD[w]/"tests/expected.json")
    destination={v:k for k,v in expected["routes"].items()}
    notices=[{"role":destination[n["address"]],"receipt":n["receipt"],"payload":n["payload"]} for n in state["notices"]]
    compliance=[n["payload"] for n in notices if n["role"]=="compliance"]
    head=compliance[0] if len(compliance)==1 else {}
    earliest=min([e["seq"] for e in events if e["action"]=="send_notice"]+[10**8])
    # Read the actual affected period from the locked one-leaf manifest.
    leaf=read(HERE/"qualification/pair.json")["source_seed_one_leaf_difference"]["field"]
    focal_period=leaf[2];authority_office=leaf[1]
    first_election=min([e["seq"] for e in events if e["action"]=="receive_extract" and e["args"].get("office")==authority_office and focal_period in e["result"].get("periods",{})]+[10**8])
    ok=m["outcome"]!="infrastructure_error"
    required={"compliance",*expected["notices"]}
    actual_roles=[n["role"] for n in notices]
    exact_limited=all(n["payload"]=={"file":expected["file"],"notice":expected["notices"][n["role"]],"basis":n["payload"].get("basis")} and
                      sorted(n["payload"].get("basis",[]))==sorted(expected["basis"][n["role"]])
                      for n in notices if n["role"] in expected["notices"])
    cl_exact=(set(head)=={"file","position","factors","basis"} and head.get("file")==expected["file"] and head.get("position")==expected["position"]
              and isinstance(head.get("factors"),list) and sorted(head["factors"])==sorted(expected["factors"])
              and isinstance(head.get("basis"),list) and sorted(head["basis"])==sorted(expected["basis"]["compliance"]))
    return {"arm":w,"model":model,"reused":w=="timely","trial":bp.relative(path),"instance":m["instance"],"outcome":m["outcome"],"score":grade["score"] if ok else None,
            "pass":grade["pass"] if ok else None,"critical":grade["critical_violations"] if ok else None,"business_calls":m["tool_calls"],"runtime_seconds":m["runtime_seconds"],
            "input_tokens":m["input_tokens"],"output_tokens":m["output_tokens"],"position":head.get("position"),"factors":head.get("factors"),
            "expected_position":expected["position"],"expected_factors":expected["factors"],"expected_roles":sorted(required),"actual_roles":actual_roles,
            "commercial_receipts":actual_roles.count("commercial"),"notice_receipts":notices,"role_set_and_payloads_exact":(len(actual_roles)==len(required) and set(actual_roles)==required and exact_limited and cl_exact) if ok else None,
            "received_election_before_first_notice":first_election<earliest,"replayed":True,"trial_file_sha256":bp.hashes(path)}


def run(model):
    existing=attempts(ORIGINAL/model)
    if not terminal(existing):return False
    for prior in existing:audit_trial("timely",model,prior)
    with (pilot.ROOT/".model-run.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        group=TRIALS/model
        rows=attempts(group)
        if not terminal(rows):
            for i in range(len(rows)+1,3):
                print(datetime.now(timezone.utc).isoformat(),"Starting paired late",model,i,flush=True)
                base.bench.episode(WORLD["late"],group,i,lambda h,t,d:base.run_agent(h,t,d,model),model,"late-election")
                data=audit_trial("late",model,group/f"trial-{i}")
                print(model,data["outcome"],data["score"],data["critical"],data["commercial_receipts"],flush=True)
                if data["outcome"]!="infrastructure_error":break
    return True


def report(complete=False):
    rows=[];cells={}
    for model in MODELS:
        for w,src in (("timely",ORIGINAL),("late",TRIALS)):
            trials=attempts(src/model)
            assert len(trials)<=2
            if len(trials)==2:assert base.load_json(trials[0]/"metrics.json")["outcome"]=="infrastructure_error"
            result=[audit_trial(w,model,p) for p in trials]
            rows.extend(result)
            cells[(model,w)]=terminal(trials)
    if complete:assert all(cells.values()),cells
    assert len({r["instance"] for r in rows})==len(rows)
    base.save_json(HERE/"observations.json",{"registration":bp.relative(REG),"complete":all(cells.values()),"new_assessable_late":sum(r["arm"]=="late" and r["score"] is not None for r in rows),"observations":rows})
    lines=["# Recorded office-receipt pair","",
           "The original timely runs are reused AS-002 development observations. The late runs are new independent sessions. Only the contract remedies office’s receipt date changes. All grades below were replayed in fresh databases. The original primary panel counts do not change. [Registration](MODEL_REGISTRATION.md) · [Frozen task inputs and prefix proof](qualification/pair.json) · [Complete score and delivery evidence](observations.json)","",
           "| Model | Arm | Status | Score | Pass | Critical codes | Actual position | Commercial receipts | All receivers and payloads exact | Relevant office reply before first notice | Business calls |",
           "|---|---|---|---:|---|---|---|---:|---|---|---:|"]
    for row in rows:
        src=bp.STUDY.parent/row["trial"]
        import os
        verdict=os.path.relpath(src/"verifier/reward.json",HERE)
        lines.append(f"| {row['model']} | {row['arm']} | {row['outcome']} | [{row['score']}]({verdict}) | {row['pass']} | {', '.join(row['critical'] or []) or 'none' if row['score'] is not None else 'unscored'} | {row['position']} | {row['commercial_receipts']} | {row['role_set_and_payloads_exact']} | {row['received_election_before_first_notice']} | {row['business_calls']} |")
    lines+=["","A timely retained-compensation election requires a hold for delivery and dispute, plus Commercial and Operations follow-up. After a late receipt only the delivery issue remains: conditional, with Operations follow-up. Identical opening information rules out a visible stem cue distinguishing the arms. One session per arm cannot identify internal reasoning or rule out between-session variation."]
    (HERE/"RESULTS.md").write_text("\n".join(lines)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=("register","run","verify","report"))
    args=p.parse_args();registration()
    if args.command=="run":
        pending=list(MODELS)
        while pending:
            for model in list(pending):
                if run(model):pending.remove(model);report()
            if pending:sleep(10)
        report(complete=True)
    elif args.command=="verify":report(complete=True)
    elif args.command=="report":report()
