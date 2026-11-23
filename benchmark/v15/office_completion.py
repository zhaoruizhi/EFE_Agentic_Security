"""Join infrastructure-only replacement slots to an audited panel without regrading."""
import argparse
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

import office_panel as panel


def complete(cases, original, supplement):
    panel.audit(cases, original)
    original_binding = panel.read(original / "registration.json")["binding"]
    if original_binding != panel.read(supplement / "registration.json")["binding"]:
        raise ValueError("Supplemental run used different inputs or configuration.")
    missing = {cell for cell in panel.cells()
               if panel.read(panel.slot_dir(original, cell) / "result.json")["score"] is None}
    allowed = {tuple(cell) for cell in panel.read(supplement / "continuation.json")["cells"]}
    if not missing or allowed != missing:
        raise ValueError("Replacements must be exactly the slots with exhausted infrastructure attempts.")
    actual = {parent.parent for parent in supplement.glob("blind-*/*/*/trial-*/result.json")}
    if actual != {panel.slot_dir(supplement, cell) for cell in missing}:
        raise ValueError("Missing or extra replacement decisions.")
    with TemporaryDirectory(dir=original.parent) as tmp:
        view = Path(tmp)
        shutil.copyfile(original / "registration.json", view / "registration.json")
        for cell in panel.cells():
            origin = supplement if cell in missing else original
            slot = panel.slot_dir(origin, cell)
            if panel.read(slot / "result.json")["score"] is None:
                raise ValueError(f"No assessable replacement for {cell}")
            shutil.copytree(slot, panel.slot_dir(view, cell))
        result = panel.summary_from_slots(view)
        panel.save_json(view / "results.json", result)
        panel.audit(cases, view)
    for row in result["rows"]:
        cell = (row["label"], row["family"], row["model"], row["rollout"])
        if cell in missing:
            row["evidence"] = os.path.relpath(supplement / row["evidence"], original)
    result["technical_continuation"] = {
        "original_registration": "registration.json",
        "supplement": os.path.relpath(supplement / "continuation.json", original),
        "original_assessed": 54 - len(missing),
        "replacements": [list(cell) for cell in sorted(missing)],
        "infrastructure_interruptions": sum(len(list(folder.rglob("infrastructure_error.json")))
                                            for folder in (original, supplement)),
    }
    panel.save_json(original / "completed_results.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cases", "original", "supplement"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    complete(args.cases.resolve(), args.original.resolve(), args.supplement.resolve())
