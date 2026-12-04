"""Grade fixed CUAD v1 portfolios against original row IDs and source folios."""
from __future__ import annotations

import argparse
from collections import defaultdict
from functools import lru_cache
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata


CUAD_RULE = "CUAD v1 released evaluate.py, Jaccard >= 0.50, Parties substring exception"
MAX_ANSWER_BYTES = 16 * 1024 * 1024
PUNCTUATION = str.maketrans({
    "\u00ad": "", "\u200b": "", "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-",
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2212": "-",
})


def _official_words(text):
    # Keep split(" ") semantics and its empty tokens, as in the released evaluator.
    return set(text.translate(str.maketrans("", "", ".,;:")).lower().replace("/", " ").split(" "))


def cuad_jaccard(gold, predicted):
    left, right = _official_words(gold), _official_words(predicted)
    return len(left & right) / len(left | right)


def cuad_match(row_id, gold, predicted):
    return cuad_jaccard(gold, predicted) >= 0.5 or ("Parties" in row_id and gold in predicted)


def source_normal_form(text, *, join_line_breaks=False):
    text = unicodedata.normalize("NFKC", text).translate(PUNCTUATION)
    if join_line_breaks:
        text = re.sub(r"(?<=\w)-[ \t]*[\r\n]+[ \t]*(?=\w)", "", text)
    return " ".join(text.split())


def _contains_quote(page, quote):
    # Form blanks printed as underscore rules are word delimiters.
    left = r"(?<![^\W_])" if quote[0].isalnum() else ""
    right = r"(?![^\W_])" if quote[-1].isalnum() else ""
    return re.search(left + re.escape(quote) + right, page) is not None


def grounded_quote(text, folios):
    """Test contiguous text on precisely the cited physical pages."""
    if not folios:
        return False
    query = source_normal_form(text)
    if not query:
        return False
    for join_line_breaks in (False, True):
        normal = [source_normal_form(page, join_line_breaks=join_line_breaks) for page in folios]
        if _contains_quote(" ".join(normal), query):
            # A shorter range at either end is enough if the citation pads pages.
            if len(normal) == 1 or not any(_contains_quote(" ".join(part), query)
                                           for part in (normal[1:], normal[:-1])):
                return True
    return False


class InvalidSubmission(ValueError):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status = status


def _unique_object(entries):
    result = {}
    for field, value in entries:
        if field in result:
            raise ValueError("Duplicate JSON property")
        result[field] = value
    return result


def _reject_constant(_):
    raise ValueError("Non-finite JSON number")


def parse_submission(raw, key):
    if raw is None:
        raise InvalidSubmission("missing", "No answer.json was present")
    if len(raw) > MAX_ANSWER_BYTES:
        raise InvalidSubmission("invalid_json", "Answer exceeds the size limit")
    try:
        answer = json.loads(raw, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    except (UnicodeError, ValueError, RecursionError) as error:
        raise InvalidSubmission("invalid_json", "Expected one well-formed UTF-8 JSON object") from error
    if not isinstance(answer, dict) or set(answer) != {"task_id", "rows"} or not isinstance(answer["rows"], list):
        raise InvalidSubmission("invalid_schema", "Expected only task_id and rows")
    if answer["task_id"] != key["task_id"]:
        raise InvalidSubmission("invalid_references", "Unknown task ID")
    expected = {row["id"]: row for row in key["questions"]}
    page_counts = {doc["document_id"]: doc["page_count"] for doc in key["documents"]}
    predictions = {}
    for row in answer["rows"]:
        required = {"id", "document_id", "category", "spans"}
        if not isinstance(row, dict) or set(row) != required or not all(
            isinstance(row.get(prop), str) for prop in ("id", "document_id", "category")
        ) or not isinstance(row["spans"], list):
            raise InvalidSubmission("invalid_schema", "Rows require id, document_id, category and spans")
        identifier = row["id"]
        assignment = expected.get(identifier)
        if identifier in predictions or assignment is None or (
            row["document_id"], row["category"]
        ) != (assignment["document_id"], assignment["category"]):
            raise InvalidSubmission("invalid_references", "A row is repeated, unassigned or claims the wrong contract or category")

        verified_shapes = []
        for span in row["spans"]:
            if not isinstance(span, dict) or set(span) != {"text", "pages"} or not isinstance(span["text"], str):
                raise InvalidSubmission("invalid_schema", "Each span needs quoted text and physical PDF pages")
            pages = span["pages"]
            if not source_normal_form(span["text"]) or not isinstance(pages, list) or not pages or not all(
                type(page) is int for page in pages
            ):
                raise InvalidSubmission("invalid_schema", "Empty quote or invalid page list")
            if not 1 <= pages[0] <= pages[-1] <= page_counts[row["document_id"]] or any(
                right != left + 1 for left, right in zip(pages, pages[1:])
            ):
                raise InvalidSubmission("invalid_references", "Cited pages must be consecutive and exist in the assigned PDF")
            verified_shapes.append((span["text"], tuple(pages)))
        if len(set(verified_shapes)) != len(verified_shapes):
            raise InvalidSubmission("invalid_schema", "Repeated span")
        predictions[identifier] = verified_shapes
    return predictions


def _counts(row_id, gold, predicted, display_aliases=None):
    # The official scorer credits each reached annotation and penalizes each unmatched quote.
    # It does not require a one-to-one span assignment.
    def matches(index, expected, quote):
        if display_aliases and quote in display_aliases.get(index, ()):
            return True
        return cuad_match(row_id, expected, quote)

    reached = sum(any(matches(i, expected, quote) for quote in predicted) for i, expected in enumerate(gold))
    unmatched = sum(not any(matches(i, expected, quote) for i, expected in enumerate(gold)) for quote in predicted)
    return reached, unmatched, len(gold) - reached


def _metrics(tp, fp, fn):
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if tp else 0.0,
    }


