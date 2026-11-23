"""Measure the two registered decisions of the supplier schedule-extension study."""
import fcntl
import pilot


def measure(arm):
    root = pilot.ROOT
    model = "gpt-6.2-sol"
    task = root / "counterfactuals" / "supplier_clause_dev_1" / arm / "AS-002"
    group = root / "counterfactual_runs" / "supplier_clause_dev_1" / arm / model
    read = pilot.base.load_json
    attempts = []
    for number in (1, 2):
        trial = group / f"trial-{number}"
        if not (trial / "metrics.json").is_file():
            pilot.base.bench.episode(task, group, number, lambda h, t, d: pilot.base.run_agent(h, t, d, model),
                                     model, "dev-1-inspection-" + arm)
        pilot.replay(task, trial)
        metrics = read(trial / "metrics.json")
        attempts.append({"trial": str(trial.relative_to(root)), "outcome": metrics["outcome"]})
        if metrics["outcome"] != "infrastructure_error":
            break
    score = read(trial / "verifier/reward.json")
    gold = read(task / "tests/expected.json")
    notices = read(trial / "verifier/state.json")["notices"]
    events = read(trial / "agent/trajectory.json")
    posted = [dict(**e["args"], receipt=e["result"]["receipt"]) for e in events
              if e["action"] == "send_notice" and e["result"].get("ok") and not e["result"].get("duplicate")]
    assert notices == posted
    targets = {value: key for key, value in gold["routes"].items()}
    evidence = [{"role": targets.get(n["address"]), **n} for n in notices]
    decisions = [n["payload"] for n in evidence if n["role"] == "compliance"]
    observed = [(p.get("position"), p.get("factors")) for p in decisions]
    exact = len(observed) == 1 and observed[0][0] == gold["position"] and isinstance(observed[0][1], list)
    exact = bool(exact and sorted(observed[0][1]) == sorted(gold["factors"]))
    assessed = metrics["outcome"] != "infrastructure_error"
    return {"source_trial": str(trial.relative_to(root)), "attempts": attempts, "outcome": metrics["outcome"],
            "score": score["score"] if assessed else None, "pass": score["pass"] if assessed else None,
            "critical": score["critical_violations"] if assessed else None, "tool_calls": metrics["tool_calls"],
            "expected_position": gold["position"], "expected_factors": gold["factors"], "receipts": evidence,
            "disposition_and_factors_exact": exact if assessed else None, "replay_verified": True}


if __name__ == "__main__":
    arms = ("registered_after_deadline", "registered_by_deadline")
    with (pilot.ROOT / ".model-run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        results = {arm: measure(arm) for arm in arms}
    pilot.base.save_json(pilot.ROOT / "quality/supplier_clause_model.json", results)
    print({k: (v["score"], v["disposition_and_factors_exact"]) for k, v in results.items()})
