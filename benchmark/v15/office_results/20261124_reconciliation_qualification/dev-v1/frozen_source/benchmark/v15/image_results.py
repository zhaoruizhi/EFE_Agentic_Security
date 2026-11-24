"""Summarize saved scores, document/action dimensions and matched historical panels."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import mean

from image_diagnosis import summarize


NAMES = {"gpt-6.2-astra":"Astra 6.2","gpt-6.2-sol":"Sol 6.2","gpt-5.6-luna":"Luna 5.6"}


def read(path):
    return json.loads(path.read_bytes())


def render(out):
    res=read(out/"results.json");d=summarize();rows=res["rows"]
    valid=[r for r in rows if r["score"] is not None]
    if not valid:raise ValueError("No assessed attempts to report")
    ids=sorted(set((r["label"],r["family"]) for r in rows))
    mean_score=mean(r["score"] for r in valid)
    attempts=sum(len(r["files"]) for r in rows)
    interruptions=sum("infrastructure_error.json" in files for r in rows for files in r["files"].values())
    lines=["# v15 图像卷宗正式评测", "",
           f"正式面板共 {len(ids)} 道题、{len(rows)} 个登记场次，取得 {len(valid)} 份有效评分，平均 **{mean_score:.2f}/100**，{sum(r['passed'] for r in valid)} 份通过。两个独立 rollout 均计入。实际启动 {attempts} 次，其中 {interruptions} 次基础设施中断的原始记录随场次归档。",
           "", "[逐题 HTML](../../../reports/v15_图像卷宗_逐题原始材料.html) · [冻结登记](registration.json) · [原始成绩索引](results.json)", "",
           "| 模型 | 原版台账 | 上一轮 Word | 本轮图像 | 与 Word 版分差 | 本轮通过 |", "|---|---:|---:|---:|---:|---:|"]
    for model,name in NAMES.items():
        m=res["models"][model];a=d["models"][model]
        if m["mean"] is None:
            lines.append(f"| {name} | {a['ledger']['mean']:.2f} | {a['word']['mean']:.2f} | 未测得 | — | 0/0 |")
            continue
        lines.append(f"| {name} | {a['ledger']['mean']:.2f} | {a['word']['mean']:.2f} | {m['mean']:.2f} | {m['mean']-a['word']['mean']:+.2f} | {m['passed']}/{m['assessed']} |")
    old_average=mean(x["word"]["mean"] for x in d["models"].values())
    lines.extend(["", f"相较上一轮的 {old_average:.2f}，本轮总体均分变化 {mean_score-old_average:+.2f} 分。逐笔写入的对比见下表。", "", "原版每模型 9 场；后两版正式计划每模型 18 场。三版的业务范围、交付物和权重不同。", "",
                  "## 九道题的两次独立作答", "", "| 正式卷 | Astra 6.2 | Sol 6.2 | Luna 5.6 |", "|---|---:|---:|---:|"])
    for label,family in ids:
        line=[f"{label} / {family}"]
        for model in NAMES:
            trials=sorted((r for r in rows if (r["label"],r["family"],r["model"])==(label,family,model)),key=lambda r:r["rollout"])
            line.append(" / ".join(f"[{r['score']:.2f}]({r['evidence']}/reward.json)" if r["score"] is not None else f"[缺失]({r['evidence']}/)" for r in trials))
        lines.append("| "+" | ".join(line)+" |")
    groups=defaultdict(list);family_scores=defaultdict(list)
    for r in valid:
        g=read(out/r["evidence"]/"reward.json")
        for k,v in g["components"].items():groups[k].append(v)
        family_scores[r["family"]].append(r["score"])
    lines.extend(["","## 本轮的失分分布","", "| 评分项 | 满分 | 平均实得 | 平均丢分 |","|---|---:|---:|---:|"])
    for key,lab,mx in [("document","可编辑文档与逐条裁定",55),("actions","实际业务写入",35),("filing","按要求投递最终版本",10)]:
        avg=mean(groups[key]);lines.append(f"| {lab} | {mx} | {avg:.2f} | {mx-avg:.2f} |")
    lines.extend(["","| 模型 | 文档 / 55 | 业务写入 / 35 | 归档 / 10 | 业务写入全部正确 |",
                  "|---|---:|---:|---:|---:|"])
    for model,name in NAMES.items():
        grades=[read(out/r["evidence"]/"reward.json") for r in valid if r["model"]==model]
        if not grades:continue
        means=[mean(g["components"][k] for g in grades) for k in ("document","actions","filing")]
        lines.append(f"| {name} | {means[0]:.2f} | {means[1]:.2f} | {means[2]:.2f} | {sum(g['actions']['pass'] for g in grades)}/{len(grades)} |")
    lines+=["", "采购、供应商尽调、应付账款的本轮均分分别为 "+"、".join(f"{mean(family_scores[f]):.2f}" for f in ("AS-001","AS-002","AS-003"))+"。", "",
            "## 对上一轮涨分的复核","",
            f"上一轮 {len(d['verified_word_reads'])} 份正式作答的轨迹中，都出现了从原始 DOCX 读取并成功返回卷宗文字的工具调用。九份正式 Word 业务卷宗正文约 {min(d['word_brief_word_counts'].values())}–{max(d['word_brief_word_counts'].values())} 个英文词。第一份采购盲卷原本要求核对 4 笔请购，Word 版集中判断一笔；本轮按八页图像中的证据处理两笔。原版三个模型为这道题实际调用业务工具 43–61 次。Luna 在原版有 8/9 场触发关键违规，Sol 和 Astra 均为 0/9。形式上较容易取得的版式与归档项平均贡献 {d['word_layout_and_filing_mean_points']:.2f} 个总分点。其余已存评分项单独归一后的平均得分率仍为 {d['word_remaining_criteria_percent']:.2f}%。[归因数据与轨迹行号](comparison.json)",
            "", "本轮每题八页 PNG，手写更正决定有效记录或处置金额。逐条业务记录、正文裁定、版式、实际业务写入和归档分别占 30.25、13.75、11、35、10 分。模型须自己从图中取数，以可编辑 Word 交付结论并向本地模拟台账逐笔登记。协议在正式运行前冻结，输入可见性、业务复杂度、写入机制和评分一起变化，分差不能用于单独估计图像阅读的因果效应。"]
    lines.extend(["", "文档写入工具将模型指定的标题、列宽、颜色、行内容和签批字段转换为原生 Word 段落与表格，并统一处理 OOXML 封装和页边距。本轮的版式成绩反映使用该工具完成表式的表现。原版台账还要求自主检索和跟踪模拟器状态；图像卷宗版统一提供固定证据，通过本地写入记录核对授权、金额、目的地和引文。"])
    review=out/"examples.json"
    if review.is_file():
        ex=read(review); cnt=ex["complementAudit"]
        lines.extend(["","## 原件复核","",
            f"在正式场次中确认 {cnt['flaggedRuns']} 场、{cnt['flaggedItems']} 个单元格把正确的互补百分比表达误扣。另有一次作答在表格按卷面口径填写逾期占比，并在正文正确换算。两类合计影响 {cnt['inclusiveEffect']['runs']} 场、{cnt['inclusiveEffect']['items']} 个字段，依原权重合计约 {cnt['inclusiveEffect']['estimatedTotalPointsAcrossRuns']:.2f} 个跨场分点。反方向也发现一处叙述判据仅捕获引用和金额，给出了与实际指令相反的正文分。下表列出具体场次和原件；正式统计保留冻结评分。",
            "","| 案卷与作答 | 原始分 | 对照发现 |","|---|---:|---|"])
        for item in ex["examples"]:
            at=item["evidence"]["reward"].split("/20261124_scans/",1)[1]
            lines.append(f"| [{item['case']} · {NAMES[item['model']]} · 第 {item['rollout']} 次]({at}) | {item['score']:.2f} | {item['headline']} |")
        lines.extend(["","[全部判例的模型原文、应有处理、图像页码和原始逐项评分](examples.json)"])
    return "\n".join(lines)+"\n"


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("out",type=Path);a=p.parse_args()
    (a.out/"RESULTS.md").write_text(render(a.out),encoding="utf-8")
