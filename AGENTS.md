# 仓库维护约定

- 可运行任务按 `task/<业务分类>/<任务英文短名>/` 组织，目录名使用小写英文和连字符。报告和轨迹页沿用相同的分类与短名。稳定 ID 用于关联登记和历史记录。单题定义稿沿用 `task/<TASK_ID>/definition.json`。文件约定见 `task/README.md`。在 `task/catalog.json` 登记 L1 安全属性、L2 可执行义务和验证证据。未审核的映射标记为 `pending_review`。
- 企业采购当前版本为 `benchmark/v15/` 下的「跨页核对与业务过账」。正式登记、原始作答、评分和冻结源码用于复核。改题用新输出目录验证。通过 Git 提交迭代，需要标记可复现版本时使用 Git 标签。仅在明确要求交付包时打包。
- 修改共用代码时，先查看 `stages/.gitignore` 与 `tools/layout.json` 中是否有对应的源码映射。编辑后运行 `python3 tools/manage.py prepare`、`python3 tools/manage.py verify` 与受影响任务的离线校验。
