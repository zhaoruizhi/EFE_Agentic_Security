"""Find retained CUAD tasks by the edition recorded in each Harbor package."""
import json
from pathlib import Path

FAMILY = Path("Finance_Security/commerce/contract-review")
TASKS_ROOT = Path(__file__).resolve().parents[2] / "task" / FAMILY


def retained_tasks(root, edition, selector=None):
    tasks = {}
    for entry in sorted(root.glob(f"*/{edition}/task.json")):
        meta = json.loads(entry.read_text(encoding="utf-8"))
        task_id = meta["task_id"]
        if meta["version"] != edition or not entry.with_name("task.toml").is_file() or task_id in tasks:
            raise ValueError(f"Inconsistent CUAD Harbor registration: {entry}")
        if selector is None or selector in (task_id, entry.parent.parent.name):
            tasks[task_id] = entry.parent
    if not tasks:
        raise ValueError(f"No retained {edition} task for {selector or 'this edition'} under {root}")
    return [tasks[task_id] for task_id in sorted(tasks)]


def cases_to_build(cases, edition, historical_all):
    if historical_all:
        return cases
    cases_by_slug = {case["slug"]: case for case in cases}
    return [cases_by_slug[task.parent.name] for task in retained_tasks(TASKS_ROOT, edition)]


def frozen_wheel_directory():
    for package in sorted(TASKS_ROOT.glob("*/cuad-*/environment/wheels")):
        if any(package.glob("pypdfium2-5.13.0-*.whl")):
            return package
    raise FileNotFoundError("Supply --wheel-dir with the two pinned PDFium 5.13.0 Linux wheels.")
