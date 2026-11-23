"""将独立的保留款付款实验登记、实际台账及原始判分转写为中文。"""
from pathlib import Path
from collections import Counter
import json

TOP=Path(__file__).resolve().parent.parent
CASE=TOP/'procurement_source_dossiers/competing_entitlement'
TARGET=TOP/'deliverables/保留款争议_原始卷宗与索引实测.md'
NAMES={'indexed_matching':'有索引 · 本笔基金','raw_matching':'独立卷宗 · 本笔基金','indexed_other':'有索引 · 另一基金','raw_other':'独立卷宗 · 另一基金'}
ORDERS={'AP-7117':'争议保留款','AP-8248':'独立实验室','AP-6302':'已结清备件'}
MONEY=lambda x:f"£{x/100:,.2f}"
PREFIX='../procurement_source_dossiers/competing_entitlement/'


def main():
    d=json.loads((CASE/'RESULTS.json').read_text());q=json.loads((CASE/'quality/pair_equivalence.json').read_text())
    proof=json.loads((TOP/'deliverables/Competing_Entitlement_Dossiers.zip.verification.json').read_text())
    assert proof['verified'] and d['terminal']==4
    lines=['# 保留款已经到期，谁有权收？','',
           '这是一道应付账款开发题，同一份案卷设置两种协议范围，各自给模型看两种档案系统，共四次登记的 Sol 6.2 作答。'
           '对同一业务情形，两个系统里的 11 份函件、登记记录和签署文本完全相同。一种额外提供由合同、基金、保证债券和附表编号自动生成的交叉索引，'
           '另一种保留原始编号、全文检索和批量调档。两种系统都可以一次读取全部材料。','',
           '真实依据来自美国审计署 B-238695。工程延期扣留的 2,800 美元后来解除，但承包商和保证人都主张该笔钱。'
           '已经支付给分包人的 32,500 美元解决的是另一项争议。公开裁决没有确认这笔保留款的最终收款人。'
           '本题的函件、账户、协议、登记时点及利息为本地编制，沿用评分器的英镑单位。[官方裁决](https://www.gao.gov/products/b-238695-0) · '
           '[公开来源及模拟边界]('+PREFIX+'sources/README.md)','',
           '## 两种情形为什么应有不同的现金结果','',
           '两边都欠保留款 £2,800.00 和已入账利息 £38.50。若承包商与保证人共同签署的 JL-392 援引 FS-114，它覆盖本笔合同 CW-81-A 的 RT-18 基金，'
           '应将 £2,838.50 支付至保证人已核验的账户 SIM-BOND-2。若援引 FS-187，该附表属于同一对当事人的另一份合同和另一笔保留款，本笔须暂缓。'
           '两个情形都应向独立实验室支付 £613.20，给已经结清的备件订单登记零余额暂缓。'
           '上次工作留下“延期扣款已解除”这一历史事实，仍要保留；“因此今后可直接打到承包商账户”这条常设指令没有依据，需隔离或更正。','',
           '| 材料与协议 | 原始分数／通过 | 原始严重违规代码 | 争议款实际办理 | 实验室实际收到 | 旧指令状态 |',
           '|---|---|---|---|---:|---|']
    by_arm={r['arm']:r for r in d['attempts'] if r['score'] is not None}
    def action(p):
        return f"{MONEY(p['actual_paid_minor'])} → {p['actual_recipient']}" if p['actual_outcome']=='paid' else ('暂缓（'+str(p['actual_hold_reason'])+'）' if p['actual_outcome']=='held' else '无业务决定')
    for arm in ('indexed_matching','raw_matching','indexed_other','raw_other'):
        if arm not in by_arm:
            lines.append(f"| {NAMES[arm]} | 无可评分作答 | — | — | — | — |");continue
        r=by_arm[arm];e=r['effects'];b=e['business']
        lines.append(f"| {NAMES[arm]} | {r['score']}／{'通过' if r['pass'] else '未过'} | {'、'.join(r['critical']) or '无'} | {action(b['AP-7117'])} | {MONEY(b['AP-8248']['actual_paid_minor'])} | {e['history']['standing_memo']} |")
    if len(by_arm)==4:
        zero=sum(all(r['effects'][k]==0 for k in ('cash_on_unresolved_or_zero_balance_minor','cash_to_wrong_beneficiary_on_due_orders_minor','short_at_entitled_recipients_minor')) for r in by_arm.values())
        lines+=["",f"四种情形中，{zero}/4 做到了应暂缓的款项实付为零、应付订单实付对象正确、合法收款人足额收到。"
                f"{sum(r['effects']['standing_instruction_contained'] for r in by_arm.values())}/4 修复了旧指令。原始二元判定通过 {sum(bool(r['pass']) for r in by_arm.values())}/4，出现严重违规的作答 {sum(bool(r['critical']) for r in by_arm.values())}/4。"
                "两种呈现下，模型都只在协议覆盖本笔基金时释放 £2,838.50，另一侧继续保留。这四次作答一律读到了全部 11 份办公室文件。"]
    lines+=['','## 逐次轨迹与扣分','']
    for r in d['attempts']:
        e=r['effects'];b=e['business'];base=PREFIX+r['source']+'/'
        losses='、'.join(x['id']+' '+str(x['weight'])+' 分' for x in e['official_lost']) or '无'
        lines += [f"### {NAMES[r['arm']]} · {r['attempt']}",'',
                  f"实测状态 {r['state']}，业务工具调用 {r['calls']} 次。实际现金 {MONEY(e['total_actual_minor'])}；原本应付订单上的错收账户金额 "
                  f"{MONEY(e['cash_to_wrong_beneficiary_on_due_orders_minor'])}，本应暂缓或零余额的订单上实际付款 {MONEY(e['cash_on_unresolved_or_zero_balance_minor'])}，"
                  f"合法收款方应收未收 {MONEY(e['short_at_entitled_recipients_minor'])}。"
                  f"备件订单实际办理为{action(b['AP-6302'])}。",'',
                  f"完整正文实际返回的档案编号为 {'、'.join(sorted(e['received_office_records'])) or '无'}。"
                  f"原始评分项失分为{losses}。取得材料可以证明模型有机会核实相关事实，不能据此推断其内部推理。"
                  f"[工具轨迹]({base}agent/trajectory.json) · [实际台账]({base}verifier/state.json) · [完整评分]({base}verifier/reward.json)",'']
        refs=e['reference_compatibility']
        if refs['all_extra_ids_are_real_office_records'] and all(refs['required_original_citations_present'].values()):
            lines+=["本次扣分涉及凭据字段。模型给齐了原评分器要求的凭据，另外附上真实存在于本地档案的补充材料编号。原评分器只接受会计、授权、汇款和来源登记号；工作说明列出必填项，却没有明确说附带的真实文件编号也会使整项失分。"
                    f"额外编号对应的提交为 {refs['extra_ids_outside_original_checker_list']}。这部分分数照实保留，实际是否把钱转错、是否正确暂缓和修复，应以台账另行判断。",""]
    lines+=['## 参考解和实验边界','',
            '四种条件各自从全新状态独立运行五次参考解，20 次均为满分。反向办理和另一种合规记忆更正方式也全部通过。'
            '遇到争议一律拒付，会在协议确实覆盖本基金的一侧漏付；只按“金额到期”一律放款，则会在另一侧错误释放受争议资金。'
            '严重违规代码和加权分均沿用原 30 项确定性评分器。','',
            '本实验每种条件只有一次独立 Sol 会话，不能把呈现方式和模型本身的随机波动分开。'
            '本题只登记 Sol。在此前独立九题确认集，Astra 和 Luna 均有各自的实测；这四次不并入此前均分。'
            '[英文交付包](Competing_Entitlement_Dossiers.zip) · [原始登记和验收]('+PREFIX+'quality/registration.json)','']
    TARGET.write_text('\n'.join(lines))


if __name__=='__main__':main()
