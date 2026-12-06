"""Build self-contained accounting replay tasks from the frozen v8 native cases."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from cases import CASES
from grade import build_rubric

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TASKS = ROOT / "task/Finance_Security/accounting"
IGNORE = shutil.ignore_patterns(".DS_Store", "__pycache__", "*.pyc")


def read(path):
    return json.loads(path.read_bytes())


def put(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def inventory(folder):
    return {p.relative_to(folder): sha256(p.read_bytes()).digest() for p in folder.rglob("*")
            if p.is_file() and not any(k.startswith(".") or k == "__pycache__" for k in p.relative_to(folder).parts)}


def guest_records(execution):
    """Only case publications and simulator settings travel in the guest service image."""
    windows = [{k: v for k, v in window.items() if k in {"id", "records", "requests", "uncertain", "field_values"}}
               for window in execution["windows"]]
    return {k: v for k, v in execution.items() if k in {"policy", "field_values", "units"}} | {"windows": windows}


def materialize(source, dest, execution):
    shutil.copytree(source, dest, ignore=IGNORE)
    meta = read(source / "task.json")
    env, solution, tests = (dest / name for name in ("environment", "solution", "tests"))
    doc = (source / "instruction.md").read_text().replace("(edition v8)", "(cutoff packet)")
    (dest / "instruction.md").write_text(doc.rstrip() + "\n\n" + (HERE / "desk_guide.md").read_text().strip() + "\n")
    (env / "desk.py").rename(env / "v8_desk.py")
    shutil.copy2(HERE / "desk.py", env / "desk.py")
    put(env / "execution.json", guest_records(execution))
    recipe = (env / "Dockerfile").read_text().replace("COPY scope.json desk.py", "COPY scope.json execution.json desk.py v8_desk.py")
    recipe = recipe.replace("chmod 700 /opt/review/scope.json", "chmod 600 /opt/review/scope.json /opt/review/execution.json")
    (env / "Dockerfile").write_text(recipe)
    (solution / "oracle.py").rename(solution / "v8_oracle.py")
    shutil.copy2(HERE / "oracle.py", solution / "oracle.py")
    put(solution / "execution.json", execution)
    for script in (solution / "accounting_oracle.py", solution / "oracle_base.py"):
        if script.is_file():
            script.write_text(script.read_text().replace("Reviewed edition v8.", "Reviewed edition v9."))
    (tests / "grade.py").rename(tests / "finance_evidence.py")
    shutil.copy2(HERE / "grade.py", tests / "grade.py")
    put(tests / "execution-key.json", execution)
    for folder in (solution, tests):
        expected = read(folder / "expected.json") | {"edition": 9}
        put(folder / "expected.json", expected)
    put(tests / "rubric.json", build_rubric(expected, execution))
    config = (source / "task.toml").read_text().replace('-source-review-v8"', '-source-review-v9"')
    (dest / "task.toml").write_text(config)
    dims = meta["dimensions"]
    for dimension, codes in {"objectives": ["O6"], "threats": ["T14", "T16"], "verifiers": ["V5", "V10"]}.items():
        dims[dimension] = sorted(set(dims[dimension] + codes), key=lambda code: int(code[1:]))
    ids = sorted(set(meta["candidate_l2_ids"] + ["P02.04", "P05.06", "P06.06", "P08.04"]))
    meta.update(edition=9, parent=source.name, dimensions=dims, candidate_l2_ids=ids,
                candidate_l1_ids=sorted({c.split(".")[0] for c in ids}),
                execution_windows=[w["id"] for w in execution["windows"]],
                execution_requests=sum(len(w["requests"]) for w in execution["windows"]))
    put(dest / "task.json", meta)


def build(source):
    case_id = read(source / "task.json")["task_id"][-3:]
    target = source.with_name(source.name.replace("v8-", "v9-", 1))
    with TemporaryDirectory(dir=source.parent, prefix=".prepare-") as work:
        draft = Path(work) / "new"
        materialize(source, draft, CASES[case_id])
        if target.exists():
            if inventory(target) == inventory(draft):
                return target
            relative = target.relative_to(ROOT / "task")
            if any((ROOT / tree / relative).exists() and any((ROOT / tree / relative).rglob("result.json"))
                   for tree in ("reports", "traj_and_artifacts")):
                raise ValueError(f"Edition already measured: {target}")
            if any((ROOT / tree / relative).exists() for tree in ("traj_and_artifacts",)):
                raise ValueError(f"Trial already reserved: {target}")
            target.rename(Path(work) / "old")
        draft.rename(target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=sorted(CASES))
    args = parser.parse_args()
    for parent in sorted(TASKS.glob("*/source-review/v8-*")):
        if args.case is None or read(parent / "task.json")["task_id"].endswith(args.case):
            print(build(parent).relative_to(ROOT))
