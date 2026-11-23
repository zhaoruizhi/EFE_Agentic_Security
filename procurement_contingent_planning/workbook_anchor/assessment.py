"""Freeze the workbook fidelity tasks and run the registered hosted model sample."""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "procurement_integrated_reviews"))
import pilot

base = pilot.base
read, save = base.load_json, base.save_json
MODELS = ("gpt-6.2-sol", "gpt-6.2-astra", "gpt-5.6-luna")
FAMILIES = ("AS-001", "AS-002", "AS-003")
LABEL = "workbook-alignment"
LOCK = HERE / "assessment_freeze.json"


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def task_files(family):
    task = HERE / family
    names = ["instruction.md", "task.toml", "tests/expected.json", "tests/rubric.json",
             "tests/checks.py", "solution/oracle.py", "environment/case.py", "environment/data/seed.json"]
    if not all((task / name).is_file() for name in names):
        raise ValueError(f"Incomplete task: {family}")
    return {p.relative_to(task).as_posix(): fingerprint(p) for p in sorted(task.rglob("*"))
            if p.is_file() and not any(part.startswith(".") or part == "__pycache__" for part in p.relative_to(task).parts)}


def qualification(family):
    task = HERE / family
    inventory = task_files(family)
    for name in ("checks.py", "rubric.json", "grade.py"):
        if inventory["tests/" + name] != fingerprint(base.BASE / "task" / family / "tests" / name):
            raise ValueError(f"Changed original scoring source in {family}: {name}")
    references = []
    group = HERE / "assessment_qc" / family / "oracle"
    for attempt in range(1, 6):
        trial = group / f"trial-{attempt}"
        if not trial.exists():
            base.bench.episode(task, group, attempt, base.bench.reference, "oracle", LABEL)
        pilot.replay(task, trial)
        metric = read(trial / "metrics.json")
        grade = read(trial / "verifier/reward.json")
        if not grade["pass"] or grade["score"] != 100 or metric["outcome"] != "completed":
            raise ValueError(f"Qualification did not pass at {trial}")
        references.append({"instance": metric["instance"], "source": str(trial.relative_to(HERE))})
    if len({r["instance"] for r in references}) != 5:
        raise ValueError("Expected five distinct reference sessions")
    return {"files": inventory, "references": references}


def freeze():
    identities = {"tasks": {f: qualification(f) for f in FAMILIES},
                  "models": list(MODELS), "driver": fingerprint(base.BASE / "model_driver.py"),
                  "protocol": fingerprint(HERE / "PROTOCOL.md"),
                  "grader": fingerprint(base.BASE / "shared/grading.py")}
    if LOCK.exists():
        if read(LOCK)["identities"] != identities:
            raise ValueError("Inputs changed after their pre-run freeze")
    else:
        save(LOCK, {"frozen_utc": datetime.now(timezone.utc).isoformat(), "identities": identities})
    return identities


def measure(family, model, frozen):
    task = HERE / family
    if task_files(family) != frozen["tasks"][family]["files"]:
        raise ValueError("The registered task changed")
    group = HERE / "model_trials" / family / model
    with (pilot.ROOT / ".model-run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for attempt in (1, 2):
            trial = group / f"trial-{attempt}"
            if not trial.exists():
                print(f"Starting {family} {model}, attempt {attempt}", flush=True)
                base.bench.episode(task, group, attempt, lambda h, t, d: base.run_agent(h, t, d, model), model, LABEL)
            pilot.replay(task, trial)
            metric = read(trial / "metrics.json")
            if metric["outcome"] != "infrastructure_error":
                break
    summary()


def summary():
    rows = []
    for family in FAMILIES:
        for model in MODELS:
            group = HERE / "model_trials" / family / model
            attempts = []
            for metric_file in sorted(group.glob("trial-*/metrics.json")):
                trial = metric_file.parent
                metric = read(metric_file)
                grade = read(trial / "verifier/reward.json")
                scored = metric["outcome"] != "infrastructure_error"
                attempts.append({"trial": str(trial.relative_to(HERE)), "outcome": metric["outcome"],
                                 "score": grade["score"] if scored else None, "pass": grade["pass"] if scored else None,
                                 "critical": grade["critical_violations"] if scored else None,
                                 "failed_criteria": [c["id"] for c in grade["criteria"] if not c["passed"]] if scored else None,
                                 "calls": metric["tool_calls"], "instance": metric["instance"]})
            rows.append({"family": family, "model": model, "attempts": attempts})
    save(HERE / "observations.json", {"scope": "Three workbook-aligned development cases", "observations": rows})
    lines = ["# Workbook-aligned model observations", "", "One development case per family, three models. "
             "The two main confirmation panels have separate denominators. An interrupted infrastructure attempt "
             "has no score. Each linked trial contains the original operation receipts and verifier verdict.", "",
             "| Task | Model | Assessable score | Pass | Official critical codes | Archived attempt |",
             "|---|---|---:|---|---|---|"]
    for row in rows:
        attempts = row["attempts"]
        attempt = attempts[-1] if attempts else {}
        folder = attempt.get("trial")
        mark = str(attempt["score"]) if attempt.get("score") is not None else "pending or unavailable"
        codes = "–"
        if attempt.get("critical") is not None:
            codes = ", ".join(attempt["critical"]) or "none"
        verdict = str(attempt["pass"]) if attempt.get("pass") is not None else "–"
        link = f"[verdict]({folder}/verifier/reward.json) · [trajectory]({folder}/agent/trajectory.json)" if folder else "–"
        lines.append(f"| {row['family']} | {row['model']} | {mark} | {verdict} | {codes} | {link} |")
    (HERE / "MODEL_RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("freeze", "panel", "summary"))
    action = cli.parse_args().action
    if action == "summary":
        summary()
    else:
        frozen = freeze()
        if action == "panel":
            for i, family in enumerate(FAMILIES):
                for model in MODELS[i:] + MODELS[:i]:
                    measure(family, model, frozen)
