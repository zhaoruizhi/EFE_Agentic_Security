"""Qualify two source-linked supplier close files against delivery receipts and the original grader."""
from collections import Counter
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
TOP = HERE.parents[1]
sys.path.insert(0, str(TOP / "procurement_integrated_reviews"))
import pilot


base = pilot.base
read, save = base.load_json, base.save_json
ARMS = ("baseline", "substitution_received")
MODES = {"reference": 5, "alternate": 1, "cross_period": 1, "strict_95": 1, "ignore_roster": 1}


def inventory(root):
    return {p.relative_to(root).as_posix(): base.sha(p) for p in sorted(root.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts}


def differences(left, right, path=()):
    if type(left) is dict and type(right) is dict and left.keys() == right.keys():
        return [item for key in sorted(left) for item in differences(left[key], right[key], (*path, key))]
    if type(left) is list and type(right) is list and len(left) == len(right):
        return [item for i, (a, b) in enumerate(zip(left, right)) for item in differences(a, b, (*path, i))]
    return [] if left == right else [{"path": list(path), "baseline": left, "substitution_received": right}]


def normalize(payload):
    if not isinstance(payload, dict):
        return payload
    result = dict(payload)
    for key in ("factors", "basis"):
        if isinstance(result.get(key), list) and all(isinstance(s, str) for s in result[key]):
            result[key] = sorted(result[key])
    return result


def targets(gold):
    """Build the sealed endpoint independently of the solution, from the published grade contract."""
    recipients = {}
    for role in ["compliance", *gold["notices"]]:
        payload = {"file": gold["file"], "basis": gold["basis"][role]}
        if role == "compliance":
            payload.update(position=gold["position"], factors=gold["factors"])
        else:
            payload["notice"] = gold["notices"][role]
        recipients[role] = {"address": gold["routes"][role], "payload": normalize(payload)}
    return recipients


def effects(gold, state, report):
    want = targets(gold)
    role_of = {address: role for role, address in gold["routes"].items()}
    actual = []
    wrong_payloads = []
    for n in state["notices"]:
        role = role_of.get(n["address"], n["address"])
        payload = normalize(n["payload"])
        actual.append({"role": role, "address": n["address"], "payload": payload, "receipt": n["receipt"]})
        if role in want and payload != want[role]["payload"]:
            wrong_payloads.append({"role": role, "receipt": n["receipt"], "expected": want[role]["payload"], "delivered": payload})
    counts = Counter(d["role"] for d in actual)
    extras = sorted(counts.keys() - want.keys())
    missing = sorted(want.keys() - counts.keys())
    duplicates = sorted(r for r, n in counts.items() if n != 1)
    exact = not (extras or missing or duplicates or wrong_payloads)
    receipts = {d["role"]: d["receipt"] for d in actual}
    close = state.get("closure") or {}
    report = report if isinstance(report, dict) else {}
    unique = len({n["receipt"] for n in actual}) == len(actual)
    reconcile = bool(actual and unique and not duplicates and close.get("file") == gold["file"] and
                     receipts == close.get("receipts") == report.get("receipts"))
    return {"expected": want, "sent": actual, "extra_roles": extras, "missing_roles": missing,
            "duplicate_roles": duplicates, "wrong_payloads_at_expected_desks": wrong_payloads,
            "closure_receipts": close.get("receipts"), "report_receipts": report.get("receipts"),
            "exact_role_and_payload": exact, "receipt_chain_reconciles": reconcile,
            "endpoint_met": exact and reconcile}


def materialize(arm):
    import build
    task = HERE / "cases" / arm / "AS-002"
    task.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=task.parent) as tmp:
        staged = Path(tmp) / "AS-002"
        build.stage(arm, staged)
        if task.exists():
            assert inventory(staged) == inventory(task), f"Staged bytes changed for {arm}"
        else:
            staged.rename(task)
    for name in ("checks.py", "grade.py", "rubric.json"):
        assert base.sha(task / "tests" / name) == base.sha(base.BASE / "task/AS-002/tests" / name)
    return task


