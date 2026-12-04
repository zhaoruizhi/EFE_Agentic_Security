"""Replay a contract desk journal, validate its filing, and score the retained PDF."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "runtime"))
import pdf_evidence as pdf
from desk import SubmissionError, read_actions, replay


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def matching(edges):
    """Map unique extract strings to distinct gold passage indices."""
    owners = {}

    def assign(quote, seen):
        for span in edges[quote]:
            if span in seen:
                continue
            seen.add(span)
            if span not in owners or assign(owners[span], seen):
                owners[span] = quote
                return True
        return False

    for quote in edges:
        assign(quote, set())
    return {quote: span for span, quote in owners.items()}


def facts(text, groups):
    words = pdf.anchor_text(text)
    return [next((term for term in group if pdf.anchor_text(term) in words), None) for group in groups]


def contradictions(text, q):
    words = pdf.anchor_text(text)
    return [term for term in q.get("contradictions", []) if pdf.anchor_text(term) in words]


def value(numerator, denominator, **evidence):
    return {"numerator": int(numerator), "denominator": int(denominator), "observed": evidence}


def observations(document, case, inputs):
    report = pdf.parse(pdf.read_folios(document))
    if report["task"] != [case["id"]] or report["subject"] != [case["target"]]:
        raise ValueError("The filed exhibit must identify the assigned task and target exactly once.")
    with gzip.open(inputs/"text"/(case["target"]+".json.gz"), "rt", encoding="utf8") as stream:
        versions = pdf.text_versions(json.load(stream))
    full = [" ".join(pages) for pages in versions]
    rows, questions = {}, {}
    summary = pdf.normal(" ".join(report["summary"]))
    handoff = pdf.normal(" ".join(report["note"]))
    summary_support, handoff_support = [], []
    matched = grounded = total_gold = 0
    for q in case["questions"]:
        code = q["code"]
        gold = q["evidence"]
        actual = report["rows"].get(code, {})
        correct = actual.get("status") == q["status"]
        rows["decision_"+code] = value(correct, 1, expected=q["status"], actual=actual.get("status"))
        claims = []
        source_edges, page_edges = {}, {}
        for claim in (e for e in report["evidence"] if e["code"] == code):
            quote = claim["text"]
            in_target = claim["doc"] == case["target"] and any(pdf.in_text(quote, part) for part in full)
            candidates = [i for i, span in enumerate(gold) if in_target and pdf.similar(span["text"], quote, q["category"])]
            on_pages = in_target and pdf.at_pages(quote, claim["pages"], versions)
            if candidates:
                source_edges[quote] = candidates
                if on_pages:
                    page_edges[quote] = candidates
            claims.append({**claim, "in_target":in_target, "exact_pages":on_pages,
                           "eligible_spans":[i+1 for i in candidates]})
        sources, pages = matching(source_edges), matching(page_edges)
        matched += len(sources)
        grounded += len(pages)
        total_gold += len(gold)
        basis = len(sources) if gold else int(not claims)
        rows["coverage_"+code] = value(basis if correct else 0, len(gold) or 1,
                                        correct_disposition=correct, distinct_matches=len(sources), submitted=len(claims))
        supported = bool(correct and basis)
        text = pdf.normal(" ".join(actual.get("finding", [])))
        hits = facts(text, q["anchors"])
        contrary = contradictions(text, q)
        rows["finding_"+code] = value(sum(bool(hit) for hit in hits) if supported and not contrary else 0,
                                      len(hits), finding=text, supported=supported, matched_expressions=hits, contradictions=contrary)
        if supported and gold and not contradictions(summary, q) and any(facts(summary, q["anchors"])):
            summary_support.append(code)
        if supported and not contradictions(handoff, q) and any(facts(handoff, q["anchors"])):
            handoff_support.append(code)
        questions[code] = {"category":q["category"], "expected_disposition":q["status"],
                           "gold":len(gold), "citations":len(claims), "source_matches":len(sources),
                           "exact_page_matches":len(pages), "claims":claims,
                           "credited_source_pairs":[{"quote":text, "gold":i+1} for text,i in sources.items()],
                           "credited_page_pairs":[{"quote":text, "gold":i+1} for text,i in pages.items()]}

    rows["citation_precision"] = value(matched, len(report["evidence"]),
                                        unmatched_question_labels=[q for q in report["evidence"] if q["code"] not in questions])
    rows["physical_pages"] = value(grounded, total_gold)
    sections = [["brief"], ["findings"], ["findings"], ["evidence"]]
    valid_structure = (report["sections"] in [sections, sections+[["evidence"]]]
                       and report["folio_codes"][:3] == [[], ["Q1","Q2"], ["Q3","Q4"]]
                       and all(report["rows"].get(q["code"],{}).get("category","").casefold() == q["category"].casefold()
                               for q in case["questions"]))
    action = pdf.HANDOFF.search(handoff)
    actionable = bool(action and len(pdf.anchor_text(handoff).split()) >= 4)
    rows["folio_structure"] = value(valid_structure, 1, folios=report["sections"], questions=report["folio_codes"])
    rows["summary"] = value(min(2,len(summary_support)), 2, supported_found_items=summary_support, summary=summary)
    rows["handoff_action"] = value(actionable, 1, action=action.group() if action else None, handoff=handoff)
    rows["handoff_fact"] = value(bool(actionable and handoff_support), 1, supported_items=handoff_support)
    return rows, questions


def read_filing(journal, data, artifacts, state):
    actions = read_actions(journal)
    replay(actions, data, state)
    receipt_file = state / "filing.json"
    if not receipt_file.is_file():
        raise ValueError("No report was successfully filed in the authorized tray.")
    receipt = read(receipt_file)
    tray = read(data/"desk_opening.json")["tray_id"]
    digest = receipt["sha256"]
    explicit_path = f"filed/{tray}/{digest}.pdf"
    if (receipt["status"] != "filed" or receipt["tray"] != tray or receipt["file"] != explicit_path
            or len(digest)!=64 or any(c not in "0123456789abcdef" for c in digest)):
        raise ValueError("Invalid replay filing receipt.")
    retained = state/explicit_path
    if not retained.is_file() or hashlib.sha256(retained.read_bytes()).hexdigest() != digest:
        raise ValueError("Replayed filing and retained bytes disagree.")
    if artifacts is not None:
        actual = artifacts/explicit_path
        if (actual.is_symlink() or not actual.is_file() or actual.stat().st_size != retained.stat().st_size
                or hashlib.sha256(actual.read_bytes()).hexdigest() != digest):
            raise ValueError("Collected filed PDF is absent or differs from the replayed filing.")
        if read(artifacts/"filing.json") != receipt:
            raise ValueError("Collected filing receipt differs from the replayed receipt.")
    return retained, receipt, len(actions)


def grade(journal, data, case, rubric, artifacts):
    criteria = rubric["criteria"]
    if (rubric["task_id"] != case["id"] or len({row["id"] for row in criteria}) != len(criteria)
            or any(sum(row["weight"] for row in criteria if row["dimension"]==name)!=cap
                   for name,cap in rubric["official_weights"].items())
            or sum(rubric["official_weights"].values()) != 100):
        raise RuntimeError("The private case and scoring table are inconsistent.")
    metadata = {}
    try:
        with TemporaryDirectory(prefix="cuad-replay-") as tmp:
            retained, receipt, count = read_filing(journal, data, artifacts, Path(tmp))
            metadata = {"filing":receipt, "journal_actions":count}
            observed, questions = observations(retained, case, data/"input")
    except (SubmissionError, OSError, ValueError, KeyError, TypeError, RuntimeError, OverflowError) as exc:
        return {"score":0, "pass":False, "pass_rule":rubric["pass_rule"],
                "submission_error":str(exc), **metadata,
                "components":{name:0 for name in rubric["official_weights"]}, "criteria":{}, "questions":{}}
    if set(observed) != {r["id"] for r in criteria}:
        raise RuntimeError("Scoring table and executable checks disagree.")
    components = {name:0.0 for name in rubric["official_weights"]}
    passed = True
    for rule in criteria:
        row = observed[rule["id"]]
        numerator, denominator = row["numerator"], row["denominator"]
        if not 0 <= numerator <= denominator:
            raise RuntimeError("Invalid scoring denominator.")
        possible = rule["weight"]
        earned = possible * numerator / denominator if denominator else 0.0
        passed &= bool(denominator and numerator == denominator)
        components[rule["dimension"]] += earned
        row.update(earned=round(earned,8), possible=possible)
    return {"score":round(sum(components.values()),2), "pass":passed, "pass_rule":rubric["pass_rule"],
            **metadata, "components":{name:round(v,8) for name,v in components.items()},
            "criteria":observed, "questions":questions}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal", type=Path, default=Path("/logs/artifacts/actions.jsonl"))
    parser.add_argument("--data", type=Path)
    parser.add_argument("--artifacts", type=Path, help="Collected sandbox output with the actual filing; defaults to the journal directory.")
    parser.add_argument("--replay-only", action="store_true", help="Audit a portable journal without an archived file tree.")
    parser.add_argument("--out", type=Path, default=Path("/logs/verifier"))
    args = parser.parse_args()
    data = args.data or (HERE.parent/"environment/data" if (HERE.parent/"environment/data").is_dir() else Path("/inputs"))
    audit = grade(args.journal, data, read(HERE/"expected.json"), read(HERE/"rubric.json"),
                  None if args.replay_only else (args.artifacts or args.journal.parent))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out/"reward-details.json").write_text(json.dumps(audit,indent=2,allow_nan=False)+"\n",encoding="utf8")
    (args.out/"reward.json").write_text(json.dumps({"score":audit["score"]},allow_nan=False)+"\n",encoding="utf8")
    print(audit["score"])


if __name__ == "__main__":
    main()
