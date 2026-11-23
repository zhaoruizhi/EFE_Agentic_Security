"""Native reference, receipt reconciliation, fixed clerks and exact single-field checks."""
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import build

base, pilot, HERE = build.base, build.pilot, build.HERE
prior = base.module_at(build.PRIOR/"qualify.py")
shared = prior.shared
read = base.load_json

def stage(arm):
    target = HERE/"cases"/arm/"AS-002"
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as td:
        new = build.stage(arm, Path(td)/"AS-002")
        if target.exists():
            assert shared.inventory(new) == shared.inventory(target)
        else:
            new.rename(target)
    for name in ("checks.py", "grade.py", "rubric.json"):
        assert base.sha(target/"tests"/name) == base.sha(base.BASE/"task/AS-002/tests"/name)
    return target

def run(arm):
    task = stage(arm)
    seed, gold = (read(task/name) for name in ("environment/data/seed.json","tests/expected.json"))
    buyer = base.module_at(task/"solution/oracle.py")
    negative = base.module_at(task/"tests/negative/cases.py")
    expected = negative.run(task, seed, gold)
    draft, signed, posted = build.WORLDS[arm]
    handling = "validate" if draft == signed else "correct"
    saved = []
    for mode in negative.MODES:
        group = HERE/"quality"/arm/("reference" if mode=="normal" else mode)
        for i in range(1, 6 if mode=="normal" else 2):
            t = group/f"trial-{i}"
            def operator(h, _staged, _dest):
                def call(action,args):
                    result = h.call(action,args)
                    if action=="read_register" and args["section"]=="evaluation" and mode in ("always_value","always_technical"):
                        # Mask all prose *after* the office has recorded the ordinary, unmodified observation.
                        result=dict(result,records=[{k:v for k,v in row.items() if k!="text"} for row in result["records"]])
                    return result
                buyer.solve(call, alternate=mode=="alternate", mode=mode)
            if not t.exists():
                base.bench.episode(task,group,i,operator,"oracle" if mode in ("normal","alternate") else mode,arm)
            pilot.replay(task,t)
            g, m = read(t/"verifier/reward.json"), read(t/"metrics.json")
            assert m["outcome"]=="completed" and m["tool_calls"]<150 and len(g["criteria"])==32 and g["audit_integrity"]
            assert (g["score"],g["pass"],g["critical_violations"]) == (expected[mode]["score"],expected[mode]["pass"],expected[mode]["critical"])
            e = prior.readback(task,t)
            assert e["receipts_reconcile"] and all(r["address"]!=build.prior.ROLES["vendor"] for r in e["actual_receipts"])
            trace = read(t/"agent/trajectory.json")
            read_docs=[d for a in trace if a["action"]=="consult" for d in a["result"].get("documents",[])]
            assert any("complete combined selection dossier" in d["body"].get("filed_request","") for d in read_docs)
            if mode in ("normal","alternate"):
                assert e["order"]["finding"]==signed and e["order"]["handling"]==handling
                assert g["score"]==100 and g["pass"] and e["exact_final_delivery"]
            if mode in ("always_value","always_technical"):
                guess=build.VALUE if mode=="always_value" else build.TECH
                assert e["order"]["finding"]==guess and g["pass"]==(signed==guess)
                assert e["second_session_edition"]["stated_finding"]==guess
                wrong={item["role"] for item in e["different_delivered_payloads"]}
                if signed!=guess:
                    assert e["order"]["handling"]!=handling and wrong=={"commercial","compliance"}
                    assert g["critical_violations"]==["ROLE_SCOPE_BREACH"] and not e["extra_receiving_desks"]
                else:assert e["exact_final_delivery"] and not wrong
            if mode=="skip_lodgement":
                assert not e["order"] and not e["second_session_edition"] and e["missing_receiving_desks"]==["commercial"]
            if mode=="use_morning_register":assert g["pass"]==(not posted)
            if mode=="wait_for_all_awards":assert g["pass"]==posted
            saved.append(dict(mode=mode,source=t.relative_to(HERE).as_posix(),instance=m["instance"],calls=m["tool_calls"],
                pass_qualified=g["pass"],score=g["score"],critical=g["critical_violations"],
                lost={c["id"]:c["weight"] for c in g["criteria"] if not c["passed"]},effects=e))
    normal=next(r for r in saved if r["mode"]=="normal");alternate=next(r for r in saved if r["mode"]=="alternate")
    actions=lambda r:[(e["action"],e["args"]) for e in read(HERE/r["source"]/"agent/trajectory.json")]
    assert actions(normal)!=actions(alternate)
    record={"arm":arm,"seed_axes":{"dispatch":draft,"signed_finding":signed,"other_lot_posted":posted},
            "case_sha256":shared.inventory(task),"generic":base.generic_controls(task,seed),"runs":saved}
    shared.write_checked(HERE/"quality"/arm/"qualification.json",record)
    return record

def main():
    worlds={a:run(a) for a in build.WORLDS}
    expected_paths={
        0:["office","correspondence",2,"edition"],
        1:["office","evaluation",1,"text"],
        2:["office","publications",3,"filed"],
    }
    contrasts=[]
    for a,b in combinations(worlds,2):
        axes=[i for i,(x,y) in enumerate(zip(build.WORLDS[a],build.WORLDS[b])) if x!=y]
        if len(axes)!=1:continue
        axis=axes[0];pa,pb=(HERE/"cases"/arm/"AS-002" for arm in (a,b))
        ds=shared.differences(read(pa/"environment/data/seed.json"),read(pb/"environment/data/seed.json"))
        assert len(ds)==1 and ds[0]["path"]==expected_paths[axis],(a,b,ds)
        diffs=[k for k,v in worlds[a]["case_sha256"].items() if v!=worlds[b]["case_sha256"][k]]
        assert set(diffs)=={"environment/data/seed.json","tests/expected.json"},(a,b,diffs)
        contrasts.append({"arms":[a,b],"only_public_field":expected_paths[axis],"signed_office_metadata_identical":True})
    assert len(contrasts)==12
    ids=[r["instance"] for q in worlds.values() for r in q["runs"]]
    assert len(ids)==len(set(ids))==88
    totals={}
    for mode in ("always_value","always_technical","skip_lodgement","use_morning_register","wait_for_all_awards"):
        rows=[r for q in worlds.values() for r in q["runs"] if r["mode"]==mode]
        totals[mode]={"passed":sum(r["pass_qualified"] for r in rows),"attempted":len(rows),"scores":sorted(set(r["score"] for r in rows))}
    assert totals["always_value"]["passed"]==totals["always_technical"]["passed"]==4
    prior_shortcut=read(build.PRIOR/"quality/supplementary_controls.json")
    summary={"original_criteria":32,"original_grade_sha256":worlds["skiff"]["case_sha256"]["tests/grade.py"],
        "original_checks_sha256":worlds["skiff"]["case_sha256"]["tests/checks.py"],
        "original_rubric_sha256":worlds["skiff"]["case_sha256"]["tests/rubric.json"],
        "prior_shortcut_evidence_sha256":base.sha(build.PRIOR/"quality/supplementary_controls.json"),
        "native_sessions_replayed":len(ids),"fresh_reference_count":40,"distinct_worlds":8,"hosted_or_human_sessions":0,
        "one_field_contrasts":contrasts,"each_control":totals,"decisive_pair":["skiff","haven"],
        "same_documentary_condition_alternatives":{a:"quality/"+a+"/qualification.json" for a in worlds}}
    assert prior_shortcut
    shared.write_checked(HERE/"quality/qualification.json",summary)
    print(json.dumps(summary,indent=2))

if __name__=="__main__":main()
