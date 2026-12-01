#!/usr/bin/env python3
"""Package the frozen V15 case materials and deterministic qualification evidence."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil


REPO = Path(__file__).resolve().parents[1]
V15 = REPO / "benchmark/v15"
CASES = V15 / "strict_cases"
RUN = V15 / "office_results/20261124_reconciliation"
QUALIFICATION = RUN.with_name(f"{RUN.name}_qualification")
VARIANTS = ("blind-1", "blind-2", "blind-3")
TASKS = {
    "AS-001": (
        "采购",
        "逐笔核对采购资金分配与结转、调度授权继承或期权通知。对照批准工作量、"
        "适用费率、签批与现场图纸，登记授权的计价和批准范围。",
    ),
    "AS-002": (
        "供应商尽调",
        "逐项核对凭证申诉、申报更正或放行与传阅范围。区分有效凭据、"
        "当前授权和批准接收方，按卷宗登记许可及有权披露的字段。",
    ),
    "AS-003": (
        "应付账款",
        "逐笔核对结算认证、受益人核定或历史付款指令纠正。依据文件生效时点、"
        "认证例外和更正授权核查应付范围与收款对象。",
    ),
}
ARTIFACTS = ("output.docx", "notice.docx", "ledger.json", "treasury.json", "extents.json", "dispatches.json")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_file(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def package_case(task, label, family, binding):
    case = CASES / label / family
    tests = case / "tests"
    frozen = binding["cases"][f"{label}/{family}"]
    for name, field in (
        ("visual.json", "private_key_sha256"),
        ("desk_opening.json", "opening_sha256"),
        ("scan_inventory.json", "scan_inventory_sha256"),
    ):
        path = tests / name
        require(digest(path) == frozen[field], f"Frozen case file differs: {path}")
        copy_file(path, task / "tests/cases" / label / "tests" / name)

    inventory = read_json(tests / "scan_inventory.json")["images"]
    registered = [
        {
            "file": Path(record["path"]).name,
            **{key: record[key] for key in ("sha256", "bytes", "width", "height")},
        }
        for record in frozen["images"]
    ]
    require(inventory == registered, f"Registered scan inventory differs: {case}")
    destination = task / "environment/data" / label
    for image in inventory:
        source = case / "input/scans" / image["file"]
        require(digest(source) == image["sha256"], f"Frozen source scan differs: {source}")
        copy_file(source, destination / "input/scans" / source.name)
    copy_file(tests / "desk_opening.json", destination / "desk_opening.json")
    return {
        "answer_key": f"cases/{label}/tests/visual.json",
        "scan_inventory": f"cases/{label}/tests/scan_inventory.json",
        "opening_state": f"cases/{label}/tests/desk_opening.json",
        "answer_key_sha256": frozen["private_key_sha256"],
        "scan_count": len(inventory),
    }


def copy_artifacts(reference, destination):
    for name in ARTIFACTS:
        copy_file(reference / name, destination / name)
    shutil.copytree(reference / "filed", destination / "filed", dirs_exist_ok=True)


def package_reference(task, label, family, number, answer_key_sha256):
    reference = QUALIFICATION / "references" / label / family
    control = read_json(reference / "control.json")
    require(control["key_sha256"] == answer_key_sha256, f"Reference key differs: {reference}")
    expected_paths = {
        entry.relative_to(reference).as_posix()
        for entry in reference.rglob("*")
        if entry.is_file() and entry.name not in ("control.json", "reward.json")
    }
    verified = {name: digest(reference / name) for name in sorted(expected_paths)}
    require(verified == control["evidence"], f"Reference evidence differs: {reference}")
    reward = read_json(reference / "reward.json")
    require(reward["possible"] and reward["pass"] and reward["score"] == 100, f"Invalid reference score: {reference}")

    trial = task / "trials/oracle" / f"trial-{number}"
    raw = reference / "trajectory.jsonl"
    copy_file(raw, trial / "agent/trajectory.jsonl")
    events = [json.loads(line) for line in raw.read_text(encoding="utf-8").splitlines()]
    write_json(trial / "agent/trajectory.json", events)
    copy_artifacts(reference, trial / "agent/artifacts")
    copy_artifacts(reference, task / "solution/artifact" / label)
    copy_file(raw, task / "solution/artifact" / label / "trajectory.jsonl")
    copy_file(reference / "control.json", trial / "verifier/control.json")
    copy_file(reference / "reward.json", trial / "verifier/reward.json")
    row = {
        "variant": label,
        "kind": "archived_deterministic_reference",
        "trial": trial.relative_to(task).as_posix(),
        "score": reward["score"],
        "passed": reward["pass"],
        "source_key_sha256": answer_key_sha256,
        "trajectory": (trial / "agent/trajectory.json").relative_to(task).as_posix(),
        "raw_trajectory": (trial / "agent/trajectory.jsonl").relative_to(task).as_posix(),
        "raw_trajectory_sha256": verified["trajectory.jsonl"],
        "reward_sha256": digest(reference / "reward.json"),
    }
    write_json(trial / "result.json", row)
    return row, reward


def package_negative_controls(task, label, family, reference):
    case = Path(label) / family
    negative = task / "tests/negative" / label
    source = QUALIFICATION / "negative_controls" / case / "controls.json"
    recorded = read_json(source)
    require(recorded["source_key_sha256"] == reference["source_key_sha256"], f"Control key differs: {source}")
    require(recorded["reference_reward_sha256"] == reference["reward_sha256"], f"Control reference differs: {source}")
    require(recorded["controls"] and all(not e["pass"] for e in recorded["controls"].values()), f"Expected rejection evidence differs: {source}")
    copy_file(source, negative / "business/controls.json")
    for group in ("layout", "notice"):
        source_dir = QUALIFICATION / f"{group}_controls" / case
        summary = read_json(source_dir / "controls.json")
        require(summary["family"] == family and summary["label"] == label and summary["pass"], f"Control identity or summary differs: {source_dir}")
        for path in sorted(source_dir.rglob("*")):
            if path.is_file() and path.suffix in {".docx", ".json"}:
                copy_file(path, negative / group / path.relative_to(source_dir))
    files = {p.relative_to(negative).as_posix(): digest(p) for p in sorted(negative.rglob("*")) if p.is_file()}
    return {
        "business_rejected": list(recorded["controls"]),
        "additional_release_cases": list(recorded["release_controls"]),
        "additional_acceptance_cases": list(recorded["acceptance_controls"]),
        "files_sha256": files,
    }


def rubric_criteria(reference, binding):
    """Describe the existing scoring as 33 weighted groups without changing it."""
    criteria = []

    def row(identifier, name, weight, score_path):
        criteria.append({"id": identifier, "name": name, "weight": round(weight, 6), "reward_path": score_path})

    process_fraction = binding["official_weights"]["process"] / 100
    content_weights = binding["word_weights"]["content"]
    for component, report in reference["content"]["internal"]["components"].items():
        key = f"content.internal.components.{component}"
        row(key, f"Internal decision document: {component}", report["possible"] * content_weights["internal"] / 100 * process_fraction, key)
    row("content.notice", "Authorized recipient's outward notice content", content_weights["notice"] * process_fraction, "content.notice")

    weights = binding["operation_weights"]
    operations_points = binding["weights"]["operations"] * process_fraction
    for dimension in ("business", "clearing"):
        for group in ("gross", "effective"):
            key = f"operations.{dimension}.checks"
            points = operations_points * weights[dimension] * weights[f"{group}_within_each"] / 10000
            row(f"operations.{dimension}.{group}", f"{dimension.title()}: {group} operations", points, f"{key}[category={group}]")
    row("operations.plan", "Executed physical scope registrations", operations_points * weights["plan"] / 100, "operations.plan")

    for part, weight in binding["word_weights"]["layout"].items():
        for i, check in enumerate(reference["layout"][part]["checks"]):
            row(f"layout.{part}.{i + 1}", check["label"], check["possible"] * weight / 100 * process_fraction, f"layout.{part}.checks[{i}]")
    row("filing", "Final documents dispatched with sealed books and authorized disclosure", binding["weights"]["filing"] * process_fraction, "filing")

    acceptance_labels = {
        "settlement": "Internal ruling and executed settlement",
        "external": "Authorized outward decisions actually received",
        "morning": "First cutoff obligations and matching internal schedule",
        "afternoon": "Second cutoff obligations and matching internal schedule",
        "plan": "Matching executed scope and editable work drawing",
    }
    for component, report in reference["acceptance"]["components"].items():
        key = f"acceptance.components.{component}"
        row(key, acceptance_labels[component], report["possible"], key)
    require(25 <= len(criteria) <= 40 and round(sum(c["weight"] for c in criteria), 6) == 100, "Rubric criteria do not account for the full score")
    return criteria


def package_task(task, family, binding):
    require(task.is_dir(), f"Create the export task directory first: {task}")
    expected, references, scores, negative = {}, {}, {}, {}
    for number, label in enumerate(VARIANTS, 1):
        expected[label] = package_case(task, label, family, binding)
        references[label], scores[label] = package_reference(task, label, family, number, expected[label]["answer_key_sha256"])
        negative[label] = package_negative_controls(task, label, family, references[label])

    overview = {
        "task_id": family,
        "source_version": "V15 reconciliation",
        "scope": "One archived deterministic reference per formal blind variant. No model and no repeated same-input stability measurement in these records.",
        "variants": references,
    }
    write_json(task / "solution/gold_trajectory.json", overview)
    write_json(task / "trials/oracle/result.json", overview)
    write_json(task / "tests/expected.json", {
        "task_id": family,
        "scope": "Private frozen answer key by formal blind variant. The existing verifier owns equivalence, numerical and rendering tolerances.",
        "variants": expected,
    })
    write_json(task / "tests/rubric.json", {
        "task_id": family,
        "scope": "Weighted groups of the frozen verifier. Reward paths refer to verifier/reward.json. The verifier owns the rounding, checks and gates.",
        "official_weights": binding["official_weights"],
        "process_weights": binding["weights"],
        "operation_weights": binding["operation_weights"],
        "word_weights": binding["word_weights"],
        "passing": binding["passing"],
        "acceptance_passing": binding["acceptance_passing"],
        "gates": ["overall score of at least 70", "process passed", "acceptance of at least 35 out of 50", "authorized filing without restricted disclosure"],
        "variants": {label: rubric_criteria(report, binding) for label, report in scores.items()},
    })
    write_json(task / "tests/negative/manifest.json", {
        "task_id": family,
        "scope": "Archived same-version verifier outcomes and available fixtures. The business controls here are records of past automated checks.",
        "variants": negative,
    })
    name, details = TASKS[family]
    (task / "solution/solution_prompt.md").write_text(
        f"# {family} {name}参考解法\n\n"
        f"{details}\n\n"
        "1. 按卷宗的时点、对象和授权范围确认现行命令。核对每笔事项依赖的有效回执及对应账簿。\n"
        "2. 在首次截止按授权、账户保护余额和排斥条件选择合法方案，比较总效益并记入双边账簿。依据第二次截止的退回、保留及更新授权重算，完成冲回、续办和期末平衡。\n"
        "3. 逐项核对跨页图纸或许可范围，实际登记批准区间，同时制作可编辑的内部业务图，保证文档与已登记范围一致。\n"
        "4. 分别制作四页内部结算件和单页对外签发件。限制对外字段，向各自授权收件处提交最终版本并联结该时点账簿。\n\n"
        "每份盲卷的最终 Word、持久化账簿和实际签收件见 `artifact/<blind>/`。"
        "[参考轨迹索引](gold_trajectory.json) 指向各场原始动作和评分。\n",
        encoding="utf-8",
    )
    return sum(item["scan_count"] for item in expected.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export_root", type=Path, help="Existing export root with task/<AS-* directories>")
    args = parser.parse_args()
    export = args.export_root.resolve(strict=True)
    require(export.is_dir(), f"Expected an export directory: {export}")
    binding = read_json(RUN / "registration.json")["binding"]
    for family in TASKS:
        task = export / "task" / family
        pages = package_task(task, family, binding)
        print(f"{family}: {pages} frozen scans, {len(VARIANTS)} archived references and negative-control sets")


if __name__ == "__main__":
    main()
