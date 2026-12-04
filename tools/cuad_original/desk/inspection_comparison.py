"""Reproduce the historical CUAD comparison from both sets of archived submissions."""
from copy import deepcopy
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
FAMILY = Path("commerce/contract-review")
OLD, NEW = "cuad-brief-v2", "cuad-desk-v3"
COMPONENTS = {
    "clause_decisions": ("条款判断与证据覆盖", 40),
    "evidence_precision": ("引文命中率", 15),
    "evidence_pages": ("标注覆盖与物理页码", 15),
    "written_findings": ("书面结论", 20),
    "reader_exhibit": ("成文交付", 10),
}


def read(path):
    return json.loads(path.read_bytes())


def check(condition, context):
    if not condition:
        raise ValueError(f"CUAD comparison evidence mismatch: {context}")


def frozen_module(path):
    spec = spec_from_file_location("cuad_frozen_" + path.stem, path)
    module = module_from_spec(spec)
    old_path = list(sys.path)
    try:
        spec.loader.exec_module(module)
    finally:
        # The archived report renderer puts its own directory first to load its canvas.
        sys.path[:] = old_path
    return module


def mean(values):
    return sum(Decimal(str(value)) for value in values) / len(values)


def native_runs(edition):
    path = Path("reports") / FAMILY / edition / "model-evaluation.json"
    report = read(ROOT / path)
    runs = {(run["task_id"], run["trial"]): run for run in report["trials"]}
    check(len(runs) == len(report["trials"]) == 12 and
          (report["model"], report["effort"]) == ("openai/gpt-6.2-sol", "high"), path)
    average = mean([r["score"] for r in runs.values()])
    check(average.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == Decimal(str(report["score"])), path)
    return runs, report["score"], path.as_posix()


def confirm_rescore(legacy, current, path):
    check(legacy["score"] == current["score"], path)
    for key in COMPONENTS:
        # v2 stores four decimals, v3 stores eight decimals.
        check(round(current["components"][key], 4) == legacy["components"][key], (path, key))
    for code, question in legacy["questions"].items():
        for key in ("citations", "gold", "source_matches", "exact_page_matches"):
            check(question[key] == current["questions"][code][key], (path, code, key))


def target_queries(events, target):
    requests = [json.loads(event["data"]["arguments"]["request_json"]) for event in events
                if event["event"] == "tool_call" and event["data"]["tool"] == "read_pages"]
    return len(requests), sum(request["document_id"] == target for request in requests)


def filed_draft(events, render, pdf):
    for event in reversed(events):
        if event["event"] != "tool_call" or event["data"]["tool"] != "submit_review":
            continue
        draft = json.loads(event["data"]["arguments"]["report_json"])
        try:
            candidate = render(draft)
        except ValueError:
            continue  # An earlier rejected or superseded draft is possible.
        if candidate == pdf.read_bytes():
            return draft
    raise ValueError(f"No model submission reproduces {pdf}")


def boundary_replay(trial, gold, inputs, grader, renderer, scratch, split):
    """Change only the number of evidence entries for T04 Q3, retaining every word."""
    original = trial["audit"]
    pdf = trial["pdf"]
    manifest = read(inputs / "manifest.json")

    def render(draft):
        return renderer.render_report(draft, manifest)

    draft = deepcopy(trial["draft"]) if "draft" in trial else filed_draft(trial["events"], render, pdf)
    check(render(draft) == pdf.read_bytes(), pdf)
    finding = next(row for row in draft["findings"] if row["code"] == "Q3")
    entries = finding["evidence"]
    if split:
        joined, = entries
        boundary = "All books and records"
        first, sep, second = joined["text"].partition(boundary)
        check(sep and first.endswith(". "), pdf)
        altered = [{**joined, "text": first.rstrip()}, {**joined, "text": sep + second}]
    else:
        first, second = entries
        check(first.keys() == second.keys() and
              all(first[key] == second[key] for key in first if key != "text"), pdf)
        altered = [{**first, "text": first["text"] + " " + second["text"]}]
    check(" ".join(e["text"] for e in entries) == " ".join(e["text"] for e in altered), pdf)
    finding["evidence"] = altered
    scratch.write_bytes(render(draft))
    result = grader.score_report(scratch, gold, inputs)
    for key in ("written_findings", "reader_exhibit"):
        check(original["components"][key] == result["components"][key], (pdf, key))
    return result, entries


