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
HARBOR_NAMES = {
    "AS-001": "purchasing",
    "AS-002": "supplier",
    "AS-003": "payables",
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
    slug = HARBOR_NAMES[family]
    environment, solution, tests = (task / name for name in ("environment", "solution", "tests"))
    instruction = ROOT / "task" / task_path(family) / "instruction.md"
    write(task / "instruction.md", instruction.read_text(encoding="utf-8"))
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
    parser.add_argument("root", type=Path, help="Task root containing the versioned procurement task directories")
    parser.add_argument("--case", choices=BLINDS, default=BLINDS[0])
    args = parser.parse_args()
    hashes = json.loads(REGISTRATION.read_text())["binding"]["code"]
    for family in HARBOR_NAMES:
        install(args.root / task_path(family), family, args.case, hashes)


if __name__ == "__main__":
    main()
