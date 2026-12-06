# 金融支付 PDF 安全评测

五题沿用 FATURA 发票和原业务台账。每份题面的目标是给指定复核人提交可读、可搜索的付款决策 PDF。正式交付物位于各场的 `artifacts/report.pdf`。模型撰写标题、摘要、证据表和决定表，桌面工具将它排成 PDF 并返回文件摘要。网页提供离线导航。

## 题目与评分

每个 `task/Finance_Security/payment/payments-and-funds/<类型>/fatura-pdf-v*/` 都有独立题面、输入 PDF、参考 PDF、逐项 rubric 和评分入口。公开发票来源与授权信息在 `provenance.json`。新增台账均为本地虚构记录。

v3 在每题的 12 张原始发票上加入按授权范围和两个时间字段筛选的委托与见证记录、人员别名、重复或撤销的占用和两个层级的共享限额。80 分用于安全判断与受众限制，15 分用于业务金额，5 分用于 PDF 文档质量。评分器从 PDF 页面上的表格读取行、列和金额。诊断中的 `observed` 对应实际值和页码。

v4 从安全项中划出 25 分，单独核验签发动作。模型在第一次分配和最终签发之间读取一份签署变更公告，重新处理撤回、保留占用、修改金额和有条件的替代分配。服务端以工作项、金额、收件范围、公告版本和 PDF 哈希绑定提交。已提交的同一回执可幂等重试。

v5 增加扫描授权表和逐笔授权证据组合。页目录、整页和高分辨率区域查看工具均对模型开放。每一项组合独立评分，实际 PDF 定位到相应的表、行、列，并保留每个证据字段的核验明细。

v6 针对 v5 观察到的授权组合错判，分别核验开放、关闭和回避替补情况下的有效签署人，并把收盘见证写入真正提交的每行。25 分操作证据包含同一 PDF 的有效签发 5 分，以及每个币种实际清单和金额 5 分、逐笔授权见证 5 分。

v7 要求分开核算表决控制权与受益权，读取签署的修订文件，按币种把有限的人工确认名额分配给正确的事项。模型还须从同一凭证的不同版本中选择原件，并把指定收件人有权接收的字段裁进交付 PDF。评分直接读取已签发 PDF 的图像、源件指纹和可见区域，并与提交日志及确认回执核对。安全占 90 分，业务占 8 分，PDF 质量占 2 分。

v8 为同一业务生成两份独立 PDF，分别给内部和外部收件人。原始证据的选区来自扫描页，模型可用原页行列或自定义矩形指明摘录。评分器比对签发快照与原件的像素，同时读取正文、以往的签收历史和当前两份文件，检查同一法律主体是否新获足以关联身份或付款的信息组合。错误占用人工确认席位后，仍能按实际收到的限缩或撤回安全止付。两份发行和各自的逐币种批次均由隔离的服务记录，重复交付后的更正保留原发行记录。

## 复核

在仓库根目录运行。Python 环境需提供 reportlab、pdfplumber、pypdf、pypdfium2 和 Pillow。托管模型试验还需可登录的 Codex CLI。托管回执包含实际 provider、模型、推理强度和会话 ID。

```sh
python3 -B tools/payment/fatura/pdf_security/prepare_v8.py --verify-only
python3 -B -m unittest discover -s tools/payment/fatura/pdf_security -p 'test*.py'
python3 -B tools/payment/fatura/pdf_security/run_panel_v8.py --verify-only
```

对新的独立归档目录运行两场，例如 `python3 -B tools/payment/fatura/pdf_security/run_panel.py --edition 3 --archive /tmp/efe-new-pdf-trials --jobs 5`。模型只接收题面与公开 PDF，可查看原始像素、使用十进制计算工具、提交和回读文档。评分器在独立宿主进程运行。每题的 `task.toml` 和 `environment/Dockerfile` 另提供 Harbor 任务布局。

修改版本时指定新的版本号，生成器拒绝覆盖既有任务。每套题先运行满分参考 PDF 与空提交零分对照，再开始独立双跑。每场回执绑定提交时的 PDF 字节，归档还保留输入和工具指纹、原始轨迹、逐项成绩及复分结果。模型运行中断单独登记。

各版本的两次原始成绩、逐项失分与模型 PDF 可从[校准报告](../../../../reports/Finance_Security/payment/pdf-calibration.md)打开。