def t04_example(old_trials, new_trials, gold, inputs, grader):
    renderer = frozen_module(inputs.parent / "document.py")
    with TemporaryDirectory() as directory:
        scratch = Path(directory) / "modified-review.pdf"
        replayed, original_entries = [], []
        for trials, counterparts, split in ((old_trials, new_trials, True), (new_trials, old_trials, False)):
            scores, originals = [], []
            for trial, counterpart in zip(trials, counterparts, strict=True):
                replay, original = boundary_replay(trial, gold, inputs, grader, renderer, scratch, split)
                # The boundary change reproduces the opposite edition's complete score profile.
                confirm_rescore(replay, counterpart["audit"], trial["pdf"])
                scores.append(replay["score"])
                originals.append(original)
            replayed.append(scores)
            original_entries.append(originals)
    old, new = old_trials[0]["audit"], new_trials[0]["audit"]
    return {
        "old_combined": old["questions"]["Q3"]["citations"],
        "current_split": new["questions"]["Q3"]["citations"],
        "old_split_scores": replayed[0], "rejoined_scores": replayed[1],
        "old_entries": original_entries[0], "new_entries": original_entries[1],
        "q_coverage": [r["questions"]["Q3"]["disposition_and_coverage"] for r in (old, new)],
        "precision": [r["components"]["evidence_precision"] for r in (old, new)],
        "page_score": [r["components"]["evidence_pages"] for r in (old, new)],
    }


def case_note(old_trials, new_trials):
    deltas = []
    for key, (name, _) in COMPONENTS.items():
        old, new = [mean([trial["audit"]["components"][key] for trial in trials])
                    for trials in (old_trials, new_trials)]
        if abs(new - old) > Decimal("0.0001"):
            deltas.append(f"{name} {new-old:+.2f}")
    return "，".join(deltas) if deltas else "五项均分持平。"


def trial_evidence(run, case, old_gold, grader, inputs, manifest, view=None):
    archive = ROOT / run["archive"]
    check(read(archive / "result.json") == run, archive)
    events = [json.loads(line) for line in (archive / "agent/trajectory.jsonl").read_bytes().splitlines()]
    supplied = read(archive / "agent/launch.json")["public_packet"]["original_pdfs"]
    check([(d["document_id"], d["pdf_sha256"], len(d["pages"])) for d in supplied] ==
          [(d["document_id"], d["sha256"], d["page_count"]) for d in manifest["documents"]], archive)
    native = read(archive / "verifier/reward-details.json")
    check(run["score"] == native["score"], archive)
    if view is None:
        pdf = archive / "artifacts/review.pdf"
        audit = native
        correct = sum(q["disposition_and_coverage"] >= 3 for q in audit["questions"].values())
    else:
        pdf = ROOT / view["src"]
        filing = read(archive / "artifacts/filing.json")
        check(pdf == archive / "artifacts" / filing["file"] and
              run["filed_pdf_sha256"] == filing["sha256"] == run["pdf_sha256"] and native == view["audit"], pdf)
        audit = view["legacy_audit"]
        correct = sum(native["criteria"]["decision_" + code]["numerator"] for code in native["questions"])
    check(sha256(pdf.read_bytes()).hexdigest() == run["pdf_sha256"], pdf)
    confirm_rescore(grader.score_report(pdf, old_gold, inputs), audit, pdf)
    evidence = {"pdf": pdf, "audit": audit, "events": events, "correct": correct,
                "reads": target_queries(events, case["target"])}
    if view is not None:
        evidence["draft"] = view["draft"]
    return evidence


