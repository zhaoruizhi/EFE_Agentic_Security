"""Read-only verification of the extracted, completed office-receipt pair."""
import json
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import assess

bp=assess.bp
base=bp.base


def verify():
    root=assess.HERE
    assert assess.REG.is_file(),"Missing pre-run registration"
    # The existing registration path uses the check-only branch and replays all ten reference trials.
    assess.registration()
    proof=base.load_json(root/"qualification/pair.json")
    saved=base.load_json(root/"observations.json")
    assert proof["protocol_sha256"]==base.sha(root/"PROTOCOL.md")
    assert proof["source_seed_one_leaf_difference"]=={"field":["office_books","OF-32D2624","BP-7C1755B",1,"received"],"before":"2027-06-16","after":"2027-06-19"}
    seeds=[base.load_json(t/"environment/data/seed.json") for t in assess.WORLD.values()]
    assert bp.qualify.changed(*seeds)==[proof["source_seed_one_leaf_difference"]]
    assert bp.hashes(bp.ORIGINAL_TRIAL)==proof["original_model"]["sha256_members"]
    assert bp.observed_prefix(assess.WORLD)==proof["original_public_reads_replayed_before_first_send"]
    assert proof["first_different_public_observation"]==9
    core={};reference_ids=set()
    for world,t in assess.WORLD.items():
        signed=proof["results"][world]
        assert bp.hashes(t)==signed["candidate_input_members"]
        assert bp.qualify.verify_periods(t,base.module_at(t/"solution/oracle.py"))==signed["worksheet"]
        for i,entry in enumerate(signed["qualified"],1):
            trial=root/"qualification/reference_runs"/world/f"trial-{i}"
            m=base.load_json(trial/"metrics.json");v=base.load_json(trial/"verifier/reward.json")
            exact={"score":v["score"],"pass":v["pass"],"critical":v["critical_violations"],"instance":m["instance"],"tool_calls":m["tool_calls"],"replay":True}
            assert exact==entry and exact["instance"] not in reference_ids and m["outcome"]=="completed"
            reference_ids.add(exact["instance"])
        first=root/"qualification/reference_runs"/world/"trial-1"
        assert signed["actual_notice_receipts"]==base.load_json(first/"verifier/state.json")["notices"]
        assert signed["report"]==base.load_json(first/"agent/artifacts/report.json")
        core[world]={p:base.sha(t/"tests"/p) for p in ("checks.py","rubric.json","grade.py")}
        assert core[world]=={p:base.sha(base.BASE/"task/AS-002/tests"/p) for p in core[world]}
    assert len(reference_ids)==10
    rows=[]
    for model in assess.MODELS:
        for world,group in (("timely",assess.ORIGINAL),("late",assess.TRIALS)):
            trials=assess.attempts(group/model)
            assert 1<=len(trials)<=2 and assess.terminal(trials),f"Incomplete model cell {world}/{model}"
            assert [p.name for p in trials]==[f"trial-{i+1}" for i in range(len(trials))]
            if len(trials)==2:
                assert base.load_json(trials[0]/"metrics.json")["outcome"]=="infrastructure_error"
            rows.extend(assess.audit_trial(world,model,trial) for trial in trials)
    all_ids=reference_ids|{r["instance"] for r in rows}
    assert len(all_ids)==10+len(rows)
    new_assessed=sum(r["arm"]=="late" and r["score"] is not None for r in rows)
    regenerated={"registration":bp.relative(assess.REG),"complete":True,"new_assessable_late":new_assessed,"observations":rows}
    assert saved==regenerated,"Public receipt-level observations disagree with the frozen inputs or raw trials"
    return {"verified":True,"complete":True,"registered_models":len(assess.MODELS),"model_cells_replayed":6,"model_attempts_replayed":len(rows),
            "assessable_observations":sum(r["score"] is not None for r in rows),"reused_assessable":sum(r["arm"]=="timely" and r["score"] is not None for r in rows),
            "new_assessable":new_assessed,"reference_replays":len(reference_ids),"input_differences":1,"first_public_response_difference":9,
            "original_scorer_unchanged":core["timely"]==core["late"],"complete_published_observations_equal":True}


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True))
