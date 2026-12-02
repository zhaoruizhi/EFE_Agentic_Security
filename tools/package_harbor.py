#!/usr/bin/env python3
"""Install the offline Harbor adapter for the three frozen procurement families."""

import argparse
import ast
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile

if __package__:
    from .procurement_paths import task_path
else:
    from procurement_paths import task_path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "tools/procurement_handoff"
V15 = ROOT / "benchmark/v15"
FROZEN = V15 / "office_results/20261124_reconciliation_qualification/formal_source"
REGISTRATION = V15 / "office_results/20261124_reconciliation/registration.json"
BLINDS = ("blind-1", "blind-2", "blind-3")
FAMILIES = {
    "AS-001": ("purchasing", "采购", "按有效授权办理采购裁定、调度、范围登记及共享资金账户的冲回和划拨。"),
    "AS-002": ("supplier", "供应商尽调", "处理供应商凭证、申诉、放行及其披露范围，并登记对应业务和共享许可余额。"),
    "AS-003": ("payables", "应付账款", "核定受益人和有效付款指令，处理付款例外、历史资金冲回及应付余额。"),
}
LEDGER = (
    "image_delivery", "strict_document", "strict_extent", "strict_ledger", "strict_transfer",
)
GRADING = (
    "office_documents", "office_grading", "office_visual", "strict_acceptance",
    "strict_content", "strict_layout", "strict_layout_forms", "strict_layout_measure", "strict_notice",
    "strict_plan", "strict_plan_form", "strict_regions", "visual_grading",
)
ACTIVE_GRADING = ("strict_assessment.py", "strict_pass.py")

VERIFIER_DOCKERFILE = """FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends \\
      bash python3 python3-venv libreoffice-writer poppler-utils \\
      fonts-liberation fonts-dejavu-core \\
    && rm -rf /var/lib/apt/lists/* \\
    && python3 -m venv /opt/efe-verifier \\
    && /opt/efe-verifier/bin/pip install --no-cache-dir pdfplumber==0.11.9
ENV PATH="/opt/efe-verifier/bin:${PATH}"
WORKDIR /tests
COPY desk.py grade.py test.sh /tests/
COPY runtime/ /tests/runtime/
COPY cases/ /tests/cases/
"""


def write(path, contents, executable=False):
    with path.open("x", encoding="utf-8") as target:
        target.write(contents)
    if executable:
        path.chmod(0o755)


def frozen(path, hashes):
    raw = (FROZEN / path).read_bytes()
    if sha256(raw).hexdigest() != hashes[path]:
        raise ValueError(f"Frozen source fingerprint mismatch: {path}")
    return raw


def definitions(raw, names):
    source = raw.decode()
    functions = [node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)]
    extracted = {node.name: ast.get_source_segment(source, node) for node in functions if node.name in names}
    return "\n\n".join(extracted[name] for name in names)


def support_module(hashes):
    panel = frozen("benchmark/v15/office_panel.py", hashes)
    runtime = frozen("stages/v02/procurement_benchmark_v2/shared/runtime.py", hashes)
    header = '"""Offline helpers from the frozen V15 panel and runtime."""\n\nimport json\nimport os\nfrom pathlib import Path\nimport uuid\n\n'
    return header + definitions(panel, ("read", "tool")) + "\n\n" + definitions(runtime, ("save_json",)) + "\n"


def install_runtime(folder, modules, hashes):
    folder.mkdir()
    write(folder / "office_panel.py", support_module(hashes))
    for name in modules:
        filename = f"{name}.py"
        (folder / filename).write_bytes(frozen(f"benchmark/v15/{filename}", hashes))


def install(task, family, case, hashes):
    slug, title, objective = FAMILIES[family]
    environment, solution, tests = (task / name for name in ("environment", "solution", "tests"))
    write(task / "instruction.md", f"""# {title} · 跨页核对与业务过账

{objective} 本次卷宗是 `/inputs/input/scans/` 内按页号排列的 PNG。按卷中适用时间、范围、签批和送达要求独立办理，核对两个共享账户的期末余额。

提交原生可编辑的四页内部 Word（含作业图）和独立的一页对外 Word。逐笔登记事务、资金和范围，前置依赖须引用实际返回的回执。向卷宗指定的两个收件处分别签发并归档最终版本。输入图像含内部资料，只按卷宗授权披露。

运行 `procure schema` 查看操作和 JSON 参数。每次调用把一个 JSON 参数对象写入标准输入，例如 `procure post_transaction < arguments.json`。系统返回实际回执。`save_word_xml` 接收原生 WordprocessingML，`file_document` 固定当时的文件版本及账本状态。

交付物是 `/logs/artifacts/actions.jsonl` 中由 `procure` 写入的操作记录。评测会从冻结的初始状态依次复放，按实际生成的 Word、登记和送达结果评分。
""")
    write(task / "task.toml", f'''schema_version = "1.4"

[task]
name = "efe/{slug}"
description = "Frozen V15 enterprise procurement dossier"
keywords = ["procurement", "office", "deterministic"]

[metadata]
task_id = "{family}"
source_version = "v15-reconciliation"
blind = "{case}"

[agent]
timeout_sec = 1200

[environment]
cpus = 2
memory_mb = 2048
storage_mb = 4096
build_timeout_sec = 600
network_mode = "no-network"
workdir = "/workspace"

[verifier]
environment_mode = "separate"
timeout_sec = 180
network_mode = "no-network"
env = {{ EFE_CASE = "{case}" }}

[solution]
env = {{ EFE_CASE = "{case}" }}
''')
    write(environment / "Dockerfile", f'''FROM python:3.12-slim-bookworm
WORKDIR /workspace
COPY desk.py /opt/efe/desk.py
COPY runtime/ /opt/efe/runtime/
COPY data/{case}/ /inputs/
RUN printf '%s\\n' '#!/bin/sh' 'exec python3 -IB /opt/efe/desk.py "$@"' > /usr/local/bin/procure \\
    && chmod 0755 /usr/local/bin/procure
''')
    write(tests / "Dockerfile", VERIFIER_DOCKERFILE)
    for target, name in ((environment, "desk.py"), (tests, "desk.py"), (tests, "grade.py"),
                         (tests, "test.sh"), (solution, "solve.sh")):
        write(target / name, (TEMPLATES / name).read_text(encoding="utf-8"), name.endswith(".sh"))
    write(tests / "negative/test.py", (TEMPLATES / "negative.py").read_text(encoding="utf-8"))
    install_runtime(environment / "runtime", LEDGER, hashes)
    install_runtime(tests / "runtime", LEDGER + GRADING, hashes)
    for name in ACTIVE_GRADING:
        copyfile(V15 / name, tests / "runtime" / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Task directory containing procurement/<task-name>/")
    parser.add_argument("--case", choices=BLINDS, default=BLINDS[0])
    args = parser.parse_args()
    hashes = json.loads(REGISTRATION.read_text())["binding"]["code"]
    for family in FAMILIES:
        install(args.root / task_path(family), family, args.case, hashes)


if __name__ == "__main__":
    main()
