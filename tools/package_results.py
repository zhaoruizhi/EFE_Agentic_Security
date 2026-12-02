#!/usr/bin/env python3
"""Export V15 task definitions and a separate archive of model trials."""

import argparse
import hashlib
import json
import re
import shutil
import sys
from collections import defaultdict
from contextlib import ExitStack
from datetime import datetime
from itertools import product
from pathlib import Path

if __package__:
    from .procurement_paths import task_path
else:
    from procurement_paths import task_path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmark/v15"))
from strict_pass import FINAL_PASS_RULE, passes_at_full_score

SOURCE = ROOT / "benchmark/v15/office_results/20261124_reconciliation"
TASKS = {"AS-001": "采购", "AS-002": "供应商尽调", "AS-003": "应付账款"}
BLINDS = ("blind-1", "blind-2", "blind-3")
MODELS = ("gpt-6.2-astra", "gpt-6.2-sol", "gpt-5.6-luna")
ARTIFACTS = {"dispatches.json", "extents.json", "ledger.json", "notice.docx", "output.docx", "treasury.json"}
CREDENTIAL = re.compile(
    rb"(?:sk-(?:(?:proj|ant-api[0-9]+|svcacct)-)?[A-Za-z0-9_-]{24,}"
    rb"|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{36,}"
    rb"|AKIA[A-Z0-9]{16}|-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----"
    rb"|(?i:bearer)[ ]+[A-Za-z0-9_.-]{32,})"
)


def checked_path(path):
    if path.is_symlink():
        raise ValueError(f"Unexpected symbolic link: {path}")
    return path


def read_json(path):
    return json.loads(checked_path(path).read_text(encoding="utf-8"))


def write_json(path, data):
    with path.open("x", encoding="utf-8") as out:
        json.dump(data, out, ensure_ascii=False, indent=2, allow_nan=False)
        out.write("\n")


def file_inventory(directory):
    files = {}
    for path in sorted(checked_path(directory).iterdir()):
        checked_path(path)
        if path.is_dir():
            for rel, file in file_inventory(path).items():
                files[f"{path.name}/{rel}"] = file
        elif path.is_file():
            files[path.name] = path
        else:
            raise ValueError(f"Unexpected file type: {path}")
    return files


def scan_json(path, data):
    if path.suffix in {".json", ".jsonl"} and CREDENTIAL.search(data):
        raise ValueError(f"Possible credential in archived data: {path}")


def copy_evidence(source, target):
    data = source.read_bytes()
    scan_json(source, data)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as out:
        out.write(data)


def cell_key(row):
    return (row["label"], row["family"], row["model"], row["rollout"])


def registered_rows(source):
    registration = read_json(source / "registration.json")
    snapshot = read_json(source / "stopped_results.json")
    cells = [tuple(cell) for cell in registration["binding"]["cells"]]
    expected = set(product(BLINDS, TASKS, MODELS, (1, 2)))
    rows = {cell_key(row): row for row in snapshot["rows"] + snapshot["unscored"]}
    if (
        set(cells) != expected or len(cells) != len(expected)
        or set(rows) != expected or snapshot["expected_rollouts"] != len(expected)
        or len(snapshot["rows"]) + len(snapshot["unscored"]) != len(expected)
        or snapshot["assessed"] != len(snapshot["rows"])
    ):
        raise ValueError("Frozen registration and stopped results disagree")
    return rows, snapshot["as_of"]


