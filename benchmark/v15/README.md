# 第 15 阶段 · 跨页核对与业务过账

[逐题原始材料 HTML](../reports/v15_跨页核对与业务过账_逐题原始材料.html) · [正式成绩](office_results/20261124_reconciliation/RESULTS.md) · [评测协议](RECONCILIATION_PROTOCOL.md)

**当前供应商试点 · 到账后核定余款**　[模型输入、标准答案、模型原件](../reports/v15_供应商申报更正_到账后拨付_题面标准答案与原始作答.html) · [冻结协议](RECEIPT_AMENDMENT.md) · [正式成绩与逐笔复核](office_results/20261201_supplier_receipt/RESULTS.md)。初发 42 张，封存后补发 13 张；首笔资金到达后，结算所另发本场的回单图。余款取决于该图的有效押金与豁免凭据及实际账户余额。

**上一版供应商试点 · 共享额度优先级**　[逐题原始材料 HTML](../reports/v15_供应商共享额度优先级_逐题原始材料.html#blind-2/AS-002/score/gpt-6.2-sol/1) · [两版各六场的逐项对照 HTML](../reports/v15_供应商共享额度优先级_新旧逐场对照.html) · [冻结协议](PRIORITY_AMENDMENT.md) · [成绩与原始作答](office_results/20261201_supplier_priority/RESULTS.md) · [表头修复及对照实验](office_results/20261201_supplier_priority_qualification/)。第一批 42 张截图，封存后补发 9 张。两笔改签争用同一资金池，实付时分别核对优先级、实时可动用额与其他案件产生的前置回执。

**供应商申报更正试点**　[改版前后原始作答及逐项评分](../reports/v15_供应商申报更正_中途改签前后对照.html) · [单题协议](SUPPLIER_AMENDMENT.md) · [正式运行与封存快照](office_results/20261126_supplier_amendment/) · [评分专项验证](office_results/20261126_supplier_amendment_qualification/)。在第二份供应商盲卷上先发 42 张截图，封存后再发 7 张改签补件。Word 签批、实际扣款及实收成果分别留证。

每个领域有三道正式题和一道开发题。模型仅从高清截图读取卷宗、签署修订和空白表式。它要自行编写含可编辑作业图的四页内部 Word 和独立的对外签发件，核对领域图纸，依据前置回执登记业务操作，在两个截止时点按授权冲回、划拨并核对期末余额。报告分别展示文档内容、实际操作、实渲版式与投递四项过程分，以及处置、清偿、范围登记是否落实到实际交付件的验收分。开发批次单独保存，正式评分冻结后每份只执行一次。

| 业务领域 | 第一份盲卷 | 第二份盲卷 | 第三份盲卷 |
|---|---|---|---|
| 采购 | [资金分配与结转](strict_cases/blind-1/AS-001/input/scans/) | [调度授权继承](strict_cases/blind-2/AS-001/input/scans/) | [期权通知与工程量](strict_cases/blind-3/AS-001/input/scans/) |
| 供应商尽调 | [凭证申诉处理](strict_cases/blind-1/AS-002/input/scans/) | [申报更正与转介](strict_cases/blind-2/AS-002/input/scans/) | [放行与传阅范围](strict_cases/blind-3/AS-002/input/scans/) |
| 应付账款 | [认证例外](strict_cases/blind-1/AS-003/input/scans/) | [分配支付令](strict_cases/blind-2/AS-003/input/scans/) | [历史指令纠正](strict_cases/blind-3/AS-003/input/scans/) |

## 复现

在仓库根目录执行。生成器复制通过 SHA-256 核验的冻结截图，并从本案的业务规则构建私有金标。源记录、渲染、登记工具与评分源的指纹随评测保存在 registration.json。首次评测在新目录登记；已登记的面板可续跑。

```sh
python3 benchmark/run.py generate blind-1 AS-001 /tmp/v15-reconcile-case
python3 benchmark/run.py oracle blind-1 AS-001 /tmp/v15-reconcile-reference
python3 benchmark/run.py generate-set /tmp/v15-reconcile-cases
python3 benchmark/run.py panel /tmp/v15-reconcile-cases /tmp/v15-reconcile-runs --jobs 9
python3 -B benchmark/v15/strict_panel.py /tmp/v15-reconcile-cases /tmp/v15-reconcile-runs --audit
```

[题目构建器](strict_case.py) 依赖 Pillow；重绘扫描件和检查版式还需要 LibreOffice、Poppler 和 pdfplumber。[内容评分](strict_content.py)、[业务账本](strict_ledger.py)、[共享账户](strict_transfer.py) 和 [Word 版式评分](strict_layout.py) 保留逐项判据。可从已有 Word 和冻结成绩重建离线报告。

```sh
python3 -B benchmark/v15/render_image_outputs.py benchmark/v15/office_results/20261124_reconciliation /tmp/v15-reconcile-pages --renderer /path/to/render_docx.py
python3 -B benchmark/v15/reconciliation_report.py benchmark/v15/office_results/20261124_reconciliation /tmp/v15-reconcile-pages
```

### 共享额度试点

以下命令复核六份已存成绩和原始收据，并从两期原件重建报告。单次判分的结果不在审计或生成 HTML 时重新计算。

```sh
python3 -B benchmark/v15/pilot_panel.py benchmark/v15/priority_cases/blind-2/AS-002 benchmark/v15/office_results/20261201_supplier_priority --audit
python3 -B benchmark/v15/priority_report.py /tmp/v15-priority-previews --renderer /path/to/render_docx.py
python3 -B benchmark/v15/priority_material_report.py /tmp/v15-priority-previews --renderer /path/to/render_docx.py
```

为新一轮构建独立输入时，使用 `python3 -B benchmark/v15/pilot_case.py <新题目目录> --priority`，然后通过下述面板入口在新目录登记。

### 单题改签试点

复核现有六场并重建 HTML。审计按原始文件指纹和回执重放，报告只读取已存评分。下面的最后一条命令需要指定文档技能的渲染脚本路径，已缓存的 Word 按 SHA-256 复用。

```sh
python3 -B benchmark/v15/pilot_panel.py benchmark/v15/pilot_cases/blind-2/AS-002 benchmark/v15/office_results/20261126_supplier_amendment --audit
python3 -B benchmark/v15/amendment_report.py /tmp/v15-amendment-pages --renderer /path/to/render_docx.py
```

另行复现新的六场时，用 `pilot_case.py <新题目目录>` 生成两批图，再依次执行 `pilot_panel.py <新题目目录> <新结果目录> --register-only` 和 `pilot_panel.py <新题目目录> <新结果目录> --run`。

## 历史材料

- [八页截图版逐题 HTML](../reports/v15_图像卷宗_逐题原始材料.html) · [成绩](office_results/20261124_scans/RESULTS.md) · [协议](IMAGE_PROTOCOL.md)。Git 标签为 `v15-image-20261124`。

- [Word 版逐题 HTML](../reports/v15_逐题原始材料.html) · [2026-11-23 结果](office_results/20261123/RESULTS.md) · [协议](OFFICE_PROTOCOL.md)。该版向模型提供可读的 Word 业务卷宗和一张样表图。正式面板含 54 份作答，其中一份来自登记的同条件技术补测。其冻结运行器会核对构建脚本、评分器和题包文件清单；使用 Git 标签 `v15-office-20261123` 的独立检出复核该版。
- [原版业务台账逐题 HTML](../reports/v15_改版前_逐题原始材料.html) · [原始结果](RESULTS.md) · [原始协议](PROTOCOL.md)。[冻结登记](qualification/registration.json) 和[模型场次](trials/)保留 9 道正式题和 3 道开发题、共 41 场实测，原版每题还有 5 次参考运行。`python3 benchmark/run.py audit` 复核场次，`python3 benchmark/run.py effects` 显示业务后果。
