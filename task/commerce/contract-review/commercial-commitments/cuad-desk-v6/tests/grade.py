"""Replay a contract desk journal, validate its filing, and score the retained PDF."""
import argparse
from difflib import SequenceMatcher
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "runtime"))
import pdf_evidence as pdf
import schedule
from desk import SubmissionError, read_actions, replay


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def local_passages(quote, gold, contexts):
    """Find local support for distinct gold passages, including neighboring passages in one entry."""
    words = pdf.anchor_text(quote).split()
    supported, relevant, covered_positions = [], [], set()
    for i, passage in enumerate([*gold, *contexts]):
        source = pdf.anchor_text(passage["text"]).split()
        block = SequenceMatcher(None, source, words, autojunk=False).find_longest_match()
        if not source or 2 * block.size < len(source):
            continue
        relevant.append(i + 1)
        covered_positions.update(range(block.b, block.b + block.size))
        if i < len(gold):
            supported.append(i + 1)
    focused = bool(words and 5 * len(covered_positions) >= 4 * len(words))
    return supported, relevant if focused else []




def evidence_summary(claims, require_page=False):
    """Assign one representative extract per supported obligation for the audit trail."""
    credited = {}
    for claim in claims:
        if not require_page or claim["exact_pages"]:
            for span in claim["eligible_spans"]:
                credited.setdefault(span, claim["text"])
    return [{"quote": quote, "gold": span} for span, quote in sorted(credited.items())]


def necessary_entry_count(claims):
    """Smallest number of entries required to cover the union of supported obligations."""
    costs = {frozenset(): 0}
    for claim in claims:
        spans = frozenset(claim["precision_units"])
        for previous, count in list(costs.items()):
            combined = previous | spans
            if count + 1 < costs.get(combined, float("inf")):
                costs[combined] = count + 1
    all_spans = frozenset().union(*costs)
    return costs[all_spans]


def assess_propositions(text, question, *, brief=False):
    """Expose both the matched expressions and any contradicting operative assertion."""
    words = pdf.anchor_text(text.replace("%", " percent "))
    facts = []
    propositions = question.get("brief_propositions", question["propositions"]) if brief else question["propositions"]
    for proposition in propositions:
        hits = [re.search(pattern, words) for pattern in proposition["all_patterns"]]
        facts.append({"name": proposition["name"], "matched": all(hits),
                      "expressions": [hit.group().strip() if hit else None for hit in hits]})

    conflicts = []
    # Separate sentences and contrasting clauses so an expressly rejected assertion
    # does not become a positive instruction to take that action.
    for clause in re.split(r"[.!?;\n]|\b(?:but|whereas|instead)\b", text, flags=re.I):
        normalized = pdf.anchor_text(clause)
        for rule in question["incompatible"]:
            if rule.get("except_clause") and re.search(rule["except_clause"], normalized):
                continue
            for hit in re.finditer(rule["pattern"], normalized):
                if rule.get("except_if") and re.search(rule["except_if"], hit.group()):
                    continue
                prefix = normalized[:hit.start()]
                if re.search(r"\b(?:not|never|no|neither|cannot|reject|decline|without)(?: [\w]+){0,4}\s*$", prefix):
                    continue
                conflicts.append({"name": rule["name"], "expression": hit.group().strip()})
                if not brief:
                    for index in rule["invalidates"]:
                        facts[index]["matched"] = False
    return facts, conflicts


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
    application = read(HERE / "application.json")
    handoff_conflicts = []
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
        for claim in (e for e in report["evidence"] if e["code"] == code):
            quote = claim["text"]
            in_target = claim["doc"] == case["target"] and any(pdf.in_text(quote, part) for part in full)
            candidates, precision = local_passages(quote, gold, q["context"]) if in_target else ([], [])
            on_pages = in_target and pdf.at_pages(quote, claim["pages"], versions)
            claims.append({**claim, "in_target":in_target, "exact_pages":on_pages,
                           "eligible_spans":candidates, "precision_units":precision})
        sources = evidence_summary(claims)
        pages = evidence_summary(claims, require_page=True)
        required_entries = necessary_entry_count(claims)
        matched += required_entries
        grounded += len(pages)
        total_gold += len(gold)
        text = pdf.normal(" ".join(actual.get("finding", [])))
        rows["application_"+code] = schedule.assess(code, text, application[code])
        propositions, contrary = assess_propositions(text, q)
        # Findings grade the signed business propositions. Source reliability and
        # page location are separately measurable in the 30-point evidence dimension.
        earned = sum(f["matched"] for f in propositions) if correct else 0
        rows["finding_"+code] = value(earned, len(propositions), finding=text, supported=correct,
                                     propositions=propositions, contradictions=contrary)
        summary_facts, summary_errors = assess_propositions(summary, q, brief=True)
        handoff_facts, handoff_errors = assess_propositions(handoff, q, brief=True)
        handoff_conflicts.extend(handoff_errors)
        if correct and gold and sources and not summary_errors and any(f["matched"] for f in summary_facts):
            summary_support.append(code)
        if correct and not handoff_errors and any(f["matched"] for f in handoff_facts):
            handoff_support.append(code)
        questions[code] = {"category":q["category"], "expected_disposition":q["status"],
                           "gold":len(gold), "citations":len(claims), "source_matches":len(sources),
                           "exact_page_matches":len(pages), "claims":claims,
                           "necessary_entries":required_entries,
                           "credited_source_pairs":sources, "credited_page_pairs":pages}

    responsive = [claim for question in questions.values() for claim in question["claims"] if claim["eligible_spans"]]
    combined = [claim["text"] for claim in responsive if len(claim["eligible_spans"]) > 1]
    rows["separate_entries"] = value(bool(responsive) and not combined, 1,
                                     responsive_entries=len(responsive), bundled_entries=combined)
    rows["citation_precision"] = value(matched, len(report["evidence"]),
                                        unmatched_question_labels=[q for q in report["evidence"] if q["code"] not in questions])
    rows["physical_pages"] = value(grounded, total_gold)
    sections = [["brief"], ["findings"], ["findings"], ["evidence"]]
    valid_structure = (report["sections"] in [sections, sections+[["evidence"]]]
                       and report["folio_codes"][:3] == [[], ["Q1","Q2"], ["Q3","Q4"]]
                       and all(report["rows"].get(q["code"],{}).get("category","").casefold() == q["category"].casefold()
                               for q in case["questions"]))
    action = pdf.HANDOFF.search(handoff) or re.search(
        r"\b(?:hold|withhold|release|reissue|attach|reroute|cancel|suspend|correct|recalculate|postpone|send)\b", handoff, re.I)
    actionable = bool(action and len(pdf.anchor_text(handoff).split()) >= 4 and not handoff_conflicts)
    rows["folio_structure"] = value(valid_structure, 1, folios=report["sections"], questions=report["folio_codes"])
    rows["summary"] = value(min(2,len(summary_support)), 2, supported_found_items=summary_support, summary=summary)
    rows["handoff_action"] = value(actionable, 1, action=action.group() if action else None, handoff=handoff, contradictions=handoff_conflicts)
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
