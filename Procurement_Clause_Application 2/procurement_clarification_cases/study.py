"""Qualify, freeze, run and replay the clarifications study on a native workstation."""
import argparse
import fcntl
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "procurement_integrated_reviews"))
import pilot

base = pilot.base
read, save = base.load_json, base.save_json
FAMILIES = {"AS-001": "purchasing", "AS-002": "supplier", "AS-003": "payables"}
PRIMARY = ("gpt-6.2-sol", "gpt-6.2-astra", "gpt-5.6-luna")
OTHERS = ("gpt-6.1-sol", "gpt-6-astra", "gpt-6-sol", "gpt-6-luna", "gpt-5.6-sol")
HOLDOUT = ("blind-1", "blind-2", "blind-3")
DEV = "dev-1"

def now():
    return datetime.now(timezone.utc).isoformat()

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def inventory(folder):
    return {p.relative_to(folder).as_posix(): digest(p) for p in sorted(folder.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and not p.name.startswith(".")}

def tier(label):
    return "development" if label == DEV else "confirmation"

def lock_record(path, binding):
    if path.is_file():
        record = read(path)
        if record["binding"] != binding:
            raise ValueError(f"Frozen inputs changed at {path}")
    else:
        record = {"frozen_utc": now(), "binding": binding}
        save(path, record)
    return record

def generate(label, family, dest):
    directory = ROOT / FAMILIES[family]
    sys.path.insert(0, str(directory))
    spec = importlib.util.spec_from_file_location("registered_case_builder", directory / "build.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    builder.stage(label, dest, "clarification-cases-" + tier(label) + "-01")

def case(label, family):
    return ROOT / "cases" / label / family

def qualify(label, family):
    task = case(label, family)
    if not task.exists():
        task.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=task.parent) as tmp:
            staged = Path(tmp) / family
            subprocess.run([sys.executable, "-B", __file__, "generate", label, family, str(staged)], check=True)
            staged.rename(task)
    for name in ("checks.py", "rubric.json", "grade.py"):
        if digest(task / "tests" / name) != digest(base.BASE / "task" / family / "tests" / name):
            raise ValueError(f"Scorer differs for {family} {name}")
    quality = ROOT / "qualification" / label / family
    fingerprint = inventory(task)
    path = quality / "certificate.json"
    if path.exists():
        previous = read(path)
        if previous["files"] != fingerprint:
            raise ValueError(f"Qualified case changed at {task}")
        return previous
    refs = []
    folder = quality / "oracle"
    for i in range(1, 6):
        trial = folder / f"trial-{i}"
        if not trial.exists():
            base.bench.episode(task, folder, i, base.bench.reference, "oracle", label)
        pilot.replay(task, trial)
        g, m = read(trial / "verifier/reward.json"), read(trial / "metrics.json")
        if not (g["pass"] and g["score"] == 100 and m["tool_calls"] <= 150 and m["outcome"] == "completed"):
            raise ValueError((label, family, g["score"], m["outcome"], g["missing_required"]))
        refs.append({"instance": m["instance"], "calls": m["tool_calls"], "score": g["score"]})
    if len({r["instance"] for r in refs}) != 5:
        raise ValueError("Repeated reference identity")
    base.bench.aggregate(folder)
    result = dict(qualified_utc=now(), files=fingerprint, references=refs)
    save(path, result)
    print("Qualified", label, family, refs[0]["calls"], flush=True)
    return result

def freeze(split):
    labels = (DEV,) if split == "development" else HOLDOUT
    tasks = {f"{l}/{f}": qualify(l, f)["files"] for l in labels for f in FAMILIES}
    binding = {"tasks": tasks, "driver": digest(base.BASE / "model_driver.py"),
               "grading": digest(base.BASE / "shared/grading.py"), "protocol": digest(ROOT / "PROTOCOL.md"),
               "runner": digest(Path(__file__)), "primary": list(PRIMARY), "additional": list(OTHERS)}
    return lock_record(ROOT / "qualification" / (split + ".json"), binding)

def attempts(label, family, model):
    return sorted((ROOT / "trials" / label / family / model).glob("trial-*/metrics.json"))

def observations():
    results = []
    for path in sorted((ROOT / "trials").glob("*/*/*/trial-*/metrics.json")):
        t = path.parent
        label, family, config, attempt = t.relative_to(ROOT / "trials").parts
        meta, grade = read(path), read(t / "verifier/reward.json")
        if (meta["packet"], meta["task"], meta["configuration"]) != (label, family, config):
            raise ValueError(f"Wrong case or configuration at {t}")
        valid = meta["outcome"] != "infrastructure_error"
        if meta["outcome"] == "completed" and read(t / "agent/model.json")["model"] != config:
            raise ValueError(f"Provider model identity mismatch at {t}")
        results.append(dict(label=label, family=family, model=config, attempt=attempt, outcome=meta["outcome"],
                            score=grade["score"] if valid else None, passed=grade["pass"] if valid else None,
                            critical=grade["critical_violations"] if valid else None, calls=meta["tool_calls"],
                            missing_required=grade["missing_required"] if valid else None, source=str(t.relative_to(ROOT))))
    return results

def decision(rows):
    scores = [r["score"] for r in rows if r["label"] == DEV and r["model"] == PRIMARY[0] and r["score"] is not None]
    if len(scores) != 3:
        return {"outcome":"incomplete_screen", "assessed":len(scores), "sol_mean":None}
    mean = sum(scores) / 3
    return {"outcome":"advance" if 55 <= mean <= 85 else "screen_not_advanced", "assessed":3, "sol_mean":mean}

def single(label, family, model):
    task = case(label, family)
    binding = read(ROOT / "qualification" / (tier(label) + ".json"))["binding"]
    if binding["tasks"][label + "/" + family] != inventory(task):
        raise ValueError("Task differs from the registered freeze")
    group = ROOT / "trials" / label / family / model
    with (pilot.ROOT / ".model-run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for i in (1, 2):
            t = group / f"trial-{i}"
            if not (t / "metrics.json").is_file():
                print(now(), "Starting", label, family, model, i, flush=True)
                base.bench.episode(task, group, i, lambda h, task, dst: base.run_agent(h, task, dst, model), model, label)
            pilot.replay(task, t)
            m, g = read(t / "metrics.json"), read(t / "verifier/reward.json")
            print(now(), label, family, model, m["outcome"], g["score"], g["critical_violations"], flush=True)
            if m["outcome"] != "infrastructure_error":
                break
    base.bench.aggregate(group)

def panel():
    freeze("development")
    for model in PRIMARY:
        for family in FAMILIES:
            single(DEV, family, model)
    for model in OTHERS:
        single(DEV, "AS-001", model)
    gate = decision(observations())
    save(ROOT / "qualification/screen.json", gate)
    print("Development screen:", gate, flush=True)
    freeze("confirmation")
    if gate["outcome"] == "advance":
        for n, label in enumerate(HOLDOUT):
            for j, family in enumerate(FAMILIES):
                k = (n + j) % 3
                for model in PRIMARY[k:] + PRIMARY[:k]:
                    single(label, family, model)
    save(ROOT / "qualification/observations.json", observations())

if __name__ == "__main__":
    args = sys.argv[1:]
    if args[0] == "generate":
        generate(args[1], args[2], Path(args[3]))
    elif args[0] == "qualify":
        qualify(args[1], args[2])
    elif args[0] == "freeze":
        freeze(args[1])
    elif args[0] == "panel":
        panel()
    elif args[0] == "status":
        print(json.dumps({"decision":decision(observations()),"observations":observations()}, indent=2))
    else:
        raise SystemExit("Expected generate, qualify, freeze, panel or status")
