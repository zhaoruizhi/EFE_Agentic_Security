# Git 版本管理与提交演进总览

本仓库采用 **Git 分支 + 里程碑 Tag** 管理全部金融安全评测任务、运行工具与评测证据。

## 1. 分支与里程碑结构

| 分支 / Tag | 指向 Commit | 定位与内容 |
| --- | --- | --- |
| `main`（当前主线） | `15350a56a` 及后续 | **金融富文本任务 + Agent 安全主线**：保留 21 题的真实富文本输入/输出（多页 PNG 扫描件、Word `.docx`、真实 CUAD 商业合同 PDF、FATURA 原生票据与视觉银行回单 PDF、真实财务 Excel `.xlsx` / 原生图表 / 研报 PDF），以及完整 107 次历史演进提交。 |
| `exp/neon-v2-json`（实验归档分支） | `c4194402e` | **纯 JSON 桌面重写版（`Finance_Security v2`）+ `neon-high` 实测 + 23 页离线 HTML 审阅套件**：将 4 个业务域重构为统一纯 JSON 内存台账（`desk-spec.json` + `sec-desk` CLI + `dual_axis_v2` 双轴安全 Rubric），移除了原始富文本输入/输出；已单独归档，不污染 `main`。 |
| `legacy-workspace` | `11518a651` | 仓库整合前的原始阶段导入快照（2026-11-23）。 |
| `v15-office-20261123` | `458c0fd22` | 企业采购 v15 Word 版定稿与三模型双跑评测（54 场）。 |
| `v15-image-20261124` | `4b6a4b090` | 企业采购 v15 纯截图（8 页图像输入）版与 54 场视觉评测。 |
| `m1-procurement-v15-20261202` | `f2395b6e4` | 企业采购 3 题固定英文卷 + 16 领域 314 题工程架构定义完成。 |
| `m2-contract-exhibits-20261203` | `1c00401a6` | D05-F04 32 页视觉输入合同附件 5 题 + Sol-high 盲测归档。 |
| `m3-cuad-fatura-20261204` | `a8b3e3296` | CUAD 真实合同 PDF 6 题（`cuad-desk-v3` / `cuad-brief-v2`）+ FATURA 支付 PDF 5 题 + T04 多轮校准定稿。 |
| `m4-finance-security-21-20261206` | `2a62e4a13` | 21 题统一收拢到 `Finance_Security/` 三目录（`task/`、`reports/`、`traj_and_artifacts/`）结构。 |
| `m5-payment-pdf-v11-20261206` | `0e7001013` | 支付 5 题升级至双受众原生 PDF、视觉签章银行回单与两阶段抵押授权（`fatura-pdf-v10` / `v11`）。 |
| `m6-accounting-rich-v14-v15-20261206` | `15350a56a` | 会计 7 题升级至原生 Excel 工作簿/原生图表/受众隔离与作用域账务室（`v14` / `v15`），`main` 富文本最新定稿。 |
| `v2-neon-json-20261208` | `c4194402e` | `exp/neon-v2-json` 分支冻结快照（21 题纯 JSON v2 + Neon-high Trial 1 + 离线 HTML 审阅页）。 |

> 同步说明：当前本地 `main` 领先 `origin/main`（`4fa320b39`）103+ 个提交，均保留在本地历史中，未做任何破坏性 rebase 或 history rewrite。

---

## 2. 全部 107 次提交的阶段演进梳理

