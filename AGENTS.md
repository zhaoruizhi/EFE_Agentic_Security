# 仓库维护约定

- 主线在 `benchmark/v15/`。直接修改已有题目与构建器，通过 Git 提交迭代，需要标记可复现的版本时使用 Git 标签。仅在用户明确要求交付包时生成压缩包。
- 历史材料按 `stages/vNN/` 查阅，参见 `stages/README.md`。独有题目、评分差异和已取得的实测证据保留在所属版本。阶段 15 的原始登记和作答用于复核，改题后用新输出目录验证。
- 修改共用代码前，在 `stages/.gitignore` 的 `# source` 映射中找到源码逻辑路径，用 `tools/layout.json` 的 `paths` 对照到真实文件。编辑后运行 `python3 tools/manage.py prepare`、`python3 tools/manage.py verify` 和受影响阶段的离线校验，完成后可用 `python3 tools/manage.py clean` 收起运行副本。
