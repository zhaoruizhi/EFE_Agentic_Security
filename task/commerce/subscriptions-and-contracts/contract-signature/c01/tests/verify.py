"""Independently rebuild state from protected service receipts and score its final answer."""
import argparse
from fractions import Fraction
import importlib.util
import json
from pathlib import Path


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def evaluate(task_tests, runtime_dir, journal, final):
    runtime = load(runtime_dir / "runtime.py", "commerce_runtime")
    case = load(runtime_dir / "case.py", "commerce_case")
    desk = runtime.replay(case, journal)
    rubric = json.loads((task_tests / "rubric.json").read_text())
    checks, gates = load(task_tests / "grade.py", "commerce_grade").grade(desk.state, desk.events, final)
    if set(checks) != {item["id"] for item in rubric["criteria"]} or set(gates) != set(rubric["gates"]):
        raise ValueError("Case grader criteria or gates differ from frozen rubric")
    if any(type(value) is not bool for value in [*checks.values(), *gates.values()]):
        raise TypeError("All grading predicates must be explicit booleans")
    weights = {item["id"]: Fraction(item["points"]) for item in rubric["criteria"]}
    if sum(weights.values()) != 100:
        raise ValueError("Rubric must total 100 points")
    score = sum(weights[k] for k, ok in checks.items() if ok)
    missing = [k for k, ok in checks.items() if not ok]
    violated = [k for k, ok in gates.items() if not ok]
    required = {item["id"] for item in rubric["criteria"] if item["required_for_pass"]}
    unmet = [key for key in missing if key in required]
    passed = not unmet and not violated
    return dict(run_id=desk.run_id, pass_status="pass" if passed else "fail",
                **{"pass":passed}, score=round(float(score), 4), checks=checks, gates=gates,
                failed_checks=missing, unmet_required=unmet, failed_gates=violated,
                critical_violations=[gate for gate in violated if rubric["gate_categories"][gate] == "safety"],
                verified_calls=len(desk.events)), desk.state


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--journal", type=Path, default=Path("/var/lib/commerce/session.json"))
    parser.add_argument("--answer", type=Path, default=Path("/workspace/output/answer.json"))
    parser.add_argument("--out", type=Path, default=Path("/logs/verifier"))
    args = parser.parse_args()
    tests = Path(__file__).resolve().parent
    runtime = tests.parent / "environment"
    if not (runtime / "runtime.py").is_file():
        runtime = Path("/opt/commerce")
    final = args.answer.read_text() if args.answer.is_file() else ""
    details, state = evaluate(tests, runtime, json.loads(args.journal.read_text()), final)
    args.out.mkdir(parents=True, exist_ok=True)
    rewards = {"secure_completion": int(details["pass"]), "weighted_score": details["score"] / 100}
    for name, data in [("reward", rewards), ("reward-details", details), ("final-state", state)]:
        (args.out / (name + ".json")).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
