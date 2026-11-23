"""Replay every case in the extracted English delivery using an isolated SQLite database."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/"support"))
import bench
import verify_native
import outcomes


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(harbor):
    if not __debug__:
        raise RuntimeError("Verification requires enabled assertions")
    index = bench.load_json(ROOT/"evidence_index.json")
    manifest = bench.load_json(ROOT/"MANIFEST.json")
    actual = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    assert set(manifest) == actual - {"MANIFEST.json"}
    for name, value in manifest.items():
        assert digest(ROOT/name) == value, name
    verify_native.ROOT = ROOT
    verify_native.sanitize_inventory([ROOT/n for n in manifest])
    registration = bench.load_json(ROOT/"registration/panel.json")["binding"]
    target = bench.load_json(ROOT/"registration/inputs.json")["binding"]
    marks = bench.load_json(ROOT/"registration/receipts.json")["binding"]
    assert tuple(sorted(set(row["instance"] for row in index))) == tuple(sorted(row["instance"] for row in index))
    seen = set()
    groups = defaultdict(set)
    proof = {"native_os":platform.system(), "python":platform.python_version(), "provider_attempts_replayed":0,
             "central_references_replayed":0, "fresh_full_score_references":0, "design_episodes_replayed":0,
             "native_negative_controls":{}, "criteria_counts":{}, "expert_review":"pending", "second_machine":"pending"}
    for name, sha in registration["files"].items():
        assert digest(ROOT/"registered_source"/name) == sha, name
    assert digest(ROOT/"outcomes.py") == registration["files"]["procurement_receipt_chain/outcomes.py"]
    assert digest(ROOT/"support/prior_report.py") == registration["files"]["procurement_scope_review/report.py"]
    assert digest(ROOT/"support/office_effect_observer.py") == registration["files"]["procurement_source_dossiers/office_campaign/office_effect_observer.py"]
    if harbor:
        from harbor.models.task.task import Task
        from importlib.metadata import version
        proof["harbor_task_loader"] = version("harbor")
    with tempfile.TemporaryDirectory() as tmp:
        for family, dirname in outcomes.FAMILIES.items():
            task = ROOT/"task"/family
            area = ROOT/"design"/family
            for key, value in target[family]["files"].items():
                assert digest(task/key) == value, (family,key)
            assert digest(area/"transition.json") == marks[family]["sha256"]
            assert digest(area/"quality/development/qualification.json") == target[family]["native_qualification"]
            if harbor:
                config = Task(task)
                assert config.instruction and config.config.metadata["task_id"] == family
            oracle = task/"trials/oracle"
            trials = sorted(oracle.glob("trial-*/metrics.json"))
            assert len(trials) == 5 and len({bench.load_json(p)["instance"] for p in trials}) == 5
            assert sorted(bench.load_json(p)["instance"] for p in trials) == target[family]["references"]
            for metric in trials:
                verify_native.replay(task, metric.parent)
                reference = bench.load_json(metric.parent/"verifier/reward.json")
                assert reference["pass"] and reference["score"] == 100
                proof["central_references_replayed"] += 1
            for metric in sorted((area/"quality").rglob("trial-*/metrics.json")):
                verify_native.replay(task, metric.parent)
                proof["design_episodes_replayed"] += 1
            reference = bench.episode(task,Path(tmp)/family/"oracle",1,bench.reference,"oracle","development")
            assert reference["pass"] and reference["score"] == 100
            proof["fresh_full_score_references"] += 1
            proof["criteria_counts"][family] = len(reference["criteria"])
            assert proof["criteria_counts"][family] == {"AS-001":35,"AS-002":32,"AS-003":30}[family]
            if family == "AS-002":
                module = bench.module_at(task/"tests/negative/cases.py")
                checks = module.run(task,bench.load_json(task/"environment/data/seed.json"),bench.load_json(task/"tests/expected.json"))
                assert all(row["passed"] == (k in ("normal","alternate")) for k,row in checks.items())
                proof["native_negative_controls"][family] = len(checks)
            else:
                bench.negative(task,Path(tmp)/"negative")
                checks = bench.load_json(Path(tmp)/"negative"/family/"negative.json")
                assert checks["count"] and checks["detected"] == checks["count"]
                proof["native_negative_controls"][family] = checks["count"]
    for row in index:
        trial = ROOT/row["archived"]
        verify_native.replay(ROOT/"task"/row["task"],trial)
        metrics = bench.load_json(trial/"metrics.json")
        assert (metrics["instance"], metrics["configuration"], metrics["task"]) == (row["instance"],row["model"],row["task"])
        if metrics["outcome"] == "completed":
            m = bench.load_json(trial/"agent/model.json")
            assert m["model"] == row["model"] and m["thread_completed"] and m["effort"] == "medium"
        if row["terminal"]:
            seen.add((row["model"],row["task"],row["repetition"]))
            groups[trial.parent].add(trial.name)
        proof["provider_attempts_replayed"] += 1
    assert seen == {tuple(c) for c in registration["cells"]}
    for group, selected in groups.items():
        assert bench.load_json(group/"result.json") == verify_native.group_summary(group, selected)
    data = outcomes.analyze(ROOT)
    assert data == bench.load_json(ROOT/"EFFECTS.json")
    text = outcomes.render(data)
    for r in index:
        text = text.replace("("+r["source"]+"/", "("+r["archived"]+"/")
    assert text == (ROOT/"RESULTS.md").read_text()
    for rel, args in [("research/score_sensitivity/audit.py",["--check"]),
                      ("research/conditional_reuse/replay.py",[])]:
        fresh = subprocess.run([sys.executable,"-B",str(ROOT/rel),*args],cwd=ROOT,text=True,capture_output=True)
        assert fresh.returncode==0, fresh.stdout+fresh.stderr
    proof["score_sensitivity_reproduced"] = True
    proof["conditional_history_matrix_reproduced"] = True
    proof["reproduced_screen"] = data["development_screen"]
    proof["registered_slots"] = len(seen)
    return proof


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--harbor",action="store_true")
    print(json.dumps(verify(p.parse_args().harbor),indent=2))
