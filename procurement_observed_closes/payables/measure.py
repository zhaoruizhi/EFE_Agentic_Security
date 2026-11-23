"""Freeze and measure only the five registered AP diagnostic cells."""
import fcntl
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study
base=study.base
CELLS=(("baseline","gpt-6.2-sol"),("baseline","gpt-6.2-astra"),("baseline","gpt-5.6-luna"),
       ("cleared_refund","gpt-6.2-sol"),("late_counter_signature","gpt-6.2-sol"))
LOCK=HERE/"quality/registered_cells.json"


def binding():
    result={}
    for arm in dict(CELLS):
        task=HERE/"cases"/arm/"AS-003";cert=study.read(HERE/"quality"/arm/"qualification.json")
        files=study.inventory(task)
        assert files==cert["files"]
        for f in ("checks.py","grade.py","rubric.json"):
            assert files["tests/"+f]==study.digest(base.BASE/"task/AS-003/tests"/f)
        refs=[]
        for i,r in enumerate(cert["references"],start=1):
            path=HERE/"quality"/arm/"oracle"/f"trial-{i}";study.pilot.replay(task,path)
            g,m=study.read(path/"verifier/reward.json"),study.read(path/"metrics.json")
            assert m["instance"]==r["instance"] and g["score"]==100 and g["pass"] and not g["critical_violations"]
            refs.append(m["instance"])
        assert len(set(refs))==5 and cert["controls"]["published_overpayment_gyd"]==35215
        result[arm]={"files":files,"reference_instances":refs,"certificate_sha256":study.digest(HERE/"quality"/arm/"qualification.json")}
    return {"cells":[list(v) for v in CELLS],"tasks":result,"original_case_namespace":"observed-closes-development-01",
            "source":study.digest(HERE.parent/"sources/payments/source.json"),"protocol":study.digest(HERE/"PROTOCOL.md"),
            "runner":study.digest(Path(__file__)),"driver":study.digest(base.BASE/"model_driver.py"),"grading":study.digest(base.BASE/"shared/grading.py"),
            "runtime":study.digest(base.BASE/"shared/runtime.py"),"strict_panel":"development; five cells; one optional infrastructure-only retry; no score target"}


def freeze():
    if not LOCK.exists() and list((HERE/"trials").glob("*/*/trial-*/metrics.json")):raise RuntimeError("A hosted trial predates registration.")
    return study.lock_record(LOCK,binding())


def panel():
    registration=freeze()
    for arm,model in CELLS:
        task=HERE/"cases"/arm/"AS-003";group=HERE/"trials"/arm/model
        with (study.pilot.ROOT/".model-run.lock").open("a") as mutex:
            fcntl.flock(mutex,fcntl.LOCK_EX)
            assert study.inventory(task)==registration["binding"]["tasks"][arm]["files"]
            for i in (1,2):
                trial=group/f"trial-{i}"
                if not trial.exists():
                    print(study.now(),"Starting",arm,model,i,flush=True)
                    base.bench.episode(task,group,i,lambda h,t,p:base.run_agent(h,t,p,model),model,"dev-1")
                study.pilot.replay(task,trial)
                m=study.read(trial/"metrics.json");g=study.read(trial/"verifier/reward.json")
                print(study.now(),arm,model,m["outcome"],g["score"],g["critical_violations"],flush=True)
                if m["outcome"]!="infrastructure_error":break
        base.bench.aggregate(group)


if __name__=="__main__":
    if sys.argv[1:] == ["freeze"]:print(freeze()["frozen_utc"])
    elif sys.argv[1:] == ["panel"]:panel()
    else:raise SystemExit("Use freeze or panel.")
