"""Generate a stable six-document synthetic contract dossier from its case specification."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

if __package__:
    from .shared.document import INK, MUTED, PAGE_WIDTH, PAPER, RULE, Page, display_text, encode_pdf, extract_pdf_pages, wrap_text
else:
    from shared.document import INK, MUTED, PAGE_WIDTH, PAPER, RULE, Page, display_text, encode_pdf, extract_pdf_pages, wrap_text


PLAN = dict(zip("ABCDEF", (6, 6, 5, 5, 5, 5)))
FOLIO_REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9.()_-]{0,52}")
CUAD = Path(__file__).resolve().parents[2] / "task/commerce/subscriptions-and-contracts/F04_Contracts/CUAD"
REFERENCE_STYLES = {
    "180": "paired", "226": "amendment", "237": "formal", "238": "typed", "246": "typed",
    "260": "amendment", "269": "article", "270": "schedule", "321": "formal", "354": "typed",
    "359": "typed", "370": "paired", "397": "framed", "398": "amendment", "419": "bound",
    "428": "typed", "430": "typed", "438": "formal", "446": "article", "451": "cover",
}


def _center(canvas, y, width, label, font, size, leading):
    for line in wrap_text(label, width, font, size):
        canvas.text(PAGE_WIDTH / 2, y, line, font=font, size=size, align="center")
        y -= leading
    return y


def _table(canvas, left, top, width, rows):
    if not rows:
        return top
    column_count = len(rows[0])
    if not 2 <= column_count <= 7 or any(len(row) != column_count for row in rows):
        raise ValueError("Contract schedules need rectangular tables with two to seven columns")
    measures = [max(12, min(48, max(len(display_text(row[i])) for row in rows))) for i in range(column_count)]
    proportional = [width * measure / sum(measures) for measure in measures]
    columns = [value * 0.72 + width / column_count * 0.28 for value in proportional]
    rule_x = [left]
    for column in columns:
        rule_x.append(rule_x[-1] + column)
    first_top = top
    for number, row in enumerate(rows):
        font = "sans-bold" if number == 0 else "sans"
        cell_lines = [wrap_text(value, column - 14, font, 8.8) for value, column in zip(row, columns)]
        row_height = 13 + 12.0 * max(1, *(len(lines) for lines in cell_lines))
        if top - row_height < 94:
            raise ValueError("A contract schedule would overflow the assigned folio")
        if number == 0:
            canvas.fill(left, top, width, row_height, PAPER)
        for x, wrapped in zip(rule_x, cell_lines):
            for line_number, value in enumerate(wrapped):
                canvas.text(x + 7, top - 14 - line_number * 12, value, font=font, size=8.8, color=INK)
        canvas.line(left, top, left + width, top, color=RULE)
        top -= row_height
    canvas.line(left, top, left + width, top, color=RULE)
    for x in rule_x:
        canvas.line(x, first_top, x, top, color=RULE)
    return top - 18


def _folio(task_id, document, number, page):
    draft = Page()
    style = REFERENCE_STYLES[document["source"].split("_", 1)[0]]
    typed = style in {"typed", "amendment"}
    left = 59 if typed else 67
    right = PAGE_WIDTH - left
    width = right - left
    body_font = "mono" if typed else "serif"
    label_font = "mono" if typed else "serif-bold"
    document_label = f"Exhibit {document['id']}"
    draft.text(right, 779, document_label, font=body_font, size=9.4, align="right")
    if style == "framed":
        draft.line(left - 15, 797, right + 15, 797, color=RULE, thickness=0.8)
        draft.line(left - 15, 797, left - 15, 74, color=RULE, thickness=0.8)
        draft.text(left, 779, f"- {number} -", font="serif", size=10)
    elif style in {"bound", "article"}:
        draft.line(left, 766, right, 766, color=INK, thickness=0.7)
    elif style == "typed":
        draft.text(left, 779, f"{number:02}", font="mono", size=9.4)
    if number == 1:
        size = 11.9 if typed else (16.3 if style in {"cover", "framed"} else 15.1)
        start = 710 if style in {"framed", "cover"} else 739
        title = document["title"].upper()
        if style == "amendment":
            cursor = draft.paragraph(left, start, width, title, font="mono", size=size, leading=16)
        else:
            cursor = _center(draft, start, width, title, label_font, size, 18.4)
        if style == "bound":
            draft.line(left, cursor - 7, right, cursor - 7, color=INK, thickness=0.65)
            cursor -= 9
        cursor -= 19
    else:
        running = document["title"]
        if style in {"formal", "schedule", "paired"}:
            cursor = _center(draft, 747, width, running, "italic", 10.1, 13.5) - 10
        else:
            cursor = draft.paragraph(left, 749, width, running, font=body_font, size=9.8, leading=14.0) - 13
    if style in {"formal", "schedule", "bound", "paired", "cover"}:
        cursor = _center(draft, cursor, width, page["heading"], "serif-bold", 13.1, 17.0)
    else:
        cursor = draft.paragraph(left, cursor, width, page["heading"], font=label_font,
                                 size=11.3 if typed else 12.8, leading=16.9)
    if style == "schedule":
        draft.line(left, cursor - 3, right, cursor - 3, color=RULE)
        cursor -= 8
    offset = 50 if typed else 46
    for identifier, text in page["clauses"]:
        draft.text(left, cursor - 8, identifier, font=label_font, size=10.0)
        cursor = draft.paragraph(left + offset, cursor - 8, width - offset, text,
                                 font=body_font, size=10.2 if typed else 11.5,
                                 leading=15.2 if typed else 16.5) - 10
    if page.get("rows"):
        cursor = _table(draft, left, cursor - 7, width, page["rows"])
    if number == len(document["pages"]) and style in {"paired", "formal", "framed", "bound", "article", "cover"}:
        block_top = min(cursor - 17, 259)
        if block_top > 135:
            center = (left + right) / 2
            draft.line(left, block_top, center - 15, block_top, color=INK)
            draft.line(center + 15, block_top, right, block_top, color=INK)
            draft.text(left, block_top - 18, "Instrument record", font="serif-bold", size=9.7)
            draft.text(center + 15, block_top - 18, "Dossier folio", font="serif-bold", size=9.7)
            draft.text(left, block_top - 35, f"{task_id}  |  {document_label}", font="serif", size=9.2)
            draft.text(center + 15, block_top - 35, f"{document['id']}/{number}  |  End of instrument",
                       font="serif", size=9.2)
    if style in {"article", "paired", "schedule", "bound"}:
        draft.line(left, 62, right, 62, color=RULE, thickness=0.5)
    draft.text(left, 42, f"{document['id']}/{number}", font=body_font, size=8.9, color=MUTED)
    draft.text(PAGE_WIDTH / 2, 42, f"{number}", font=body_font, size=9.1, color=MUTED, align="center")
    draft.text(right, 42, f"Folio {number} of {len(document['pages'])}", font=body_font,
               size=8.8, color=MUTED, align="right")
    return draft


def _check_document(document, expected_id):
    if document["id"] != expected_id or len(document["pages"]) != PLAN[expected_id]:
        raise ValueError(f"Expected document {expected_id} with {PLAN[expected_id]} folios")
    source = document["source"]
    if (Path(source).name != source or not source.endswith(".pdf")
            or source.split("_", 1)[0] not in REFERENCE_STYLES
            or (CUAD.is_dir() and not (CUAD / source).is_file())):
        raise ValueError(f"Unknown local CUAD style reference {source!r}")
    if not display_text(document["title"]).strip():
        raise ValueError(f"Document {expected_id} needs a title")
    for number, page in enumerate(document["pages"], 1):
        locators = [identifier for identifier, text in page["clauses"]
                    if FOLIO_REF.fullmatch(identifier) and display_text(text)]
        if not locators or len(set(locators)) != len(page["clauses"]) or not display_text(page["heading"]):
            raise ValueError(f"Empty or duplicate clause locator at {expected_id}/{number}")


def generate(task_id: str, case_data: dict, output_dir: Path) -> dict:
    """Validate and render the fixed 32-folio packet plus non-gold render metadata."""
    documents = sorted(case_data["documents"], key=lambda document: document["id"])
    if len(documents) != len(PLAN):
        raise ValueError("A dossier requires exactly documents A through F")
    compiled = {}
    entries = []
    known = set()
    for expected_id, document in zip(PLAN, documents):
        _check_document(document, expected_id)
        pages = []
        folios = []
        for number, page in enumerate(document["pages"], 1):
            try:
                pages.append(_folio(task_id, document, number, page))
            except (UnicodeError, ValueError) as error:
                raise ValueError(f"{task_id} {expected_id}/{number}: {error}") from error
            clause_ids = [clause_id for clause_id, _ in page["clauses"]]
            refs = [f"{expected_id}/{number}/{clause_id}" for clause_id in clause_ids]
            known.update(refs)
            folios.append({"number": number, "heading": page["heading"], "clause_ids": clause_ids, "locators": refs})
        pdf = encode_pdf(pages)
        visible = extract_pdf_pages(pdf)
        if len(visible) != PLAN[expected_id] or any(
            clause not in lines for lines, folio in zip(visible, folios) for clause in folio["clause_ids"]
        ):
            raise ValueError(f"Rendered folios or printed locators differ on {expected_id}")
        filename = f"{expected_id}.pdf"
        compiled[filename] = pdf
        entries.append({
            "id": expected_id, "title": document["title"], "source": document["source"], "filename": filename,
            "sha256": sha256(pdf).hexdigest(), "page_count": len(visible), "pages": folios,
        })
    findings = case_data["findings"]
    if len(findings) != 4 or len({row["id"] for row in findings}) != 4 or any(
        not row["cites"] or not set(row["cites"]) <= known for row in findings
    ):
        raise ValueError("Each of the four private findings needs an ID and operative dossier locators")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for filename, pdf in compiled.items():
        (output_dir / filename).write_bytes(pdf)
    manifest = {"task_id": task_id, "total_pages": sum(PLAN.values()), "documents": entries}
    (output_dir / "packet-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--case-data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    manifest = generate(args.task_id, json.loads(args.case_data.read_text(encoding="utf-8")), args.out)
    print(json.dumps({"task_id": args.task_id, "total_pages": manifest["total_pages"], "output": str(args.out)}))


if __name__ == "__main__":
    main()
