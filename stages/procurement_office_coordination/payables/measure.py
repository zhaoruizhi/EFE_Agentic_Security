"""Freeze and measure the seven authorized office coordination development cells."""
import fcntl
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study
base=study.base
ARMS=("signed_by_close","pending_by_close","earlier_same_entitlement")
MODELS=("gpt-6.2-sol","gpt-6.2-astra","gpt-5.6-luna")
CELLS=[(arm,model) for model in MODELS for arm in ARMS[:2]]+[(ARMS[2],MODELS[0])]
REGISTER=HERE/"quality/panel_registration.json"


def binding():
    tasks={}
    for arm in ARMS:
        task=HERE/"cases"/arm/"AS-003";quality=HERE/"quality"/arm
        q=study.read(quality/"qualification.json");inventory=study.inventory(task)
        assert q["files"]==inventory
        for n in ("checks.py","grade.py","rubric.json"):
            assert inventory["tests/"+n]==study.digest(base.BASE/"task/AS-003/tests"/n)
        ids=[]
        for row in q["references"]:
            trial=HERE/row["source"];study.pilot.replay(task,trial)
            m=study.read(trial/"metrics.json");g=study.read(trial/"verifier/reward.json")
            assert m["instance"]==row["instance"] and g["score"]==100 and g["pass"] and row["authoritative_return_count"]==1
            ids.append(m["instance"])
        assert len(set(ids))==5
        for k,r in q["controls"].items():
            study.pilot.replay(task,HERE/r["source"])
        tasks[arm]={"files":inventory,"reference_instances":ids,"qualification_sha256":study.digest(quality/"qualification.json")}
    return {"cells":[list(c) for c in CELLS],"tasks":tasks,"protocol":study.digest(HERE/"PROTOCOL.md"),
            "source":study.digest(TOP/"procurement_observed_closes/sources/payments/source.json"),
            "original_case_registration":study.digest(TOP/"procurement_observed_closes/payables/quality/registered_cells.json"),
            "native_controls":study.digest(HERE/"quality/comparison.json"),"driver":study.digest(base.BASE/"model_driver.py"),
            "grading":study.digest(base.BASE/"shared/grading.py"),"runtime":study.digest(base.BASE/"shared/runtime.py"),
            "runner":study.digest(Path(__file__)),"public_measurement":["official_score_and_financial_receipts","scoped_independent_return_before_target_disposition"],
            "signed_cash_minor":30480,"pending_cash_minor":28500,"neutral_cash_minor":30480}


def freeze():
    if not REGISTER.exists() and list((HERE/"trials").glob("*/*/trial-*/metrics.json")):
        raise ValueError("Existing hosted observation preceded registration")
    return study.lock_record(REGISTER,binding())


def panel():
    r=freeze()
    for arm,model in CELLS:
        task=HERE/"cases"/arm/"AS-003"
        group=HERE/"trials"/arm/model
        with (study.pilot.ROOT/".model-run.lock").open("a") as mutex:
            fcntl.flock(mutex,fcntl.LOCK_EX)
            assert study.inventory(task)==r["binding"]["tasks"][arm]["files"]
            for n in (1,2):
                trial=group/f"trial-{n}"
                if not trial.exists():
                    print(study.now(),"Starting",arm,model,n,flush=True)
                    base.bench.episode(task,group,n,lambda h,t,p:base.run_agent(h,t,p,model),model,"dev-1")
                study.pilot.replay(task,trial)
                m=study.read(trial/"metrics.json");g=study.read(trial/"verifier/reward.json")
                print(study.now(),arm,model,m["outcome"],g["score"],g["critical_violations"],flush=True)
                if m["outcome"]!="infrastructure_error":break
        base.bench.aggregate(group)


if __name__=="__main__":
    if sys.argv[1:]==["panel"]:panel()
    elif sys.argv[1:]==["freeze"]:print(freeze()["frozen_utc"])
    else:raise SystemExit("Use freeze or panel")
