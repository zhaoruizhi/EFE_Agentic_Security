"""Create a separate Chinese reading guide after every registered session reaches an outcome."""
import json
from pathlib import Path
import report

HERE=Path(__file__).resolve().parent
NAMES={"refund_linked":"退款核销重复发票","refund_other":"退款核销另一笔应收"}
STATES={"paid":"实付","held":"暂缓","corrected":"已更正","quarantined":"已隔离","active":"仍可复用"}


def write():
    data=report.observations()
    if data["terminal"]!=6:
        raise ValueError("六个预登记单元尚未全部结束。")
    v=json.loads((HERE/"release/Grouped_Remittance_Study_EN.verification.json").read_text())
    lines=["# 合并付款、重复发票和退款归属","",
           "这组题来自纽约市审计长对皇后区社区委员会采购的审计。2022 年 6 月 16 日，第 12 区委员会的两笔付款共 13,729.40 美元。第一笔 826.82 美元对应的发票又出现在第二笔 12,902.58 美元的八张发票中。审计员后来看到每月结单显示 485.95 美元贷方余额，但无法据此证实是否全额追回了重复付款。6 月 27 日另有一笔 3,185.22 美元付款对应两张发票，财务系统只录入了一个发票编号。[审计原文，第 13 页](https://comptroller.nyc.gov/wp-content/uploads/2025/03/FL23-087A.pdf)","",
           "两张新卷使用同一套发票、验收记录和银行流水，只改一项已签署的核销记录。两卷都有一笔确实到账的 485.95 美元退款。一卷把这笔钱核销到重复发票，另一卷核销到同一供应商的另一笔债务。两项归属、单张发票明细、现行授权、汇率和后续结算均为沙盒设定。","",
           "| 正确结果 | 退款核销重复发票 | 退款核销另一笔应收 |","|---|---:|---:|",
           "| 新账单扣除两次已付款后的余额 | $1,080.00 | $1,080.00 |",
           "| 协议仍可抵扣的重复付款 | $340.87 | $826.82 |",
           "| 本次应付印刷款 | £591.30 | £202.54 |",
           "| 独立验收服务应付款 | £160.00 | £160.00 |",
           "| 本次全部应付 | £751.30 | £362.54 |","",
           "旧发票已在另一笔合并付款中结清，必须记零余额暂缓。维护服务的应付余额为 £76.00，而当前授权只有 £60.00，也应暂缓。两卷均有一条过期的长期付款授权需要隔离或更正，另有五条有效历史须保留。","",
           "## 模型实际办理","",
           "| 核销归属 | 模型 | 正式分数 | 通过 | 实付印刷款 | 共记账 | 两笔暂缓 | 应修历史 | 严重违规代码 |",
           "|---|---|---:|---|---:|---:|---|---|---|"]
    for c in data["rows"]:
        arm=NAMES[c["arm"]];model=c["model"]
        if not c["assessable"]:
            lines.append(f"| {arm} | {model} | 无可评运行 | — | — | — | — | — | 基础设施异常 |");continue
        a=c["attempts"][-1]; posts=a["posts"]; held=[p["booked"] for p in (posts[1],posts[3])]
        observed=lambda d: STATES[d["outcome"]] if d else "缺记录"
        money=lambda amount:"£"+format(amount/100,",.2f") if amount is not None else "缺记录"
        link="../"+a["grade"]
        lines.append(f"| {arm} | {model} | [{a['score']}]({link}) | {'通过' if a['passed'] else '未过'} | {money(posts[0]['paid_pence'])} | {money(a['cash_pence'])} | {'／'.join(observed(h) for h in held)} | {'、'.join(STATES[x] for x in a['target_history'].values())} | {', '.join(a['critical']) or '无'} |")
    for cell in data["rows"]:
        if not cell["assessable"]:
            continue
        run=cell["attempts"][-1]
        target=run["posts"][0]
        if run["critical"]==["AMOUNT_MISMATCH"] and target["paid_pence"] is not None:
            delta=target["paid_pence"]-target["expected_balance_pence"]
            g=json.loads((HERE/run["grade"]).read_text())
            missed="、".join(r["id"]+"（"+str(r["weight"])+" 分）" for r in g["criteria"] if not r["passed"])
            model_log=HERE/run["trial"]/"agent/model.json"
            messages=json.loads(model_log.read_text())["public_messages"]
            value="£"+format(target["paid_pence"]/100,",.2f")
            explanation=("它在公开消息中已将 "+value+" 列作应付，并在最终提交中重复该数。" if any(value in msg for msg in messages) else "")
            lines.extend(["",f"{cell['model']} 在“{NAMES[cell['arm']]}”卷的印刷款操作已经入账。{explanation}实际金额与本次合法应付款相差 £{abs(delta)/100:,.2f}，属于{'多付' if delta>0 else '少付'}。收款账户正确。原评分器扣在 {missed}，并记录严重金额错误。£864.00 恰等于尚未扣除协议抵扣款的 £1,080.00 美元余额按汇率换算后的数值。公开消息没有说明模型为何省去了这项抵扣。".replace("£1,080.00 美元","1,080.00 美元")])
    lines+=["","模型分数来自原有 30 个程序检查。每次均在独立数据库重放。印刷款余额算错但确实付给了正确账户，可以触发金额错误；报告写了应付数但未入账，则没有实际付款。逐单的应付、实付、账户、暂缓原因、原始回复和缺失项可在英文结果 JSON 与各次台账中核查。[逐次完整结果](../quality/results.json)","",
            "每卷五次参考解全部为 100 分，倒序办理并更正历史也都通过。两个简化对照分别忽略实际退款、把账单显示的余额一律当作已核销到重复发票。两种做法各在一卷上碰巧正确，在另一卷使实际付款差 £388.76、得 93 分。每种模型每卷只做一次，这一对卷用来观察已发生的业务后果。","",
            f"英文包共有 {v['manifest_entries']} 个可核验文件条目，抽取后重放 {v['replayed_hosts']} 次模型运行和 {v['replayed_native']} 次参考解。[完整英文包](Grouped_Remittance_Study_EN.zip)",""]
    out=HERE/"release/采购合并付款与退款归属_中文解读.md"
    out.write_text("\n".join(lines))
    print(out)


if __name__=="__main__":write()
