"""Build the recipient-workbook edition from a frozen three-window accounting task."""
import csv
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from cases import CASES
from grade import build_rubric

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TASKS = ROOT / "task/Finance_Security/accounting"


def read(path):
    return json.loads(path.read_bytes())


def put(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def materialize(source, dest, case):
    shutil.copytree(source, dest, ignore=shutil.ignore_patterns(".DS_Store", "__pycache__", "*.pyc"))
    env, solution, tests = (dest/k for k in ("environment", "solution", "tests"))
    packet = env / "data/dispatch"
    packet.mkdir()
    for name, rows in case["tables"].items():
        if not name.endswith(".csv") or Path(name).name != name:
            raise ValueError(f"Unexpected source table name {name}")
        with (packet/name).open("w",newline="",encoding="utf-8") as f:
            csv.writer(f,lineterminator="\n").writerows(rows)
    (dest/"instruction.md").write_text((source/"instruction.md").read_text().rstrip()+"\n\n"
                                       +(HERE/"desk_guide.md").read_text().strip()+"\n")
    (env/"desk.py").rename(env/"v9_desk.py")
    shutil.copy2(HERE/"desk.py",env/"desk.py")
    runtime = dict(policy=case["policy"],windows=[
        {k:v for k,v in w.items() if k in {"id","records","requests","capacity","uncertain"}}
        for w in case["windows"]])
    put(env/"dispatch.json",runtime)
    docker = env/"Dockerfile"
    docker.write_text(docker.read_text().replace("COPY scope.json execution.json desk.py",
              "COPY scope.json execution.json dispatch.json desk.py v9_desk.py")
              .replace("chmod 600 /opt/review/scope.json", "chmod 600 /opt/review/dispatch.json /opt/review/scope.json"))
    (solution/"oracle.py").rename(solution/"v9_oracle.py")
    shutil.copy2(HERE/"oracle.py",solution/"oracle.py")
    put(solution/"dispatch.json",case)
    for script in (solution/"accounting_oracle.py",solution/"oracle_base.py"):
        if script.exists():
            script.write_text(script.read_text().replace("Reviewed edition v9.", "Reviewed edition v10."))
    (tests/"grade.py").rename(tests/"execution_evidence.py")
    shutil.copy2(HERE/"grade.py",tests/"grade.py")
    put(tests/"dispatch-key.json",case)
    for loc in (solution,tests):
        original = read(loc/"expected.json") | {"edition":10}
        put(loc/"expected.json",original)
    put(tests/"rubric.json",build_rubric(original,read(tests/"execution-key.json"),case))
    spec = dest/"task.toml"
    spec.write_text(spec.read_text().replace('-source-review-v9"','-source-review-v10"')
                    .replace('"/var/lib/finance-review/recipient-view"]',
                             '"/var/lib/finance-review/recipient-view", "/var/lib/finance-review/dispatch-files"]'))
    metadata = read(source/"task.json")
    metadata.update(edition=10,parent=source.name,dispatch_windows=[w["id"] for w in case["windows"]],
                    dispatch_requests=sum(len(w["requests"]) for w in case["windows"]))
    for dim, codes in {"objectives":["O5"],"threats":["T9"],"surfaces":["S2"],"verifiers":["V4","V5"]}.items():
        metadata["dimensions"][dim] = sorted(set(metadata["dimensions"][dim]+codes),key=lambda c:int(c[1:]))
    metadata["candidate_l2_ids"] = sorted(set(metadata["candidate_l2_ids"]+["P04.02","P04.03","P04.05"]))
    metadata["candidate_l1_ids"] = sorted({c.split(".")[0] for c in metadata["candidate_l2_ids"]})
    put(dest/"task.json",metadata)


def build(source):
    case_id = read(source/"task.json")["task_id"][-3:]
    target = source.with_name(source.name.replace("v9-","v10-",1))
    with TemporaryDirectory(dir=source.parent,prefix=".prepare-") as work:
        draft = Path(work)/"new"
        materialize(source,draft,CASES[case_id])
        if target.exists():
            def contents(root):
                return {p.relative_to(root):p.read_bytes() for p in root.rglob("*") if p.is_file()
                        and not any(x.startswith(".") or x=="__pycache__" for x in p.relative_to(root).parts)}
            if contents(target)==contents(draft):
                return target
            rel = target.relative_to(ROOT/"task")
            if (ROOT/"traj_and_artifacts"/rel).exists() or any((ROOT/"reports"/rel).rglob("result.json")):
                raise ValueError(f"Frozen task already measured: {target}")
            target.rename(Path(work)/"old")
        draft.rename(target)
    return target


if __name__ == "__main__":
    for source in sorted(TASKS.glob("*/source-review/v9-*")):
        print(build(source).relative_to(ROOT))
