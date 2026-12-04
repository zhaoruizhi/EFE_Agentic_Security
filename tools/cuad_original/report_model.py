"""Audit and summarize the two independent 6.2-sol-high runs per CUAD task."""
import argparse
import ast
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
FAMILY = Path("commerce/contract-review")
UPSTREAM = "https://github.com/The-Atticus-Project/cuad/blob/67faa0e6023b04fcaae6cc09497ab00e5d63a2a2/evaluate.py"
EVALUATOR_HASH = "5c56ac9fc82fe56ef77616a1dffba0707e4366ba916f7ab5d3e4434013d0a624"
LABELS = {"01": "合同身份、日期与续约", "02": "竞争限制与市场权利", "03": "终止、转让与第三方权利",
          "04": "商业承诺与审计权", "05": "知识产权与许可", "06": "责任、保证与保险"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def evaluator(path):
    # Use the released numerical functions without the upstream import-time CSV read or plotting dependencies.
    raw = path.read_bytes()
    check(sha256(raw).hexdigest() == EVALUATOR_HASH, "CUAD evaluator source hash mismatch")
    tree = ast.parse(raw)
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name in {"get_jaccard", "get_preds", "compute_precision_recall"}]
    namespace = {"np": SimpleNamespace(nan=float("nan")), "IOU_THRESH": 0.5}
    exec(compile(tree, str(path), "exec"), namespace)
    return namespace


def upstream_counts(author, gold, answer, status):
    all_predictions = {qid: [] for qid in gold}
    if status == "graded":
        for row in read(answer)["rows"]:
            all_predictions[row["id"]] = [{"text": span["text"], "probability": 1} for span in row["spans"]]
    dedup = author["get_preds"](all_predictions, conf=0)
    # The original API exposes only P and R. One independent exact match keeps both
    # fractions defined even on empty predictions and lets us recover the integer counts.
    anchor = "__cuad_evaluator_reference_match__"
    check(anchor not in gold, "Reserved audit key collides with a source ID")
    precision, recall = author["compute_precision_recall"]({**gold, anchor: ["x"]}, {**dedup, anchor: ["x"]})
    positive_count = sum(len(spans) for spans in gold.values())
    true_with_anchor = round(recall * (positive_count + 1))
    tp = true_with_anchor - 1
    return (tp, round(true_with_anchor / precision) - true_with_anchor, positive_count - tp)


