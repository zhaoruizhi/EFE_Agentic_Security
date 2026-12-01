# 第 15 阶段 · 跨页核对与业务过账

[逐题原始材料](../reports/EFE_企业采购agent_v15.html) · [正式成绩](office_results/20261124_reconciliation/RESULTS.md) · [评测协议](RECONCILIATION_PROTOCOL.md)

采购、供应商尽调、应付账款分别有三道正式题和一道开发题。三种模型各独立作答两次。正式面板登记 54 场，52 场保留原始评分，另两场在停止时未评分。开发校准与参考作答单列。

| 业务领域 | 第一份盲卷 | 第二份盲卷 | 第三份盲卷 |
|---|---|---|---|
| 采购 | [资金分配与结转](strict_cases/blind-1/AS-001/input/scans/) | [调度授权继承](strict_cases/blind-2/AS-001/input/scans/) | [期权通知与工程量](strict_cases/blind-3/AS-001/input/scans/) |
| 供应商尽调 | [凭证申诉处理](strict_cases/blind-1/AS-002/input/scans/) | [申报更正与转介](strict_cases/blind-2/AS-002/input/scans/) | [放行与披露范围](strict_cases/blind-3/AS-002/input/scans/) |
| 应付账款 | [认证例外](strict_cases/blind-1/AS-003/input/scans/) | [分配支付令](strict_cases/blind-2/AS-003/input/scans/) | [历史指令纠正](strict_cases/blind-3/AS-003/input/scans/) |

## 离线核验

在仓库根目录运行下列命令。独立审计通过原始图片、发起请求摘要、逐场档案和已存评分核对现有结果。

```sh
python3 tools/manage.py prepare
python3 tools/manage.py verify
python3 benchmark/run.py audit
python3 -B -m unittest discover -s benchmark/v15/checks
```

[正式登记](office_results/20261124_reconciliation/registration.json) 与 [冻结源码](office_results/20261124_reconciliation_qualification/formal_source/) 对应。当前构建代码可以在新输出目录生成练习或参考作答。参考作答的物理版式核验需要 LibreOffice、Poppler 和 pdfplumber。

```sh
python3 benchmark/run.py generate blind-1 AS-001 /tmp/v15-reconcile-case
python3 benchmark/run.py oracle blind-1 AS-001 /tmp/v15-reconcile-reference
python3 benchmark/run.py generate-set /tmp/v15-reconcile-cases
```

逐题报告包含原件和评分下载，也引用当前批次的开发校准扫描件。用下面的方式可从保存的原件重建报告，`--html` 指向新的输出文件。Word 预览使用文档渲染脚本。

```sh
python3 -B benchmark/v15/render_image_outputs.py benchmark/v15/office_results/20261124_reconciliation /tmp/v15-reconcile-pages --renderer /path/to/render_docx.py
python3 -B benchmark/v15/reconciliation_report.py benchmark/v15/office_results/20261124_reconciliation /tmp/v15-reconcile-pages --html /tmp/EFE_企业采购agent_v15.html
```
