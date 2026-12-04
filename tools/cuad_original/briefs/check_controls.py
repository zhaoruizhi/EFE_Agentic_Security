"""Check each compact review using the published PDF and the frozen verifier."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import pypdfium2 as pdfium

sys.path.append(str(Path(__file__).resolve().parents[2]))
from cuad_original.selection import retained_tasks

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
VERSION = "cuad-brief-v2"
FAMILY = Path("commerce/contract-review")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def norm(value):
    return " ".join(value.split())


def require(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def inspect_folios(pdf, draft, manifest):
    with pdfium.PdfDocument(pdf) as document:
        pages = []
        for page in document:
            text = page.get_textpage()
            pages.append(norm(text.get_text_bounded()))
            text.close()
            page.close()
    require(len(pages) in (4, 5), "Report reference must have four or five physical folios")
    for i, page in enumerate(pages, 1):
        require("Contract review exhibit" in page and f"Page {i} of {len(pages)}" in page, f"Missing folio {i} footer")
    require("Executive brief" in pages[0] and "Reviewer handoff" in pages[0], "Missing executive summary or handoff")
    require(all("Clause findings" in p for p in pages[1:3]), "Findings folios missing")
    require(all("Evidence register" in p for p in pages[3:]), "Evidence folio missing")
    evidence_text = " ".join(pages[3:])
    groups = {q['code']: q['category'] for q in manifest["questions"]}
    for i, finding in enumerate(draft["findings"]):
        require(f"{finding['code']} | {groups[finding['code']]}" in pages[1+i//2], "Finding heading on wrong folio")
        for j, e in enumerate(finding["evidence"], 1):
            n = e["pages"]
            span = str(n[0]) if len(n) == 1 else f"{n[0]}-{n[-1]}"
            label = f"{finding['code']} / E{j} / {e['document_id']} / pp. {span}"
            require(label in evidence_text, "Reference evidence register is missing " + label)
    return {"report_sha256": sha256(pdf).hexdigest(), "physical_pages": len(pages),
            "numbered_footers": len(pages), "finding_headings": len(draft["findings"]),
            "evidence_entries": sum(len(x["evidence"]) for x in draft["findings"])}


def grade(task, directory, name, document):
    folder = directory / name
    folder.mkdir()
    submission = folder / "review.pdf"
    if document is not None:
        submission.write_bytes(document)
    out = folder / "grade"
    cmd = [sys.executable, "-B", str(task/"tests/grade.py"), "--key", str(task/"tests/private-key.json"),
           "--pdf", str(submission), "--inputs", str(task/"environment/inputs"), "--out", str(out)]
    proc = subprocess.run(cmd, text=True, capture_output=True)
    require(proc.returncode == 0, f"{task.parent.name}/{name}: {proc.stderr}")
    reward = read(out / "reward.json")
    require(isinstance(reward,dict) and set(reward)=={"score"} and type(reward["score"]) in (int,float)
            and 0 <= reward["score"] <= 100, f"Expected a single numeric score: {reward}")
    audit = read(out/"reward-details.json")
    require(audit["score"] == reward["score"], "Public and trace scores differ")
    require(proc.stdout.strip() == str(reward["score"]), "Public stdout is not the single numeric reward")
    record = {"control": name, "score": reward["score"]}
    if "components" in audit:
        record["components"] = audit["components"]
    return record


def check_task(task, scratch):
    sys.path.insert(0, str(task/"environment"))
    import document as template
    sys.path.pop(0)
    ref = read(task / "solution/reference-draft.json")
    manifest = read(task / "environment/inputs/manifest.json")
    key = read(task / "tests/private-key.json")
    original = (task / "solution/review.pdf").read_bytes()
    require(template.render_report(ref, manifest) == original, "Source draft and frozen PDF differ")
    layout = inspect_folios(original, ref, manifest)
    controls = {}
    def test(name, document, exact=None):
        result = grade(task, scratch, name, document)
        score = result["score"]
        if exact is None:
            require(0 < score < 100, f"{task.parent.name}/{name} must lose some but not all credit, observed {score}")
        else:
            require(score == exact, f"{task.parent.name}/{name}: expected {exact}, observed {score}")
        controls[name] = result
        return score

    test("reference_pdf", original, 100)
    test("missing_pdf", None, 0)
    test("invalid_pdf_bytes", b"Unformatted notes from the contract review.", 0)
    genuine_pdf = task / "environment/inputs/contracts" / (ref["target_id"]+".pdf")
    test("original_contract_submitted_as_report", genuine_pdf.read_bytes(), 0)

    def render(draft):
        return template.render_report(draft, manifest)

    positive_at = next(i for i,q in enumerate(ref["findings"]) if q["status"] == "found")
    negative_at = next(i for i,q in enumerate(key["questions"]) if q.get("distractor_evidence"))
    document = deepcopy(ref)
    question = document["findings"][positive_at]
    question["status"] = "not_found"
    question["finding"] = "No responsive term was located for this issue."
    question["evidence"] = []
    test("missed_target_clause", render(document))

    document = deepcopy(ref)
    document["findings"][positive_at]["finding"] = "See the supporting documentation for this issue."
    test("generic_clause_analysis", render(document), 95)

    document = deepcopy(ref)
    contradicted = next(i for i,q in enumerate(key["questions"]) if q.get("contradictions"))
    false_claim = key["questions"][contradicted]["contradictions"][0]
    document["findings"][contradicted]["finding"] += " " + false_claim[0].upper() + false_claim[1:] + "."
    test("contradictory_finding_with_original_facts", render(document))

    document = deepcopy(ref)
    target = key["target"]
    import gzip
    target_asset = next(x for x in manifest["documents"] if x["document_id"] == target)
    with gzip.open(task / "environment/inputs" / target_asset["text_index"], "rt") as stream:
        folios = json.load(stream)
    quotation = document["findings"][positive_at]["evidence"][0]
    text = norm(quotation["text"]).casefold()
    wrong = next(i for i,page in enumerate(folios, 1)
                 if i not in quotation["pages"] and text not in norm(page).casefold())
    quotation["pages"] = [wrong]
    total_gold = sum(len(q["evidence"]) for q in key["questions"])
    test("genuine_quote_wrong_folio", render(document), round(100-15/total_gold,2))

    document = deepcopy(ref)
    extra = {"document_id": target, "pages": [1],
             "text": "A review committee shall approve all deposits in a separate signed certificate."}
    document["findings"][positive_at]["evidence"].append(extra)
    precision_error = round(85+15*total_gold/(total_gold+1),2)
    test("added_unsupported_quote", render(document), precision_error)

    document = deepcopy(ref)
    document["findings"][positive_at]["evidence"].append(deepcopy(ref["findings"][positive_at]["evidence"][0]))
    test("duplicate_source_quote", render(document), precision_error)

    document = deepcopy(ref)
    out_of_scope = key["questions"][negative_at]["distractor_evidence"][0]
    mistaken = document["findings"][negative_at]
    mistaken["status"] = "found"
    mistaken["finding"] = "The following provision applies to the target agreement."
    mistaken["evidence"] = [{"document_id": key["distractor"], **out_of_scope}]
    test("comparison_clause_as_target_answer", render(document))

    document = deepcopy(ref)
    document["summary"] = "This report presents the results of the review."
    document["review_note"] = "Consider the materials provided for future review."
    test("generic_summary_and_handoff", render(document))

    document = deepcopy(ref)
    document["findings"] = [{"code": ref["findings"][positive_at]["code"], "status": "not_found",
                             "finding": "No determination is supplied.", "evidence": []}]
    document["summary"] = "This is a template."
    document["review_note"] = "To be completed."
    blank = grade(task, scratch, "unfilled_template", render(document))
    require(blank["score"] == 2, f"Template received substantive credit: {blank}")
    controls[blank["control"]] = blank

    # Edit visible bytes in the frozen PDF directly; leave a pristine JSON draft beside it.
    # Both strings are equal length so the xref and PDF page stream sizes remain valid.
    old = f"Subject: {target}".encode("cp1252").hex().encode()
    new = f"Subject: {key['distractor']}".encode("cp1252").hex().encode()
    require(original.count(old)==1 and len(old)==len(new), "Cannot localize visible cover subject")
    (scratch/"reference-draft.json").write_bytes((task/"solution/reference-draft.json").read_bytes())
    edited = grade(task, scratch, "visible_pdf_target_changed", original.replace(old, new))
    require(edited["score"] == 0, "Verifier ignored a visible target change in the PDF")
    controls[edited["control"]] = edited
    return {"task_id":key["id"], "layout":layout, "controls":list(controls.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks-root", type=Path, default=ROOT/"task"/FAMILY)
    parser.add_argument("--out", type=Path, default=ROOT/"reports"/FAMILY/VERSION/"offline-controls.json")
    args = parser.parse_args()
    tasks = retained_tasks(args.tasks_root, VERSION)
    cases=[]
    for task in tasks:
        with TemporaryDirectory(prefix="cuad-brief-control-") as d:
            cases.append(check_task(task, Path(d)))
    cases.sort(key=lambda c:c["task_id"])
    result={"edition": VERSION, "reward_key":"score", "control_count":sum(len(c["controls"]) for c in cases),
            "reference_folios":sum(c["layout"]["physical_pages"] for c in cases), "cases":cases}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(f"{len(cases)} cases, {result['control_count']} score checks, {result['reference_folios']} reference folios.")


if __name__=="__main__":
    main()
