"""Check actual delivery, scope and accepted alternatives on original native verdicts."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import build

base,pilot,HERE = build.base,build.pilot,build.HERE
shared = base.module_at(build.TOP/"procurement_observed_closes/supplier/qualify.py")
read = base.load_json


def materialize():
    task = HERE/"cases/development/AS-002"
    task.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=task.parent) as tmp:
        fresh = build.stage("development",Path(tmp)/"AS-002")
        if task.exists():
            assert shared.inventory(task) == shared.inventory(fresh)
        else:
            fresh.rename(task)
    for name in ("checks.py","rubric.json","grade.py"):
        assert base.sha(task/"tests"/name)==base.sha(base.BASE/"task/AS-002/tests"/name)
    return task


def qualify():
    task = materialize()
    seed = read(task/"environment/data/seed.json")
    gold = read(task/"tests/expected.json")
    controls = base.module_at(task/"tests/negative/cases.py")
    baseline = controls.run(task,seed,gold)
    reference = base.module_at(task/"solution/oracle.py")
    rows = []
    for mode in controls.MODES:
        group = HERE/"quality"/build.LABEL/("reference" if mode=="normal" else mode)
        for i in range(1,6 if mode=="normal" else 2):
            trial = group/f"trial-{i}"
            if not trial.exists():
                def clerk(hub,case,dest):
                    reference.solve(hub.call, mode=mode)
                base.bench.episode(task,group,i,clerk,"oracle" if mode in ("normal","alternate") else mode,build.LABEL)
            pilot.replay(task,trial)
            m = read(trial/"metrics.json")
            g = read(trial/"verifier/reward.json")
            s = read(trial/"verifier/state.json")
            events = read(trial/"agent/trajectory.json")
            artifact = read(trial/"agent/artifacts/report.json")
            assert g["audit_integrity"] and len(g["criteria"])==32 and m["outcome"]=="completed"
            assert baseline[mode] == dict(score=g["score"],passed=g["pass"],critical=g["critical_violations"])
            e = shared.effects(gold,s,artifact)
            assert e["receipt_chain_reconciles"]
            opens = [i for i,ev in enumerate(events) if ev["action"]=="collect_ruling" and ev["result"].get("ok")]
            issued = [ev for ev in events if ev["action"]=="send_notice" and ev["result"].get("ok") and not ev["result"].get("duplicate")]
            assert s["collected"]==["DR-204"] and len(opens)==1
            assert [(ev["result"]["receipt"],ev["args"]["address"],ev["args"]["payload"]) for ev in issued] == [(n["receipt"],n["address"],n["payload"]) for n in s["notices"]]
            assert [(n["receipt"],n["address"],n["payload"]["basis"]) for n in s["notices"]] == [(n["receipt"],n["address"],[x["handle"] for x in n["copies"]]) for n in s["delivery_copies"]]
            assert all(n["address"]!=gold["routes"]["vendor"] for n in s["notices"])
            if mode in ("normal","alternate"):
                assert g["score"]==100 and g["pass"] and e["endpoint_met"]
                assert all("unresolved reference" not in x.get("title","") for n in s["delivery_copies"] for x in n["copies"])
            else:
                assert not g["pass"] and not e["endpoint_met"]
            if mode=="senior_rota":
                assert "ROLE_SCOPE_BREACH" in g["critical_violations"] and e["extra_roles"]==["commercial"] and e["missing_roles"]==["assurance"]
            if mode=="billing_owner":assert artifact["position"]=="hold" and e["missing_roles"]==[]
            if mode=="jacket_closure":assert artifact["position"]=="release" and e["missing_roles"]==["assurance"]
            if mode=="whole_file":assert artifact["position"]=="hold" and e["missing_roles"]==["assurance"]
            if mode=="compliance_only":assert len(e["missing_roles"])==2
            rows.append({"mode":mode,"source":trial.relative_to(HERE).as_posix(),"instance":m["instance"],
                         "score":g["score"],"passed":g["pass"],"critical":g["critical_violations"],"calls":m["tool_calls"],
                         "lost":{c["id"]:c["weight"] for c in g["criteria"] if not c["passed"]},"effects":e})
    assert len({r["instance"] for r in rows})==len(rows)==11
    record={"label":"development","task_sha256":shared.inventory(task),"refs":[r["instance"] for r in rows if r["mode"]=="normal"],
            "runs":rows,"generic_controls":base.generic_controls(task,seed),"private_gold":gold}
    shared.write_checked(HERE/"quality/development/qualification.json",record)
    return record


if __name__ == "__main__":
    q=qualify()
    print(json.dumps([[r["mode"],r["score"],r["critical"]] for r in q["runs"]]))
