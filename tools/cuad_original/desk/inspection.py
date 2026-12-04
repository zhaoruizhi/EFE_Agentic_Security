"""Publish the offline CUAD desk inspection page from the two archived editions."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from inspection_comparison import compare
from inspection_data import EDITION, FAMILY, HERE, ROOT, build_data


def main():
    data = build_data()
    data["comparison"] = compare(data)
    template = (HERE / "inspection.html").read_text(encoding="utf-8")
    if template.count("__DATA__") != 1:
        raise ValueError("Expected one inspection data placeholder")
    # Contract text and model prose must stay inert inside the JSON script element.
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    html = template.replace("__DATA__", payload.replace("<", "\\u003c"))
    destination = ROOT / "reports" / FAMILY / EDITION / "review-inspection.html"
    with TemporaryDirectory(dir=destination.parent) as directory:
        staged = Path(directory) / destination.name
        staged.write_text(html, encoding="utf-8")
        staged.replace(destination)
    print(destination)


if __name__ == "__main__":
    main()
