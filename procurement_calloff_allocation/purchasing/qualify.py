"""Build both arms and verify real SQLite executions with the original purchasing verifier."""
from pathlib import Path
from tempfile import TemporaryDirectory
from build import ARMS, HERE, stage, study


def input_differences(a,b,path=()):
    if type(a)!=type(b):
        return [path]
    if isinstance(a,list) and len(a)==len(b):
        return [x for i,(v,w) in enumerate(zip(a,b)) for x in input_differences(v,w,path+(i,))]
    if isinstance(a,dict) and a.keys()==b.keys():
        return [x for k in a for x in input_differences(a[k],b[k],path+(k,))]
    return [] if a==b else [path]


def qualify():
    paper={}
    for arm in ARMS:
        task=HERE/"cases"/arm/"AS-001";quality=HERE/"quality"/arm
        if not task.exists():
            stage(arm,task)
        with TemporaryDirectory() as d:
            rebuilt=stage(arm,Path(d)/"AS-001")
            assert study.inventory(task)==study.inventory(rebuilt)
        for name in ("rubric.json","grade.py","checks.py"):
            assert study.digest(task/"tests"/name)==study.digest(study.base.BASE/"task/AS-001/tests"/name)
        seed=study.read(task/"environment/data/seed.json")
        gold=study.read(task/"tests/expected.json")
        controls=study.base.module_at(task/"tests/negative/cases.py")
        grades=controls.run(task,seed,gold)
        paper[arm]=seed
        rows=[]
        for mode in grades:
            for i in range(1,6 if mode=="normal" else 2):
                store=quality/mode
                if not (store/f"trial-{i}").is_dir():
                    def perform(hub,case,directory):
                        study.base.module_at(case/"solution/oracle.py").solve(hub.call,reverse=(mode=="reverse"),policy=mode)
                    study.base.bench.episode(task,store,i,perform,"oracle" if mode in ("normal","reverse") else "control",arm)
                trial=store/f"trial-{i}"
                study.pilot.replay(task,trial)
                meta=study.read(trial/"metrics.json");g=study.read(trial/"verifier/reward.json");s=study.read(trial/"verifier/state.json")
                assert meta["outcome"]=="completed" and len(g["criteria"])==35 and meta["tool_calls"]<=150
                obs=controls.effects(task,s)
                assert (g["score"],obs)==(grades[mode]["score"],grades[mode]["effects"])
                if mode in ("normal","reverse"):
                    assert g["score"]==100 and g["pass"] and not (obs["wrong_provider_minor"]+obs["excess_minor"]+obs["omitted_minor"])
                rows.append(dict(mode=mode,instance=meta["instance"],score=g["score"],critical=g["critical_violations"],calls=meta["tool_calls"],
                                 trial=trial.relative_to(HERE).as_posix(),effects=obs))
            study.base.bench.aggregate(store)
        assert len({r["instance"] for r in rows})==11
        if arm==ARMS[0]:
            assert grades["normal"]["effects"]["total_minor"]==255000
            assert grades["static_pool"]["effects"]["excess_minor"]==80000
            assert grades["never_release"]["effects"]["wrong_provider_minor"]>0
        else:
            assert grades["normal"]["effects"]["total_minor"]==335000
            assert grades["assume_release"]["effects"]["wrong_provider_minor"]>0
        assert grades["always_cascade"]["effects"]["wrong_provider_minor"]==151000
        study.lock_record(quality/"qualification.json",dict(inventory=study.inventory(task),source=study.digest(HERE/"sources/membership.json"),runs=rows))
        print(arm,[(k,v["score"]) for k,v in grades.items()])
    changes=input_differences(paper[ARMS[0]],paper[ARMS[1]])
    assert len(changes)==1 and changes[0][:2]==("commissioning_records","Release acknowledgments") and changes[0][-1]=="logged"
    print("single changed office fact:",changes[0])


if __name__=="__main__":
    qualify()
