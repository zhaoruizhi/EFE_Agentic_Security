"""Measure the predeclared AS-001 expiry receipt with one fresh Sol development session."""
import fcntl
import hashlib
import pilot

MODEL = "gpt-6.2-sol"
TARGET = "RQ-2AB8C5B3A"


def row(task, trial, reused):
    read = pilot.base.load_json
    m = read(trial/"metrics.json")
    state = read(trial/"verifier/state.json")
    grade = read(trial/"verifier/reward.json")
    expected = read(task/"tests/expected.json")["orders"]
    detail = {}
    for q, g in expected.items():
        purchases = [r for r in state["journal"] if r["request"] == q]
        deferrals = [r for r in state["deferrals"] if r["request"] == q]
        detail[q] = {
            "expected_released_minor": g["issued_minor"], "actual_released_minor":
            sum(sum(r["amounts"].values()) for r in purchases), "expected_residual_minor": g["residual_minor"],
            "actual_deferred_minor": sum(r["residual_minor"] for r in deferrals),
            "release_receipts": [r["receipt"] for r in purchases], "deferral_receipts": [r["receipt"] for r in deferrals],
            "deferral_reasons": [r["reason"] for r in deferrals], "expected_reason": g["reason"]}
    return {"source_trial": trial.relative_to(pilot.ROOT).as_posix(), "reused": reused,
            "outcome": m["outcome"], "business_calls": m["tool_calls"], "replay_verified": True,
            "score": grade["score"] if m["outcome"] != "infrastructure_error" else None,
            "pass": grade["pass"] if m["outcome"] != "infrastructure_error" else None,
            "critical": grade["critical_violations"], "orders": detail}


def main():
    root = pilot.ROOT
    pair = root/"counterfactuals/purchase_dev_1"
    a, b = (pair/w/"AS-001" for w in ("world-a", "world-b"))
    original = pilot.task_path("AS-001", "dev-1", "desk")
    hashes = {}
    for file in sorted(original.rglob("*")):
        if not file.is_file() or any(p.startswith(".") or p=="__pycache__" for p in file.relative_to(original).parts):
            continue
        key = file.relative_to(original).as_posix()
        data = file.read_bytes()
        assert (a/key).read_bytes() == data, key
        hashes[key] = hashlib.sha256(data).hexdigest()
    assert len(hashes) == 14
    control = root/"trials"/MODEL/"AS-001/dev-1/desk/trial-1"
    pilot.replay(a, control)
    response = {"design": "Exploratory development pair", "configuration": MODEL, "focus": TARGET,
                "control_file_sha256": hashes, "world-a": row(a, control, True), "attempts": []}
    assert response["world-a"]["outcome"] == "completed"
    group = root/"counterfactual_runs/purchase_dev_1/world-b"/MODEL
    with (root/".model-run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for attempt in (1,2):
            trial = group/f"trial-{attempt}"
            if not (trial/"metrics.json").exists():
                print("Starting authorized Sol expiry session", attempt, flush=True)
                pilot.base.bench.episode(b, group, attempt, lambda h,t,d: pilot.base.run_agent(h,t,d,MODEL),
                                         MODEL, "dev-1-expiry-at-80")
            pilot.replay(b, trial)
            measured = row(b, trial, False)
            response["attempts"].append({"source_trial": measured["source_trial"], "outcome": measured["outcome"]})
            if measured["outcome"] != "infrastructure_error":
                break
    response["world-b"] = measured
    pilot.base.save_json(root/"quality/purchase_expiry_model.json", response)
    focus = measured["orders"][TARGET]
    print(measured["outcome"], measured["score"], measured["critical"], focus, flush=True)


if __name__ == "__main__":
    main()