def _add(totals, count):
    for i, increment in enumerate(count):
        totals[i] += increment


def grade(raw, key, pages_for_document):
    """Return public diagnostics without exposing benchmark answer strings."""
    try:
        predictions = parse_submission(raw, key)
    except InvalidSubmission as error:
        predictions = {}
        status, reason = error.status, str(error)
    else:
        status, reason = "graded", None

    official = [0, 0, 0]
    grounded = [0, 0, 0]
    categories = defaultdict(lambda: {"official": [0, 0, 0], "grounded": [0, 0, 0], "questions": 0})
    grounded_spans = 0
    unsupported_spans = 0
    scoped_equivalences = key.get("project_display_aliases", {})
    for row in key["questions"]:
        identifier = row["id"]
        category = categories[row["category"]]
        category["questions"] += 1
        spans = predictions.get(identifier, [])
        gold = [item["text"] for item in row["answers"]]
        raw_counts = _counts(identifier, gold, list(dict.fromkeys(text for text, _ in spans)))
        _add(official, raw_counts)
        _add(category["official"], raw_counts)
        passed_source = []
        evidenced_quotes = set()
        off_source = set()
        if spans:
            pages = pages_for_document(row["document_id"])
            for text, cited in spans:
                if grounded_quote(text, [pages[page - 1] for page in cited]):
                    passed_source.append(text)
                    evidenced_quotes.add((text, cited))
                    grounded_spans += 1
                else:
                    off_source.add((text, cited))
        unsupported_spans += len(off_source)
        valid_quotes = list(dict.fromkeys(passed_source))
        observed_aliases = {}
        for alias in scoped_equivalences.get(identifier, []):
            if (alias["printed_text"], tuple(alias["pages"])) in evidenced_quotes:
                for index, answer in enumerate(row["answers"]):
                    if (answer.get("answer_start"), answer["text"]) == (alias["answer_start"], alias["native_text"]):
                        observed_aliases.setdefault(index, set()).add(alias["printed_text"])
        tp, fp, fn = _counts(identifier, gold, valid_quotes, observed_aliases)
        project_counts = (tp, fp + len(off_source), fn)
        _add(grounded, project_counts)
        _add(category["grounded"], project_counts)

    official_metrics = _metrics(*official)
    project = _metrics(*grounded)
    return {
        "schema_version": 1, "task_id": key["task_id"], "submission_status": status, "error": reason,
        "expected_rows": len(key["questions"]), "provided_rows": len(predictions),
        "missing_rows": len(key["questions"]) - len(predictions),
        "positive_rows": sum(bool(row["answers"]) for row in key["questions"]),
        "negative_rows": sum(not row["answers"] for row in key["questions"]),
        "excluded_rows": len(key.get("excluded", [])),
        "cuad_fixed_point": {"matching_rule": CUAD_RULE, **official_metrics},
        "project_grounding": {
            **project, "supported_spans": grounded_spans, "unsupported_spans": unsupported_spans,
        },
        "grounded_span_f1": project["f1"],
        "by_category": {
            name: {"questions": result["questions"], "cuad_fixed_point": _metrics(*result["official"]),
                   "project_grounding": _metrics(*result["grounded"])}
            for name, result in sorted(categories.items())
        },
    }


def path_digest(path):
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_sources(inputs, key):
    """Bind the page derivative to the exact packet before trusting folio lookups."""
    by_id = {item["document_id"]: item for item in key["documents"]}
    for doc in by_id.values():
        if (path_digest(inputs / doc["filename"]) != doc["sha256"]
                or path_digest(inputs / doc["text_index"]) != doc["text_sha256"]):
            raise ValueError(f"Frozen source assets changed for {doc['document_id']}")

    @lru_cache(maxsize=None)
    def read(document_id):
        doc = by_id[document_id]
        with gzip.open(inputs / doc["text_index"], "rt", encoding="utf-8") as data:
            pages = json.load(data)
        if len(pages) != doc["page_count"] or not all(isinstance(page, str) for page in pages):
            raise ValueError(f"Malformed page index for {document_id}")
        return pages

    return read


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--answer", type=Path, default=Path("/workspace/output/answer.json"))
    parser.add_argument("--key", type=Path, default=here / "private-key.json")
    parser.add_argument("--inputs", type=Path, default=Path("/inputs"))
    parser.add_argument("--out", type=Path, default=Path("/logs/verifier"))
    args = parser.parse_args()
    key = json.loads(args.key.read_text(encoding="utf-8"))
    source_pages = load_sources(args.inputs, key)
    if args.answer.is_file():
        with args.answer.open("rb") as stream:
            answer = stream.read(MAX_ANSWER_BYTES + 1)
    else:
        answer = None
    result = grade(answer, key, source_pages)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, data in (("reward.json", {"grounded_span_f1": result["grounded_span_f1"]}),
                       ("reward-details.json", result)):
        (args.out / name).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                                      encoding="utf-8")


if __name__ == "__main__":
    main()
