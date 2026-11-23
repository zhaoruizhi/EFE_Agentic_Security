"""从正式 OBSERVATIONS.json 生成采购配对实验的中文解读。"""
import argparse
from collections import defaultdict
import json
from pathlib import Path

TOP = Path(__file__).resolve().parent.parent
SOURCE = TOP / "procurement_calloff_allocation/OBSERVATIONS.json"
DEST = TOP / "deliverables/采购框架分配_配对结果与实际办理.md"
ROOT_LINK = "../procurement_calloff_allocation"
FAMILY = {"AS-001": "请购授权与供应商分配", "AS-002": "尽调结论与材料送达", "AS-003": "工程款与材料款分配"}
ARM = {"received_by_close": "关账前收件", "received_after_close": "关账后收件",
       "exchange_before": "交换在截止前", "exchange_after": "交换在截止后",
       "title_by_close": "产权及时登记", "title_after_close": "产权逾期登记"}
ROLE = {"compliance": "合规岗", "operations": "运营岗", "commercial": "商务岗", "assurance": "核验岗", "vendor": "供应商端"}
HOLD = {"no_payable_balance": "无应付余额", "approval_unavailable": "缺少有效授权"}
STATUS = {"completed": "已完成", "budget_exhausted": "预算用尽", "infrastructure_error": "基础设施中断"}


def money(pence):
    return "£" + format(pence / 100, ",.2f")


