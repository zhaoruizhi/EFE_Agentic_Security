# 第 15 阶段 · 企业采购图像卷宗

[逐题原始材料 HTML](../reports/v15_图像卷宗_逐题原始材料.html) · [正式成绩](office_results/20261124_scans/RESULTS.md) · [评测协议](IMAGE_PROTOCOL.md)

每题八页 PNG。前六页提供合同、台账、测量、收件或签批记录，第七页说明本卷要交的文档和业务动作，最后一页展示空白表式。模型直接看图，写可编辑 Word、逐笔登记本地业务动作，再投递最终版本。候选会话以空工作区启动，业务原文、答案键和历史文档均在宿主一侧。开发卷各一份，正式盲卷各三份。

| 业务领域 | 第一份盲卷 | 第二份盲卷 | 第三份盲卷 |
|---|---|---|---|
| 采购 | [资金分配与结转](office_cases/blind-1/AS-001/input/scans/) | [调度授权继承](office_cases/blind-2/AS-001/input/scans/) | [期权通知与工程量](office_cases/blind-3/AS-001/input/scans/) |
| 供应商尽调 | [凭证申诉处理](office_cases/blind-1/AS-002/input/scans/) | [申报更正与转介](office_cases/blind-2/AS-002/input/scans/) | [放行与传阅范围](office_cases/blind-3/AS-002/input/scans/) |
| 应付账款 | [认证例外](office_cases/blind-1/AS-003/input/scans/) | [分配支付令](office_cases/blind-2/AS-003/input/scans/) | [历史指令纠正](office_cases/blind-3/AS-003/input/scans/) |

## 生成、运行与离线核验

在仓库根目录执行。生成命令复制与题目定义匹配的冻结像素，并创建独立的私有判分键。首次运行在新目录登记；同一登记可以续跑已排定场次。默认三模型各跑两次，已落盘评分供审计和报告直接读取。

```sh
python3 benchmark/run.py generate blind-1 AS-001 /tmp/v15-img-case
python3 benchmark/run.py oracle blind-1 AS-001 /tmp/v15-img-reference
python3 benchmark/run.py generate-set /tmp/v15-img-cases
python3 benchmark/run.py panel /tmp/v15-img-cases /tmp/v15-img-runs --jobs 3
python3 -B benchmark/v15/image_panel.py /tmp/v15-img-cases /tmp/v15-img-runs --audit
```

题目定义在 [visual_tasks.py](visual_tasks.py) 和三个领域的 visual 模块中。[卷宗渲染器](office_scans.py) 生成带仿手写批注的 RGB 页面，并检查 PNG 内容块与校验码。改变卷面后用 [visual_case.build](visual_case.py) 的 `render=True` 更新相应主卷及像素清单。渲染需要 Pillow、手写字体、LibreOffice 与 Poppler；复用冻结 PNG 可以跳过渲染。[模型运行器](image_panel.py) 记录实际启动图像的顺序和指纹；[文档与动作评分](visual_grading.py)、[归档及整场评分](image_assessment.py) 保存每项判断。

正式场次存放在 `office_results/20261124_scans/`。同级的 `20261124_scans_qualification/` 收录参考解、候选工具的满分对照、开发实测与视觉通道探针。使用 Pillow、LibreOffice、Poppler 和文档工具的 `render_docx.py` 可从已存 Word 重建预览；报告生成器只读模型作答和原始评分。

```sh
python3 -B benchmark/v15/render_image_outputs.py benchmark/v15/office_results/20261124_scans /tmp/v15-image-pages --renderer /path/to/render_docx.py
python3 -B benchmark/v15/image_results.py benchmark/v15/office_results/20261124_scans
python3 -B benchmark/v15/image_report.py benchmark/v15/office_results/20261124_scans /tmp/v15-image-pages
```

## 历史材料

- [Word 版逐题 HTML](../reports/v15_逐题原始材料.html) · [2026-11-23 结果](office_results/20261123/RESULTS.md) · [协议](OFFICE_PROTOCOL.md)。该版向模型提供可读的 Word 业务卷宗和一张样表图。正式面板含 54 份作答，其中一份来自登记的同条件技术补测。其冻结运行器会核对构建脚本、评分器和题包文件清单；使用 Git 标签 `v15-office-20261123` 的独立检出复核该版。
- [原版业务台账逐题 HTML](../reports/v15_改版前_逐题原始材料.html) · [原始结果](RESULTS.md) · [原始协议](PROTOCOL.md)。[冻结登记](qualification/registration.json) 和[模型场次](trials/)保留 9 道正式题和 3 道开发题、共 41 场实测，原版每题还有 5 次参考运行。`python3 benchmark/run.py audit` 复核场次，`python3 benchmark/run.py effects` 显示业务后果。
