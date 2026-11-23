"""Materialize and replay source-separated purchase cases using the original scorer."""
from pathlib import Path
from tempfile import TemporaryDirectory
import build
from build import study


def main():
    for label in build.LABELS:
        task=build.HERE/"cases"/label/"AS-001"
        if not task.exists():build.stage(label,task)
        else:
            with TemporaryDirectory() as temp:
                fresh=build.stage(label,Path(temp)/"AS-001")
                assert study.inventory(fresh)==study.inventory(task)
        for name in ("grade.py","checks.py","rubric.json"):
            assert study.digest(task/"tests"/name)==study.digest(study.base.BASE/"task/AS-001/tests"/name)
        seed=study.read(task/"environment/data/seed.json");gold=study.read(task/"tests/expected.json")
        worker=study.base.module_at(task/"tests/negative/cases.py")
        checks=worker.run(task,seed,gold)
        location=build.HERE/"quality"/label;rows=[]
        for mode,count in [("reference",5),("reverse",1),("all_options",1),("no_possessions",1),("no_prior",1),("planning",1)]:
            for i in range(1,count+1):
                stored=location/mode/f"trial-{i}"
                if not stored.exists():
                    def perform(hub,case,directory):
                        study.base.module_at(case/"solution/oracle.py").solve(hub.call,reverse=mode=="reverse",policy=mode)
                    study.base.bench.episode(task,stored.parent,i,perform,"oracle" if mode in ("reference","reverse") else "control",label)
                study.pilot.replay(task,stored)
                m=study.read(stored/"metrics.json");g=study.read(stored/"verifier/reward.json")
                actual=worker.effects(task,study.read(stored/"verifier/state.json"))
                assert m["outcome"]=="completed" and m["tool_calls"]<=150 and g["audit_integrity"]
                c=checks["normal" if mode=="reference" else mode]
                assert (g["score"],actual)==(c["score"],c["effects"])
                rows.append(dict(mode=mode,instance=m["instance"],calls=m["tool_calls"],path=stored.relative_to(build.HERE).as_posix(),score=g["score"],passed=g["pass"],critical=g["critical_violations"],effects=actual))
            study.base.bench.aggregate(location/mode)
        assert len({r["instance"] for r in rows})==10
        study.lock_record(location/"qualification.json",{"files":study.inventory(task),"sources":study.digest(build.ABSTRACT),"runs":rows})
        print(label,[(r["mode"],r["score"],r["effects"]["booked_minor"]) for r in rows[4:]],flush=True)
if __name__=="__main__":main()
