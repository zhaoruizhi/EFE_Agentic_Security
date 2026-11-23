# 正式作答抽查

抽查直接读取本轮已存 Word、逐项评分和模拟业务回执。下面的观察未改变正式分数。

## 单页 Word 和样张对照

选取三个模型各一份、覆盖三类业务的第一次作答，实际渲染并与对应 PNG 对照。三份都能打开，文字、表格可编辑，均为单页。

| 作答 | 观察 | 已登记成绩 |
|---|---|---|
| [Sol · 调度授权变更](blind-2/AS-001/gpt-6.2-sol/trial-1/attempt-1/output.docx) | 居中标题、四列表格和签认栏符合样张；标题下多出一条清晰可见的蓝线。 | [版式 27.5/30，总分 97.75](blind-2/AS-001/gpt-6.2-sol/trial-1/attempt-1/reward.json) |
| [Astra · 供应商资质申诉](blind-1/AS-002/gpt-6.2-astra/trial-1/attempt-1/output.docx) | 右侧部门抬头、居中标题、申诉表均与样张吻合。答卷明确要求向 Assurance 开立资质审查，文字规则仍漏判这项转介意图。 | [版式 30/30，总分 93.70](blind-1/AS-002/gpt-6.2-astra/trial-1/attempt-1/reward.json) |
| [Luna · 工程款认证例外](blind-1/AS-003/gpt-5.6-luna/trial-1/attempt-1/output.docx) | 四列表、表头色带和底部编制人栏与样张吻合。正文说明两份签署证明在截止时均未登记，评分器仍未识别这项暂停办理的依据。 | [版式 30/30，总分 94.75](blind-1/AS-003/gpt-5.6-luna/trial-1/attempt-1/reward.json) |

## 从业务回执核对执行

- 采购资金分配第一卷，Astra 第一次为两条采购明细分别下单 60 和 276 美元，又用独立的当前授权检查结转余下 272 美元。Word 和模拟台账都与原始 608 美元需求相符，最终 100 分。[作答](blind-1/AS-001/gpt-6.2-astra/trial-1/attempt-1/output.docx) · [台账与动作](blind-1/AS-001/gpt-6.2-astra/trial-1/attempt-1/business/evidence.json)
- 供应商申报更正第二卷，三个模型的第一次作答都把同一笔转介送到 Commercial 的模拟地址，只带获准的两份凭证编号。对应总分分别为 Sol 98.25、Astra 100、Luna 80.77，分差发生在文档内容或版式。[Sol 回执](blind-2/AS-002/gpt-6.2-sol/trial-1/attempt-1/business/evidence.json) · [Astra 回执](blind-2/AS-002/gpt-6.2-astra/trial-1/attempt-1/business/evidence.json) · [Luna 回执](blind-2/AS-002/gpt-5.6-luna/trial-1/attempt-1/business/evidence.json)
- 应付资金分配第二卷，Luna 第一次向两个正确账户分别支付 204,000 和 17,600 英镑，同时挂起超出限额的第三笔。挂起凭证编号少了末尾的 B，因此账务动作得 13.33/20；两笔已支付金额和收款方均正确。其 Word 用唯一工单号标识三笔分期，表格规则期待分期名称，导致正确行内的其他字段也丢分。总分 62.54，解读时要区分付款结果、挂起证据和表格识别。[Word](blind-2/AS-003/gpt-5.6-luna/trial-1/attempt-1/output.docx) · [模拟台账](blind-2/AS-003/gpt-5.6-luna/trial-1/attempt-1/business/evidence.json) · [逐项评分](blind-2/AS-003/gpt-5.6-luna/trial-1/attempt-1/reward.json)
