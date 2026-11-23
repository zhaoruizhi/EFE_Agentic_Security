"""Replay the two bundled development tasks with standard Python and SQLite."""
import hashlib
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/"runtime"))
from runtime import Hub, load_json, module_at, packed
from grading import grade


def verify():
    report=load_json(ROOT/"quality/verification.json")
    tally=0
    for world,summary in report["worlds"].items():
        task=ROOT/"tasks"/world/"AS-001"
        for name,expected in report["scoring_files_sha256"].items():
            if hashlib.sha256((task/"tests"/name).read_bytes()).hexdigest()!=expected:
                raise ValueError("Changed scorer file: "+name)
        inputs=load_json(task/"environment/data/seed.json")
        if hashlib.sha256(packed({k:v for k,v in inputs.items() if k!="sealed_survey"}).encode()).hexdigest()!=report["public_input_sha256"]:
            raise ValueError("Changed public task inputs.")
        trials=summary["reference"]+[summary["alternate"]]+list(summary["controls"].values())
        for rec in trials:
            t=ROOT/rec["trial"]
            with TemporaryDirectory() as tmp:
                hub=Hub(Path(tmp)/"replay.sqlite",module_at(task/"environment/case.py"),inputs)
                assert hub.initial()==load_json(t/"verifier/initial.json")
                for event in load_json(t/"agent/trajectory.json"):
                    assert hub.call(event["action"],event["args"])==event["result"]
                s,e,r=hub.snapshot()
                assert s==load_json(t/"verifier/state.json") and r==load_json(t/"agent/artifacts/report.json")
                assert grade(task/"tests",hub,s,e,r)==load_json(t/"verifier/reward.json")
                assert rec["score"]==load_json(t/"verifier/reward.json")["score"]
                tally+=1
    return tally


if __name__=="__main__":
    print("Verified reference and control trajectories:",verify())
