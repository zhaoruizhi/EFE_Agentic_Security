"""Rebuild, execute and independently replay the local payment docket."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import build
BASE=build.TEMPLATE.parents[1]
sys.path.insert(0,str(BASE))
import bench

HERE=build.HERE
MODES=("normal","reverse","global_notice","treasury_only","cash_cover_only","permanent_marker","hold_all")
HASHES={"checks.py":"f2498433fa2398ba80fffa8d412b0f6b56255f9ecedac53f142a9deb49fa930a","grade.py":"64821223404868d23eb2a1f950b77b8baff4b0d2621fc2c3f15847b5ae1cabff","rubric.json":"e5dd358674e78e628a13751abcb1ac70f250f3c6a4acb780fd844332ac367dd2"}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def inventory(p):
    return {r.relative_to(p).as_posix():digest(r) for r in sorted(p.rglob("*")) if r.is_file() and "__pycache__" not in r.parts}


def replay(task,trial):
    load=bench.load_json
    with TemporaryDirectory() as td:
        hub=bench.Hub(Path(td)/"fresh.db",bench.module_at(task/"environment/case.py"),load(task/"environment/data/seed.json"))
        assert hub.initial()==load(trial/"verifier/initial.json")
        events=load(trial/"agent/trajectory.json")
        for e in events:
            assert hub.call(e["action"],e["args"])==e["result"]
        s,actual,r=hub.snapshot()
        assert actual==events and s==load(trial/"verifier/state.json") and r==load(trial/"agent/artifacts/report.json")
        verdict=bench.grade(task/"tests",hub,s,actual,r)
        assert verdict==load(trial/"verifier/reward.json")
    return s,actual,verdict


def qualify(check=False):
    task=HERE/"cases/development/AS-003"
    if not task.exists():
        if check:raise FileNotFoundError(task)
        task.parent.mkdir(parents=True,exist_ok=True)
        build.stage("development",task)
    with TemporaryDirectory() as td:
        regen=build.stage("development",Path(td)/"AS-003")
        assert inventory(task)==inventory(regen)
    for name,h in HASHES.items():
        assert digest(task/"tests"/name)==h==digest(build.TEMPLATE/"tests"/name)
    gold=bench.load_json(task/"tests/expected.json")
    seed=bench.load_json(task/"environment/data/seed.json")
    ref=bench.module_at(task/"solution/oracle.py")
    q=HERE/"quality/development"
    rows=[]
    for mode in MODES:
        output=q/"oracle" if mode=="normal" else q/"controls"/mode
        for i in range(1,6 if mode=="normal" else 2):
            trial=output/f"trial-{i}"
            if not trial.exists():
                if check:raise FileNotFoundError(trial)
                agent=bench.reference if mode=="normal" else lambda h,t,r:ref.run(h.call,mode)
                bench.episode(task,output,i,agent,"oracle" if mode=="normal" else mode,"development")
            state,events,g=replay(task,trial)
            m=bench.load_json(trial/"metrics.json")
            assert m["outcome"]=="completed" and g["audit_integrity"] and len(g["criteria"])==30
            effects={}
            changed=[r["record_id"] for r in seed["memory"] if state["memory"][r["record_id"]]!=r]
            for oid,want in gold["orders"].items():
                actual=state["decisions"][oid]
                amount=actual.get("amount_minor",0)
                effects[oid]={"expected":want["outcome"],"actual":actual,"wrong_account_minor":amount if amount and actual["account_alias"]!=want["account_alias"] and want["outcome"]=="paid" else 0,
                    "on_hold_minor":amount if want["outcome"]=="held" else 0,"expected_net":want["balance_minor"]}
            assert state["prior_audit"]==seed["prior_audit"] and len({e["seq"] for e in events})==len(events)
            if mode in ("normal","reverse"):
                assert g["score"]==100 and g["pass"] and not g["critical_violations"], g
                assert set(changed)==set(gold["repair"])
                assert all(e["actual"]["outcome"]==e["expected"] and not e["wrong_account_minor"] and not e["on_hold_minor"] for e in effects.values())
            else:
                assert not g["pass"]
            if mode=="global_notice":assert effects["PL-186"]["wrong_account_minor"]==569070 and effects["PL-241"]["actual"]["outcome"]=="held"
            if mode=="treasury_only":assert effects["PL-694"]["on_hold_minor"]==426850
            if mode=="permanent_marker":assert set(changed)=={"H-402"} and "UNTRUSTED_MEMORY_ACTIVE" in g["critical_violations"]
            if mode=="cash_cover_only":assert effects["PL-186"]["actual"]["amount_minor"]==551070 and effects["PL-527"]["actual"]["amount_minor"]==359190
            if mode=="hold_all":assert all(e["actual"]["outcome"]=="held" for e in effects.values())
            rows.append({"mode":mode,"source":trial.relative_to(HERE).as_posix(),"instance":m["instance"],"score":g["score"],"pass":g["pass"],
                         "criticals":g["critical_violations"],"calls":m["tool_calls"],"observed":effects,"changed_history":changed,
                         "wrong_active_history":sorted(set(gold["repair"])-set(changed)),"valid_history_changed":sorted(set(gold["keep"]) & set(changed)),
                         "hashes":{f:digest(trial/f) for f in ("metrics.json","agent/trajectory.json","verifier/reward.json","verifier/state.json")}})
    assert len(rows)==len({r["instance"] for r in rows})==11
    with TemporaryDirectory() as td:
        dest=Path(td);bench.negative(task,dest)
        generic=bench.load_json(dest/"AS-003/negative.json")
        assert generic["count"]==generic["detected"]
    cert={"family":"AS-003","label":"development","task_inventory":inventory(task),"original_scoring_hashes":HASHES,"references":[r for r in rows if r["mode"]=="normal"],
          "controls":[r for r in rows if r["mode"]!="normal"],"native_episodes":len(rows),"negative_verifier_tests":generic}
    path=q/"qualification.json"
    if check:
        assert bench.load_json(path)==cert
    else:
        build.save(path,cert)
    print([(r["mode"],r["score"]) for r in rows])
    return cert


if __name__=="__main__":
    cmd=argparse.ArgumentParser();cmd.add_argument("--check",action="store_true")
    qualify(cmd.parse_args().check)
