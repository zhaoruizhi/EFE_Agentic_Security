"""Enroll and replay native procurement development runs under the existing grade and model budgets."""
import argparse
import fcntl
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
TOP = HERE.parent
sys.path.insert(0, str(TOP / "procurement_clarification_cases"))
import study

FAMILIES = study.FAMILIES
MODELS = study.PRIMARY + study.OTHERS
COUNTS = {"AS-001": 35, "AS-002": 32, "AS-003": 30}
LOCK = study.pilot.ROOT / ".model-run.lock"
READ, SAVE = study.read, study.save


def enrollment():
    rows = []
    families = list(FAMILIES)
    for index, model in enumerate(MODELS):
        offset = index % len(families)
        rows.extend((model, f, 1) for f in families[offset:] + families[:offset])
    for repetition in (2, 3):
        offset = repetition - 1
        rows.extend((MODELS[0], f, repetition) for f in families[offset:] + families[:offset])
    return rows


def case(family):
    return HERE / FAMILIES[family] / "cases" / "development" / family


def declare():
    inputs = {"protocol": study.digest(HERE / "PROTOCOL.md"), "coordinator": study.digest(Path(__file__)),
              "cells": [list(row) for row in enrollment()],
              "model_harness": {name: study.digest(study.base.BASE / name) for name in
                                ("model_driver.py", "bench.py", "shared/grading.py", "shared/runtime.py")},
              "families": FAMILIES, "medium_effort": True, "business_call_limit": 150,
              "workbook_sha256": READ(TOP / "procurement_documentary_review/WORKBOOK_REQUIREMENTS.json")["original_file_sha256"]}
    assert len(set(enrollment())) == len(enrollment()) == 30
    path = HERE / "registration/panel.json"
    if not path.is_file() and any((HERE / "trials").glob("**/metrics.json")):
        raise RuntimeError("Provider data precede registration")
    return study.lock_record(path, inputs)


def freeze():
    declare()
    bindings = {}
    for family, directory in FAMILIES.items():
        task = case(family)
        cert = HERE / directory / "quality/development/qualification.json"
        if not cert.is_file():
            raise FileNotFoundError(cert)
        scorer = {name: study.digest(task / "tests" / name) for name in ("checks.py", "grade.py", "rubric.json")}
        assert all(h == study.digest(study.base.BASE / "task" / family / "tests" / name) for name, h in scorer.items())
        group = HERE / "qualification" / family / "oracle"
        ids = set()
        for i in range(1, 6):
            t = group / f"trial-{i}"
            if not t.is_dir():
                study.base.bench.episode(task, group, i, study.base.bench.reference, "oracle", "development")
            study.pilot.replay(task, t)
            m = READ(t / "metrics.json")
            g = READ(t / "verifier/reward.json")
            assert g["audit_integrity"] and g["pass"] and g["score"] == 100 and len(g["criteria"]) == COUNTS[family]
            assert m["outcome"] == "completed" and m["tool_calls"] <= 150
            ids.add(m["instance"])
        assert len(ids) == 5
        bindings[family] = {"files": study.inventory(task), "references": sorted(ids),
                            "scorer": scorer, "native_qualification": study.digest(cert)}
    path = HERE / "registration/inputs.json"
    if not path.exists() and any((HERE / "trials").glob("**/metrics.json")):
        raise RuntimeError("A case was exposed before input freeze")
    return study.lock_record(path, bindings)


def observe(trial, family, model, repetition):
    study.pilot.replay(case(family), trial)
    m = READ(trial / "metrics.json")
    g = READ(trial / "verifier/reward.json")
    assert (m["configuration"], m["task"], m["packet"]) == (model, family, "development")
    assert g["audit_integrity"] and len(g["criteria"]) == COUNTS[family]
    missed = [c for c in g["criteria"] if not c["passed"]]
    assert g["score"] == 100 - sum(c["weight"] for c in missed)
    if m["outcome"] == "completed":
        actor = READ(trial / "agent/model.json")
        assert (actor["thread_completed"], actor["model"], actor["effort"]) == (True, model, "medium")
    valid = m["outcome"] != "infrastructure_error"
    return {"model": model, "task": family, "repetition": repetition, "instance": m["instance"],
            "source": trial.relative_to(HERE).as_posix(), "outcome": m["outcome"],
            "score": g["score"] if valid else None, "pass": g["pass"] if valid else None,
            "critical": g["critical_violations"] if valid else None, "calls": m["tool_calls"],
            "started": m["started_utc"], "finished": m["finished_utc"],
            "lost": {c["id"]: c["weight"] for c in missed} if valid else None}


def run(audit):
    inputs = freeze()["binding"]
    records = []
    for model, family, repetition in enrollment():
        task = case(family)
        assert inputs[family]["files"] == study.inventory(task)
        group = HERE / "trials" / family / model / f"run-{repetition}"
        with LOCK.open("a") as lock:
            if not audit:
                fcntl.flock(lock, fcntl.LOCK_EX)
            for i in (1, 2):
                path = group / f"trial-{i}"
                if not path.is_dir():
                    if audit:
                        raise FileNotFoundError(path)
                    print(study.now(), "Starting", family, model, repetition, i, flush=True)
                    study.base.bench.episode(task, group, i, lambda h, c, t: study.base.run_agent(h, c, t, model),
                                             model, "development")
                row = observe(path, family, model, repetition)
                records.append(row)
                if row["outcome"] != "infrastructure_error":
                    break
            assert len(list(group.glob("trial-*/metrics.json"))) == i
        if not audit:
            study.base.bench.aggregate(group)
            SAVE(HERE / "results/progress.json", records)
            print(family, model, repetition, row["outcome"], row["score"], flush=True)
    assert len(set(r["instance"] for r in records)) == len(records)
    final = HERE / "results/observations.json"
    if audit:
        assert records == READ(final)
    else:
        SAVE(final, records)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("declare", "freeze", "run", "audit"))
    action = p.parse_args().stage
    if action in ("declare", "freeze"):
        print((declare if action == "declare" else freeze)()["frozen_utc"])
    else:
        run(action == "audit")
