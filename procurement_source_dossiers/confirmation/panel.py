"""Run the fixed nine-file confirmation on the three primary model configurations."""
import argparse
import fcntl
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
TOP = HERE.parents[1]
sys.path.insert(0, str(TOP / "procurement_clarification_cases"))
import study

FOLDERS = {"AS-001": "purchasing", "AS-002": "supplier", "AS-003": "payables"}
COUNT = {"AS-001": 35, "AS-002": 32, "AS-003": 30}
LABELS = ("blind-1", "blind-2", "blind-3")
ORDER = [(label, f, m) for i, label in enumerate(LABELS) for k, m in enumerate(study.PRIMARY)
         for f in list(FOLDERS)[(i+k)%3:] + list(FOLDERS)[:(i+k)%3]]


def case(label, f):
    return HERE / FOLDERS[f] / "cases" / label / f


def predeclare():
    row = {"cells": [list(c) for c in ORDER], "protocol": study.digest(HERE / "PROTOCOL.md"),
           "panel": study.digest(Path(__file__)), "model_effort": "medium", "business_call_limit": 150,
           "driver": study.digest(study.base.BASE / "model_driver.py"),
           "runtime": study.digest(study.base.BASE / "shared/runtime.py"),
           "grader": study.digest(study.base.BASE / "shared/grading.py"),
           "coordinator": study.digest(study.base.BASE / "bench.py"),
           "workbook": study.read(TOP / "procurement_documentary_review/WORKBOOK_REQUIREMENTS.json")["original_file_sha256"]}
    assert len(set(ORDER)) == len(ORDER) == 27
    return study.lock_record(HERE / "registration/panel.json", row)


def register_inputs():
    predeclare()
    rows = {}
    for f, name in FOLDERS.items():
        directory = HERE / name
        protocol = directory / "PROTOCOL.md"
        for label in LABELS:
            task = case(label, f)
            quality = directory / "quality" / label / "qualification.json"
            assert quality.is_file() and protocol.is_file()
            with TemporaryDirectory() as tmp:
                repeat = Path(tmp) / f
                subprocess.run([sys.executable, "-B", __file__, "generate", f, label, str(repeat)], check=True)
                assert study.inventory(repeat) == study.inventory(task), task
            for file in ("rubric.json", "checks.py", "grade.py"):
                assert study.digest(task / "tests" / file) == study.digest(study.base.BASE / "task" / f / "tests" / file)
            group = HERE / "qualification" / label / f / "oracle"
            ids = []
            for i in range(1, 6):
                t = group / f"trial-{i}"
                if not t.exists():
                    study.base.bench.episode(task, group, i, study.base.bench.reference, "oracle", label)
                study.pilot.replay(task, t)
                g = study.read(t / "verifier/reward.json")
                m = study.read(t / "metrics.json")
                assert g["score"] == 100 and g["pass"] and len(g["criteria"]) == COUNT[f]
                assert m["outcome"] == "completed" and m["tool_calls"] <= 150
                ids.append(m["instance"])
            assert len(set(ids)) == 5
            study.base.bench.aggregate(group)
            rows[label + "/" + f] = {"protocol": study.digest(protocol), "case": study.inventory(task),
                                      "family_certificate": study.digest(quality), "references": ids}
    path = HERE / "registration/cases.json"
    if not path.exists() and list((HERE / "trials").glob("**/metrics.json")):
        raise ValueError("Existing model observations precede input freeze")
    return study.lock_record(path, rows)


def observe(label, family, model, t):
    study.pilot.replay(case(label, family), t)
    g = study.read(t / "verifier/reward.json")
    m = study.read(t / "metrics.json")
    assert len(g["criteria"]) == COUNT[family] and g["audit_integrity"]
    assert (m["task"], m["packet"], m["configuration"]) == (family, label, model)
    missed = [{"criterion":c["id"],"group":c["group"],"weight":c["weight"]} for c in g["criteria"] if not c["passed"]]
    assert g["score"] == 100 - sum(c["weight"] for c in missed)
    if m["outcome"] == "completed":
        agent = study.read(t / "agent/model.json")
        assert agent["thread_completed"] and (agent["model"], agent["effort"]) == (model, "medium")
    assessed = m["outcome"] != "infrastructure_error"
    return {"case":label, "task":family, "model":model, "trial":t.relative_to(HERE).as_posix(),
            "instance":m["instance"], "outcome":m["outcome"], "calls":m["tool_calls"], "started":m["started_utc"],
            "finished":m["finished_utc"], "score":g["score"] if assessed else None, "passed":g["pass"] if assessed else None,
            "critical":g["critical_violations"] if assessed else None, "lost":missed if assessed else None}


def panel(auditing=False):
    fixed = register_inputs()["binding"]
    rows = []
    for label, f, model in ORDER:
        group = HERE / "trials" / label / f / model
        task = case(label, f)
        assert study.inventory(task) == fixed[label + "/" + f]["case"]
        with (study.pilot.ROOT / ".model-run.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            for index in (1, 2):
                t = group / f"trial-{index}"
                if not t.exists():
                    if auditing:
                        raise ValueError(f"Missing {t}")
                    print(study.now(), "Starting", label, f, model, index, flush=True)
                    study.base.bench.episode(task, group, index, lambda h, c, r: study.base.run_agent(h, c, r, model), model, label)
                row = observe(label, f, model, t)
                rows.append(row)
                if row["outcome"] != "infrastructure_error":
                    break
            assert len(list(group.glob("trial-*/metrics.json"))) == index
        if not auditing:
            study.base.bench.aggregate(group)
            study.save(HERE / "results/progress.json", rows)
    assert len({r["instance"] for r in rows}) == len(rows)
    if auditing:
        assert rows == study.read(HERE / "results/observations.json")
    else:
        study.save(HERE / "results/observations.json", rows)


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("operation", choices=("declare", "generate", "freeze", "panel", "audit"))
    cmd.add_argument("family", nargs="?", choices=FOLDERS)
    cmd.add_argument("label", nargs="?", choices=LABELS)
    cmd.add_argument("destination", nargs="?", type=Path)
    a = cmd.parse_args()
    if a.operation == "generate":
        sys.path.insert(0, str(HERE / FOLDERS[a.family]))
        import build
        build.stage(a.label, a.destination)
    elif a.operation == "declare":
        print(predeclare()["frozen_utc"])
    elif a.operation == "freeze":
        print(register_inputs()["frozen_utc"])
    else:
        panel(a.operation == "audit")
