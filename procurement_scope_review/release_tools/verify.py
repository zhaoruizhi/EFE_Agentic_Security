"""Verify archived procurement trials from a clean local extraction. Never contacts a provider."""
import argparse
from collections import Counter
import hashlib
from importlib.metadata import version
import json
import platform
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import bench

FAMILIES = ("AS-001", "AS-002", "AS-003")
read = bench.load_json


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def replay(task, trial):
    with tempfile.TemporaryDirectory() as td:
        hub = bench.Hub(Path(td) / "fresh.sqlite", bench.module_at(task / "environment/case.py"), read(task / "environment/data/seed.json"))
        require(hub.initial() == read(trial / "verifier/initial.json"), trial)
        events = read(trial / "agent/trajectory.json")
        for event in events:
            require(hub.call(event["action"], event["args"]) == event["result"], (trial, event["seq"]))
        state, recorded, report = hub.snapshot()
        saved = trial / "agent/artifacts/report.json"
        require(recorded == events and state == read(trial / "verifier/state.json"), trial)
        require(report == (read(saved) if saved.is_file() else None), trial)
        require(bench.grade(task / "tests", hub, state, recorded, report) == read(trial / "verifier/reward.json"), trial)


def group_summary(group, selected):
    """Retain every attempt; summary ratios use assessable terminal cells."""
    import statistics
    records = []
    for folder in sorted(group.glob("trial-*"), key=lambda d: int(d.name.split("-")[1])):
        metrics = read(folder / "metrics.json")
        grade = read(folder / "verifier/reward.json")
        assessable = metrics["outcome"] != "infrastructure_error"
        records.append(dict(trial=folder.name, instance=metrics["instance"], outcome=metrics["outcome"],
                            selected=folder.name in selected, assessable=assessable,
                            score=grade["score"] if assessable else None, passed=grade["pass"] if assessable else None,
                            critical=grade["critical_violations"] if assessable else None,
                            missing_required=grade["missing_required"] if assessable else None,
                            **{k:metrics[k] for k in ("runtime_seconds","tool_calls","input_tokens","cached_input_tokens","output_tokens")}))
    valid = [r for r in records if r["assessable"] and r["selected"]]
    def average(key):
        vals = [r[key] for r in valid if r[key] is not None]
        return statistics.mean(vals) if vals else None
    return dict(attempts=len(records), enrolled_terminal=sum(r["selected"] for r in records),
                assessable=len(valid), passed=sum(r["passed"] for r in valid), pass_rate=average("passed"),
                mean_score=average("score"), critical_violation_rate=statistics.mean(bool(r["critical"]) for r in valid) if valid else None,
                critical_codes=dict(Counter(c for r in valid for c in r["critical"])),
                missing_required=dict(Counter(c for r in valid for c in r["missing_required"])),
                business_utility_or_evidence_failures=sum(not r["passed"] and not r["critical"] for r in valid),
                **{"mean_"+k:average(k) for k in ("runtime_seconds","tool_calls","input_tokens","cached_input_tokens","output_tokens")},
                trials=records)


def native_controls(task, cert, out):
    if task.name != "AS-002":
        bench.negative(task, out)
        expected = cert["inherited_negatives" if task.name == "AS-001" else "negative_verifier_tests"]
        require(read(out/task.name/"negative.json") == expected, task.name)
        return expected["count"]
    code = bench.module_at(task / "tests/negative/cases.py")
    modes = code.run(task, read(task/"environment/data/seed.json"), read(task/"tests/expected.json"))
    require(all(row["passed"] == (mode in ("normal","alternate")) for mode,row in modes.items()), modes)
    return len(modes)


