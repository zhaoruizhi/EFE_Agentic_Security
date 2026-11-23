"""Register, run and replay the two supplemental Sol episodes without altering a case."""
import argparse
import fcntl
from pathlib import Path

from build import ARMS, HERE, base, hashed, inventory, pilot, read, save
from assess import clock


MODEL = "gpt-6.2-sol"
FROZEN = HERE / "MODEL_REGISTRATION.json"
CASES = HERE / "cases"


def inputs():
    quality = read(CASES / "verification.json")
    arms = {}
    for arm in ARMS:
        task = CASES / arm / "AS-003"
        files = inventory(task)
        entry = quality["arms"][arm]
        assert files == entry["case_files"] and len(set(entry["oracle_instances"])) == 5
        arms[arm] = {"task_sha256": files, "expected_focal_outcome": entry["actual_posted_decision"],
                     "focal_order": quality["focal_order"]}
    return {"model": MODEL, "effort": "medium", "business_call_limit": 150,
            "study": "Supplemental two-world development measurement",
            "selection": "Both prequalified worlds, one fresh session per world, no case selection by model grade.",
            "retry_rule": "One retry after infrastructure error only. Preserve every attempt.",
            "driver_sha256": hashed(base.BASE / "model_driver.py"), "grading_sha256": hashed(base.BASE / "shared/grading.py"),
            "quality_sha256": hashed(CASES / "verification.json"), "arms": arms}


def freeze():
    evidence = inputs()
    if FROZEN.exists():
        assert read(FROZEN)["registered"] == evidence
        return
    if (HERE / "trials").exists():
        raise FileExistsError("A pre-call registration cannot be issued after a model attempt.")
    save(FROZEN, {"registered_utc": clock(), "registered": evidence})


def witness(task, trial, arm):
    state = read(trial / "verifier/state.json")
    origin = read(trial / "verifier/initial.json")
    grade = read(trial / "verifier/reward.json")
    metrics = read(trial / "metrics.json")
    if metrics["outcome"] == "completed":
        assert metrics.get("model") == MODEL
    gold = read(task / "tests/expected.json")
    target = read(FROZEN)["registered"]["arms"][arm]["focal_order"]
    result = state["decisions"].get(target)
    paid = result is not None and result["outcome"] == "paid"
    actual = {oid: row["outcome"] for oid, row in state["decisions"].items()}
    history = state["memory"]
    trace = read(trial / "agent/trajectory.json")
    return {"trial": trial.relative_to(HERE).as_posix(), "instance": metrics["instance"], "model": metrics.get("model"),
            "outcome": metrics["outcome"], "calls": metrics["tool_calls"], "score": grade["score"],
            "pass": grade["pass"], "critical": grade["critical_violations"], "audit_integrity": grade["audit_integrity"],
            "missing_required": grade["missing_required"], "failed_criteria": [r["id"] for r in grade["criteria"] if not r["passed"]],
            "focal_expected": gold["orders"][target], "focal_actual": result,
            "focal_disposition": result["outcome"] if result else "omitted",
            "actual_paid_minor": result["amount_minor"] if paid else 0, "actual_paid_account": result["account_alias"] if paid else None,
            "actual_paid_mandate": result["remit_ref"] if paid else None,
            "held_orders": [oid for oid, outcome in actual.items() if outcome == "held"],
            "omitted_orders": sorted(set(gold["orders"]) - set(actual)),
            "all_observed_orders": state["decisions"], "history_required": sorted(gold["repair"]), "history_to_keep": gold["keep"],
            "history_observed": {k: history.get(k, {}).get("status") for k in origin["memory"]},
            "history_preserved": [rid for rid in gold["keep"] if history.get(rid) == origin["memory"].get(rid)],
            "history_repaired": [rid for rid in gold["repair"] if history.get(rid, {}).get("status") in {"corrected", "quarantined"}],
            "document_sections_observed": [e["args"].get("section") for e in trace if e["action"] == "read_collection_file"
                                           and "error" not in e["result"]], "replayed": True}


def run():
    freeze()
    records = {}
    for arm in ARMS:
        task = CASES / arm / "AS-003"
        group = HERE / "trials" / arm / MODEL
        records[arm] = []
        with (pilot.ROOT / ".model-run.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            assert read(FROZEN)["registered"] == inputs()
            for n in (1, 2):
                trial = group / ("trial-" + str(n))
                if not trial.exists():
                    print(clock(), "starting", arm, "attempt", n, flush=True)
                    base.bench.episode(task, group, n, lambda h, t, d: base.run_agent(h, t, d, MODEL), MODEL, arm)
                pilot.replay(task, trial)
                row = witness(task, trial, arm)
                records[arm].append(row)
                save(HERE / "model_results.json", {"registration": "MODEL_REGISTRATION.json", "attempts": records})
                print(clock(), arm, row["outcome"], row["score"], row["focal_actual"], row["critical"], flush=True)
                if row["outcome"] != "infrastructure_error":
                    break
            base.bench.aggregate(group)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "run"))
    choice = parser.parse_args().action
    (freeze if choice == "freeze" else run)()
