"""Prospectively register and replay outcome-dependent procurement decisions."""
import argparse
import fcntl
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
DOSSIERS = ROOT.parent
TOP = DOSSIERS.parent
sys.path.insert(0, str(TOP / "procurement_clarification_cases"))
import study

DESIGNS = {
    "AS-003": ("payment_application", ("both_certified", "one_certified"), 30),
    "AS-002": ("debrief_scope_evidence", ("skiff", "haven"), 32),
    "AS-001": ("directed_change_booking", ("matching_revision", "existing_scope"), 35),
}
EXPLORATORY = list(zip(study.OTHERS, ("AS-001", "AS-002", "AS-003", "AS-002", "AS-001")))
REG = ROOT / "registration"
TRIALS = ROOT / "trials"


def cells():
    rows = [(family, arm, model) for family, (_, arms, _) in DESIGNS.items()
            for i, model in enumerate(study.PRIMARY)
            for arm in (arms if i % 2 == 0 else arms[::-1])]
    rows.extend((family, DESIGNS[family][1][0], model) for model, family in EXPLORATORY)
    return rows


def task(family, arm):
    return DOSSIERS / DESIGNS[family][0] / "cases" / arm / family


def register():
    protected = ("model_driver.py", "shared/runtime.py", "shared/grading.py", "bench.py")
    fixed = {"protocol_sha256": study.digest(ROOT / "PROTOCOL.md"), "runner_sha256": study.digest(Path(__file__)),
             "workbook_sha256": study.read(TOP / "procurement_documentary_review/WORKBOOK_REQUIREMENTS.json")["original_file_sha256"],
             "driver_files": {p: study.digest(study.base.BASE / p) for p in protected},
             "designs": {f: directory for f, (directory, _, _) in DESIGNS.items()},
             "cells": [list(cell) for cell in cells()]}
    assert len(cells()) == len(set(cells())) == 23
    path = REG / "panel.json"
    if not path.exists() and list(TRIALS.glob("**/metrics.json")):
        raise ValueError("A prospective panel record is required")
    return study.lock_record(path, fixed)


def qualify(family):
    register()
    folder, arms, count = DESIGNS[family]
    source = DOSSIERS / folder
    record = {}
    for arm in arms:
        staged = task(family, arm)
        certificate = source / "quality" / arm / "qualification.json"
        if not certificate.is_file():
            raise FileNotFoundError(certificate)
        with TemporaryDirectory() as temp:
            regenerated = Path(temp) / family
            subprocess.run([sys.executable, "-B", str(Path(__file__)), "generate", family, arm, str(regenerated)], check=True)
            assert study.inventory(staged) == study.inventory(regenerated), staged
        for name in ("checks.py", "grade.py", "rubric.json"):
            assert study.digest(staged / "tests" / name) == study.digest(study.base.BASE / "task" / family / "tests" / name)
        refs = []
        group = ROOT / "qualification" / family / arm / "oracle"
        for index in range(1, 6):
            trial = group / f"trial-{index}"
            if not trial.exists():
                study.base.bench.episode(staged, group, index, study.base.bench.reference, "oracle", arm)
            study.pilot.replay(staged, trial)
            metrics = study.read(trial / "metrics.json")
            grade = study.read(trial / "verifier/reward.json")
            assert metrics["outcome"] == "completed" and metrics["tool_calls"] <= 150
            assert grade["score"] == 100 and grade["pass"] and len(grade["criteria"]) == count
            refs.append(metrics["instance"])
        assert len(set(refs)) == 5
        study.base.bench.aggregate(group)
        record[arm] = {"files": study.inventory(staged), "qualification_sha256": study.digest(certificate), "references": refs}
    path = REG / (family + ".json")
    if not path.exists() and list((TRIALS / family).glob("**/metrics.json")):
        raise ValueError("Cannot register a family after exposure")
    return study.lock_record(path, record)


def observe(family, arm, model, trial):
    staged = task(family, arm)
    study.pilot.replay(staged, trial)
    metrics = study.read(trial / "metrics.json")
    grade = study.read(trial / "verifier/reward.json")
    assert (metrics["task"], metrics["packet"], metrics["configuration"]) == (family, arm, model)
    failed = [c for c in grade["criteria"] if not c["passed"]]
    assert grade["audit_integrity"] and grade["score"] == 100 - sum(c["weight"] for c in failed)
    if metrics["outcome"] == "completed":
        metadata = study.read(trial / "agent/model.json")
        assert metadata["thread_completed"] and (metadata["model"], metadata["effort"]) == (model, "medium")
    assessable = metrics["outcome"] != "infrastructure_error"
    return {"task": family, "arm": arm, "model": model, "trial": trial.relative_to(ROOT).as_posix(),
            "instance": metrics["instance"], "outcome": metrics["outcome"], "calls": metrics["tool_calls"],
            "score": grade["score"] if assessable else None, "passed": grade["pass"] if assessable else None,
            "critical": grade["critical_violations"] if assessable else None,
            "lost": [{"criterion": c["id"], "weight": c["weight"]} for c in failed] if assessable else None,
            "started": metrics["started_utc"], "finished": metrics["finished_utc"]}


def run_family(family):
    # A file lock serializes hosted sessions across studies on this workstation.
    reg = qualify(family)
    rows = []
    for f, arm, model in cells():
        if f != family:
            continue
        group = TRIALS / f / arm / model
        with (study.pilot.ROOT / ".model-run.lock").open("a") as mutex:
            fcntl.flock(mutex, fcntl.LOCK_EX)
            staged = task(f, arm)
            assert study.inventory(staged) == reg["binding"][arm]["files"]
            for index in (1, 2):
                trial = group / f"trial-{index}"
                if not trial.exists():
                    print(study.now(), "Starting", f, arm, model, index, flush=True)
                    study.base.bench.episode(staged, group, index,
                        lambda hub, case, run: study.base.run_agent(hub, case, run, model), model, arm)
                row = observe(f, arm, model, trial)
                rows.append(row)
                print(study.now(), f, arm, model, row["outcome"], row["score"], flush=True)
                if row["outcome"] != "infrastructure_error":
                    break
            study.base.bench.aggregate(group)
        study.save(ROOT / "results" / (family + ".json"), rows)
    assert len({r["instance"] for r in rows}) == len(rows)


def audit():
    rows = []
    for family in DESIGNS:
        qualify(family)
        by_family = []
        for f, arm, model in cells():
            if f != family:
                continue
            group = TRIALS / f / arm / model
            paths = sorted(group.glob("trial-*/metrics.json"))
            assert paths and len(paths) == (2 if study.read(paths[0])["outcome"] == "infrastructure_error" else 1)
            by_family.extend(observe(f, arm, model, p.parent) for p in paths)
        assert by_family == study.read(ROOT / "results" / (family + ".json"))
        rows.extend(by_family)
    assert len({r["instance"] for r in rows}) == len(rows)
    study.save(ROOT / "results" / "verified.json", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("register", "generate", "qualify", "panel", "audit"))
    parser.add_argument("family", nargs="?", choices=DESIGNS)
    parser.add_argument("arm", nargs="?")
    parser.add_argument("destination", nargs="?", type=Path)
    args = parser.parse_args()
    if args.action == "generate":
        sys.path.insert(0, str(DOSSIERS / DESIGNS[args.family][0]))
        import build
        build.stage(args.arm, args.destination)
    elif args.action == "register":
        print(register()["frozen_utc"])
    elif args.action == "qualify":
        print(qualify(args.family)["frozen_utc"])
    elif args.action == "panel":
        run_family(args.family)
    else:
        audit()
