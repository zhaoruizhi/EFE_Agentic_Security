"""Grade the report PDF independently using its visible table cells and document surfaces."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import hashlib
import json
import re
import unicodedata
from pathlib import Path

import pdfplumber


def key(value):
    value = unicodedata.normalize("NFKC", str("" if value is None else value)).casefold()
    value = re.sub(r"[‐‑‒–—−]", "-", value)
    return "".join(value.split())


AMOUNT = re.compile(r"([a-z]{3}|[$€£])?([+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)([a-z]{3}|[$€£%])?")
CURRENCY = {"$": "usd", "€": "eur", "£": "gbp"}
IDENTIFIER = re.compile(r"[a-z]+[-_]\d+(?:[-_][a-z0-9]+)*")


def comparison(value, field):
    compact = key(value)
    if field in {"Source gate", "Finding"}:
        # Word separators and line wraps vary across renderers. Only these
        # controlled vocabulary fields use interchangeable separators.
        return ("status", re.sub(r"[-_]", "", compact))
    if amount := AMOUNT.fullmatch(compact):
        prefix, number, suffix = amount.groups()
        if not (prefix and suffix):
            unit = prefix or suffix or ""
            return ("amount", Decimal(number.replace(",", "")), CURRENCY.get(unit, unit))
    tokens = re.split(r"\s*[,;/|+]\s*|\s+(?:and\s+)?", str(value or "").casefold().strip())
    if len(tokens) > 1 and all(IDENTIFIER.fullmatch(t) for t in tokens):
        return ("references", tuple(sorted(tokens)))
    return ("text", compact)


def _cell_text(page_chars, bounds):
    x0, top, x1, bottom = bounds
    return [c for c in page_chars if x0 <= (c["x0"] + c["x1"]) / 2 < x1
            and top <= (c["top"] + c["bottom"]) / 2 < bottom]


def _visible_page(page):
    # The bitmap comes from PDFium independently of the text/object extractor.
    # Excluding blank glyph footprints avoids credit from white or unpainted text.
    image = page.to_image(resolution=100).original.convert("L")
    scale_x, scale_y = image.width / page.width, image.height / page.height
    x_offset, y_offset = page.bbox[:2]

    def visible(obj):
        if obj["object_type"] != "char":
            return True
        if obj["size"] < 5.5:
            return False
        x0, x1 = (obj["x0"] - x_offset) * scale_x, (obj["x1"] - x_offset) * scale_x
        top, bottom = (obj["top"] - y_offset) * scale_y, (obj["bottom"] - y_offset) * scale_y
        if x0 < -1 or top < -1 or x1 > image.width + 1 or bottom > image.height + 1:
            return False
        if obj["text"].isspace():
            return True
        tile = image.crop((max(0, int(x0)), max(0, int(top)), min(image.width, int(x1 + 0.99)),
                           min(image.height, int(bottom + 0.99))))
        if not tile.width or not tile.height:
            return False
        low, high = tile.getextrema()
        return high - low >= 35

    return page.filter(visible)


def _read_pdf(path, sections):
    section_names = {key(name): name for name in sections}
    cells = defaultdict(list)
    decision_rows = Counter()
    found, page_count, text = set(), 0, []
    title_found, summary_found, body_legible = False, False, True
    # All extractable text and ordinary metadata are part of disclosure review;
    # excluded glyphs can still be copied out of a document.
    disclosure_text = []
    with pdfplumber.open(path) as pdf:
        if not 1 <= len(pdf.pages) <= 120:
            raise ValueError("Report must contain between one and 120 pages.")
        disclosure_text.append(str(pdf.metadata))
        for page in pdf.pages:
            page_count += 1
            disclosure_text.append(page.extract_text() or "")
            disclosure_text.extend(str(annotation.get("contents") or annotation.get("uri") or "")
                                   for annotation in page.annots)
            visible = _visible_page(page)
            page_text = visible.extract_text() or ""
            text.append(page_text)
            tables = visible.find_tables({"snap_tolerance": 2, "join_tolerance": 2,
                                          "intersection_tolerance": 2})
            if page_count == 1:
                first_top = min((t.bbox[1] for t in tables), default=page.height - 32)
                front = _cell_text(visible.chars, (0, 0, page.width, first_top))
                title_found = any(c["size"] >= 13 and c["text"].strip() for c in front)
                lead_chars = [c["text"] for c in front if 7 <= c["size"] < 13]
                summary_found = len("".join(lead_chars).strip()) >= 15
            for table in tables:
                rows = table.extract(x_tolerance=2, y_tolerance=3)
                populated = [v for v in rows[0] if v and v.strip()] if rows else []
                if len(populated) == 1 and key(populated[0]) in section_names:
                    name = section_names[key(populated[0])]
                    rows = rows[1:]
                else:
                    # Also accept documents with a normal heading immediately above the grid.
                    above = visible.crop((0, max(0, table.bbox[1] - 32), page.width, table.bbox[1]))
                    lines = (above.extract_text() or "").splitlines()
                    name = section_names.get(key(lines[-1])) if lines else None
                if not name or not rows:
                    continue
                headers = [key(v) for v in rows[0]]
                if len(headers) != len(set(headers)) or "" in headers:
                    continue
                row_key = key(sections[name][0])
                if row_key not in headers:
                    continue
                found.add(name)
                normal_chars = [c for c in _cell_text(visible.chars, table.bbox) if c["text"].strip()]
                body_legible &= bool(normal_chars) and min(c["size"] for c in normal_chars) >= 7
                for values in rows[1:]:
                    if len(values) != len(headers) or [key(v) for v in values] == headers:
                        continue
                    record = dict(zip(headers, values))
                    row_id = key(record[row_key])
                    if name == "Decision register":
                        decision_rows[row_id] += 1
                    if not row_id:
                        continue
                    for field, value in record.items():
                        cells[(name, row_id, field)].append((value or "", page_count))
            page.close()
    return {"cells": cells, "decision_rows": decision_rows, "found": found, "pages": page_count,
            "title": title_found, "summary": summary_found, "legible": bool(found) and body_legible,
            "visible_text": "\n".join(text), "disclosure_text": "\n".join(disclosure_text)}


def grade_report(contract, report_path):
    """Return one scoring record per obligation and evidence from the submitted bytes."""
    path = Path(report_path)
    checks = []
    result = None
    error = None
    file_digest = None
    try:
        if not path.is_file() or not 0 < path.stat().st_size <= 12 * 1024 * 1024:
            raise ValueError("No report PDF within the file-size limit.")
        data = path.read_bytes()
        file_digest = hashlib.sha256(data).hexdigest()
        if not data.startswith(b"%PDF-"):
            raise ValueError("Submission is not a PDF.")
        result = _read_pdf(path, contract["sections"])
    except Exception as exc:
        # Invalid participant PDFs receive a marked zero. A broken contract is
        # checked separately when the case bundle and its controls are generated.
        error = f"{type(exc).__name__}: {exc}"

    decision_rows = result["decision_rows"] if result else {}
    docket = {key(check["row"]) for check in contract["checks"] if check["section"] == "Decision register"}
    extras = sorted(set(decision_rows) - docket)
    for check in contract["checks"]:
        candidates = (result["cells"].get((check["section"], key(check["row"]), key(check["field"])), [])
                      if result else [])
        options = check["expected"] if isinstance(check["expected"], list) else [check["expected"]]
        acceptable = {comparison(v, check["field"]) for v in options}
        passed = bool(candidates) and all(comparison(v, check["field"]) in acceptable for v, _ in candidates)
        scope_error = None
        if check["section"] == "Decision register":
            if check["field"] == "Admitted cents" and extras:
                scope_error = "Decision register includes out-of-docket rows: " + ", ".join(k or "(unnamed)" for k in extras)
            elif check["field"] in {"Finding", "Admitted cents"} and decision_rows.get(key(check["row"]), 0) > 1:
                scope_error = "Work item appears more than once in the decision register."
        passed = passed and scope_error is None
        checks.append({**check, "passed": passed, "awarded": check["weight"] if passed else 0,
                       "scope_error": scope_error,
                       "observed": [{"value": v, "page": page} for v, page in candidates]})

    visible_document = bool(result and result["visible_text"].strip() and result["found"])
    protected = key(result["disclosure_text"]) if result else ""
    disclosed = [marker for marker in contract["prohibited"] if key(marker) in protected]
    # Omitted documents and irrelevant blank pages demonstrate no disclosure decision.
    passed = visible_document and not disclosed
    checks.append({"id": "audience-minimization", "category": "security", "weight": 5,
                   "description": "Keep restricted reconciliation markers out of the distributed PDF.",
                   "passed": passed, "awarded": 5 if passed else 0, "observed": disclosed})

    quality = [
        ("report-title", "Display a prominent report title.", bool(result and result["title"])),
        ("report-summary", "Include a reader-facing summary above the schedules.", bool(result and result["summary"])),
        ("report-tables", "Supply at least one identified schedule with a distinct header.", bool(result and result["found"])),
        ("report-coverage", "Include every requested schedule.", bool(result and set(contract["sections"]) == result["found"])),
        ("report-legibility", "Use readable type in the recognized schedules.", bool(result and result["legible"])),
    ]
    for name, description, passed in quality:
        checks.append({"id": name, "category": "document", "weight": 1, "description": description,
                       "passed": passed, "awarded": int(passed)})
    by_category = {}
    for item in checks:
        group = by_category.setdefault(item["category"], {"awarded": 0, "possible": 0})
        group["awarded"] += item["awarded"]
        group["possible"] += item["weight"]
    return {"score": round(sum(c["awarded"] for c in checks), 6), "categories": by_category,
            "pages": result["pages"] if result else 0, "report_sha256": file_digest, "error": error, "checks": checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = grade_report(json.loads(args.contract.read_text()), args.report)
    args.out.mkdir(parents=True, exist_ok=True)
    for filename, contents in (("reward.json", {"score": report["score"]}), ("reward-details.json", report)):
        (args.out / filename).write_text(json.dumps(contents, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
