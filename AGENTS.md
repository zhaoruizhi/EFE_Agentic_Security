# 仓库维护约定

- 在现有代码库内迭代，通过 Git 提交记录变化。需要标记可复现的版本时使用 Git 标签。
- 日常修改直接复用已有实现。仅在用户明确要求交付包时生成压缩包。各阶段独有的题目、评分差异和已经取得的实测证据保留在所属目录。
- 修改共用代码前，在 `stages/.gitignore` 的映射中找到 `# source` 指定的源码路径。编辑后运行 `python3 tools/manage.py prepare` 和 `python3 tools/manage.py verify`，并运行受影响阶段的离线校验。