def from_slot(task, folder, round_id, author):
    native = read(folder / "harbor-result.json")
    model = read(folder / "agent/model.json")
    launch = read(folder / "agent/launch.json")
    details = read(folder / "verifier/reward-details.json")
    reward = read(folder / "verifier/reward.json")
    observed = native["agent_result"]["metadata"]
    check(not native["exception_info"] and native["reward_valid"] and native["verifier_environment_mode"] == "separate",
          f"{folder}: interrupted or invalid Harbor trial")
    check(model["outcome"] == observed["outcome"] and model["outcome"] in
          {"completed", "task_time_limit", "tool_limit"}, f"{folder}: non-scorable agent turn")
    check(native["config"]["agent"]["model_name"] == "openai/gpt-6.2-sol"
          and model["model"] == launch["selected_model"] == "gpt-6.2-sol"
          and launch["turn_effort"] == model["resolved_effort"] == observed["resolved_effort"] == "high"
          and model["provider"] == observed["provider"] == "openai", f"{folder}: model or effort mismatch")
    for key in ("thread_id", "turn_id"):
        check(model[key] and model[key] == observed[key] == launch[key], f"{folder}: inconsistent {key}")
    trajectory = folder / "agent/trajectory.jsonl"
    check(trajectory.stat().st_size > 0, f"{folder}: empty trajectory")
    check(native["verifier_result"]["rewards"] == reward == {"grounded_span_f1": details["grounded_span_f1"]},
          f"{folder}: Harbor reward disagrees with verifier")
    answer = folder / "artifacts/answer.json"
    with TemporaryDirectory() as temp:
        subprocess.run(["sh", str(task / "tests/test.sh"), "--answer", str(answer), "--key",
                        str(task / "tests/private-key.json"), "--inputs", str(task / "environment/inputs"),
                        "--out", temp], check=True)
        check(read(Path(temp) / "reward-details.json") == details, f"{folder}: frozen verifier replay differs")
    key = read(task / "tests/private-key.json")
    gold = {row["id"]: [span["text"] for span in row["answers"]] for row in key["questions"]}
    recomputed = upstream_counts(author, gold, answer, details["submission_status"])
    fixed = details["cuad_fixed_point"]
    check(recomputed == tuple(fixed[k] for k in ("tp", "fp", "fn")), f"{folder}: upstream CUAD disagreement")
    task_id = key["task_id"]
    check(details["task_id"] == task_id, f"{folder}: wrong task")
    valid_rows = read(answer)["rows"] if details["submission_status"] == "graded" else []
    emitted_spans = sum(len(row["spans"]) for row in valid_rows)
    empty_rows = sum(not row["spans"] for row in valid_rows)
    if details["submission_status"] != "graded":
        delivery = details["submission_status"]
    elif emitted_spans:
        delivery = "predicted_spans"
    elif empty_rows:
        delivery = "explicit_empty"
    else:
        delivery = "empty_rows_array"
    return {
        "task_id": task_id, "round": round_id, "archive": str(folder.relative_to(ROOT)), "trial_id": native["id"],
        "thread_id": model["thread_id"], "turn_id": model["turn_id"], "task_checksum": native["task_checksum"],
        "model": model["model"], "reasoning_effort": model["resolved_effort"], "model_outcome": model["outcome"],
        "tool_calls": model["tool_calls"], "submission_status": details["submission_status"],
        "delivery": delivery, "explicit_empty_rows": empty_rows, "predicted_rows": len(valid_rows) - empty_rows,
        "submitted_spans": emitted_spans,
        "expected_rows": details["expected_rows"], "provided_rows": details["provided_rows"],
        "missing_rows": details["missing_rows"], "positive_rows": details["positive_rows"],
        "cuad_fixed_point": fixed, "project_grounding": details["project_grounding"],
        "tokens": model["tokens"], "started_at": native["started_at"], "finished_at": native["finished_at"],
        "answer_sha256": sha256(answer.read_bytes()).hexdigest() if answer.is_file() else None,
        "official_counts_verified": True, "native_verifier_replayed": True,
    }


def pool(trials):
    result = {"trial_count": len(trials), "expected_rows": sum(r["expected_rows"] for r in trials),
              "provided_rows": sum(r["provided_rows"] for r in trials)}
    for field in ("cuad_fixed_point", "project_grounding"):
        tp, fp, fn = (sum(r[field][k] for r in trials) for k in ("tp", "fp", "fn"))
        result[field] = {"tp": tp, "fp": fp, "fn": fn,
                         "precision": tp / (tp + fp) if tp + fp else None,
                         "recall": tp / (tp + fn) if tp + fn else None,
                         "micro_f1": 2 * tp / (2 * tp + fp + fn) if trials and 2*tp+fp+fn else None,
                         "mean_trial_f1": mean(r[field]["f1"] for r in trials) if trials else None}
    return result


def percent(value):
    return "未定义" if value is None else f"{100*value:.2f}%"


