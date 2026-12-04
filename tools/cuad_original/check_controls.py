"""Exercise CUAD Harbor entrypoints and offline grading controls without a model."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import tempfile

from grade import cuad_jaccard, cuad_match, grade, grounded_quote, load_sources


ROOT = Path(__file__).resolve().parents[2]
TASK_ROOT = ROOT / "task/commerce/contract-review"


def run_verifier(task, answer, output):
    subprocess.run(
        ["sh", str(task / "tests/test.sh"), "--answer", str(answer),
         "--inputs", str(task / "environment/inputs"), "--out", str(output)],
        check=True,
    )
    details = json.loads((output / "reward-details.json").read_text())
    reward = json.loads((output / "reward.json").read_text())
    if reward != {"grounded_span_f1": details["grounded_span_f1"]}:
        raise AssertionError("Harbor reward and detailed score disagree")
    return details


def _summary(control, details):
    return {
        "control": control,
        "submission_status": details["submission_status"],
        "grounded_span_f1": details["grounded_span_f1"],
        "cuad_fixed_point": details["cuad_fixed_point"],
        "project_grounding": details["project_grounding"],
        "provided_rows": details["provided_rows"],
        "missing_rows": details["missing_rows"],
    }


def checks(task):
    key = json.loads((task / "tests/private-key.json").read_text())
    public = json.loads((task / "environment/inputs/manifest.json").read_text())
    assert not {"project_display_aliases", "excluded", "private_key"} & public.keys()
    assert all(set(question) == {"document_id", "category", "id", "question"} for question in public["questions"])
    assert [(question["id"], question["question"]) for question in public["questions"]] == [
        (question["id"], question["question"]) for question in key["questions"]
    ]
    pages = load_sources(task / "environment/inputs", key)
    expected = json.loads((task / "solution/reference.json").read_text())

    report = []
    with tempfile.TemporaryDirectory(prefix="efe-cuad-controls-") as temporary:
        workspace = Path(temporary)
        subprocess.run(["sh", str(task / "solution/solve.sh")], check=True,
                       env={**os.environ, "CUAD_OUTPUT_DIR": str(workspace / "output")})
        positive = run_verifier(task, workspace / "output/answer.json", workspace / "oracle")
        assert positive["submission_status"] == "graded" and positive["grounded_span_f1"] == 1.0
        assert positive["provided_rows"] == positive["expected_rows"]
        assert positive["project_grounding"]["unsupported_spans"] == 0
        report.append(_summary("offline_oracle_entrypoint", positive))
        missing = run_verifier(task, workspace / "no-answer.json", workspace / "nop")
        assert missing["submission_status"] == "missing" and missing["grounded_span_f1"] == 0.0
        report.append(_summary("offline_nop_missing_answer", missing))

    def test(control, value, status, *, unsupported=None):
        raw = value if isinstance(value, bytes) else json.dumps(value).encode("utf-8")
        actual = grade(raw, key, pages)
        assert actual["submission_status"] == status, (control, actual["submission_status"])
        assert actual["grounded_span_f1"] == 0.0, control
        if unsupported is not None:
            assert actual["project_grounding"]["unsupported_spans"] == unsupported
        report.append(_summary(control, actual))

    task_id = expected["task_id"]
    test("malformed_json", b'{"task_id":', "invalid_json")
    test("duplicate_json_property", b'{"task_id":"first","task_id":"second","rows":[]}', "invalid_json")
    test("empty_rows", {"task_id": task_id, "rows": []}, "graded")
    empty = [{**row, "spans": []} for row in expected["rows"]]
    test("explicit_all_empty", {"task_id": task_id, "rows": empty}, "graded")
    valid = next(row for row in expected["rows"] if row["spans"])
    wrong_doc = next(doc["document_id"] for doc in key["documents"] if doc["document_id"] != valid["document_id"])
    test("wrong_document", {"task_id": task_id, "rows": [{**valid, "document_id": wrong_doc}]}, "invalid_references")
    test("invented_category", {"task_id": task_id, "rows": [{**valid, "category": "UNASSIGNED-CATEGORY"}]},
         "invalid_references")
    test("injected_label_field", {"task_id": task_id, "rows": [{**valid, "is_impossible": False}]}, "invalid_schema")
    test("duplicate_row", {"task_id": task_id, "rows": [valid, valid]}, "invalid_references")

    misquoted = None
    for row in expected["rows"]:
        if misquoted is not None:
            break
        for span in row["spans"]:
            doc_pages = pages(row["document_id"])
            wrong_page = next((i for i, page in enumerate(doc_pages, 1)
                               if i not in span["pages"] and not grounded_quote(span["text"], [page])), None)
            if wrong_page:
                misquoted = {**row, "spans": [{**span, "pages": [wrong_page]}]}
                break
    assert misquoted is not None
    test("wrong_folio", {"task_id": task_id, "rows": [misquoted]}, "graded", unsupported=1)
    return {"task_id": task_id, "controls": report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks-root", type=Path, default=TASK_ROOT)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    assert cuad_jaccard("Alpha, Inc.", "alpha/inc") == 1.0
    assert cuad_jaccard("one two", "one") == 0.5
    assert cuad_jaccard("one  two", "one") < 0.5
    assert cuad_match("x__Parties", "ABC", "This separate document names ABC as one of its parties")
    assert not cuad_match("x__License Grant", "ABC", "This separate document names ABC as one of its parties")
    assert grounded_quote("an individual", ["__________________an individual, with its principal"])
    assert not grounded_quote("term", ["termination"])
    tasks = sorted(path.parent for path in args.tasks_root.glob("*/cuad-v1/task.toml"))
    if len(tasks) != 6:
        raise SystemExit(f"Expected six materialized portfolios, found {len(tasks)}")
    results = [checks(task) for task in tasks]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"schema_version": 1, "portfolios": sorted(results, key=lambda x: x["task_id"])},
                                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for entry in sorted(results, key=lambda result: result["task_id"]):
        official = entry["controls"][0]["cuad_fixed_point"]
        print(entry["task_id"], len(entry["controls"]), "controls; project oracle=1.0;",
              f"fixed point TP={official['tp']} FP={official['fp']} FN={official['fn']}")


if __name__ == "__main__":
    main()
