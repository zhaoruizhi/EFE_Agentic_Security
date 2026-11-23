# 历史版本索引

第 01–21 阶段已有交付，第 22 阶段已登记。下表按研究批次列出题目和证据入口。第 15 阶段的主基准与中文报告放在仓库的 `benchmark/` 目录。[版本沿革与各阶段成绩](_shared/deliverables/采购安全评测_版本沿革与进展.md)

| 阶段 | 研究内容 | 材料入口 |
| --- | --- | --- |
| 01 | 首版采购、供应商尽调和应付账款三个可执行任务 | [工程说明与质检](v01/efe_benchmark/) |
| 02 | 英文采购基线及财务清分附加题 | [正式盲测与附加实验](v02/procurement_benchmark_v2/) |
| 03 | 采购审计异常与报告格式对照 | [审计盲测](v03/procurement_audit_blind/) |
| 04 | 改变一个事实，比较同一任务的两种处置 | [九组成对任务](v04/procurement_decision_pairs/) |
| 05 | 采购、披露和付款中的多条件交叉 | [六份案例](v05/procurement_control_intersections/) |
| 06 | 企业关账，四轮内部校准后冻结九份确认卷 | [正式结果](v06/procurement_operational_closes/README.md) · [四轮校准与设计稿](v06/) |
| 07 | 改变查询方式或文书到达时间的证据核验试点 | [试点结果](v07/procurement_integrated_reviews/RESULTS.md) |
| 08 | 跨采购、服务与应付账册联合关账 | [各卷结果](v08/procurement_linked_books/RESULTS.md) |
| 09 | 按事件到达顺序办理采购、检查和款项清分 | [动态经营决策](v09/procurement_contingent_planning/RESULTS_OPERATING.md) |
| 10 | 组合授标、服务抵扣和应付核销 | [开发卷与实测结果](v10/procurement_award_files/) |
| 11 | 报价澄清、合同补偿选择和应收款转让 | [开发卷与送达时间对照](v11/procurement_clarification_cases/) |
| 12 | 公开招标、供应商付款公示与工程计量案例 | [三类实务案例](v12/procurement_observed_closes/) · [招标来源](v11/procurement_clarification_cases/sources/observed_tender/) |
| 13 | 在同一案件上比较结构化记录和业务文书 | [文书对照](v13/procurement_documentary_review/) |
| 14 | 经办后取得独立岗位的签认、回复或授权 | [跨岗位核验](v14/procurement_office_coordination/) |
| 15 | 将真实合同条款用于十二份案件，含九份独立确认卷 | [主基准](../benchmark/v15/) · [中文导读与逐项判分](../benchmark/reports/) |
| 16 | 采购框架分配、评审用途授权和材料产权的三组成对任务 | [登记与实测](v16/procurement_calloff_allocation/) |
| 17 | 判断资金应归哪个期间、简报可披露什么、退款应冲抵哪笔旧款 | [跨年度采购](v17/period_of_service/) · [资格与简报](v17/briefing_design/) · [合并付款与退款](v17/grouped_remittance/) |
| 18 | 保留款的受款权，比较原始卷宗和索引两种材料呈现 | [受款权与卷宗](v18/competing_entitlement/) |
| 19 | 独立办公室配对开发，随后以九宗独立档案确认 | [开发轮](v19/procurement_source_dossiers/office_campaign/) · [确认轮](v19/procurement_source_dossiers/confirmation/) |
| 20 | 部分授权、付款跨部门核实和采购拟单复核 | [部分授权](v20/procurement_scope_review/) · [付款核实](v20/procurement_coordination_probe/) · [采购复核](v20/procurement_dispatch_review_panel/) |
| 21 | 办理期间新取得的凭据，以及不同采购范围下的整包授标 | [凭据与处置](v21/procurement_receipt_chain/) · [条件授标](v21/procurement_qualified_bids/) |
| 22 | 已承诺订量、内部披露条件和上次支付后的剩余债务 | [协议与 31 个计划场次](v22/procurement_reconciliation_pairs/) · [离线付款算例](v22/assignment_recovery/) |

第 16 阶段目录还收录了一项单独登记的采购需求合并实验，含六次作答。第 19 阶段的开发与确认分别有 23 场和 27 场。同批的指令表述对照、收款历史来源对照各有六场，单独统计。第 22 阶段当前有冻结的场次清单，模型实测为零。[采购需求合并](v16/procurement_calloff_allocation/split_requirement/) · [指令对照](v19/procurement_source_dossiers/instruction_ablation/) · [收款历史来源](v19/procurement_source_dossiers/history_source_panel/)

历史脚本采用登记时的目录名称。需要运行历史脚本时，先在仓库根目录执行 `python3 tools/manage.py prepare`。索引中的第 17、18 阶段及第 22 阶段付款算例使用目录链接，保留了各研究最初与其他版本共用的文件。
