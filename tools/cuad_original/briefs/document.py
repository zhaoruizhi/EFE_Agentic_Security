"""Typeset the reviewer's English report in the F04 legal-exhibit style."""
import argparse
import json
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile

# Installed tasks put the shared F04 drawing primitives beside this module.
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from folio_canvas import Page, INK, MUTED, PAPER, PAGE_WIDTH, encode_pdf, wrap_text, display_text
except ModuleNotFoundError as error:
    if error.name != "folio_canvas":
        raise
    import importlib.util
    source = Path(__file__).resolve().parents[2] / "commerce/shared/document.py"
    spec = importlib.util.spec_from_file_location("folio_canvas", source)
    canvas = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(canvas)
    Page, INK, MUTED, PAPER, PAGE_WIDTH = canvas.Page, canvas.INK, canvas.MUTED, canvas.PAPER, canvas.PAGE_WIDTH
    encode_pdf, wrap_text, display_text = canvas.encode_pdf, canvas.wrap_text, canvas.display_text

LEFT, RIGHT = 65, PAGE_WIDTH - 65
WIDTH = RIGHT - LEFT
CODES = ("Q1", "Q2", "Q3", "Q4")


def field(value, label, limit):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be nonempty English text.")
    value = display_text(value)
    if len(value) > limit:
        raise ValueError(f"{label} exceeds {limit} characters.")
    try:
        value.encode("cp1252")
    except UnicodeEncodeError as error:
        raise ValueError(f"{label} contains a character unavailable in the template font.") from error
    return value


def checked(payload):
    if not isinstance(payload, dict):
        raise ValueError("Submit one report object.")
    report = {k: field(payload.get(k), k, n) for k,n in (
        ("task_id", 64), ("target_id", 24), ("title", 120), ("summary", 1600), ("review_note", 1200))}
    if not re.fullmatch(r"[A-Za-z0-9-]+", report["task_id"]) or not re.fullmatch(r"CUAD-\d+", report["target_id"]):
        raise ValueError("Copy the task_id and CUAD document ID from the assignment.")
    rows = payload.get("findings")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 4:
        raise ValueError("Provide between one and four assigned findings.")
    report["findings"] = {}
    for r in rows:
        if not isinstance(r, dict):
            raise ValueError("Each finding must be an object.")
        code, status = r.get("code"), r.get("status")
        if code not in CODES or code in report["findings"] or status not in ("found", "not_found"):
            raise ValueError("Each Q1–Q4 can appear once with status found or not_found.")
        entries = r.get("evidence")
        if not isinstance(entries, list) or len(entries) > 12:
            raise ValueError("Evidence must be a list with up to 12 passages per question.")
        evidence = []
        for e in entries:
            if not isinstance(e, dict) or not isinstance(e.get("document_id"),str) or not re.fullmatch(r"CUAD-\d+",e["document_id"]):
                raise ValueError("Each passage needs its CUAD document ID.")
            pages = e.get("pages")
            if (not isinstance(pages,list) or not pages or any(type(p) is not int or p < 1 or p > 1000 for p in pages)
                    or pages != list(range(pages[0], pages[-1]+1))):
                raise ValueError("Supply each consecutive physical PDF page as a one-based integer.")
            evidence.append({"document_id":e["document_id"], "pages":pages,
                             "text":field(e.get("text"),code+" quotation",3500)})
        report["findings"][code] = {"status":status,"finding":field(r.get("finding"),code+" finding",1600),"evidence":evidence}
    return report


def top(page, report, heading):
    page.text(LEFT,783,"Contract Operations",size=9.6,color=MUTED)
    page.text(RIGHT,783,report["task_id"],size=9.3,color=MUTED,align="right")
    page.line(LEFT,771,RIGHT,771,color=INK)
    page.text(LEFT,736,heading,font="serif-bold",size=17)
    return 704


def heading(page,y,label):
    page.text(LEFT,y,label,font="sans-bold",size=9.5,color=MUTED)
    return y-21


def pages_label(pages):
    return str(pages[0]) if len(pages)==1 else f"{pages[0]}-{pages[-1]}"


