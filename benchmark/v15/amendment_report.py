"""Publish an offline, two-version comparison from frozen scores and original receipts."""
import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
import re

from image_report import doc_text

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REPORTS = HERE.parent / "reports"
BASELINE = REPORTS / "v15_三模型同题作答与逐项评分对照.html"
TARGET = REPORTS / "v15_供应商申报更正_中途改签前后对照.html"
PILOT = HERE / "office_results/20261126_supplier_amendment"


def read(path):
    return json.loads(path.read_bytes())


class Archive:
    def __init__(self, cache, renderer, assets):
        self.cache, self.renderer, self.assets = cache, renderer, assets
        self.documents = {}

    def put(self, path, expected=None):
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest()
        if expected is not None and digest != expected:
            raise ValueError(f"File differs from registered inventory: {path}")
        if digest not in self.assets:
            self.assets[digest] = base64.b64encode(raw).decode("ascii")
        return digest

    def file(self, path, expected=None):
        return {"hash": self.put(path, expected), "name": path.name,
                "path": path.relative_to(ROOT).as_posix()}

    def doc(self, path, ref):
        digest = ref["hash"]
        if digest not in self.documents:
            meta = self.cache / digest / "pages.json"
            if not meta.exists() and self.renderer:
                from render_image_outputs import render
                self.cache.mkdir(parents=True, exist_ok=True)
                render(path, self.cache, self.renderer)
            preview = read(meta)
            if preview["sha256"] != digest or not preview["pages"]:
                raise ValueError(f"Word preview mismatch: {path}")
            self.documents[digest] = {"text": doc_text(path), "pages": [
                self.put(meta.parent / p["name"]) for p in preview["pages"]]}
        return {**ref, **self.documents[digest]}

    def folder(self, directory, inventory):
        files = {n: self.file(directory / n, h) for n, h in inventory.items()}
        docs = {n: self.doc(directory / n, ref) for n, ref in files.items() if n.endswith(".docx")}
        return {"files": files, "docs": docs}


def build(cache, renderer, target):
    previous = BASELINE.read_text()
    archived = json.loads(re.search(r'<script type="application/json" id="payload">(.*?)</script>', previous, re.S)[1])
    old = archived["first"] + archived["second"]
    # The previous offline report identifies the actual Word/score sources for each cell.
    for run in old:
        for ref in run["files"].values():
            if sha256((ROOT / ref["path"]).read_bytes()).hexdigest() != ref["hash"]:
                raise ValueError(f"Old evidence differs: {ref['path']}")
    used = set()
    for submission in [*old, archived["gold"]]:
        used.update(f["hash"] for f in submission["files"].values())
        for doc in submission["docs"].values():
            used.add(doc["hash"])
            used.update(doc["pages"])
    used.update(f["hash"] for f in archived["scans"])
    assets = {h: archived["assets"][h] for h in sorted(used)}
    for h, encoded in assets.items():
        if sha256(base64.b64decode(encoded, validate=True)).hexdigest() != h:
            raise ValueError("Embedded baseline asset does not match its digest: " + h)
    archive = Archive(cache, renderer, assets)
    out = PILOT
    support = out.with_name(out.name + "_qualification")
    verify = read(out / "verification.json")
    if verify["assessed"] != 6 or verify["single_assessments"] != 6:
        raise ValueError("Comparison requires all six singly assessed runs.")
    manifest = read(out / "results.json")
    latest = []
    for row in manifest["rows"]:
        attempt = out / row["evidence"]
        run = archive.folder(attempt, row["files"][attempt.name])
        events = [json.loads(line) for line in (attempt / "trajectory.jsonl").read_text().splitlines()]
        run.update({k: row[k] for k in ("model", "rollout", "score", "stages", "sealed", "tool_calls", "outcome")})
        run["messages"] = [e["data"] for e in events if e["event"] == "agent_message"]
        latest.append(run)
    case = out / "frozen/case"
    scans = {stage: [archive.file(case / stage / page["path"], page["sha256"]) for page in pages]
             for stage, pages in read(case / "tests/scan_inventory.json")["stages"].items()}
    if [s["hash"] for s in scans["initial"][:37]] != [s["hash"] for s in archived["scans"]]:
        raise ValueError("The original 37 scans differ.")
    reference = support / "reference"
    gold = archive.folder(reference, read(reference / "control.json")["files"])
    evidence = [out / "registration.json", out / "verification.json", out / "results.json", out / "independent_witness.json",
                HERE / "SUPPLIER_AMENDMENT.md", support / "word_policy/diagnostic.json", support / "readiness.json",
                reference / "control.json", support / "counterfactual/audit.json",
                case / "tests/visual.json", case / "tests/scan_inventory.json",
                support / "counterfactual/alternate-supplement-page-03.png"]
    evidence += sorted((support / "post_run_review").glob("*.json"))
    evidence += sorted((support / "word_policy").glob("*post*.json"))
    extra = {p.relative_to(HERE).as_posix(): archive.file(p) for p in evidence}
    payload = {"models": archived["models"], "old": old, "new": latest, "scans": scans,
               "oldGold": archived["gold"], "gold": gold, "support": extra, "verification": verify,
               "assets": archive.assets}
    encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).replace("<", r"\u003c")
    html = (HERE / "report_views/amendment.html").read_text()
    css = re.search(r"<style>(.*?)</style>", previous, re.S)[1]
    html = html.replace("__ARCHIVE_STYLE__", css).replace("__APP__", (HERE / "report_views/amendment.js").read_text().replace("/*__ARCHIVE_UI__*/\n", (HERE / "report_views/archive_ui.js").read_text()))
    target.write_text(html.replace("__PAYLOAD__", encoded))
    print(f"{len(latest) + len(old)} submissions, {len(archive.assets)} original files and render images, {target.stat().st_size:,} bytes: {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="Content-addressed Word page previews")
    parser.add_argument("--renderer", type=Path, help="Document skill render_docx.py for missing previews")
    parser.add_argument("--output", type=Path, default=TARGET)
    args = parser.parse_args()
    build(args.cache, args.renderer, args.output)
