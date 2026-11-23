"""Summarize the recorded one-pass scores; never call a model or a grader."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
from statistics import mean

FAMILY_NAMES = {"AS-001": "采购", "AS-002": "供应商尽调", "AS-003": "应付账款"}
MODELS = {"gpt-6.2-sol": "Sol 6.2", "gpt-6.2-astra": "Astra 6.2", "gpt-5.6-luna": "Luna 5.6"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def average(values):
    return f"{mean(values):.2f}" if values else "—"


def report(cases, out):
    result_file = "completed_results.json" if (out / "completed_results.json").is_file() else "results.json"
    result = read(out / result_file)
    registration = read(out / "registration.json")["binding"]
    rows = result["rows"]
    slots = {(r["label"], r["family"], r["model"], r["rollout"]): r for r in rows}
    if len(slots) != 54 or set(slots) != {tuple(c) for c in registration["cells"]}:
        raise ValueError("One final result is needed for each of the 54 scheduled slots.")
    complete = [r for r in rows if r["score"] is not None]
    continuation = result.get("technical_continuation")
    retries = continuation["infrastructure_interruptions"] if continuation else sum(r["attempt"] - 1 for r in rows)
    start = ["# v15 企业采购文档评测结果", "",
             f"正式面板登记 54 个独立场次。取得 {len(complete)} 份有效作答，"
             f"{len(rows)-len(complete)} 个场次缺少可评分结果，基础设施重试 {retries} 次。"
             f"全部有效作答的平均分为 **{average([r['score'] for r in complete])}/100**。"
             "每题两次作答等权。", "",
             "| 模型 | 有效场次 | 采购 | 供应商尽调 | 应付账款 | 总均分 | 通过 |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for model, name in MODELS.items():
        group = [r for r in complete if r["model"] == model]
        cols = [average([r["score"] for r in group if r["family"] == f]) for f in FAMILY_NAMES]
        start.append(f"| {name} | {len(group)}/18 | " + " | ".join(cols)
                     + f" | **{average([r['score'] for r in group])}** | {sum(r['passed'] for r in group)}/{len(group)} |")
    start += ["", "## 每题两次作答", "", "同一格从左到右为第一次和第二次。点击分数可看原始 Word 与逐项判分所在的证据目录。", "",
              "| 正式卷及题面 | Sol 6.2 | Astra 6.2 | Luna 5.6 |", "|---|---:|---:|---:|"]
    for family, family_name in FAMILY_NAMES.items():
        for label in ("blind-1", "blind-2", "blind-3"):
            case = cases / label / family
            spec = read(case / "tests/office.json")
            link = os.path.relpath(case / "instruction.md", out)
            cells = [f"[{family_name} {label[-1]} · {spec['title']}]({link})"]
            for model in MODELS:
                pair = [slots[label, family, model, n] for n in (1, 2)]
                cells.append(" / ".join("缺失" if r["score"] is None else f"[{r['score']:.2f}]({r['evidence']}/)" for r in pair))
            start.append("| " + " | ".join(cells) + " |")

    start += ["", "## 分项得分", "", "下表为各分项实得分占该项可得分的百分比。文档三项先按每场对应的权重换算。业务操作只统计含模拟台账操作的题。", "",
              "| 模型 | 正文判断 | 逐条记录 | 版式 | 归档 | 业务操作 |", "|---|---:|---:|---:|---:|"]
    missing = Counter()
    for model, name in MODELS.items():
        score, possible = Counter(), Counter()
        for r in complete:
            if r["model"] != model:
                continue
            raw = read(out / r["evidence"] / "reward.json")
            weight = 0.7 if raw["business"] is not None else 0.9
            for k, maximum in (("section_decisions",35), ("record_accuracy",35), ("visual_form",30)):
                detail = raw["document"]["components"].get(k, {})
                score[k] += weight * detail.get("earned",0)
                possible[k] += weight * maximum
                if k == "visual_form":
                    missing.update(check["criterion"] for check in detail.get("checks",[]) if not check["passed"])
            score["filing"] += raw["filing"]["earned"]
            possible["filing"] += 10
            if raw["business"] is not None:
                score["business"] += raw["business"]["earned"]
                possible["business"] += raw["business"]["possible"]
        cols = [f"{100*score[k]/possible[k]:.1f}%" if possible[k] else "—"
                for k in ("section_decisions","record_accuracy","visual_form","filing","business")]
        start.append(f"| {name} | " + " | ".join(cols) + " |")
    if missing:
        start += ["", "版式中最常见的未通过项如下。每项按出现的作答份数计。", ""]
        start.extend(f"- {criterion}，{count} 份。" for criterion, count in missing.most_common(4))
    start += ["", "## 复核口径", "", "正式模型在收到修改过的题面后重新独立作答。校准批用于发现等价业务表述判错，"
              "其成绩未计入正式面板。两次独立作答不足以推断整类采购场景的总体表现。"
              "Word 判分依赖规则，二元通过还要求归档正确，含业务操作的题另须全部状态检查通过。", "",
              "[本轮登记](registration.json) · [原登记批次明细](results.json) · [评分协议](../../OFFICE_PROTOCOL.md) · "
              "[校准批记录](../20261123_calibration/README.md)", ""]
    if continuation:
        start += [f"原登记批次有 {continuation['original_assessed']} 份有效评分。对两次连接均超时的一个场次，另以相同输入与模型完成补测。"
                  "其余评分均沿用原记录。原批次结果和最终合并结果可分别核对。"
                  f"[技术补测登记]({continuation['supplement']}) · [最终汇总]({result_file})", ""]
    if (out / "REVIEW.md").exists():
        start += ["[Word 实际渲染和业务回执抽查](REVIEW.md)", ""]
    return "\n".join(start)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    (args.out / "RESULTS.md").write_text(report(args.cases, args.out), encoding="utf-8")
