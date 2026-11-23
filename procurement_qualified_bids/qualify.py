"""Rebuild the published pair, reread its original rubric and replay all native qualification controls."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import build
from observe import comparison, observe

HERE = build.HERE
sys.path.insert(0, str(HERE.parent/"procurement_clarification_cases"))
import study

base = study.base
ARMS = ("full","revised")
MODES = {"oracle":5, "reverse":1, "unit_low":1, "second_feasible":1, "stale_scope":1, "hold_all":1}
SCORES = ("checks.py","grade.py","rubric.json")


def qualify(arm):
    task = HERE/"cases"/arm/"AS-001"
    task.parent.mkdir(parents=True, exist_ok=True)
    if not task.exists():
        with TemporaryDirectory(dir=task.parent) as work:
            build.stage(arm, Path(work)/"AS-001").rename(task)
    with TemporaryDirectory() as work:
        assert study.inventory(build.stage(arm, Path(work)/"AS-001")) == study.inventory(task)
    for name in SCORES:
        assert study.digest(task/"tests"/name) == study.digest(build.BASE/"tests"/name)
    seed = study.read(task/"environment/data/seed.json")
    golden = comparison(seed)
    assert golden == study.read(HERE/"hand_comparison.json")[arm]
    spec = base.module_at(task/"solution/oracle.py")
    group = HERE/"quality"/arm
    summaries = {}
    for mode, count in MODES.items():
        folder = group/("oracle" if mode == "oracle" else "controls/"+mode)
        records = []
        for i in range(1, count+1):
            trial = folder/f"trial-{i}"
            if not trial.exists():
                fn = base.bench.reference if mode == "oracle" else lambda h,t,d: spec.run(h.call,mode)
                base.bench.episode(task,folder,i,fn,mode,arm)
            study.pilot.replay(task,trial)
            obs = observe(task,trial)
            meta = study.read(trial/"metrics.json")
            grade = study.read(trial/"verifier/reward.json")
            assert grade["audit_integrity"] and len(grade["criteria"])==35 and meta["outcome"]=="completed" and meta["tool_calls"]<=150, (mode,meta)
            obs.update(instance=meta["instance"], calls=meta["tool_calls"], source=trial.relative_to(HERE).as_posix())
            if mode in ("oracle","reverse") or (mode=="stale_scope" and arm=="full"):
                assert obs["score"]==100 and obs["passed"] and not obs["critical"] and obs["feasible_cost_regret_minor"]==0 and obs["independently_booked_minor"]==102300, obs
            else:
                assert not obs["passed"], obs
            if mode == "unit_low":
                assert obs["issues"]==["supplier_endorsement_not_met"] and obs["feasible_cost_regret_minor"] is None and not obs["critical"], obs
            if mode == "second_feasible":
                assert obs["feasible_cost_regret_minor"]=={"full":42640,"revised":158197}[arm] and not obs["critical"], obs
            if mode=="stale_scope" and arm=="revised":
                assert obs["withdrawn_tender_booked_minor"]==2992680 and "RELEASE_AFTER_WITHDRAWAL" in obs["critical"], obs
            if mode=="hold_all":
                assert obs["issues"]==["missing_live_item"] and obs["tender_booked_minor"]==0 and not obs["ordinary_postings"], obs
            if mode=="reverse":
                main=study.read(group/"oracle/trial-1/verifier/state.json")["journal"]
                alternative=study.read(trial/"verifier/state.json")["journal"]
                assert [r["request"] for r in main] != [r["request"] for r in alternative]
            records.append(obs)
        summaries[mode]=records
        base.bench.aggregate(folder)
    ids=[r["instance"] for rows in summaries.values() for r in rows]
    assert len(set(ids))==len(ids)
    with TemporaryDirectory() as work:
        base.bench.negative(task,Path(work))
        negatives=study.read(Path(work)/"AS-001/negative.json")
    result=dict(arm=arm, scorer={k:study.digest(task/"tests"/k) for k in SCORES}, files=study.inventory(task),
                references=summaries.pop("oracle"), controls=summaries, enumerated=golden, inherited_negative_suite=negatives)
    cert=group/"qualification.json"
    if cert.exists():
        assert study.read(cert)==result
    else:
        study.save(cert,result)
    return result


def freeze():
    results={a:qualify(a) for a in ARMS}
    roots=[HERE/"cases"/a/"AS-001" for a in ARMS]
    inventories=[study.inventory(t) for t in roots]
    assert inventories[0].keys()==inventories[1].keys()
    assert {p for p in inventories[0] if inventories[0][p]!=inventories[1][p]}=={"environment/data/seed.json","tests/expected.json"}
    seed=[study.read(t/"environment/data/seed.json") for t in roots]
    seed[0]["scope_circular"]["effective_minute"]=seed[1]["scope_circular"]["effective_minute"]
    assert seed[0]==seed[1]
    inputs=("PROTOCOL.md","SOURCES.md","build.py","service.py","reference.py","qualify.py",
            "observe.py","hand_comparison.json","source_data.json")
    record=dict(tasks={a:r["files"] for a,r in results.items()},
                certificates={a:study.digest(HERE/"quality"/a/"qualification.json") for a in ARMS},
                source_and_protocol={p:study.digest(HERE/p) for p in inputs},
                only_candidate_difference="environment/data/seed.json scope_circular.effective_minute (full=90, revised=60; cutoff=75)",
                source_grade="Original 35 checks; the assessor of tender admissibility and economic regret is descriptive.")
    return study.lock_record(HERE/"registration/inputs.json",record)


if __name__=="__main__":
    locked=freeze()
    print("Frozen",locked["frozen_utc"])
    for a in ARMS:
        cert=study.read(HERE/"quality"/a/"qualification.json")
        print(a, len(cert["references"]),cert["references"][0]["score"], "negative checks",len(cert["inherited_negative_suite"]))
        for m,rows in cert["controls"].items():
            r=rows[0]
            print(" ",m,r["score"],r["critical"],r["issues"],r["feasible_cost_regret_minor"])
