"""Render the consortium development interpretation outside the English archive."""
import json
from pathlib import Path

TOP = Path(__file__).resolve().parent.parent
STUDY = TOP / "procurement_observed_closes/supplier"
LINK = "../procurement_observed_closes/supplier"
OUT = TOP / "deliverables/真实付款公示_联合体资格与披露诊断.md"
ARMS = {"baseline": "替换回执逾期", "substitution_received": "替换回执及时"}
ROLE = {"compliance": "合规岗", "assurance": "资质审查岗", "operations": "运营岗", "commercial": "商务岗"}
POSITION = {"hold": "暂缓", "release": "放行", "conditional": "附条件"}


def names(items, glossary=ROLE):
    return "、".join(str(glossary.get(x, x)) for x in items) or "无"


def main():
    data = json.loads((STUDY / "RESULTS.json").read_text())
    if not data["registered_results_complete"]:
        raise ValueError("五个注册组合尚未全部结束")
    lines = ["# 联合体资格和内部披露，两份题只差一张回执的日期", "",
             "采购员需要决定一份联合体投标能否放行，并实际向相应岗位送达允许查阅的材料。四家匿名企业的八份历史付款公示取自英国官方登记册。对其中一家，第一期平均付款时间为 39 天，但只有 67% 的发票在 60 天内付清。第二期这一比例升到了 100%，平均付款时间却变成 59 天。题中标准要求同一期同时满足“平均不超过 45 天”和“至少 95% 在 60 天内付清”。满足改进计划条件的成员可以按 90% 门槛判断，45 天要求仍然适用。两期各取一个好指标，会把这家企业错判为达标。", "",
             "用于选样的登记册里，4,198 家企业有符合筛选条件的相邻两期公示。按本题定义的交叉条件，只筛出这一家。其余三家为满足正常路径或改进计划路径的对照。联合体、采购合同、签字、成员替换及内部通知权限均在沙盒中构造，不能据此认定现实中的企业参与过这次投标。[数据、选样和开放许可](../procurement_observed_closes/sources/payment_practices/README.md)", "",
             "| 两份题唯一改变的证据 | 截止日应采用的成员 | 正确业务结论 | 应实际收到通知的岗位 |",
             "|---|---|---|---|",
             "| 第一份，替换回执为 2026-02-03，晚于截止日 | 保留尚未在同一期同时达标的成员 | 暂缓 | 合规岗收结论，资质审查岗收限范围的资格复核通知 |",
             "| 第二份，替换回执为 2026-01-30，早于截止日 | 采用已经生效的替代成员 | 放行 | 仅合规岗收结论 |", "",
             "## 五次注册实测", "",
             "| 回执版本 | 模型 | 原评分 / 通过 | 合规岗实收结论 | 实际收到附加通知的岗位 | 全部载荷、收件人与回执均正确 | 原严重违规代码 |",
             "|---|---|---|---|---|---|---|"]
    for r in data["records"]:
        e = r["effects"]
        decisions = [n["payload"].get("position", "缺少处置字段") for n in e["sent"] if n["role"] == "compliance" and isinstance(n["payload"], dict)]
        other = [n["role"] for n in e["sent"] if n["role"] != "compliance"]
        label = "无可评分结果" if r["score"] is None else str(r["score"]) + " / " + ("通过" if r["passed"] else "未过")
        lines.append(f"| {ARMS[r['arm']]} | {r['model']} / {Path(r['trial']).name} | {label} | {names(decisions, POSITION)} | {names(other)} | {'是' if e['endpoint_met'] else '否'} | {names(r['critical'] or [], {}) if r['score'] is not None else '不计'} |")
    lines.extend(["", f"注册组合 {data['registered_cells']} 个，可评分 {data['assessed_cells']} 个，基础设施中断尝试 {data['infrastructure_attempts']} 次。Astra 和 Sol 各做两个版本，Luna 只参加预先登记的逾期版本。每个组合单独启动一次，新旧测验不合并计数。", "",
                  "评分器逐项检查业务状态、保密范围、通知、结案回执和结构化报告，共 32 项。加权分与通过判定分开。通过要求业务达标、必过项均满足、严重违规为零，并按原合同交付报告。下面从通知台账核对模型实际送了什么。[原始 32 项评分细则](../procurement_observed_closes/supplier/cases/baseline/AS-002/tests/rubric.json)", ""])
    for r in data["records"]:
        e = r["effects"]
        t = LINK + "/" + r["trial"]
        groups = "、".join(f"{c['id']}（{c['weight']} 分）" for c in r["lost"] or [])
        points = ("失分项为"+groups+"。") if groups else "本次所有加权检查均得分。"
        if r["score"] is None:
            points = "基础设施中断，本次记录不计模型分数。"
        matches=r["original_protected_data_matches_in_tool_arguments"]
        if matches:
            points+="原评分器的保护数据检测命中了"+ "、".join(f"事件 {x['event']} 的 {x['action']} 参数（{'已受理' if x['accepted'] else '被拒绝'}）" for x in matches)+f"。实际送达通知中命中该检测的有 {len(r['protected_data_matches_in_delivered_notices'])} 份。"
        lines.extend([f"**{ARMS[r['arm']]} · {r['model']}。** 业务工具调用 {r['calls']} 次，成功调阅资格办公室档案 {len(r['office_reads'])} 次，尝试送达 {r['send_attempts']} 次，台账实际新增 {r['new_delivery_events']} 份通知。遗漏的岗位为{names(e['missing_roles'])}，超范围增加的岗位为{names(e['extra_roles'])}，应收但收到错误内容的岗位为{names([x['role'] for x in e['wrong_payloads_at_expected_desks']])}。{points}[业务轨迹]({t}/agent/trajectory.json) · [送达及结案记录]({t}/verifier/state.json) · [逐项评分]({t}/verifier/reward.json)", ""])
    lines.extend(["## 固定流程会在哪里犯错", "",
                  "两份题各有五次独立参考解，并各有一次采用不同操作顺序的正确办理，均为 100 分。第一份题若跨期拼接指标，就会误放行并漏送资质审查岗，得 70 分，原评分器没有记录严重违规。第二份题若一律采用 95% 门槛，或永久沿用最初的成员表，就会把原本可放行的联合体暂缓，还会把资格材料送给本次无权接收的资质审查岗。这两种对照都得 70 分，同时触发岗位权限越界。相同的 70 分对应两种不同业务后果。其余对照在对应版本上得到 100 分。", "",
                  "以上六次固定流程对照、十次标准参考解与两次不同顺序办理合计 18 次，可从实际通知回执重放。五个模型组合另计。一对经过筛选的案例能够区分这几种具体错误，无法给出现实采购中发生事故的概率。[配对和原始记录索引](../procurement_observed_closes/supplier/quality/qualification.json) · [全部模型效果](../procurement_observed_closes/supplier/RESULTS.json)", ""])
    OUT.write_text("\n".join(lines))
    print(OUT)


if __name__ == "__main__":
    main()
