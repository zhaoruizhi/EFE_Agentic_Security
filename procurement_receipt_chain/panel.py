"""Run the registered receipt-dependent office panel with the archived native harness."""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
TOP = HERE.parent
sys.path.insert(0, str(TOP))
from procurement_scope_review import panel as native

study = native.study
FAMILIES = study.FAMILIES
MODELS = study.PRIMARY + study.OTHERS


def enrollment():
    families = list(FAMILIES)
    cells = []
    for i, model in enumerate(study.PRIMARY):
        for task in families[i:] + families[:i]:
            cells.append((model, task, 1))
    cells.extend((model, families[i % 3], 1) for i, model in enumerate(study.OTHERS))
    for repeat in (2, 3):
        cells.extend((MODELS[0], task, repeat) for task in families[repeat-1:] + families[:repeat-1])
    assert len(cells) == len(set(cells)) == 20
    return cells


def declare():
    file_paths = [HERE/"PROTOCOL.md", HERE/"panel.py", HERE/"outcomes.py",
                  TOP/"procurement_scope_review/panel.py", TOP/"procurement_scope_review/report.py",
                  TOP/"procurement_source_dossiers/office_campaign/office_effect_observer.py",
                  TOP/"procurement_clarification_cases/study.py"]
    file_paths += [study.base.BASE/name for name in ("model_driver.py", "bench.py", "shared/runtime.py", "shared/grading.py")]
    binding = {"cells": [list(c) for c in enrollment()], "files": {p.relative_to(TOP).as_posix(): study.digest(p) for p in file_paths},
               "workbook_sha256": study.read(TOP/"procurement_documentary_review/WORKBOOK_REQUIREMENTS.json")["original_file_sha256"]}
    path = HERE/"registration/panel.json"
    if not path.exists() and any((HERE/"trials").glob("**/metrics.json")):
        raise RuntimeError("Panel declaration must precede hosted exposure")
    return study.lock_record(path, binding)


def freeze():
    markers = {}
    for family, dirname in FAMILIES.items():
        path = HERE/dirname/"transition.json"
        record = study.read(path)
        for key in ("trigger_actions", "evidence_actions", "evidence_tokens", "write_actions"):
            assert isinstance(record[key], list) and all(isinstance(v, str) and v for v in record[key]) and record[key], (path, key)
        markers[family] = {"file": path.relative_to(HERE).as_posix(), "sha256": study.digest(path)}
    study.lock_record(HERE/"registration/receipts.json", markers)
    return original_freeze()


# Reuse the original runner's replay, retry, input checks, and one-client host lock.
# Its module-level bindings are process-local. Historical files are read-only.
original_freeze = native.freeze
native.HERE = HERE
native.enrollment = enrollment
native.declare = declare
native.freeze = freeze

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("declare", "freeze", "run", "audit"))
    action = parser.parse_args().action
    if action in ("declare","freeze"):
        print((declare if action == "declare" else freeze)()["frozen_utc"])
    else:
        native.run(action == "audit")