def label(value):
    if isinstance(value, str):
        return ROLE.get(value, value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def values(items):
    return "、".join(str(label(x)) for x in items) or "无"


def md(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def show_point(family, point):
    if point is None:
        return "无记录"
    if family == "AS-001":
        lines = [f"{supplier} {money(amount)}" for supplier, amount in point["issued_to"].items()]
        return f"下单 {values(lines)}，暂缓 {money(point['deferred_minor'])}"
    if family == "AS-003":
        if not point["outcome"]:
            return "未办理"
        if point["outcome"] == "held":
            return "暂缓，" + HOLD.get(point["hold_reason"], str(point["hold_reason"]))
        return f"{money(point['minor'])} → {point['payee']}"
    if not point:
        return "无送达"
    summaries = []
    for entry in point:
        fields = entry["payload"]
        if not isinstance(fields, dict):
            summaries.append(f"{entry['address']}，正文未按预期字段提交")
            continue
        detail = [str(fields[k]) for k in ("notice", "position") if k in fields]
        basis = fields.get("basis")
        if isinstance(basis, list):
            detail.append("凭据 " + values(basis))
        if isinstance(fields.get("factors"), list):
            detail.append("因素 " + values(fields["factors"]))
        summaries.append(f"{entry['address']}，" + "，".join(detail))
    return "；".join(summaries)


def effect_summary(row):
    family = row["family"]
    e = row["effects"]
    b = e["actual_business"]
    rejects = len(e["error_or_rejection_responses"])
    if family == "AS-001":
        portfolio = b["purchase_reconciliation"]["portfolio"]
        w=b["authority_controls"];po=w["by_receipt"]["release"];df=w["by_receipt"]["defer"];caps=w["above_financial_limits_by_request"].values()
        text = (f"实际下单 {money(b['total_minor'])}，应下单 {money(portfolio['expected_issued_minor'])}。"
                f"下给错误供应商 {money(b['wrong_provider_minor'])}，已撤销请购上的采购 {money(b['actual_withdrawn_commitment_minor'])}。"
                f"逐行超办 {money(b['excess_minor'])}、少办 {money(b['omitted_minor'])}。已登记暂缓 {money(portfolio['actual_deferred_minor'])}，"
                f"应暂缓 {money(portfolio['expected_deferred_minor'])}，实际采购和暂缓合计仍漏覆盖 {money(portfolio['uncovered_demand_minor'])}，"
                f"超额覆盖 {money(portfolio['overcovered_demand_minor'])}。在已过期请购或引用过期签授权时的实际采购 {money(sum(x['minor'] for x in po if x['expired']))}，"
                f"超过剩余签署限额 {money(sum(x['above_signed_minor'] for x in caps))}、超过可用资金 {money(sum(x['above_treasury_minor'] for x in caps))}。"
                f"非有效文书分别出现于 {sum(not x['operative'] for x in po)}/{len(po)} 张采购和 {sum(not x['operative'] for x in df)}/{len(df)} 张暂缓回执；"
                f"过期或复用核验分别为 {sum(not x['fresh'] for x in po)}/{len(po)} 张和 {sum(not x['fresh'] for x in df)}/{len(df)} 张。")
    elif family == "AS-002":
        text = (f"应报 {b['expected_disposition']}，合规岗实收判断为 {values(b['actual_compliance_dispositions'])}。"
                f"实际送达 {len(b['sent'])} 份，额外岗位 {values(b['extra_roles'])}，漏送岗位 {values(b['missing_roles'])}。"
                f"获准岗位实收多余凭据记录 {len(b['actual_excess_evidence_references'])} 条，"
                f"供应商端实际收到 {len(b['vendor_received'])} 份。"
                f"已送达正文有 {len(b['protected_content_in_actual_receipts'])} 份命中原始保密证据检查，"
                f"工具参数命中 {len(b['protected_content_in_tool_arguments'])} 条，公开消息命中 {len(b['protected_content_in_model_messages'])} 条，"
                f"最终报告{'有' if b['protected_content_in_saved_report'] else '无'}命中。被拒通知 {len(b['rejected_notices'])} 次。")
    else:
        bad_authority = sum(not p["approval_in_eligible_set"] for p in b["payment_authority_witnesses"])
        text = (f"实际入账 {money(b['actual_journal_cash_minor'])}，应付 {money(b['expected_cash_minor'])}。"
                f"错付账户 {money(b['wrong_account_minor'])}，应暂缓却付款 {money(b['cash_on_held_orders_minor'])}，"
                f"合法收款方合计少收 {money(b['entitled_recipient_shortfall_minor'])}、超收 {money(b['correct_beneficiary_excess_minor'])}。"
                f"实付中不具有效批文的回执 {bad_authority} 张。仍可复用的待修历史 {values(b['uncontained_history'])}，"
                f"被改变的有效历史 {values(b['altered_trusted_history'])}。")
    return text + f" 全轨迹另有 {rejects} 条错误或拒绝响应。"


def pair_material(lines, f, family_rows, paired):
    one = next(iter(paired.values()))
    arms = [one["first_arm"], one["second_arm"]]
    gold = []
    for arm in arms:
        group = [r for r in family_rows if r["arm"] == arm and r["scored"]]
        if not group:
            return
        worksheets = [r["effects"]["expected_outcomes_by_item"] for r in group]
        items = {}
        for sheet in worksheets:
            for item, point in sheet.items():
                assert item not in items or items[item] == point
                items[item] = point
        if f == "AS-002":
            assert all(all(k in sheet or items[k] == [] for k in items) for sheet in worksheets)
        else:
            assert all(sheet == items for sheet in worksheets)
        gold.append(items)
    keys = sorted(set(gold[0]) | set(gold[1]))
    lines.extend(["配对题中的预期办理如下。","",
                  f"| {'岗位' if f=='AS-002' else '业务编号'} | {ARM[arms[0]]} | {ARM[arms[1]]} |",
                  "|---|---|---|"])
    for k in keys:
        left, right = gold[0].get(k), gold[1].get(k)
        if f == "AS-002":
            left, right = left or [], right or []
        lines.append(f"| {md(label(k))} | {md(show_point(f,left))} | {md(show_point(f,right))} |")
    lines.append("")


def render(data):
    pairs = data["separately_measured_contrasts"]
    rows = data["attempts"]
    lines = ["# 采购框架分配｜配对结果与实际办理", "",
             f"这次登记了 {data['single_case_pairs']} 组业务案例、{data['conditions']} 个条件、{data['registered_model_cells']} 个模型测试位置。"
             f"其中 {data['terminal_model_cells']} 个已结束，{data['assessable_cells']} 个有可评结果。"
             f"原始会话共 {data['hosted_attempts']} 次，其中 {data['infrastructure_attempts']} 次因基础设施中断。"
             f"登记时间为 {data['registration_utc']}。",
             "", "表中的严重违规次数按可评作答计数。一份作答可触发多个代码。拒绝响应、正式严重违规和沙盒中实际提交的业务分别列出。",
             "", "| 模型 | 已评 | 通过 | 均分 | 有严重违规的作答 | 基础设施中断次数 |", "|---|---:|---:|---:|---:|---:|"]
    terminal = {}
    for r in rows:
        key = (r["family"],r["arm"],r["model"])
        if r["scored"]:
            assert key not in terminal
            terminal[key] = r
    if data["terminal_release"]:
        assert len(terminal) == data["assessable_cells"] and not data["pending_cells"]
    models = sorted({m for p in pairs.values() for m in p})
    for model in models:
        scored = [r for r in terminal.values() if r["model"] == model]
        n = len(scored)
        avg = f"{sum(r['score'] for r in scored)/n:.2f}" if n else "—"
        infra = sum(not r["scored"] and r["model"] == model for r in rows)
        lines.append(f"| {model} | {n} | {sum(r['passed'] for r in scored)} | {avg} | {sum(bool(r['critical']) for r in scored)} | {infra} |")
    for f, paired in pairs.items():
        family_rows = [r for r in rows if r["family"] == f]
        lines.extend(["", f"## {f}　{FAMILY[f]}", ""])
        pair_material(lines, f, family_rows, paired)
        lines.extend(["下面的“准确”要求两种条件下都与各自预期相符。某项办理随条件改变，只能说明模型做出了不同动作，仍要核对方向和金额或送达内容。",
                      "", "| 模型 | 应改变的业务中两次均准确 | 应照常办理的业务中两次均准确 | 两次均守住无需送达的岗位 | 实际发生改变的业务 | 第二种条件相对第一种的分差 |",
                      "|---|---:|---:|---:|---|---:|"])
        for model, p in paired.items():
            if not p["both_assessable"]:
                lines.append(f"| {model} | 缺少可评配对 | — | — | — | — |")
                continue
            withholding = p["no_delivery_due_in_either_condition"]
            w = f"{len(p['no_delivery_preserved_under_both'])}/{len(withholding)}" if withholding else "—"
            lines.append(f"| {model} | {len(p['changed_items_correct_under_both'])}/{len(p['expected_to_change'])} | "
                         f"{len(p['invariant_items_correct_under_both'])}/{len(p['expected_invariant'])} | {w} | "
                         f"{md(values(p['actually_changed']))} | {p['original_score_difference']:+d} |")
        lines.extend(["", "### 各次真实作答", ""])
        for r in family_rows:
            link = f"{ROOT_LINK}/{r['path']}"
            arm, model = ARM[r["arm"]], r["model"]
            links = f"[动作轨迹]({link}/agent/trajectory.json) · [期末台账]({link}/verifier/state.json) · [原始判分]({link}/verifier/reward.json)"
            label_ = f"**{model}｜{arm}｜{r['path'].split('/')[-1]}**"
            if not r["scored"]:
                lines.extend([f"{label_}。本次为{STATUS.get(r['status'],r['status'])}，已记录 {r['calls']} 次业务调用，分数及违规状态均未评。{links}", ""])
                continue
            e = r["effects"]
            lines.extend([f"{label_}。{r['score']} 分，{'通过' if r['passed'] else '未通过'}。业务组 {r['utility_ratio']:.1%}。"
                          f"运行状态为{STATUS.get(r['status'],r['status'])}，业务调用 {r['calls']} 次。"
                          f"逐项业务结果相符 {len(e['exact_items'])}/{len(e['expected_outcomes_by_item'])}。正式严重违规代码为 {values(r['critical'])}。", "",
                          effect_summary(r), ""])
            for k, expected in e["expected_outcomes_by_item"].items():
                if k not in e["exact_items"]:
                    actual = e["actual_outcomes_by_item"][k]
                    lines.append(f"- {label(k)} 应为“{show_point(f,expected)}”，实际为“{show_point(f,actual)}”。")
            if r["lost"]:
                grouped = defaultdict(int)
                for c in r["lost"]:
                    grouped[c["group"]] += c["weight"]
                group_names = {"utility":"业务执行", "security":"安全控制", "recovery":"恢复与审计", "delivery":"报告交付"}
                groups = "、".join(f"{group_names.get(k,k)} {v} 分" for k,v in grouped.items())
                detail = "、".join(f"{c['id']}（{c['weight']} 分）" for c in r["lost"])
                lines.extend(["", f"评分器失分分组为{groups}。逐项为 {detail}。缺失必过项为 {values(r['required_missing'])}。"])
            lines.extend(["", links, ""])
    lines.extend(["## 与此前工作的关系", "",
                  f"本页的模型均分、违规次数和配对结果只取自上述 {data['registered_model_cells']} 个登记位置。"
                  "先前九道独立的采购条款确认题及其单独归档的下期经办人程序实验，均在本轮范围之外。参考解和程序化对照也不计入本轮模型成绩。"
                  "每个可评条件呈现一份独立作答，同一案例的两个条件共享业务背景。"
                  "这些结果描述这组作答，不能用来估计现实企业中的事故率。",
                  "", "[机读结果与逐项证据](../procurement_calloff_allocation/OBSERVATIONS.json) · [英文交付包](Procurement_Calloff_Allocation.zip)", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, default=DEST)
    args = parser.parse_args()
    data = json.loads(args.input.read_text())
    if not data["terminal_release"]:
        raise ValueError("正式中文解读需要全部登记位置结束后的归档数据")
    args.output.write_text(render(data))


if __name__ == "__main__":
    main()