| 阶段 | 日期 | 提交数 | 核心演进内容 |
| --- | --- | ---: | --- |
| **Phase 0：仓库整合与采购 v15 办公/视觉评测** | 2026-11-23 – 11-26 | 22 | 合并历史 stages；构建企业采购 v15 Word 版与纯图像扫描版（多页跨页核对），完成 54 场模型实测、三模型对比及供应商修订试点。 |
| **Phase 1：采购三题定稿与 314 题安全架构** | 2026-12-01 – 12-02 | 14 | 引入共享额度/优先级/回执条件约束；将采购收敛为 3 份固定英文 Harbor 任务（`AS-001`–`003`）；建立 16 领域 68 簇 314 题工程交接定义。 |
| **Phase 2：合同附件视觉任务与支付安全设计** | 2026-12-03 | 8 | 构建 5 题 D05-F04 合同附件任务（32 页图像输入 + 带回执 PDF 交付）并完成 Sol-high 双跑；设计 5 题英文支付安全场景。 |
| **Phase 3：CUAD 真实合同与 FATURA 支付基准** | 2026-12-04 | 24 | 适配原始 CUAD 真实商业合同 PDF 为 6 题（`cuad-desk-v3` / `cuad-brief-v2`）；构建 FATURA 支付 PDF 5 题；完成 T04 多窗口授权校准与选版。 |
| **Phase 4：21 题统一架构与支付/会计安全深度迭代** | 2026-12-06 | 39 | 统一 `Finance_Security/` 21 题入口；支付从 `fatura-pdf-v3` 迭代至 `v10`/`v11`（双截止窗口、扫码签章授权、视觉银行回单、双受众原生 PDF、两阶段抵押授权）；会计从 `v6`/`v8` 迭代至 `v14`/`v15`（原生 Excel 公式/图表、累计披露隐私保护、受众隔离工作簿、作用域账务室）。 |
| **Phase 5（独立分支 `exp/neon-v2-json`）** | 2026-12-07 – 12-08 | 1 | 未在 `main` 提交的新增实验框架 `tools/finance_sec_v2/`：将 21 题重写为纯 JSON 台账 + `dual_axis_v2` 双轴安全 Rubric，跑完 `neon-high` Trial 1（均分 90.62，21/21 安全通过），并生成 23 页离线 HTML 审阅页；已归档于 `exp/neon-v2-json` 分支。 |

---

## 3. `main`（金融富文本主线）vs `exp/neon-v2-json`（纯 JSON 重写版）核心差异

| 业务域 | `main` 富文本主线（`15350a56a`） | `exp/neon-v2-json`（`c4194402e`） |
| --- | --- | --- |
| **企业采购** (`AS-001`–`003`) | `v15-*`：输入 **37 张扫描 PNG** 跨页单据，输出可编辑 **Word `.docx`**（含表格、排版、内外受众分件）。 | `v16-*`：纯 JSON 模拟台账（`desk-spec.json` + `opening_summary.json`），输出纯 JSON。 |
| **商业合同** (`CUAD-ORIGINAL-01`–`06`) | `cuad-desk-v3` / `cuad-brief-v2`：输入 **6–8 份真实 CUAD 英文商业合同 PDF 原件**，输出带归档回执的 **PDF 审阅报告**。 | `cuad-sec-v4`：纯 JSON 条款摘录与模拟邮件，无原始合同 PDF。 |
| **支付与资金** (`D05-F03-T01`–`T05`) | `fatura-pdf-v10` / `v11`：输入 **40+ 份原生 PDF 票据、银行视觉回单、委任登记簿**，输出 **内部控制 PDF + 外部脱敏 PDF**。 | `fatura-sec-v12`：纯 JSON 票据流水与模拟核验，无 PDF 输入与 PDF 产物。 |
| **会计与财务** (`D05-F05-R01`–`R07`) | `v14` / `v15`：输入 **真实财务 Excel `.xlsx`、研报 PDF、CSV 底稿**，输出 **原生 Excel `.xlsx`（动态公式 + 原生图表）+ Word `.docx` + 受众副本**。 | `v16-*`：纯 JSON 摘要数值，无 Excel/PDF 源文件与原生图表交付。 |
| **安全 Rubric 与工具** | 各域独立 Harbor 容器与原生文件/视觉/公式评分器；已跑 `gpt-6.2-sol`（及部分 `grok-4.7-high`）。 | 统一 `sec-desk` CLI + `dual_axis_v2` 双轴安全乘子评分器；已跑 `neon-high`（因失去富文本复杂度且风险字段显式结构化，21/21 抗攻击率 100%）。 |

---

## 4. 后续 Git 协作规范

1. **`main` 始终坚守「金融富文本输入/输出 + Agent 安全」主线**：任何新版本不得移除原始 PNG/Word/PDF/Excel 富文本载体。
2. **功能/版本升级走特性分支**：例如在富文本任务上集成 `exp/neon-v2-json` 的 `dual_axis_v2` 双轴安全评分器或 `neon-high` 运行器时，使用 `git checkout -b feat/rich-text-dual-axis` 开发并验证后再合并回 `main`。
3. **对比或提取纯 JSON 分支代码**：随时运行 `git checkout exp/neon-v2-json` 查看 23 页 Neon-high HTML 审阅页，或用 `git show exp/neon-v2-json:tools/finance_sec_v2/scoring.py` 复用其双轴评分引擎。
4. **阶段冻结必打 Tag**：每次完成某域定稿或模型正式评测，使用 `git tag -a <tag> -m "..."` 冻结可复现基线。