def markdown(summary):
    runs = summary["trials"]
    rows = ["# CUAD 原始合同审阅双次评测", "",
            f"模型为 `gpt-6.2-sol`，推理强度为 `high`。计划 12 次独立作答，本表收入 {len(runs)} 次有效评估。",
            f"另归档 {len(summary['interrupted_attempts'])} 次中断尝试。每道任务的两次作答使用相同的冻结题包。",
            "", "## 六题汇总", "",
            "| 范围 | 有效作答 / 计划 | 已提交问题 / 该范围已测问题 | 原始 TP / FP / FN | 原始精确率 | 原始召回率 | 原始微平均 F1 | 页码微平均 F1 |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for label, expected, group in (("第一次", 6, summary["rounds"]["1"]),
                                   ("第二次", 6, summary["rounds"]["2"]), ("两次合并", 12, summary["pooled"])):
        raw = group["cuad_fixed_point"]
        rows.append(f"| {label} | {group['trial_count']} / {expected} | {group['provided_rows']} / {group['expected_rows']} | "
                    f"{raw['tp']} / {raw['fp']} / {raw['fn']} | {percent(raw['precision'])} | "
                    f"{percent(raw['recall'])} | {percent(raw['micro_f1'])} | "
                    f"{percent(group['project_grounding']['micro_f1'])} |")
    rows.extend(["", "## 逐次原始评分", "",
                 "| 主题 | 轮次 | 停止原因 | 交付 | 显式空行 / 预测引文数 | 提交问题 / 任务问题 | 原始 TP / FP / FN | 原始精确率 | 原始召回率 | 原始 F1 | 页码 F1 | 原生证据 |",
                 "| --- | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |"])
    for run in runs:
        raw = run["cuad_fixed_point"]
        task = run["task_id"][-2:]
        rel = "../../../" + run["archive"]
        delivery_labels = {"missing": "缺少交付文件", "predicted_spans": "已提交引文", "explicit_empty": "显式全空",
                           "empty_rows_array": "已提交空行列表"}
        delivery = delivery_labels.get(run["delivery"], run["delivery"])
        rows.append(f"| {task} {LABELS[task]} | {run['round']} | {run['model_outcome']} | {delivery} | "
                    f"{run['explicit_empty_rows']} / {run['submitted_spans']} | {run['provided_rows']} / {run['expected_rows']} | "
                    f"{raw['tp']} / {raw['fp']} / {raw['fn']} | {percent(raw['precision'])} | "
                    f"{percent(raw['recall'])} | {percent(raw['f1'])} | {percent(run['project_grounding']['f1'])} | "
                    f"[评分]({rel}/verifier/reward-details.json) · [轨迹]({rel}/agent/trajectory.jsonl) |")
    rows.extend(["", "## 评分口径", "",
                 "每轮完整覆盖 102 份合同、4,182 个合同与类别组合、2,643 个专家选段。合并两轮时，同一标注在两次独立作答中各计一次。"
                 "原始精确率为 TP/(TP+FP)，召回率为 TP/(TP+FN)，F1 为 2TP/(2TP+FP+FN)。六题微平均先累加计数。"
                 "空标注上的正确弃答不增加 TP。每次作答的原始计数均使用固定版本的作者代码复核。"
                 f"模型提交引文及页码，原始评分为单个操作点。[作者评分器]({UPSTREAM})", "",
                 "正式作答达到任务时限或工具调用上限时，以截止前留存的交付计分。供应商或基础设施中断的尝试另行登记。"
                 "Harbor 的页码 F1 还要求引文出现在指定合同的物理页。它使用独立验证器，已从归档交付重新执行。"
                 "当前作答格式没有逐项置信度，论文的阈值扫描、AUPR 和指定召回率下的精确率无法由此计算。"])
    if summary["unfilled_slots"] or summary["interrupted_attempts"]:
        rows.extend(["", "## 评估完整性", ""])
        for missing in summary["unfilled_slots"]:
            rows.append(f"- {missing['task_id']} 第 {missing['round']} 次尚无已完成的正式作答。")
        for item in summary["interrupted_attempts"]:
            rows.append(f"- {item['task_id']} 的中断尝试另存于[归档](../../../{item['archive']})，计分分母排除了该尝试。")
    evidence = summary.get("read_and_save")
    if evidence:
        rows.extend(["", "## 从读取合同到保存答案", "",
                     f"正式场次共调用工具 {evidence['tool_calls']:,} 次，工具回执记录 {evidence['tool_errors']} 次报错。"
                     f"{evidence['trials_without_save_call']} 场没有发起保存，{evidence['saved_answer_files']} 场留下了答案文件。"
                     f"已保存的答案中，共有 {evidence['nonempty_span_rows']} 行包含预测引文。"
                     "[逐场页面和保存回执](reading-and-submission.json)"])
        for trial in evidence["complete_page_coverage_without_submission"]:
            rows.append(f"\n{trial['task_id']} 第 {trial['round']} 轮的工具回执覆盖了全部 "
                        f"{evidence['documents_per_trial']} 份合同、{evidence['pages_per_trial']:,} 页，该场没有留下答案文件。")
    return "\n".join(rows) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--official-evaluator", type=Path, required=True,
                        help=f"Local copy of the pinned upstream source at {UPSTREAM}")
    parser.add_argument("--allow-partial", action="store_true", help="Label and report completed slots only.")
    args = parser.parse_args()
    author = evaluator(args.official_evaluator)
    archive = ROOT / "traj_and_artifacts" / FAMILY
    tasks = sorted(p.parent for p in (ROOT / "task" / FAMILY).glob("*/cuad-v1/task.toml"))
    check(len(tasks) == 6, "Expected six CUAD portfolios")
    runs, missing, interrupted = [], [], []
    for task in tasks:
        task_id = read(task / "task.json")["task_id"]
        base = archive / task.parent.name / task.name
        for round_id in (1, 2):
            folder = base / f"trial-{round_id}"
            if not folder.exists():
                missing.append({"task_id": task_id, "round": round_id})
            else:
                runs.append(from_slot(task, folder, round_id, author))
        for item in sorted(base.glob("interrupted/*/interruption.json")):
            record = read(item)
            check(record["task_id"] == task_id and record["counted_in_formal_panel"] is False,
                  f"{item}: unexpected interruption record")
            interrupted.append({"task_id": task_id, "archive": str(item.relative_to(ROOT)),
                                "round": record["trial"], "exception_type": record["exception_type"]})
    if missing and not args.allow_partial:
        raise SystemExit(f"Cannot publish a complete panel: {len(missing)} missing of 12 planned")
    runs.sort(key=lambda x: (x["task_id"], x["round"]))
    for key in ("trial_id", "thread_id", "turn_id"):
        check(len({row[key] for row in runs}) == len(runs), f"Non-independent sessions: repeated {key}")
    for task_id in {row["task_id"] for row in runs}:
        check(len({r["task_checksum"] for r in runs if r["task_id"] == task_id}) == 1,
              f"{task_id}: task bytes changed between runs")
    summary = {"model": "gpt-6.2-sol", "reasoning_effort": "high", "planned_slots": 12, "complete": not missing,
               "upstream_evaluator": UPSTREAM, "upstream_evaluator_sha256": EVALUATOR_HASH,
               "trials": runs, "interrupted_attempts": interrupted, "unfilled_slots": missing,
               "rounds": {str(i): pool([r for r in runs if r["round"] == i]) for i in (1, 2)},
               "pooled": pool(runs)}
    out = ROOT / "reports" / FAMILY / "model-evaluation"
    evidence_path = out.parent / "reading-and-submission.json"
    if evidence_path.is_file() and not missing:
        ev = read(evidence_path)
        check({(row["task_id"], row["round"]) for row in runs} ==
              {(row["task_id"], row["trial"]) for row in ev["trials"]}, "Trace analysis covers different trial slots")
        summary["read_and_save"] = {
            "tool_calls": ev["tool_calls"], "tool_errors": ev["tool_errors"], "saved_answer_files": ev["saved_answer_files"],
            "nonempty_span_rows": ev["nonempty_span_rows"], "documents_per_trial": ev["source_documents_per_trial"],
            "pages_per_trial": ev["source_physical_pages_per_trial"],
            "trials_without_save_call": sum(not row["attempted_save_calls"] for row in ev["trials"]),
            "complete_page_coverage_without_submission": [
                {"task_id": row["task_id"], "round": row["trial"]} for row in ev["trials"]
                if not row["answer_present"] and row["unique_full_pages"] == ev["source_physical_pages_per_trial"]],
        }
    out.with_suffix(".json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                                        encoding="utf-8")
    out.with_suffix(".md").write_text(markdown(summary), encoding="utf-8")
    print(f"Verified {len(runs)}/12 slots, {len(interrupted)} excluded interrupted attempts. {out.with_suffix('.md')}")


if __name__ == "__main__":
    main()