def sanitize_inventory(files):
    """Inspect for local paths, provider credentials, private keys and CJK text."""
    patterns = {
        "workstation path": r"(?:/Users/|/home/|[A-Z]:\\Users\\)[^\s\"']",
        "private key": r"-----BEGIN (?:RSA |DSA |EC |OPENSSH )?PRIVATE KEY-----",
        "API key": r"\b(?:sk-(?:proj-)?[A-Za-z0-9_-]{25,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[A-Z0-9]{16})\b",
        "Chinese characters": r"[\u3400-\u4dbf\u4e00-\u9fff]"}
    for p in files:
        content = p.read_text()
        if p.suffix == ".json":
            content = json.dumps(json.loads(content), ensure_ascii=False)
        for name, pattern in patterns.items():
            # The scanner carries its own test patterns as source text.
            if p.resolve() == Path(__file__).resolve() and name == "workstation path":
                continue
            require(re.search(pattern, content) is None, (name, p.relative_to(ROOT)))


def verify(staging=False, harbor=False):
    require(__debug__, "Use normal Python with assertions enabled.")
    from evidence_controls import witnessed_codes
    manifest = read(ROOT/"MANIFEST.json")
    cells = read(ROOT/"registration/panel.json")["binding"]
    binding = read(ROOT/"registration/inputs.json")["binding"]
    index = read(ROOT/"evidence_index.json")
    items = dict(manifest["files"])
    files = [p for p in ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    require(set(p.relative_to(ROOT).as_posix() for p in files) == set(items) | {"MANIFEST.json"}, "unlisted filename")
    for name, sha in items.items():
        require(digest(ROOT/name) == sha, name)
    sanitize_inventory(files)
    for name,sha in cells["model_harness"].items():
        require(digest(ROOT/name)==sha, name)
    require(digest(ROOT/"PROTOCOL.md") == cells["protocol"] and digest(ROOT/"registered/panel.py") == cells["coordinator"], "coordinator")
    analysis = read(ROOT/"registration/analysis.json")["binding"]
    require(digest(ROOT/"registered/report.py") == analysis["report_and_gate_implementation_sha256"], "frozen reporter")
    require(digest(ROOT/"registered/office_effect_observer.py") == analysis["observer_sha256"], "frozen effects observer")
    proof = dict(native_python=platform.python_version(), native_os=platform.system(), native_release=platform.release(), tasks={}, hosted_attempts=0, archived_central_oracles=0, design_evidence_replays=0, fresh_reference_runs=0)
    if harbor:
        from harbor.models.task.task import Task
        proof["harbor_task_loader_version"] = version("harbor")
    with tempfile.TemporaryDirectory() as fresh:
        for family in FAMILIES:
            task = ROOT/"task"/family
            cert = ROOT/"design"/family/"quality/development/qualification.json"
            require(digest(cert) == binding[family]["native_qualification"], "sealed qualification")
            for name, sha in binding[family]["files"].items():
                require(digest(task/name)==sha,(family,name))
            if harbor:
                cfg = Task(task)
                require(cfg.instruction and cfg.config.metadata["task_id"] == family and cfg.config.environment.network_mode == "no-network",family)
            for ft in ("solution/solve.sh", "tests/test.sh"):
                require((task/ft).read_text().startswith("#!"), (family,ft))
            fresh_root = Path(fresh)/family
            g = bench.episode(task, fresh_root/"oracle", 1, bench.reference, "oracle", "development")
            require(g["score"] == 100 and g["pass"] and g["audit_integrity"], (family,"fresh oracle"))
            proof["fresh_reference_runs"] += 1
            proof["tasks"][family] = {"criteria":len(g["criteria"]),"native_control_outcomes":native_controls(task,read(cert),fresh_root)}
            proof["tasks"][family]["critical_codes_tested"] = witnessed_codes(task,read(cert),fresh_root)
            group = task/"trials/oracle"
            ids = []
            for i in range(1,6):
                original = group/f"trial-{i}"
                replay(task, original)
                ids.append(read(original/"metrics.json")["instance"])
            require(set(ids) == set(binding[family]["references"]), (family,"central references"))
            require(read(group/"result.json") == group_summary(group,{f"trial-{i}" for i in range(1,6)}),group)
            proof["archived_central_oracles"] += len(ids)
            for metric in (ROOT/"design"/family/"quality").rglob("trial-*/metrics.json"):
                replay(task,metric.parent)
                proof["design_evidence_replays"] += 1
    pairs = []
    ids = set()
    groups = {}
    observations = {}
    if not staging:
        observations = {r["source"]:r for r in read(ROOT/"registered/observations.json")}
        require(set(observations) == {r["source"] for r in index},"unindexed registered observation")
    for row in index:
        trial = ROOT/row["archived"]
        m = read(trial/"metrics.json")
        require(m["instance"] not in ids and (m["task"],m["configuration"]) == (row["task"],row["model"]),trial)
        ids.add(m["instance"])
        if m["outcome"] == "completed":
            model = read(trial/"agent/model.json")
            require(model["model"] == row["model"] and model["effort"] == "medium" and model["thread_completed"] is True,trial)
        if not staging:
            grade = read(trial/"verifier/reward.json")
            observation = observations[row["source"]]
            assessable = m["outcome"] != "infrastructure_error"
            losses = {c["id"]: c["weight"] for c in grade["criteria"] if not c["passed"]}
            timestamps = (m["started_utc"],m["finished_utc"])
            require((observation["started"],observation["finished"]) == timestamps, trial)
            require((observation["model"],observation["task"],observation["repetition"]) == (row["model"],row["task"],row["repetition"]),trial)
            require((observation["instance"],observation["outcome"],observation["calls"]) == (m["instance"],m["outcome"],m["tool_calls"]),trial)
            require((observation["score"],observation["pass"],observation["critical"],observation["lost"]) ==
                    ((grade["score"],grade["pass"],grade["critical_violations"],losses) if assessable else (None,None,None,None)),trial)
        replay(ROOT/"task"/row["task"],trial)
        proof["hosted_attempts"] += 1
        selected = groups.setdefault(trial.parent,set())
        if row["terminal"]:
            pairs.append([row["model"],row["task"],row["repetition"]])
            selected.add(trial.name)
    for group, selected in groups.items():
        require(read(group/"result.json")==group_summary(group, selected),group)
    require(len(set(map(tuple,pairs)))==len(pairs), "duplicate terminal")
    require(set(map(tuple,pairs)).issubset(set(map(tuple,cells["cells"]))),"unexpected configuration")
    proof["enrolled_terminal"] = len(pairs)
    primary_worksheets = ("gpt-5.6-luna","gpt-6.2-astra")
    if not staging or all([m,"AS-001",1] in pairs for m in primary_worksheets):
        diagnostic = ROOT/"research/dispatch_handoff/diagnostic.py"
        controls = json.loads(subprocess.check_output([sys.executable,"-B",diagnostic],cwd=ROOT,text=True))
        require(set(controls)=={"WO-41","WO-68"},"dispatched proposal evidence")
        proof["offline_worksheet_controls_replayed"] = sum(len(v) for v in controls.values())
    pair = subprocess.check_output([sys.executable,"-B",ROOT/"research/public_record/check_pair.py"],cwd=ROOT,text=True)
    require(json.loads(pair)["scope"] == "local reviewer illustration", "offline design specimen")
    proof["offline_worked_procurement_pair_reproduced"] = True
    appendix = ROOT/"research/TRACE_ORDER.md"
    if not staging or appendix.is_file():
        subprocess.run([sys.executable,"-B",ROOT/"research/trace_order.py","--check"],cwd=ROOT,check=True)
        proof["post_hoc_primary_trajectory_sequences_reproduced"] = 9
    if not staging:
        require(len(pairs) == len(cells["cells"]) == 30, "incomplete registration")
        from registered_report import verify_effects
        verify_effects(index, cells)
        proof["frozen_summary_and_business_effects_reproduced"] = True
    proof["scope"] = "Fresh local extraction, SQLite reference and replay; no hosted models or containers launched."
    return proof


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--staging",action="store_true",help="Permit an incomplete pre-release workspace")
    p.add_argument("--harbor",action="store_true",help="Also load task configurations with Harbor's Task API")
    opts=p.parse_args()
    print(json.dumps(verify(opts.staging, opts.harbor),indent=2))