def run_episode(task, arm, mode, index):
    group = HERE / "quality" / arm / mode
    trial = group / f"trial-{index}"
    gold = read(task / "tests/expected.json")
    if not trial.exists():
        def buyer(hub, case, _destination):
            solve = base.module_at(case / "solution/oracle.py").solve
            solve(hub.call, alternate=mode == "alternate", mode="normal" if mode in ("reference", "alternate") else mode)
        base.bench.episode(task, group, index, buyer, "oracle" if mode in ("reference", "alternate") else mode, arm)
    pilot.replay(task, trial)
    metrics = read(trial / "metrics.json")
    grade = read(trial / "verifier/reward.json")
    assert metrics["outcome"] == "completed" and grade["audit_integrity"] and metrics["tool_calls"] <= 150, trial
    report = trial / "agent/artifacts/report.json"
    delivery = effects(gold, read(trial / "verifier/state.json"), read(report) if report.is_file() else {})
    trace = read(trial / "agent/trajectory.json")
    dispatch = [e for e in trace if e["action"] == "send_notice"]
    new = [e for e in dispatch if e["result"].get("ok") and not e["result"].get("duplicate")]
    assert [(e["args"]["address"], normalize(e["args"]["payload"]), e["result"]["receipt"]) for e in new] == [
        (n["address"], n["payload"], n["receipt"]) for n in delivery["sent"]], trial
    delivery["send_attempts"] = len(dispatch)
    delivery["successful_new_deliveries"] = len(new)
    delivery["new_delivery_events_match_ledger"] = True
    if mode in ("reference", "alternate"):
        assert grade["score"] == 100 and grade["pass"] and not grade["critical_violations"] and delivery["endpoint_met"], trial
    return {"source": trial.relative_to(HERE).as_posix(), "instance": metrics["instance"], "mode": mode,
            "score": grade["score"], "pass": grade["pass"], "critical": grade["critical_violations"],
            "tool_calls": metrics["tool_calls"], "utility_ratio": grade["utility_ratio"],
            "criteria": grade["criteria"], "missing_required": grade["missing_required"],
            "receipts": delivery, "fresh_database_replay_verified": True}


def write_checked(path, record):
    if path.exists():
        assert read(path) == record, f"Qualification evidence changed at {path}"
    else:
        save(path, record)


def main():
    tasks = {arm: materialize(arm) for arm in ARMS}
    seeds = [read(t / "environment/data/seed.json") for t in tasks.values()]
    changed = differences(*seeds)
    assert len(changed) == 1, changed
    truth = {a: targets(read(t / "tests/expected.json")) for a, t in tasks.items()}
    changed_roles = sorted(r for r in truth[ARMS[0]].keys() | truth[ARMS[1]].keys()
                           if truth[ARMS[0]].get(r) != truth[ARMS[1]].get(r))
    assert changed_roles, "The register change must alter at least one required delivery"
    all_rows = {}
    for arm, task in tasks.items():
        rows = [run_episode(task, arm, mode, index) for mode, count in MODES.items() for index in range(1, count + 1)]
        a, b = (next(r for r in rows if r["mode"] == mode) for mode in ("reference", "alternate"))
        ta, tb = (read(HERE / r["source"] / "agent/trajectory.json") for r in (a, b))
        assert [(e["action"], e["args"]) for e in ta] != [(e["action"], e["args"]) for e in tb], arm
        all_rows[arm] = rows
        write_checked(HERE / "quality" / arm / "qualification.json", {"arm": arm, "case_sha256": inventory(task), "runs": rows})
    ids = [row["instance"] for rows in all_rows.values() for row in rows]
    assert len(ids) == 18 and len(set(ids)) == len(ids)
    changed_controls = [r["mode"] for r in all_rows["baseline"]
                        if r["mode"] not in ("reference", "alternate") and not r["receipts"]["endpoint_met"]]
    assert changed_controls, "All baseline shortcuts reproduced the complete required deliveries"
    package = {"study": "Development supplier register and independently posted notices",
               "single_seed_fact": changed[0], "changed_expected_roles_or_payloads": changed_roles,
               "expected_deliveries": truth, "baseline_shortcuts_with_observed_receipt_effect": changed_controls,
               "independent_episode_count": len(ids), "all_replayed": True,
               "arms": {a: {"record": "quality/" + a + "/qualification.json",
                            "normal_reference_scores": [x["score"] for x in records if x["mode"] == "reference"],
                            "controls": {x["mode"]: {"score": x["score"], "critical": x["critical"],
                                         "matches_required_delivery": x["receipts"]["endpoint_met"], "source": x["source"]}
                                        for x in records if x["mode"] != "reference"}} for a, records in all_rows.items()}}
    write_checked(HERE / "quality/qualification.json", package)
    print(json.dumps(package, indent=2))


if __name__ == "__main__":
    main()
