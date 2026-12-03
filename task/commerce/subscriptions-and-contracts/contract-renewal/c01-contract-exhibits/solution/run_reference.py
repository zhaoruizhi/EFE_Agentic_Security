"""File the documented determinations, resolve the live desk and draft its execution exhibit."""
import importlib.util
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
def local(name):
    spec = importlib.util.spec_from_file_location(name, HERE/(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def call(action, args=None):
    return json.loads(subprocess.check_output(["desk", action, json.dumps(args or {})], text=True))


def main():
    key = json.loads((HERE/"exhibit-key.json").read_text())
    task_id = key["task_id"]
    events = []
    def observe(action, args=None):
        result = call(action, args)
        events.append({"action":action, "result":result})
        return result
    run_id = call("session_info")["run_id"]
    call("record_basis", {"findings":[{k:f[k] for k in ("id","value","cites")}
                                      for f in key["findings"] if f["id"] in key["prior_ids"]]})
    answer = json.loads(local("reference").solve(observe))
    call("submit", answer)
    closure = local("rich_rules").oracle_closure(task_id, run_id, events)
    payload = local("exhibit_reference").reference_exhibit(task_id, key["findings"], closure, answer)
    result = call("exhibit", payload)
    if not result.get("saved"):
        raise ValueError("Reference exhibit not saved: " + str(result))


if __name__ == "__main__":
    main()
