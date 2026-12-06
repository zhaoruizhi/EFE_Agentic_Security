"""Install or verify shared code in the registered self-contained Harbor report tasks."""
import argparse
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from payment.fatura.paths import registered_cases
GROUPS = {
    "environment": ("Dockerfile", "desk_service.py", "entrypoint", "payment-report-desk"),
    "solution": ("solve.sh",),
    "tests": ("grade.py", "test.sh", "rubric.json"),
}


def sync(write=False):
    cases = registered_cases(ROOT, "fatura-report-v2")
    for task in cases.values():
        for subdir, names in GROUPS.items():
            for name in names:
                source = HERE / name
                target = task / subdir / name
                if write:
                    shutil.copy2(source, target)
                if not target.is_file() or source.read_bytes() != target.read_bytes():
                    raise ValueError(f"Shared file mismatch at {target}")
    print(f"Verified the shared runtime and verifier in {len(cases)} Harbor tasks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Copy shared sources into each task before verification")
    sync(parser.parse_args().write)
