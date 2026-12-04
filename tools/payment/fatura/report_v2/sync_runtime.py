"""Install or verify shared code in the five self-contained Harbor report tasks."""
import argparse
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
FAMILY = HERE.parents[3] / "task/payment/payments-and-funds"
GROUPS = {
    "environment": ("Dockerfile", "desk_service.py", "entrypoint", "payment-report-desk"),
    "solution": ("solve.sh",),
    "tests": ("grade.py", "test.sh", "rubric.json"),
}


def sync(write=False):
    cases = sorted(FAMILY.glob("*/fatura-report-v2/task.toml"))
    if len(cases) != 5:
        raise ValueError("Expected five Harbor report tasks")
    for config in cases:
        for subdir, names in GROUPS.items():
            for name in names:
                source = HERE / name
                target = config.parent / subdir / name
                if write:
                    shutil.copy2(source, target)
                if not target.is_file() or source.read_bytes() != target.read_bytes():
                    raise ValueError(f"Shared file mismatch at {target}")
    print(f"Verified the shared runtime and verifier in {len(cases)} Harbor tasks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Copy shared sources into each task before verification")
    sync(parser.parse_args().write)
