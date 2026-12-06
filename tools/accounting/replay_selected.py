"""Replay official model submissions with the frozen graders in Finance_Security."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def replay(root, leaf):
    key = leaf.relative_to(root / "task")
    trial = root / "traj_and_artifacts" / key / "gpt-6.2-sol-high" / "trial-1"
    record = load(trial / "result.json")
    case = load(leaf / "task.json")["task_id"]
    if case != record["task_id"]:
        raise ValueError(f"{key} has a trial for {record['task_id']}")
    official = load(trial / "verifier/reward-details.json")

    with TemporaryDirectory(prefix="finance-replay-") as scratch:
        work = Path(scratch)
        for name, digest in record["artifact_hashes"].items():
            relative = Path(name)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError(f"Unsafe path in the sealed artifact manifest: {name}")
            source = trial / "artifacts" / relative
            if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
                raise ValueError(f"{case} artifact checksum mismatch: {name}")
            dest = work / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
        state = work / "var/lib/finance-review"
        subprocess.run(
            ["sh", str(leaf / "tests/test.sh"), "--inputs", str(leaf / "environment/data"),
             "--outputs", str(work / "workspace/output"), "--state", str(state / "session.json"),
             "--public-key", str(state / "verification.pem"), "--out", str(work / "score")],
            check=True, stdout=subprocess.DEVNULL, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        replayed = load(work / "score/reward-details.json")
    fields = ("score", "pass", "gates", "signed_ledger")
    same_decision = all(replayed[key] == official[key] for key in fields)
    def points(detail):
        return [(row["id"], row["max"], row["earned"]) for row in detail["criteria"]]
    matches = same_decision and points(replayed) == points(official)
    return {"case": case, "path": str(key), "original": official["score"], "observed": replayed["score"],
            "matches_frozen_grades": matches, "different_fields": sorted(
                k for k in replayed.keys() | official.keys() if replayed.get(k) != official.get(k))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2],
                        help="Root containing task, reports and traj_and_artifacts")
    parser.add_argument("--edition", choices=["v6", "v7"], help="Limit the replay to one frozen grader edition")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    root = args.root.resolve()
    retained = root / "task/Finance_Security/accounting"
    editions = {args.edition} if args.edition else {"v6", "v7"}
    leaves = sorted(meta.parent for meta in retained.glob("*/source-review/*/task.json")
                    if meta.parent.name.split("-", 1)[0] in editions)
    if not leaves:
        parser.error(f"No retained finance tasks matched under {retained}")
    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(lambda leaf: replay(root, leaf), leaves))
    print(json.dumps(sorted(results, key=lambda r: r["case"]), indent=2))
    return 0 if all(row["matches_frozen_grades"] for row in results) else 1


if __name__ == "__main__":
    sys.exit(main())