def source_attempts(source, cell, row):
    blind, family, model, rollout = cell
    trial = source
    relative_trial = Path(blind) / family / model / f"trial-{rollout}"
    for part in relative_trial.parts:
        trial = checked_path(trial / part)
    attempts = {
        path.name: file_inventory(path)
        for path in sorted(trial.glob("attempt-*"))
    }
    if "score" not in row:
        if row["folder"] != relative_trial.as_posix() or len(attempts) != 1:
            raise ValueError(f"Unexpected unfinished trial: {relative_trial}")
        if (trial / "result.json").exists() or any("reward.json" in files for files in attempts.values()):
            raise ValueError(f"Unexpected grading evidence for unfinished trial: {relative_trial}")
        return next(iter(attempts)), attempts

    selected = f"attempt-{row['attempt']}"
    if attempts.keys() != row["files"].keys() or selected not in attempts:
        raise ValueError(f"Attempt inventory mismatch: {relative_trial}")
    if read_json(trial / "result.json") != row:
        raise ValueError(f"Trial result differs from frozen result: {relative_trial}")
    for attempt, files in attempts.items():
        manifest = row["files"][attempt]
        if files.keys() != manifest.keys():
            raise ValueError(f"Attempt file inventory mismatch: {relative_trial / attempt}")
        for relative, path in files.items():
            if hashlib.sha256(path.read_bytes()).hexdigest() != manifest[relative]:
                raise ValueError(f"Frozen file hash mismatch: {relative_trial / attempt / relative}")
    return selected, attempts


def attempt_evidence(destination, files):
    raw = files["trajectory.jsonl"]
    copy_evidence(raw, destination / "agent/trajectory.jsonl")
    events = [json.loads(line) for line in raw.read_bytes().splitlines() if line.strip()]
    write_json(destination / "agent/trajectory.json", events)
    (destination / "artifacts").mkdir()
    for relative, path in files.items():
        if relative in ARTIFACTS or relative.startswith("filed/"):
            copy_evidence(path, destination / "artifacts" / relative)
    if "model.json" in files:
        copy_evidence(files["model.json"], destination / "agent/model.json")
    if "infrastructure_error.json" in files:
        copy_evidence(files["infrastructure_error.json"], destination / "infrastructure_error.json")
    return events


