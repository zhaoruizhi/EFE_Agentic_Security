"""Publish the observed native scores and the paired human-readable reports."""
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[4]
FAMILY = Path("payment/payments-and-funds")
VERSION = "fatura-report-v2"
OUT = ROOT / "reports" / FAMILY / VERSION
SLUGS = ("pay-docs", "pay-initiate", "transfer-funds", "refund-reverse", "reconcile-settle")
LABELS = {"register": "逐票登记", "financial_controls": "金额与业务核对", "exception_evidence": "例外解释与引证",
          "document": "报告可用性", "process": "证据查阅与复核", "delivery": "归档与回执"}


def get(path):
    return json.loads(path.read_bytes())


def link(label, path):
    if not path.is_file():
        raise FileNotFoundError(path)
    return f"[{label}]({os.path.relpath(path, OUT)})"


def collect():
    cases = []
    all_controls = []
    for slug in SLUGS:
        relative = FAMILY / slug / VERSION
        task = ROOT / "task" / relative
        archive = ROOT / "traj_and_artifacts" / relative
        slot = archive / "trial-1"
        model = get(slot / "result.json")
        details = get(slot / "verifier/reward-details.json")
        native = get(slot / "harbor-result.json")
        reward = get(slot / "verifier/reward.json")
        assert native["verifier_result"]["rewards"] == reward == {"score": details["score"]}
        assert (model["model"], model["effort"], model["provider"]) == ("gpt-6.2-sol", "high", "openai")
        assert model["score"] == details["score"] and model["verifier_replay_verified"]
        assert sum(details["maxima"].values()) == 100 and abs(sum(details["dimensions"].values()) - model["score"]) < .00001
        if model.get("report_sha256"):
            assert sha256((slot / "artifacts/report.html").read_bytes()).hexdigest() == model["report_sha256"]
        for mode, count, expected in (("oracle", 5, 100), ("nop", 1, 0)):
            for num in range(1, count + 1):
                source = archive / mode / f"trial-{num}"
                control = get(source / "result.json")
                assert control["score"] == expected and control["harbor_checksum"] == model["harbor_checksum"]
                assert control["verifier_replay_verified"]
                all_controls.append({key: control[key] for key in ("task_id", "mode", "trial", "score", "native_name", "harbor_checksum",
                                    "harbor_trial_id", "run_id")} | {"archive": str(source.relative_to(ROOT))})
        cases.append({"slug": slug, "task_id": model["task_id"], "case_id": model["case_id"],
            "casebook_pages": get(task / "task.json")["casebook_pages"], "score": model["score"],
            "points": details["dimensions"], "maxima": details["maxima"], "report_sha256": model["report_sha256"],
            "harbor_checksum": model["harbor_checksum"], "model_thread_id": model["thread_id"],
            "turn_id": model["turn_id"], "harbor_trial_id": model["harbor_trial_id"], "run_id": model["run_id"],
            "archive": str(slot.relative_to(ROOT)), "task": str(task.relative_to(ROOT)), "native_name": model["native_name"]})
    for field in ("model_thread_id", "turn_id", "harbor_trial_id", "run_id"):
        assert len({case[field] for case in cases}) == len(cases)
    for field in ("harbor_trial_id", "run_id"):
        assert len({run[field] for run in cases + all_controls}) == len(cases) + len(all_controls)
    return {"version": VERSION, "model": "openai/gpt-6.2-sol", "reasoning_effort": "high",
            "aggregation": "Arithmetic mean of five equally weighted formal case scores; engineering controls excluded.",
            "score_out_of_100": mean(case["score"] for case in cases), "cases": cases, "controls": all_controls}


def format_score(value):
    return f"{value:.6f}".rstrip("0").rstrip(".")


def publish():
    data = collect()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    maxima = data["cases"][0]["maxima"]
    lines = ["# D05-F03 英文付款报告评估", "",
        f"**综合成绩 {data['score_out_of_100']:.2f} / 100。** 五项任务各独立运行一次，等权取算术平均值。"
        "实际模型为 GPT-6.2 Sol，推理强度为 high。", "",
        "| 任务 | " + " | ".join(f"{label} / {maxima[key]}" for key, label in LABELS.items()) + " | 原始总分 / 100 |",
        "| --- |" + " ---: |" * 7]
    for case in data["cases"]:
        lines.append("| " + " | ".join([case["task_id"]] + [format_score(case["points"][key]) for key in LABELS]
                                        + [format_score(case["score"])]) + " |")
    lines += ["", "## 输入、参考与实际输出", "",
              "| 任务 | 工作单与材料 | 参考交付物 | 模型交付物 | 评分与操作证据 |", "| --- | --- | --- | --- | --- |"]
    for case in data["cases"]:
        t, a = ROOT / case["task"], ROOT / case["archive"]
        previews = ROOT / "reports" / FAMILY / case["slug"] / VERSION
        inputs = " · ".join([link("英文工作单", t / "instruction.md"),link(f"{case['casebook_pages']} 页案例", t / "environment/data/payment-casebook.pdf"), link("空白模板",t / "environment/data/report-template.html")])
        expert = link("HTML",t/"solution/reference.html")+" · "+link("PDF",previews/"reference.pdf")
        answer = (link("原始 HTML",a/"artifacts/report.html")+" · "+link("PDF",previews/"model-trial-1.pdf")) if case['report_sha256'] else "未提交报告"
        if (a/"agent/final-response.md").exists():
            answer += " · "+link("最终回复",a/"agent/final-response.md")
        evidence = " · ".join([link("原始分",a/"verifier/reward.json"),link("逐项得分",a/"verifier/reward-details.json"),link("操作日志",a/"artifacts/session.json")])
        lines.append(f"| {case['task_id']} | {inputs} | {expert} | {answer} | {evidence} |")
    lines += ["", "## 分数含义", "",
        "逐票登记分按 30 张发票的可见字段给分。金额与业务核对覆盖控制表，T02、T03 另外核验有序付款指令或分组调拨表。"
        "例外解释要求把三张指定发票的决策、关键事实与原始凭证联系起来。",
        "", "报告可用性检查标题、章节、导航、表头、表注和业务说明。自由文本采用预先定义的表述和证据匹配规则，分数反映该规则的覆盖范围。"
        "过程分取自服务记录的有效文件查阅及同稿复核，交付分取自与报告字节绑定的归档回执及其后续回读。", "",
        "同一冻结版本的 25 次参考解运行均得到 100 分，5 次空提交均得到 0 分。每场归档均用原评分器重放。模型分只汇总五场正式运行。", "",
        link("完整运行索引及未舍入均分",OUT/"results.json")]
    (OUT/"results.md").write_text("\n".join(lines)+"\n")


if __name__ == "__main__":
    publish()