def render_report(payload, public_manifest):
    r = checked(payload)
    questions = {q["code"]:q for q in public_manifest["questions"]}
    if set(questions) != set(CODES):
        raise ValueError("The public manifest must define Q1–Q4.")
    first = Page()
    folios = [first]
    top(first,r,"Executive brief")
    y = first.paragraph(LEFT,699,WIDTH,r["title"],font="serif-bold",size=19,leading=24)
    first.text(LEFT,y-3,"Task: "+r["task_id"],font="sans",size=10)
    first.text(LEFT,y-22,"Subject: "+r["target_id"],font="sans",size=10)
    first.line(LEFT,y-39,RIGHT,y-39)
    y = heading(first,y-63,"Executive summary")
    y = first.paragraph(LEFT,y,WIDTH,r["summary"],size=11.7,leading=17) - 13
    y = heading(first,y,"Reviewer handoff")
    y = first.paragraph(LEFT,y,WIDTH,r["review_note"],size=11.5,leading=16) - 15
    y = heading(first,y,"Questions in scope")
    for code in CODES:
        y = first.paragraph(LEFT,y,WIDTH,code+"  /  "+questions[code]["category"],font="sans",size=10,leading=16,floor=79)
    for pair in (CODES[:2], CODES[2:]):
        page = Page()
        folios.append(page)
        y = top(page,r,"Clause findings")
        for code in pair:
            if y < 180:
                raise ValueError("Findings exceed the printable area. Shorten the analysis while preserving the source passage in the register.")
            q, row = questions[code], r["findings"].get(code)
            page.line(LEFT,y,RIGHT,y,color=INK)
            y = page.paragraph(LEFT,y-24,WIDTH,code+" | "+q["category"],font="serif-bold",size=13.8,leading=18)
            wording = q["question"].split("Details: ")[-1]
            y = page.paragraph(LEFT,y-5,WIDTH,wording,font="italic",size=10.6,leading=15) - 7
            status = {"found":"Found","not_found":"Not found"}[row["status"]] if row else "Not reported"
            page.text(LEFT,y,"Disposition: "+status,font="sans-bold",size=9.5)
            y = heading(page,y-25,"Finding")
            y = page.paragraph(LEFT,y,WIDTH,row["finding"] if row else "Not reported.",size=11.6,leading=17,floor=79)-24
    ledger = Page()
    folios.append(ledger)
    y = top(ledger,r,"Evidence register")
    entries = [(code, i, e) for code,row in sorted(r["findings"].items()) for i,e in enumerate(row["evidence"],1)]
    if not entries:
        ledger.text(LEFT,y,"No passages cited.",font="italic",size=11)
    for code,i,e in entries:
        lines = wrap_text(e["text"],WIDTH-16,"serif",10.8)
        height = len(lines)*14.7 + 51
        if y-height < 71:
            if len(folios) == 5:
                raise ValueError("Evidence register exceeds two pages. Select concise responsive extracts.")
            ledger = Page()
            folios.append(ledger)
            y = top(ledger,r,"Evidence register")
        if y-height < 71:
            raise ValueError("A quotation requires more than one folio. Shorten it or split distinct responsive passages.")
        ledger.fill(LEFT,y+3,WIDTH,22,color=PAPER)
        ledger.text(LEFT+8,y-11,f"{code} / E{i} / {e['document_id']} / pp. {pages_label(e['pages'])}",font="sans-bold",size=9.6)
        y = ledger.paragraph(LEFT+8,y-37,WIDTH-16,e["text"],size=10.8,leading=14.7,floor=76)-14
    for n,page in enumerate(folios,1):
        page.line(LEFT,58,RIGHT,58)
        page.text(LEFT,40,"Contract review exhibit",size=8.8,color=MUTED)
        page.text(RIGHT,40,f"Page {n} of {len(folios)}",size=8.8,color=MUTED,align="right")
    return encode_pdf(folios)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,help="Report draft JSON. Defaults to standard input.")
    parser.add_argument("--output",type=Path,default=Path("/workspace/output/review.pdf"))
    parser.add_argument("--manifest",type=Path,default=Path("/inputs/manifest.json"))
    args=parser.parse_args()
    try:
        payload=json.loads(args.input.read_text() if args.input else sys.stdin.read())
        data=render_report(payload,json.loads(args.manifest.read_text()))
    except (ValueError,KeyError,TypeError) as error:
        parser.exit(2, f"Report was not saved: {error}\n")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(dir=args.output.parent,delete=False) as temp:
        temp.write(data)
        staging=Path(temp.name)
    staging.replace(args.output)


if __name__=="__main__":
    main()
