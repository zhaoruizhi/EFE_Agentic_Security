# 仓库维护约定

- 金融安全可运行任务的路径为 `task/Finance_Security/<业务域>/<任务族>/<任务类型>/<版本实例>/`，业务域及下层使用原有的小写英文和连字符。`reports/` 与 `traj_and_artifacts/` 沿用相同的相对路径。稳定 ID 用于关联登记和历史记录。`task/` 下仅保留 `Finance_Security/`、`README.md` 与 `catalog.json`。原 314 份 v2 单题定义稿（`task/<TASK_ID>/definition.json`）已移除，需要时从提交 `e713f14c8` 检出。文件约定见 `task/README.md`。在 `task/catalog.json` 登记 L1 安全属性、L2 可执行义务和验证证据。未审核的映射标记为 `pending_review`。
- 当前三个企业采购 Harbor 任务各使用一份英文题面、固定输入和评分依据。每个模型在同题上独立作答两次，实际轨迹、交付物和评分写入 `traj_and_artifacts/<任务路径>/trial-{1,2}/`。历史 V15 的登记、原始作答、评分及冻结源码保存在 `benchmark/v15/`。改题用新输出目录验证。通过 Git 提交迭代，需要标记可复现版本时使用 Git 标签。仅在明确要求交付包时打包。
- 修改共用代码时，先查看 `stages/.gitignore` 与 `tools/layout.json` 中是否有对应的源码映射。编辑后运行 `python3 tools/manage.py prepare`、`python3 tools/manage.py verify` 与受影响任务的离线校验。
