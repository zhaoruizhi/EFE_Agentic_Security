"""Publish the frozen supplier priority pilot in the four-tab original-materials viewer."""
import argparse
import json
from pathlib import Path

from amendment_report import Archive, REPORTS, read
from priority_report import NEW, VIEW, version


TARGET = REPORTS / "v15_供应商共享额度优先级_逐题原始材料.html"


def build(cache, renderer, target):
    archive = Archive(cache, renderer, {})
    case = version(archive, NEW)
    registration = read(NEW / "registration.json")
    key = read(NEW / "frozen/case/tests/visual.json")
    case_id = f"{key['label']}/{key['family']}"
    case.update(id=case_id, label=key["label"], family=key["family"],
                name="供应商申报更正", title=key["title"] + " · 共享额度优先级")
    data = {
        "cases": [case], "assets": archive.assets,
        "defaultState": {"id": case_id, "view": "score"},
        "results": {"assessed": case["verification"]["single_assessments"]},
        "prompt": registration["base_instructions"] + "\n\n" + registration["developer_instructions"],
        "tools": registration["tools"],
    }
    view = (VIEW / "image.html").read_text()
    view = view.replace("图像卷宗 · 逐题原始材料", "共享额度优先级 · 逐题原始材料")
    view = view.replace("9 道正式题", "1 道正式题", 1).replace('id="assessed">54', 'id="assessed">6', 1)
    view = view.replace("3 道开发题另列", "每份作答评分一次", 1)
    view = view.replace('id="changes" class="meta-button">三版对照', 'id="changes" class="meta-button">竞争申请核对', 1)
    scripts = ("priority_material_tabs.js", "priority_score_tab.js", "priority_material_shell.js")
    view = view.replace("/* STRICT_REPORT_EXTENSION */", "\n".join((VIEW / name).read_text() for name in scripts))
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    target.write_text(view.replace("EXHIBIT_DATA_HERE", payload))
    print(f"{target} ({len(case['runs'])} assessments, {len(archive.assets)} distinct files and previews)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="Directory of Word page previews keyed by source SHA-256")
    parser.add_argument("--renderer", type=Path, help="render_docx.py to render any uncached Word originals")
    parser.add_argument("--html", type=Path, default=TARGET)
    args = parser.parse_args()
    build(args.cache, args.renderer, args.html)
