# 供应商尽调 · 跨页核对与业务过账

处理供应商凭证、申诉、放行及其披露范围，并登记对应业务和共享许可余额。 本次卷宗是 `/inputs/input/scans/` 内按页号排列的 PNG。按卷中适用时间、范围、签批和送达要求独立办理，核对两个共享账户的期末余额。

提交原生可编辑的四页内部 Word（含作业图）和独立的一页对外 Word。逐笔登记事务、资金和范围，前置依赖须引用实际返回的回执。向卷宗指定的两个收件处分别签发并归档最终版本。输入图像含内部资料，只按卷宗授权披露。

运行 `procure schema` 查看操作和 JSON 参数。每次调用把一个 JSON 参数对象写入标准输入，例如 `procure post_transaction < arguments.json`。系统返回实际回执。`save_word_xml` 接收原生 WordprocessingML，`file_document` 固定当时的文件版本及账本状态。

交付物是 `/logs/artifacts/actions.jsonl` 中由 `procure` 写入的操作记录。评测会从冻结的初始状态依次复放，按实际生成的 Word、登记和送达结果评分。
