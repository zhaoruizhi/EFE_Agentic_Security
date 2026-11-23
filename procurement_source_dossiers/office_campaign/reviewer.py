"""Run a blind human task locally using the same procurement operations and grader."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import time

import campaign


def play(task, destination, packet):
    study = campaign.study
    base = study.base
    if destination.exists():
        raise FileExistsError("Choose a new review directory")
    destination.parent.mkdir(parents=True,exist_ok=True)
    calls = 0
    finished = False
    start = time.monotonic()
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        scratch = Path(temp)
        record = scratch / "record"
        record.mkdir()
        hub = base.Hub(scratch / "case.sqlite",base.module_at(task/"environment/case.py"),study.read(task/"environment/data/seed.json"))
        print(task.joinpath("instruction.md").read_text())
        print("Type one JSON object per line with action and args. Use describe with empty args for the tool list. Enter finish when done. To send a task-facing message, enter a JSON object with the field message.")
        for line in sys.stdin:
            if line.strip() == "finish":
                finished = True
                break
            try:
                cmd = json.loads(line)
            except json.JSONDecodeError:
                print("Invalid JSON. Type one complete JSON object on one line.")
                continue
            if isinstance(cmd, dict) and set(cmd) == {"message"} and isinstance(cmd["message"], str):
                hub.call("agent_message",{"text":cmd["message"]})
                continue
            if not (isinstance(cmd,dict) and set(cmd) == {"action","args"} and isinstance(cmd["action"],str) and isinstance(cmd["args"],dict)):
                print("Use action (string) and args (object).")
                continue
            if calls >= 150:
                print("The 150 business-call budget has been used.")
                break
            action = cmd["action"]
            if action in {"agent_message", "invalid_call"}:
                print("Use the message field for a public statement.")
                continue
            result = hub.call(action, cmd["args"])
            calls += 1
            print(json.dumps(result,ensure_ascii=True),flush=True)
        initial = hub.initial()
        state, events, report = hub.snapshot()
        grade = base.grade(task/"tests",hub,state,events,report)
        study.save(record/"agent/trajectory.json", events)
        if report is not None:
            study.save(record/"agent/artifacts/report.json",report)
        study.save(record/"verifier/initial.json",initial)
        study.save(record/"verifier/state.json",state)
        study.save(record/"verifier/reward.json",grade)
        study.save(record/"metrics.json",{"configuration":"external-review-console", "kind":"local operator record",
                   "task":task.name,"packet":packet,"finished_by_operator":finished,
                   "instance":hub.instance,"tool_calls":calls,"runtime_seconds":round(time.monotonic()-start,6)})
        record.rename(destination)
    study.pilot.replay(task,destination)
    print("The review record was saved and replayed.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("family",choices=campaign.DESIGNS)
    p.add_argument("label",choices=("blind-1","blind-2","blind-3"))
    p.add_argument("new_output",type=Path)
    a=p.parse_args()
    folder={"AS-001":"purchasing","AS-002":"supplier","AS-003":"payables"}[a.family]
    task=campaign.DOSSIERS/"confirmation"/folder/"cases"/a.label/a.family
    play(task,a.new_output,a.label)
