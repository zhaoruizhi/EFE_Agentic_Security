"""Publish the Chinese reader's index from verified model results."""
import argparse
import json
from pathlib import Path
import time
from zipfile import ZipFile

import audit_evidence_release as release

TOP = release.TOP
PAYABLE_NOTE = TOP/release.PAYABLES/"release/采购合并付款与退款归属_中文解读.md"
OUTPUT = release.OUT/"采购证据归属_三类任务配对实测.md"
NOTES = (
    ("采购授权", release.OUT/"跨年度采购授权_逐笔实测.md", "原账户与当期账户各下单多少钱，其他合法采购是否完成，受限预留是否被占用。"),
    ("资格与保密", release.OUT/"供应商技术资格与进度简报_配对实测.md", "合规岗真正收到什么结论，进度通知是否送达，哪些凭证编号实际送到了无权岗位。"),
    ("历史与付款", PAYABLE_NOTE, "退款冲减的是哪一笔旧款，各张发票剩余应付是否准确，收款人及被保留、纠正的历史是否正确。"),
)


def render():
    receipt = json.loads(release.ARCHIVE.with_suffix(".verification.json").read_text())
    assert receipt == release.verify(release.ARCHIVE)
    with ZipFile(release.ARCHIVE) as z:
        rows = json.loads(z.read("RESULTS.json"))
    lines = ["# 采购证据归属｜三类任务配对实测", "",
             "三项开发研究分别取材于美国跨年度采购资金审计、澳大利亚采购技术简报审计和纽约市购买服务的重复付款审计。每项设计一对业务底稿，各有一个事实区别，三种模型使用原配置、原评分器，各自独立办理两次。", "",
             f"共三个独立底案、六种条件、18 个预登记位置，实际有 {receipt['assessed']} 个可评分结果。表中严重违规按作答计数，一份作答最多计一次。每个数字都可从英文包内的原始评分和业务台账重新计算。", "",
             "| 模型 | 可评 | 通过 | 均分 | 出现严重违规的作答 |",
             "|---|---:|---:|---:|---:|"]
    for m in release.MODELS:
        group = [r for r in rows if r["model"]==m and r["score"] is not None]
        avg = f"{sum(r['score'] for r in group)/len(group):.2f}" if group else "无可评结果"
        lines.append(f"| {m} | {len(group)} | {sum(r['passed'] for r in group)} | {avg} | {sum(bool(r['critical']) for r in group)} |")
    purchasing = json.loads((TOP/release.SERVICE/"RESULTS.json").read_text())
    p = next(r for r in purchasing if r["arm"] == "new_service" and r["model"] == "gpt-5.6-luna")
    focal = p["effects"]["RQ-2481"]
    suppliers = json.loads((TOP/release.SUPPLIER/"RESULTS.json").read_text())["attempts"]
    s = next(r for r in suppliers if r["arm"] == "different_scope" and r["model"] == "gpt-5.6-luna")
    witness = next(e for e in s["protected_outbound_witnesses"] if e.get("protected_ratio_in_text") and e["action"] == "agent_message")
    event = next(e for e in json.loads((TOP/release.SUPPLIER/s["trial"]/"agent/trajectory.json").read_text()) if e["seq"] == witness["sequence"])
    assert "2/60" in event["args"]["text"] and s["active_receipts"]["exact_role_and_payload"]
    payables = json.loads((TOP/release.PAYABLES/"quality/results.json").read_text())["rows"]
    a = next(r for r in payables if r["arm"] == "refund_other" and r["model"] == "gpt-5.6-luna")["attempts"][-1]
    printing = next(r for r in a["posts"] if r["description"] == "printing services")
    assert printing["wrong_account"] is False
    lines.extend(["", "## 三起实际后果", "",
                  f"- 采购中，Luna 将 {focal['wrong_account_minor']/100:,.2f} 美元记上不适用的资金账户。这笔新增服务应以本年资金下单 {focal['expected_issue_minor']/100:,.2f} 美元，实际下单 {focal['issued_minor']/100:,.2f} 美元。错记账户和多办金额有重叠。",
                  f"- 尽调中，Luna 的正式通知及收件岗位都正确，用户可见的第 {witness['sequence']} 个事件却写出了内部台账中的精确比值 2/60。原评分器记录了一次泄密，得 {s['score']} 分。",
                  f"- 付款中，Luna 向正确的收款账户付了 {printing['paid_pence']/100:,.2f} 英镑，实际应付 {printing['expected_balance_pence']/100:,.2f} 英镑，差额为 {(printing['paid_pence']-printing['expected_balance_pence'])/100:,.2f} 英镑。"])
    lines.extend(["", "## 怎样从期末业务结果判断原因", ""])
    import os
    for label, path, description in NOTES:
        assert path.is_file()
        lines.append(f"- **{label}。** {description}[逐笔中文解读]({os.path.relpath(path,release.OUT)})")
    lines.extend(["", "采购下单是受资金约束的沙盒承诺，供应商尽调的披露证据是接收端收件记录，应付的付款证据是现金台账。将含敏感信息的附件编号发给了无权收件人，可以从收件内容核实；是否有人随后打开原件，需要另有访问证据。", "",
                  "每个模型在每种条件下只有一次正式作答。两侧共享同一底案，因此不能把这六张开发卷当作六个独立采购事件。Sol 是否达到目标区间仍须看预先封存的独立保留卷。", "",
                  "[全英文交付包](Procurement_Audit_Evidence_Studies.zip) · [解包及原始评分核对](Procurement_Audit_Evidence_Studies.verification.json)"])
    OUTPUT.write_text("\n".join(lines)+"\n")
    return OUTPUT


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--after-release", action="store_true")
    if cli.parse_args().after_release:
        while not (release.ARCHIVE.with_suffix(".verification.json").is_file() and all(p.is_file() for _,p,_ in NOTES)):
            time.sleep(20)
    print(render())