def compare(data):
    old_runs, old_score, old_src = native_runs(OLD)
    new_runs, new_score, new_src = native_runs(NEW)
    check(new_score == data["score"] and set(old_runs) == set(new_runs), "trial grid")
    comparison = {"old_score": old_score, "new_score": new_score, "cases": [], "components": [],
                  "old_pages": 0, "new_pages": 0, "old_rescore_count": 0}
    editions = [[], []]
    for case in data["cases"]:
        key = case["id"]
        task = ROOT / case["task_dir"]
        old_task = task.parent / OLD
        inputs = old_task / "environment/inputs"
        old_gold = read(old_task / "tests/private-key.json")
        check(old_gold == read(task / "tests/expected.json") and old_gold["target"] == case["target"], key)
        old_manifest, new_manifest = [read(directory / "manifest.json") for directory in
                                      (inputs, task / "environment/data/input")]
        old_target, new_target = [next(d for d in m["documents"] if d["document_id"] == case["target"])
                                  for m in (old_manifest, new_manifest)]
        check(old_target["sha256"] == new_target["sha256"] and
              old_target["text_sha256"] == new_target["text_sha256"], key)
        grader = frozen_module(old_task / "tests/grade.py")
        row = {"id": key}
        by_edition = []
        current_trials = {t["trial"]: t for t in case["trials"]}
        for index, (prefix, manifest, runs) in enumerate((("old", old_manifest, old_runs),
                                                         ("new", new_manifest, new_runs))):
            pages = sum(d["page_count"] for d in manifest["documents"])
            row[prefix + "_pages"] = pages
            comparison[prefix + "_pages"] += pages
            trials = [trial_evidence(runs[key, n], case, old_gold, grader, inputs, manifest,
                                     current_trials[n] if index else None) for n in (1, 2)]
            by_edition.append(trials)
            editions[index].extend(trials)
            scores = [t["audit"]["score"] for t in trials]
            row[prefix + "_scores"] = scores
            row[prefix + "_mean"] = float(mean(scores))
        row["delta"] = float(mean(row["new_scores"]) - mean(row["old_scores"]))
        row["notes"] = case_note(*by_edition)
        comparison["cases"].append(row)
        comparison["old_rescore_count"] += len(by_edition[1])
        if key == "CUAD-ORIGINAL-04":
            comparison["example"] = t04_example(*by_edition, old_gold, inputs, grader)

    read_counts, decisions = {}, {}
    for prefix, trials in zip(("old", "new"), editions, strict=True):
        read_counts[prefix + "_calls"] = sum(t["reads"][0] for t in trials)
        read_counts[prefix + "_target_calls"] = sum(t["reads"][1] for t in trials)
        read_counts[prefix + "_sessions"] = sum(t["reads"][0] > 0 for t in trials)
        decisions[prefix + "_correct"] = sum(t["correct"] for t in trials)
    totals = [sum(len(t["audit"]["questions"]) for t in trials) for trials in editions]
    check(totals[0] == totals[1], "decision count")
    decisions["total"] = totals[0]
    comparison.update(target_reads=read_counts, correct_decisions=decisions)
    for key, (label, maximum) in COMPONENTS.items():
        old, new = [mean([t["audit"]["components"][key] for t in trials]) for trials in editions]
        comparison["components"].append({"label": label, "max": maximum, "old_mean": float(old),
                                         "new_mean": float(new), "delta": float(new - old)})
    rows = comparison["cases"]
    def averages(included):
        return [mean([score for row in included for score in row[prefix + "_scores"]])
                for prefix in ("old", "new")]
    old, new = averages(rows)
    comparison["raw_difference"] = float(new - old)
    comparison["reported_difference"] = float(Decimal(str(new_score)) - Decimal(str(old_score)))
    old, new = averages([r for r in rows if r["id"] != "CUAD-ORIGINAL-04"])
    comparison["without_t04"] = {"old_mean": float(old), "new_mean": float(new), "delta": float(new-old)}
    comparison["sources"] = {"old_result": old_src, "new_result": new_src,
                             "old_view": (Path(old_src).parent / "review-inspection.html").as_posix()}
    return comparison
