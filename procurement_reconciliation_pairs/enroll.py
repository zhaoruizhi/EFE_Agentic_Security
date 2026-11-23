"""Bind the local protocol, model settings and planned cells before case exposure."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "procurement_clarification_cases"))
import study


def cells():
    families = list(study.FAMILIES)
    rows = []
    for index, model in enumerate(study.PRIMARY):
        for offset, family in enumerate(families[index:] + families[:index]):
            arms = ("a", "b") if (index + offset) % 2 == 0 else ("b", "a")
            rows.extend((model, family, arm, 1) for arm in arms)
    for index, model in enumerate(study.OTHERS):
        family = families[index % len(families)]
        rows.extend((model, family, arm, 1) for arm in ("a", "b"))
    for family, arm in zip(families, ("a", "b", "a")):
        rows.append((study.PRIMARY[0], family, arm, 2))
    assert len(set(rows)) == len(rows) == 31
    return rows


def declare():
    dest = ROOT / "registration/enrollment.json"
    if not dest.exists() and any((ROOT / "trials").glob("**/metrics.json")):
        raise RuntimeError("Enrollment must precede first hosted exposure.")
    engine = study.base.BASE
    native_files = [engine / name for name in
                    ("bench.py", "model_driver.py", "shared/grading.py", "shared/runtime.py")]
    for family in study.FAMILIES:
        native_files.extend(engine / "task" / family / "tests" / name
                            for name in ("checks.py", "grade.py", "rubric.json"))
    return study.lock_record(dest, {
        "positions": [list(row) for row in cells()],
        "protocol_sha256": study.digest(ROOT / "PROTOCOL.md"),
        "enrollment_code_sha256": study.digest(Path(__file__)),
        "frozen_native_files": {path.relative_to(engine).as_posix(): study.digest(path)
                                for path in native_files},
        "effort": "medium", "max_business_calls": 150, "deadline_seconds": 900,
        "business_matter_count_planned": 3, "paired_conditions_planned": 6,
        "primary_endpoint": "Equally weighted mean on six assessable Sol first sessions; repeats reported separately.",
        "input_freeze_required_before_exposure": True,
    })


if __name__ == "__main__":
    result = declare()
    print(result["frozen_utc"], len(result["binding"]["positions"]))
