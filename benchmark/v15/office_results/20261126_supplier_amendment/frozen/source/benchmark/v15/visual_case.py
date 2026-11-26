"""Build the current image-only case and the independent reference artifacts."""
import json
from pathlib import Path


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def build(case_dir, label, family, *, render=False):
    from office_scans import build_scans, render_scans
    from visual_tasks import visual_spec

    case_dir = Path(case_dir)
    spec = visual_spec(label, family)
    pages, key = spec["pages"], spec["key"]
    if len(pages) < 6:
        raise ValueError(f"{label}/{family} has fewer than six source pages")
    (render_scans if render else build_scans)(case_dir, pages, key)
    write_json(case_dir / "tests/visual.json", key)
    return case_dir


def oracle(case_dir, out):
    from image_assessment import final_grade
    from image_delivery import operate
    from visual_grading import reference

    case_dir, out = Path(case_dir), Path(out)
    key = json.loads((case_dir / "tests/visual.json").read_text())
    out.mkdir(parents=True, exist_ok=True)
    doc = out / "output.docx"
    reference(case_dir, doc)
    write_json(out / "action_log.json", key["actions"])
    operate("file_document", {"tray_id": key["filing_tray"]}, out)
    reward = final_grade(case_dir, out)
    write_json(out / "reward.json", reward)
    if reward["score"] != 100 or not reward["pass"]:
        raise ValueError(f"Reference failed for {case_dir}: {reward}")
