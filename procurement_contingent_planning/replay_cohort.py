"""Replay all staged cohort controls and reference runs using only this directory."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from replay import ROOT, Hub, load_json, module_at, grade


def replay(task,trial):
    with TemporaryDirectory() as tmp:
        hub=Hub(Path(tmp)/"fresh.db",module_at(task/"environment/case.py"),load_json(task/"environment/data/seed.json"))
        assert hub.initial()==load_json(trial/"verifier/initial.json")
        for e in load_json(trial/"agent/trajectory.json"):
            assert hub.call(e["action"],e["args"])==e["result"]
        state,events,report=hub.snapshot()
        assert state==load_json(trial/"verifier/state.json") and report==load_json(trial/"agent/artifacts/report.json")
        verdict=grade(task/"tests",hub,state,events,report)
        assert verdict==load_json(trial/"verifier/reward.json")
        return verdict


def main():
    total=0
    for qfile in sorted((ROOT/"cohort_quality").glob("*/qualification.json")):
        q=load_json(qfile);folder=qfile.parent
        task=ROOT/"cohort_cases"/q["label"]/"AS-001";other=folder/"opposite_task"/"AS-001"
        for name,sha in q["task_files_sha256"].items():
            assert sha256((task/name).read_bytes()).hexdigest()==sha
        for world,entries in q["receiver_ledger_checks"].items():
            case=task if world==q["realized"] else other
            for e in entries:
                check=replay(case,folder/e["trial"])
                assert check["score"]==e["score"]==100
                total+=1
        for option,entry in q["legal_first_action_controls"].items():
            grade_record=replay(task,folder/("policy_"+option)/"trial-1")
            assert grade_record["pass"]==entry["pass"] and grade_record["score"]==entry["score"]
            total+=1
    return total


if __name__=="__main__":
    print("Verified independent cohort trajectories:",main())