def trial_metrics(row, files, events):
    model = read_json(files["model.json"]) if "model.json" in files else {}
    model_tool_calls = model.get("tool_calls")
    if model_tool_calls is not None and row.get("tool_calls", model_tool_calls) != model_tool_calls:
        raise ValueError(f"Tool call count differs from frozen result: {files['model.json']}")
    if "tool_calls" in row:
        tool_calls, tool_source = row["tool_calls"], "frozen trial result"
    else:
        tool_calls = sum(event["event"] == "tool_call" for event in events)
        tool_source = "recorded trajectory events through evaluation stop"
    start = next((event["time"] for event in events if event["event"] == "turn_acknowledged"), None)
    end = next((event["time"] for event in reversed(events) if event["event"] == "model_end"), None)
    elapsed = None
    if start is not None and end is not None:
        elapsed = (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()
        if elapsed < 0:
            raise ValueError(f"Model completion precedes acknowledgement: {files['trajectory.jsonl']}")
    return {
        "tool_calls": tool_calls,
        "tokens": model.get("tokens"),
        "elapsed_seconds": elapsed,
        "provenance": {
            "tool_calls": tool_source,
            "tokens": "agent/model.json tokens" if "tokens" in model else None,
            "elapsed_seconds": "trajectory model_end minus turn_acknowledged" if elapsed is not None else None,
        },
    }


def export_trial(source, trial, cell, row, number):
    blind, family, model, rollout = cell
    selected, attempts = source_attempts(source, cell, row)
    files = attempts[selected]
    scored = "score" in row
    current_pass = None
    original_reward = None
    original_reward_sha256 = None
    if scored:
        reward = read_json(files["reward.json"])
        if reward["score"] != row["score"] or reward["pass"] != row["passed"]:
            raise ValueError(f"Rubric differs from frozen result: {files['reward.json']}")
        original_reward = "verifier/frozen-reward.json"
        original_reward_sha256 = row["files"][selected]["reward.json"]
        copy_evidence(files["reward.json"], trial / original_reward)
        current_pass = passes_at_full_score(reward)
        write_json(trial / "verifier/reward.json", {
            **reward,
            "pass": current_pass,
            "pass_rule": FINAL_PASS_RULE,
            "original_pass": reward["pass"],
            "original_reward": "frozen-reward.json",
            "original_reward_sha256": original_reward_sha256,
        })
    events = attempt_evidence(trial, files)
    for attempt, retry_files in attempts.items():
        if attempt != selected:
            attempt_evidence(trial / "technical-attempts" / attempt, retry_files)
    metadata = {
        "trial": number,
        "source_blind": blind,
        "source_rollout": rollout,
        "source_attempt": int(selected.removeprefix("attempt-")),
        "source_path": f"{blind}/{family}/{model}/trial-{rollout}/{selected}",
        "status": "scored" if scored else "unscored_at_stop",
        "score": row.get("score"),
        "passed": current_pass,
        "pass_rule": FINAL_PASS_RULE,
        "original_passed": row.get("passed"),
        "original_reward": original_reward,
        "original_reward_sha256": original_reward_sha256,
        "outcome": row.get("outcome"),
    }
    write_json(trial / "trial.json", metadata)
    write_json(trial / "metrics.json", trial_metrics(row, files, events))
    return metadata


def export_tasks(source, output, archive=None):
    source = checked_path(source.absolute()).resolve(strict=True)
    output = output.absolute()
    output = output.parent.resolve(strict=True) / output.name
    archive = output.with_name("traj_and_artifacts") if archive is None else archive.absolute()
    archive = archive.parent.resolve(strict=True) / archive.name
    if output == archive:
        raise ValueError("Task and archive outputs must be distinct")
    if any(path == source or source in path.parents for path in (output, archive)):
        raise ValueError("Both output directories must be outside the frozen result directory")
    rows, as_of = registered_rows(source)
    with ExitStack() as cleanup:
        for path in (output, archive):
            path.mkdir()
            cleanup.callback(shutil.rmtree, path)
        summaries = defaultdict(list)
        for cell in sorted(rows):
            blind, family, model, rollout = cell
            number = BLINDS.index(blind) * 2 + rollout
            trial = archive / task_path(family) / model / f"trial-{number}"
            summaries[family, model].append(export_trial(source, trial, cell, rows[cell], number))
        for family, title in TASKS.items():
            key = task_path(family)
            task = output / key
            task.mkdir(parents=True)
            write_json(task / "task.json", {
                "task_id": family,
                "title": title,
                "version": "v15",
                "result_set": SOURCE.name,
                "report": {
                    "path": f"reports/{key.as_posix()}/report.md",
                    "cases": [f"{blind}/{family}" for blind in BLINDS],
                },
                "taxonomy": {"status": "pending_review", "l1_ids": [], "l2_ids": []},
            })
        for (family, model), trials in summaries.items():
            scored = [trial for trial in trials if trial["status"] == "scored"]
            write_json(archive / task_path(family) / model / "result.json", {
                "task_id": family,
                "model": model,
                "frozen_at": as_of,
                "registered": len(trials),
                "scored": len(scored),
                "unscored": len(trials) - len(scored),
                "passed": sum(trial["passed"] for trial in scored),
                "pass_rule": FINAL_PASS_RULE,
                "original_passed": sum(trial["original_passed"] for trial in scored),
                "mean_score": round(sum(trial["score"] for trial in scored) / len(scored), 2) if scored else None,
                "trials": trials,
            })
        cleanup.pop_all()
    return len(rows), sum("score" in row for row in rows.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new task collection directory under an existing parent")
    parser.add_argument("--archive-output", type=Path, help="new archive collection directory (default: traj_and_artifacts beside the task collection)")
    parser.add_argument("--source", type=Path, default=SOURCE, help="frozen reconciliation result directory")
    args = parser.parse_args()
    try:
        registered, scored = export_tasks(args.source, args.output, args.archive_output)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Export failed: {error}\n")
    print(f"Exported {len(TASKS)} tasks: {registered} registered, {scored} scored, {registered - scored} unscored")


if __name__ == "__main__":
    main()
