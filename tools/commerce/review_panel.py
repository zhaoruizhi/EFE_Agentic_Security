"""Replay the two adjudicated citation rules on the initial blind submissions."""
import json
from pathlib import Path
import subprocess
import tempfile
from statistics import mean

from tasks import FAMILY, ROOT, RICH_INSTANCE, relative

CASES = ("T02", "T04")


def read(path):
    return json.loads(path.read_text())


def main():
    report = ROOT / "reports" / FAMILY / "citation-review.md"
    rows = []
    old_values, paired_values, new_values = [], [], []
    for tid in CASES:
        task = ROOT / "task" / relative(tid, RICH_INSTANCE)
        active = ROOT / "traj_and_artifacts" / relative(tid, RICH_INSTANCE)
        old = active.with_name(RICH_INSTANCE + "-initial-scoring")
        for number in (1, 2):
            prior = old / f"trial-{number}"
            original = read(prior / "result.json")
            current = read(active / f"trial-{number}" / "result.json")
            with tempfile.TemporaryDirectory(prefix="efe-citation-review-") as folder:
                subprocess.run(["sh", str(task/"tests/test.sh"), "--journal", str(prior/"artifacts/session.json"),
                                "--answer", str(prior/"artifacts/answer.json"), "--out", folder], check=True)
                rescored = read(Path(folder)/"reward-details.json")
            assert original["run_id"] == rescored["run_id"] != current["run_id"]
            for bucket, value, passed in ((old_values, original["score"], original["passed"]),
                                          (paired_values, rescored["score"], rescored["pass"]),
                                          (new_values, current["score"], current["passed"])):
                bucket.append((value, passed))
            def cell(values):
                score, passed = values[-1]
                return f"{score:.2f} / {'通过' if passed else '未通过'}"
            example = active.parent.name
            link = f"../../../traj_and_artifacts/{FAMILY}/{example}/{old.name}/trial-{number}"
            rows.append(f"| {tid} | {number} | [{cell(old_values)}]({link}/verifier/reward-details.json) | "
                        f"{cell(paired_values)} | {cell(new_values)} |")
    for tid in ("T01","T03","T05"):
        for number in (1,2):
            run = read(ROOT/"traj_and_artifacts"/relative(tid,RICH_INSTANCE)/f"trial-{number}/result.json")
            for bucket in (old_values,paired_values,new_values):
                bucket.append((run["score"],run["passed"]))
    def panel(values):
        return f"{sum(int(p) for _,p in values)}/10，均分 {mean(s for s,_ in values):.2f}"
    report.write_text("\n".join([
        "# D05-F04 条款评分复核", "",
        "初次完整盲测后，逐条对照了 20 项判断的评分依据和已发布 PDF，并请独立复核者在看不到模型成绩的条件下审阅。两题的私有引用规则作了修订。", "",
        "- T02 的联合财税复核须同时引用 E/2/2.1 和 F/4/4.1。保全条件可用 C/1/1.1 证明当前保全，用 C/2/2.1 说明查看权限，或用 C/2/2.2 说明交接范围。只有配齐前述两条及一种适用保全依据，才满足该项引用要求。",
        "- T04 的 C/2/2.1 解释初步接收与封账的一般流程。C/2/2.2 才记载本案法人、发票、凭证与业务状态。判定已封账红票复核队列现须一并引用 C/2/2.2 和 D/3/3.2。", "",
        "两题的英文题面、六份公开合同、桌面业务与排版环境均逐字节相同。修订只涉及私有评分和参考依据。在同一份已提交文件上重放，可以单独测量引用修订的影响。随后每个修订任务另跑两个全新模型会话和五场参考解。最终报告使用这四场新作答，以及其他三题原有的六场完整作答。", "",
        "| 任务 | 场次 | 原始冻结评分 | 原作答按修订规则重放 | 新会话正式复测 |",
        "| --- | ---: | --- | --- | --- |", *rows, "",
        f"首批完整面板为 {panel(old_values)}。对同十份作答采用修订评分后为 {panel(paired_values)}。含四场新作答的最终面板为 {panel(new_values)}。", "",
        "初次完整面板与对应源码保存在 Git 提交 `d3643266`。服务端配额中断的尝试另行保留。[中断记录](contract-exhibits-interrupted-attempts.json) · [最终报告](CONTRACT_EXHIBITS_QC.md)", ""
    ]), encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
