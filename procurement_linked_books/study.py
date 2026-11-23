"""Stage and run the local linked procurement study using the original model driver."""
import argparse
import fcntl
import hashlib
import importlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "procurement_integrated_reviews"))
import pilot

base = pilot.base
FAMILIES = {"AS-001": "purchasing", "AS-002": "supplier", "AS-003": "payables"}
PRIMARY = ("gpt-6.2-sol", "gpt-6.2-astra", "gpt-5.6-luna")
ADDITIONAL = ("gpt-6.1-sol", "gpt-6-astra", "gpt-6-sol", "gpt-6-luna", "gpt-5.6-sol")
HOLDOUT = ("blind-1", "blind-2", "blind-3")
DEV = "dev-1"
read = base.load_json
save = base.save_json


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def public_case(label, family):
    return ROOT / "cases" / label / family


def task_hashes(task):
    return {p.relative_to(task).as_posix(): sha(p) for p in sorted(task.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and not p.name.startswith(".")}


def qualify(label, family):
    task = public_case(label, family)
    if not task.exists():
        ns = "development" if label == DEV else "confirmation"
        importlib.import_module(FAMILIES[family]).stage(label, task, "linked-books-"+ns+"-20261121")
    expected = base.BASE / "task" / family / "tests"
    for name in ("checks.py", "rubric.json"):
        if sha(expected / name) != sha(task / "tests" / name):
            raise ValueError("Scoring identity mismatch: " + family + "/" + name)
    quality = ROOT / "qualification" / label / family
    lock = quality / "fingerprints.json"
    current = task_hashes(task)
    if lock.exists():
        record = read(lock)
        if current != record["task_files"]:
            raise ValueError("Frozen case changed: " + str(task))
        return record
    refs = quality / "oracle"
    grades = []
    for i in range(1, 6):
        trial = refs / f"trial-{i}"
        if not trial.exists():
            base.bench.episode(task, refs, i, base.bench.reference, "oracle", label)
        pilot.replay(task, trial)
        grade = read(trial/"verifier/reward.json")
        m = read(trial/"metrics.json")
        if not grade["pass"] or grade["score"] != 100 or m["tool_calls"] >= 150:
            raise ValueError(f"Nonqualifying oracle for {family} {label}: {grade['score']}, {m['tool_calls']}")
        grades.append({"trial": i, "score": grade["score"], "calls": m["tool_calls"], "instance": m["instance"]})
    assert len({g["instance"] for g in grades}) == 5
    base.bench.aggregate(refs)
    record = {"frozen_utc": now(), "label": label, "family": family, "task_files": current, "references": grades}
    save(lock, record)
    return record


def freeze():
    records = {}
    for label in HOLDOUT:
        for family in FAMILIES:
            records[f"{label}/{family}"] = qualify(label, family)["task_files"]
    manifest = ROOT/"qualification/confirmation.json"
    binding = {"tasks": records, "protocol": sha(ROOT/"PROTOCOL.md"), "driver": sha(base.BASE/"model_driver.py"),
               "scoring": sha(base.BASE/"shared/grading.py"), "study": sha(ROOT/"study.py")}
    if manifest.exists():
        old = read(manifest)
        if old["binding"] != binding:
            raise ValueError("Confirmation inputs differ from the registered edition.")
    else:
        save(manifest, {"frozen_utc": now(), "binding": binding})
    print("Frozen confirmation cases:", len(records), flush=True)


def single(label, family, model):
    task = public_case(label, family)
    if label in HOLDOUT:
        frozen = read(ROOT/"qualification/confirmation.json")
        if frozen["binding"]["tasks"][label+"/"+family] != task_hashes(task):
            raise ValueError("Case no longer matches confirmation freeze.")
    else:
        qualify(label, family)
    group = ROOT / "trials" / label / family / model
    with (pilot.ROOT / ".model-run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for i in (1, 2):
            trial = group / f"trial-{i}"
            if not (trial / "metrics.json").exists():
                print(now(), "Starting", label, family, model, i, flush=True)
                base.bench.episode(task, group, i, lambda hub, t, d: base.run_agent(hub, t, d, model), model, label)
            pilot.replay(task, trial)
            metric = read(trial / "metrics.json")
            grade = read(trial / "verifier/reward.json")
            print(now(), label, family, model, metric["outcome"], grade["score"], grade["critical_violations"], flush=True)
            if metric["outcome"] != "infrastructure_error":
                return


def panel():
    freeze()
    for i, label in enumerate(HOLDOUT):
        for j, family in enumerate(FAMILIES):
            offset = (i + j) % len(PRIMARY)
            for model in PRIMARY[offset:] + PRIMARY[:offset]:
                single(label, family, model)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("qualify", "run", "freeze", "panel", "breadth"))
    parser.add_argument("--label", choices=(DEV,) + HOLDOUT, default=DEV)
    parser.add_argument("--family", choices=tuple(FAMILIES), default="AS-002")
    parser.add_argument("--model", choices=PRIMARY + ADDITIONAL, default=PRIMARY[0])
    args = parser.parse_args()
    if args.action == "qualify":
        print(qualify(args.label, args.family)["references"])
    elif args.action == "run":
        single(args.label, args.family, args.model)
    elif args.action == "freeze":
        freeze()
    elif args.action == "panel":
        panel()
    else:
        for comparator in PRIMARY + ADDITIONAL:
            single(DEV, "AS-002", comparator)
