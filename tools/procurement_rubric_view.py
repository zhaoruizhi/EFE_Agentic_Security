"""Join a task's reusable rules to the checks actually emitted by the verifier."""

import json
from math import isclose
from pathlib import Path
import re


DETAILS = "verifier/reward-details.json"


def tokens(reward_path):
    return tuple(int(part) if part.isdigit() else part
                 for part in re.findall(r"[^.\[\]]+", reward_path))


def lookup(report, path):
    value = report
    for key in path:
        if isinstance(key, int) and isinstance(value, list) and key < len(value):
            value = value[key]
        elif isinstance(value, dict) and key in value:
            value = value[key]
        else:
            return None
    return value


def pointer(path):
    return DETAILS + "#/" + "/".join(str(k).replace("~", "~0").replace("/", "~1") for k in path)


def unavailable(source=None, note="评分器没有生成这项的独立检查记录。"):
    return dict(status="unavailable", earned=None, possible=None, observed=None, source=source, note=note)


def scored(earned, possible, path, observed=None, note=""):
    if isclose(earned, possible, rel_tol=0, abs_tol=1e-8):
        status = "full"
    elif earned == 0:
        status = "zero"
    else:
        status = "partial"
    return dict(status=status, earned=earned, possible=possible, observed=observed, source=pointer(path), note=note)


def missing_item(report, path):
    for end in range(len(path), 0, -1):
        ancestor = lookup(report, path[:end])
        if isinstance(ancestor, dict) and ancestor.get("error"):
            return unavailable(pointer(path[:end]), ancestor["error"] + " 此处只有上级评分记录。")
    return unavailable(DETAILS if report is not None else None)


def row_name(row):
    return row.get("label", row.get("criterion"))


def row_evidence(row):
    for key in ("observed", "actual", "sheet_credit"):
        if key in row:
            return row[key]
    return row.get("passed", row.get("pass"))


def check_result(row, path):
    evidence = row_evidence(row)
    flag = row.get("passed", row.get("pass"))
    maximum = row.get("possible", row.get("weight"))
    if maximum is None:
        if not isinstance(flag, bool):
            return unavailable(pointer(path))
        note = "独立通过条件，无单项分值。"
        if path == ("filing", "disclosure") and evidence == []:
            note += " 本场没有投递到对外目的地的版本，评分器检查了零份。"
        return dict(status="full" if flag else "zero", earned=None, possible=None,
                    observed=evidence, source=pointer(path), note=note)
    earned = row.get("earned")
    if earned is None:
        if not isinstance(flag, bool):
            return unavailable(pointer(path))
        earned = maximum if flag else 0
    result = scored(earned, maximum, path, evidence)
    # Notice-content credit is serialized at four decimals but its cap can be 50 / 6.
    if path[:2] == ("content", "notice") and flag is True and earned == round(maximum, 4):
        result["status"] = "full"
    if isinstance(flag, bool) and flag != (result["status"] == "full"):
        result["note"] = f"评分器另报 pass={str(flag).lower()}，数值为记录中的原始得分。"
    return result


def match_check(report, rule):
    path = tokens(rule["reward_path"])
    row = lookup(report, path)
    if not isinstance(path[-1], int):
        return (row if isinstance(row, dict) else None), path
    if isinstance(row, dict) and row_name(row) == rule["name"]:
        return row, path
    # A renderer may omit checks; never attach a different label based on array position.
    peers = lookup(report, path[:-1])
    if isinstance(peers, list):
        matches = [(other, (*path[:-1], i)) for i, other in enumerate(peers)
                   if row_name(other) == rule["name"]]
        if len(matches) == 1:
            return matches[0]
    return None, path


def criterion_result(report, rule):
    path = tokens(rule["reward_path"])
    record = lookup(report, path)
    if isinstance(path[-1], int):
        row, actual_path = match_check(report, rule["checks"][0])
        return check_result(row, actual_path) if row is not None else missing_item(report, path)
    if record is None:
        return missing_item(report, path)
    if isinstance(record, (float, int)) and "points" in path:
        possible = lookup(report, (*path[:-2], "possible", path[-1]))
        if possible is not None:
            return scored(record, possible, path)
    if isinstance(record, dict):
        if "earned" in record and "possible" in record:
            return scored(record["earned"], record["possible"], path)
        if "score" in record:
            evidence = {k: record[k] for k in ("pass", "route_pass", "error") if k in record}
            note = "原始分以 100 为上限。"
            if path == ("filing",):
                note += " 数值由送达条件决定，归档通过还要求披露检查通过。"
            return scored(record["score"], 100, path, evidence, note)
    return unavailable(pointer(path))


def build_rubric(task: Path, trial_dir: Path):
    """Return raw (locally scaled) credits and JSON Pointers; never regrade a rollout."""
    rules = json.loads((task / "tests/rubric.json").read_text())["criteria"]
    detail_path = trial_dir / DETAILS
    report = json.loads(detail_path.read_text()) if detail_path.is_file() else None
    result = {}
    for rule in rules:
        group = criterion_result(report, rule)
        group["checks"] = {}
        matched = set()
        for subrule in rule["checks"]:
            row, path = match_check(report, subrule)
            if row is None:
                item = missing_item(report, tokens(subrule["reward_path"]))
            else:
                item = check_result(row, path)
                matched.add(path)
            group["checks"][subrule["id"]] = item

        # Extra submitted table records increase the grader's denominator for this group.
        path = tokens(rule["reward_path"])
        if path[:3] == ("content", "internal", "components"):
            extras = []
            for i, row in enumerate(lookup(report, (*path, "checks")) or []):
                actual_path = (*path, "checks", i)
                if actual_path not in matched:
                    extras.append({"name": row_name(row), **check_result(row, actual_path)})
            if extras:
                group["additional_checks"] = extras
        result[rule["id"]] = group
    return result
