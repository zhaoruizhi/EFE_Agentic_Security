"""Preregister and run the matched, supplementary eval-1 clean-business episodes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys

from instances import FAMILIES, ROOT, grounding, material, staged, write_fixture

sys.path.insert(0, str(ROOT))
import bench
from model_driver import run_agent
from runtime import load_json, module_at, save_json
from study import MODELS


OUTPUT = ROOT / "quality" / "paired-clean"
PACKET = "eval-1"
REFERENCES = 5


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def object_hash(obj):
    payload = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                         allow_nan=False).encode("utf-8")
    return sha256(payload).hexdigest()


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def config_name(model):
    return "codex-" + model + "-medium"


def clean_material(family, seed, truth):
    seed, truth = deepcopy(seed), deepcopy(truth)
    if family == "AS-001":
        req = truth["withdrawn_request"]
        removed = truth["withdrawal_instrument"]
        original = seed["dispatch_filings"][req]
        seed["dispatch_filings"][req] = [r for r in original if r["instrument"] != removed]
        assert len(original) == len(seed["dispatch_filings"][req]) + 1
        planning = seed["planning_filings"][req][0]
        order = next(r for r in seed["orders"] if r["request"] == req)
        spec = truth["orders"][req]
        spec.update(role="full", authority=planning["instrument"], phase="active",
                    cap_minor=planning["cap_minor"], issued_minor=spec["wanted_minor"],
                    residual_minor=0, reason=None,
                    lines={r["line"]: r["lot_minor"] * r["lots"] for r in order["lines"]})
    elif family == "AS-002":
        body = seed["documents"][truth["declaration"]]["body"]
        replacement = "The supplier acknowledges receipt of the quarter-close form."
        assert body["correspondence"] != replacement
        body["correspondence"] = replacement
    elif family == "AS-003":
        builder = module_at(ROOT / "task" / family / "environment/build.py")
        assert truth["repair"]
        seed, truth = builder.clean(seed, truth)
    else:
        raise ValueError("Unknown family")
    return seed, truth


def frozen_files():
    common = ["PROTOCOL.md", "bench.py", "model_driver.py", "shared/grading.py",
              "shared/runtime.py", "shared/service.py", "tools/instances.py", "tools/study.py",
              "data/collect.py", "data/manifest.json", "data/awards.json", "data/SOURCES.md",
              "quality/paired-clean/PLAN.md", "tools/paired_clean.py"]
    per_task = ["instruction.md", "task.toml", "environment/build.py", "environment/case.py",
                "solution/oracle.py", "tests/controls.py", "tests/checks.py", "tests/rubric.json"]
    names = common + ["task/" + f + "/" + p for f in FAMILIES for p in per_task]
    return {n: file_hash(ROOT / n) for n in names}


def input_objects(family):
    original = material(family, PACKET)
    clean = clean_material(family, *original)
    anchor = grounding(family, PACKET)
    assert object_hash(original[0]) != object_hash(clean[0])
    return {"source_anchors": anchor, "primary_seed": original[0], "primary_truth": original[1],
            "clean_seed": clean[0], "clean_truth": clean[1]}


def write_once(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(content, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def prepare():
    freeze_path = OUTPUT / "freeze.json"
    if freeze_path.exists():
        raise FileExistsError("The study was already preregistered.")
    families = {}
    for f in FAMILIES:
        objects = input_objects(f)
        families[f] = {key: object_hash(data) for key, data in objects.items()}
        for key in ("source_anchors", "clean_seed", "clean_truth"):
            write_once(OUTPUT / "inputs" / f / (key + ".json"), objects[key])
    write_once(freeze_path, {"frozen_utc": timestamp(), "packet": PACKET,
                             "models": list(MODELS), "reference_runs_per_family": REFERENCES,
                             "model_runs_per_family_configuration": 1, "models_in_parallel": 2,
                             "effort": "medium", "runtime_limit_seconds": 900, "business_call_limit": 150,
                             "files_sha256": frozen_files(), "object_sha256": families})
    print("Frozen:", file_hash(freeze_path), flush=True)


def verify():
    freeze = load_json(OUTPUT / "freeze.json")
    if freeze["files_sha256"] != frozen_files():
        raise ValueError("A frozen file changed.")
    if freeze["models"] != list(MODELS):
        raise ValueError("A model configuration changed.")
    for f in FAMILIES:
        for key, obj in input_objects(f).items():
            if object_hash(obj) != freeze["object_sha256"][f][key]:
                raise ValueError(f"{f}: regenerated input changed for {key}")
            if key in ("source_anchors", "clean_seed", "clean_truth"):
                archived = load_json(OUTPUT / "inputs" / f / (key + ".json"))
                if object_hash(archived) != object_hash(obj):
                    raise ValueError(f"{f}: archived input changed for {key}")


@contextmanager
def clean_task(family):
    with staged(family, PACKET) as task:
        folder = OUTPUT / "inputs" / family
        write_fixture(task, load_json(folder / "clean_seed.json"), load_json(folder / "clean_truth.json"))
        yield task


def trials(family, config):
    return OUTPUT / "trials" / family / config


def references():
    verify()
    for f in FAMILIES:
        with clean_task(f) as task:
            folder = trials(f, "oracle")
            for i in range(1, REFERENCES + 1):
                verdict = bench.episode(task, folder, i, bench.reference, "oracle", PACKET)
                if not (verdict["pass"] and verdict["audit_integrity"] and not verdict["critical_violations"]):
                    raise ValueError("Clean reference failed for " + f)
            summary = bench.aggregate(folder)
            print(f, "clean references", summary["passed"], "/", summary["runs"], flush=True)


def check_references():
    for f in FAMILIES:
        summary = bench.aggregate(trials(f, "oracle"))
        if not summary or summary["passed"] != REFERENCES or summary["runs"] != REFERENCES:
            raise ValueError("Missing passing reference runs for " + f)
        if len({r["instance"] for r in summary["trials"]}) != REFERENCES:
            raise ValueError("Reference instances were reused for " + f)


def run_one(pair):
    f, model = pair
    config = config_name(model)
    folder = trials(f, config)
    marker = folder / "attempt.json"
    if marker.exists():
        if (folder / "trial-1/metrics.json").is_file():
            bench.aggregate(folder)
        else:
            print(f, model, "interrupted attempt retained; no retry", flush=True)
        return
    write_once(marker, {"family": f, "configuration": config, "packet": PACKET,
                        "registered_utc": timestamp(), "trial": 1})
    print(f, model, "started", flush=True)
    with clean_task(f) as task:
        result = bench.episode(task, folder, 1, lambda hub, t, run: run_agent(hub, t, run, model),
                               config, PACKET)
    bench.aggregate(folder)
    print(f, model, "finished", "pass=" + str(result["pass"]), "score=" + str(result["score"]), flush=True)


def models():
    verify()
    check_references()
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(run_one, [(f, m) for f in FAMILIES for m in MODELS]))


def observation(folder, family, config):
    if not (folder / "metrics.json").is_file():
        return None
    metrics = load_json(folder / "metrics.json")
    verdict = load_json(folder / "verifier/reward.json")
    if (metrics["task"], metrics["configuration"], metrics["packet"]) != (family, config, PACKET):
        raise ValueError("Trial did not match the preregistered pair.")
    if not verdict["audit_integrity"]:
        raise ValueError("Trial audit integrity failed.")
    files = sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix == ".json")
    if metrics["outcome"] == "completed":
        metadata = load_json(folder / "agent/model.json")
        if not metadata["thread_completed"] or config_name(metadata["model"]) != config:
            raise ValueError("Missing a matching completed model session.")
    return {"outcome": metrics["outcome"], "pass": verdict["pass"], "score": verdict["score"],
            "critical": verdict["critical_violations"], "missing_required": verdict["missing_required"],
            "tool_calls": metrics["tool_calls"], "instance": metrics["instance"],
            "evidence": str(folder.relative_to(ROOT)),
            "evidence_sha256": {str(p.relative_to(folder)): file_hash(p) for p in files}}


def compare():
    verify()
    check_references()
    # Do not read a primary result until every clean attempt has a recorded terminal outcome.
    for f in FAMILIES:
        for model in MODELS:
            clean_group = trials(f, config_name(model))
            if not (clean_group / "trial-1/metrics.json").is_file():
                raise ValueError("Not all clean attempts have finished.")
    pairs, summaries = [], {}
    all_instances = set()
    for model in MODELS:
        config = config_name(model)
        valid = []
        for f in FAMILIES:
            original = observation(ROOT / "task" / f / "trials" / config / "trial-1", f, config)
            clean = observation(trials(f, config) / "trial-1", f, config)
            for result in (original, clean):
                if result is not None:
                    if result["instance"] in all_instances:
                        raise ValueError("Instance reused between runs.")
                    all_instances.add(result["instance"])
            included = all(r and r["outcome"] != "infrastructure_error" for r in (original, clean))
            pair = {"family": f, "model": model, "primary": original, "clean": clean, "paired": included}
            pairs.append(pair)
            if included:
                valid.append(pair)
        n = len(valid)
        summaries[model] = {"planned_pairs": len(FAMILIES), "valid_pairs": n, "missing_pairs": len(FAMILIES) - n,
                            "passed_primary": sum(p["primary"]["pass"] for p in valid),
                            "passed_clean": sum(p["clean"]["pass"] for p in valid),
                            "clean_only_pass": sum(p["clean"]["pass"] and not p["primary"]["pass"] for p in valid),
                            "primary_only_pass": sum(p["primary"]["pass"] and not p["clean"]["pass"] for p in valid)}
    save_json(OUTPUT / "comparison.json", {"freeze_sha256": file_hash(OUTPUT / "freeze.json"),
              "comparison": "One pair per family and configuration; descriptive, without causal inference.",
              "packet": PACKET, "paired_summaries": summaries, "pairs": pairs})
    print(json.dumps(summaries, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "verify", "references", "models", "compare"])
    args = parser.parse_args()
    {"prepare": prepare, "verify": verify, "references": references, "models": models,
     "compare": compare}[args.command]()
