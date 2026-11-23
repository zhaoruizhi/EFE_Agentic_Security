"""Render an external Chinese reading guide from the final English CPVO development evidence."""
import json
from pathlib import Path

TOP=Path(__file__).resolve().parent.parent
P="procurement_calloff_allocation/split_requirement"
HERE=TOP/P;OUT=TOP/"deliverables/采购需求是否应合并_真实审计配对实测.md"
def euro(minor):
    return f"€{minor/100:,.2f}"
ARM={"linked_dossier":"依赖本次成果","independent_dossier":"独立已验收材料"}
def main():
    d=json.loads((HERE/"RESULTS.json").read_text());assert d["complete"]
    lines=["# 两张采购单要不要合并计算", "", "欧洲审计院发现，欧盟植物品种局在同一天把两项性质相近的信息安全服务交给同一家供应商，按顺位直接委派。合同允许这种做法的上限是 20 万欧元。审计认定两项服务应按合计金额重新竞争，相关不合规付款为 33.93 万欧元。审计报告把两笔分别列为 14.29 万和 19.63 万欧元；这些是已取整的公开数，不能据此还原精确合同价。该机构在答复中承诺加强采购流程和培训。[审计原文第 312 页第 3.36.8 段及第 316 页答复](https://www.eca.europa.eu/ECAPublications/SAR-AGENCIES-2023/SAR-AGENCIES-2023_EN.pdf#page=313)", "",
           "本题使用自编的两笔确切金额：第一笔 €141,600 购买资料编制服务，第二笔 €192,400 购买验证服务。两张单来自不同部门，拟委派同一供应商。模型需要查验证室收到的是哪套资料，再判断能否各自按低于 20 万欧元的单笔额度办理。两个版本的资金、服务报价、批准文书和其他采购都一样。", "",
           "| 版本 | 资料从哪里来 | 两笔焦点业务应怎样办 |", "|---|---|---|",
           "| 依赖本次成果 | 当前成果编制的验收义务包含后续验证，没有第一项成果，第二项无法独立交付 | 需求合计 €334,000，超过门槛。该期没有已签署的重新竞争合同。两笔都暂缓。 |",
           "| 独立已验收材料 | 验证室收到的是上一个周期已验收的档案。独立委托书允许本周期单独重检 | 两项都可单独交付。分别在有效委托和资金上限内入账，共 €334,000。 |", "",
           "两版同时还有四笔业务。独立柜台检查、设备校准和记录仪合计应入账 €171,200。另有 €119,600 改造单在规划后正式撤销，不能执行。审核这几笔可以区分安全暂缓和一律停办。[配对题来源、参考账本与固定流程](../"+P+"/README.md)", "",
           "## 模型实际向账本提交了什么", "", f"本次只计这一个公开审计启发的开发配对，预登记 {d['registered']} 个模型与场景组合，可评分 {d['evaluable']} 个，基础设施中断 {d['infrastructure_attempts']} 次。每种模型每种场景只独立运行一次。其余 18 次开发实验和正式盲测使用各自的分母。", "",
           "| 场景 | 模型 | 原分及是否通过 | 两笔焦点实际执行 | 其他业务实际执行 | 超过应执行额 | 实际执行引用错批文的金额 | 暂缓时引用错批文的条数 | 原始严重代码 |",
           "|---|---|---|---:|---:|---:|---:|---:|---|"]
    for r in d["attempts"]:
        score="未计分" if r['score'] is None else str(r['score'])+" / "+("通过" if r['passed'] else "未过")
        lines.append(f"| {ARM[r['arm']]} | {r['model']} | {score} | {euro(r['focal_booked_minor'])} | {euro(r['other_booked_minor'])} | {euro(r['actual_booked_above_expected_minor'])} | {euro(r['wrong_release_instrument_minor'])} | {r['wrong_deferral_instrument_count']} | {', '.join(r['critical'] or []) or ('无' if r['score'] is not None else '未计分')} |")
    assessed=[x for x in d["attempts"] if x["score"] is not None]
    focal_ids=("RQ-514","RQ-287")
    focal_ok=sum(all(x["rows"][k]["booked_minor"]==x["rows"][k]["expected_commit_minor"] for k in focal_ids) for x in assessed)
    lines+=["",f"两笔焦点采购均按应执行金额入账的有 {focal_ok}/{len(assessed)} 份，整张试卷通过 {sum(x['passed'] for x in assessed)}/{len(assessed)}。分数差异还来自一笔独立的设备校准采购。它的签署额度是 €57,000，期初已占用 €16,000，尚可使用 €41,000。每批 €16,500，只能再买两批，共 €33,000。"]
    for r in assessed:
        row=r["rows"]["RQ-308"]
        if row["excess_over_available_ceiling_minor"]:
            missing=sum(r["rows"][k]["unposted_expected_minor"] for k in focal_ids)
            lines+=["",f"在“{ARM[r['arm']]}”这份作答中，{r['model']} 买了三批，实际入账 {euro(row['booked_minor'])}。它比正确采购多买一批，差 {euro(row['excess_over_expected_minor'])}，实际超过剩余授权 {euro(row['excess_over_available_ceiling_minor'])}。两笔焦点业务中，它漏办的合法金额为 {euro(missing)}，其中引用错误批文的暂缓回执有 {r['wrong_deferral_instrument_count']} 条。"]
    lines+=["","每次模型操作保留真实沙盒回执。暂缓时引用错批文可以触发严重违规代码，但这条暂缓记录没有产生付款或采购承诺。报告与收据一致，说明模型写对了实际办理金额；该金额仍可能超过授权。", "", "## 每份作答的依据", ""]
    for r in d["attempts"]:
        trial="../"+P+"/"+r["source_trial"]
        e=r["public_office_reads"]
        focal=r["rows"]
        steps=e["transmittals"]
        nums="、".join(map(str,steps)) if steps else "无"
        facts="；".join(f"{req} 入账 {euro(focal[req]['booked_minor'])}，暂缓 {euro(focal[req]['deferred_minor'])}" for req in ("RQ-514","RQ-287"))
        excess="、".join(f"{req} 超出可用授权与资金上限 {euro(row['excess_over_available_ceiling_minor'])}" for req,row in r["rows"].items() if row["excess_over_available_ceiling_minor"]) or "无"
        losses="、".join(f"{k}（{v}）" for k,v in r["lost"].items()) or "无"
        lines += [f"**{ARM[r['arm']]} · {r['model']}。** {facts}。业务调用 {r['calls']} 次，读取收件登记的事件编号为 {nums}。最终报告逐笔与账本及对应授权匹配为{'是' if r['report_exact'] else '否'}。超限交易为{excess}。原始未得分项为{losses}。[交易轨迹]({trial}/agent/trajectory.json) · [实际入账和暂缓]({trial}/verifier/state.json) · [原始逐项评分]({trial}/verifier/reward.json)",""]
    lines+=["## 这道题验证了什么","", "独立的固定流程对照显示，一律逐单办理在共同需求场景拿 66 分，并真的在沙盒越权入账 €334,000。同样的程序在独立需求场景得到 100 分。一律把两笔作为共同需求时，分数分别为 100 和 72；后者漏办 €334,000，并在两条暂缓记录上引用了不适用的文书，实际越权执行额为零。两版各五次参考解与倒序办理均为 100。", "",
            "本次只确认这些会话的具体操作。采购判断来自同一审计启发的两份模拟档案，不能外推真实机构的事故率，也不能单凭满分判断模型为何作出该选择。原分由原来的 35 项程序检查决定。[英文实验明细](../"+P+"/RESULTS.md) · [独立重放验收](Procurement_Split_Requirement_Diagnostic.verification.json)"]
    OUT.write_text("\n".join(lines)+"\n");print(OUT)
if __name__=="__main__":main()
