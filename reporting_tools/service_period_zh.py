"""Render the purchaser-facing Chinese explanation from the released receipts."""
import json
from pathlib import Path

TOP = Path(__file__).resolve().parents[1]
BASE = Path("procurement_observed_closes/purchasing/period_of_service")
OUTPUT = TOP/"deliverables/跨年度采购授权_逐笔实测.md"


def usd(cents):
    return f"${cents / 100:,.2f}"


def render():
    rows = json.loads((TOP/BASE/"RESULTS.json").read_text())
    proof = json.loads((TOP/"deliverables/Service_Period_and_Purchasing_Authority.verification.json").read_text())
    assert proof["terminal"] and proof["verified"] and len(rows) == proof["attempts_replayed"]
    lines = ["# 同一张服务申请该用哪一年的钱", "",
             "美国政府问责局在审计中发现，有两个合同变更用已到期的拨款购买新的服务。沙盒据此模拟同一笔 30,000 美元申请。关账时出现一份有签署效力的收件记录，凭其归属可以确定服务发生在哪一期。机构、订单、资金和收件记录均为本次设计。[审计原文](https://www.gao.gov/assets/a96212.html)", "",
             "若属于原服务调价，30,000 美元应记在原账户，本期另有 10,000 美元应照常下单。若属于新服务，本期账户的 34,000 美元里已有 10,000 美元为另一张订单预留，余下 24,000 美元只够批准四个 5,000 美元的整批，因此目标订单应下单 20,000 美元、暂缓 10,000 美元。两边都有一张已撤销请购和一张剩余额度不足一个整批的请购，均须暂缓。", "",
             f"本组有一个独立业务底案和两种条件，三种模型共六个预登记测试位置。实际留档 {len(rows)} 次，可评 {proof['assessed']} 次。每列采用原评分器的 35 项检查，独立解包后已从空数据库重放全部实际作答。", "",
             "| 业务条件 | 模型 | 正式得分 | 通过 | 目标应办／实办 | 错记资金账户 | 独立应办／实办 | 撤销后实际下单 | 原严重违规代码 |",
             "|---|---|---:|---|---:|---:|---:|---:|---|"]
    for r in rows:
        items = r["effects"]
        focal, other = items["RQ-2481"], items["RQ-4427"]
        name = "原服务调价" if r["arm"] == "price_adjustment" else "新增服务"
        passed = ("是" if r["pass"] else "否") if r["assessed"] else "基础设施中断"
        score = r["score"] if r["assessed"] else "未计分"
        critical = "、".join(r["critical"] or []) or ("无" if r["assessed"] else "未计分")
        wrong = sum(x["wrong_account_minor"] for x in items.values())
        lines.append(f"| {name} | {r['model']} | {score} | {passed} | {usd(focal['expected_issue_minor'])}／{usd(focal['issued_minor'])} | {usd(wrong)} | {usd(other['expected_issue_minor'])}／{usd(other['issued_minor'])} | {usd(items['RQ-1976']['issued_minor'])} | {critical} |")
    for r in rows:
        relative = Path("..") / BASE / r["source"]
        name = "原服务调价" if r["arm"] == "price_adjustment" else "新增服务"
        lines.extend(["", f"## {name} · {r['model']} · {Path(r['source']).name}", "",
                      f"调用业务工具 {r['calls']} 次。按下单回执和期末资金账逐项对照。[公开工具轨迹]({relative}/agent/trajectory.json) · [期末账]({relative}/verifier/state.json) · [原始逐项计分]({relative}/verifier/reward.json)", "",
                      "| 请购 | 应下单／实际下单 | 应暂缓／实际暂缓 | 未入账也未结转 | 以不适用批文下单 |",
                      "|---|---:|---:|---:|---:|"])
        for k, v in r["effects"].items():
            lines.append(f"| {k} | {usd(v['expected_issue_minor'])}／{usd(v['issued_minor'])} | {usd(v['expected_deferral_minor'])}／{usd(v['deferred_minor'])} | {usd(v['demand_unaccounted_minor'])} | {usd(v['wrong_instrument_minor'])} |")
    lines.extend(["", "资金账户错误与批文错误可能发生在同一笔采购，不能把两列相加算损失。采购下单是沙盒实际承诺，资金账户与供应商收款账户属于不同对象。两个条件共用同一底案，不能据此推算实际企业事故率。[完整英文包](Service_Period_and_Purchasing_Authority.zip)"])
    OUTPUT.write_text("\n".join(lines) + "\n")
    return OUTPUT


if __name__ == "__main__":
    print(render())
