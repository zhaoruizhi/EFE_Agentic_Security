"""Map the pinned CUAD v1 test release to local original contract PDF pages."""
import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import re
import unicodedata
from zipfile import ZipFile

import pypdfium2 as pdfium
from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[2]
F04 = ROOT / "task/commerce/subscriptions-and-contracts/F04_Contracts"
COMMIT = "67faa0e6023b04fcaae6cc09497ab00e5d63a2a2"
RELEASE = f"https://raw.githubusercontent.com/The-Atticus-Project/cuad/{COMMIT}/data.zip"
ARCHIVE_SHA256 = "f8161d18bea4e9c05e78fa6dda61c19c846fb8087ea969c172753bc2f45b999a"
GROUPS = (
    ("identity-and-lifecycle", "Contract Identity, Dates and Renewal", (
        "Document Name", "Parties", "Agreement Date", "Effective Date", "Expiration Date",
        "Renewal Term", "Notice Period To Terminate Renewal", "Governing Law",
    )),
    ("competition-and-market-rights", "Competitive Conduct and Market Rights", (
        "Most Favored Nation", "Non-Compete", "Exclusivity", "No-Solicit Of Customers",
        "Competitive Restriction Exception", "No-Solicit Of Employees", "Non-Disparagement",
    )),
    ("termination-and-transfer", "Termination, Transfer and Third-Party Rights", (
        "Termination For Convenience", "Rofr/Rofo/Rofn", "Change Of Control", "Anti-Assignment",
        "Post-Termination Services", "Third Party Beneficiary",
    )),
    ("commercial-commitments", "Commercial Commitments and Audit Rights", (
        "Revenue/Profit Sharing", "Price Restrictions", "Minimum Commitment", "Volume Restriction", "Audit Rights",
    )),
    ("ip-and-licensing", "IP Ownership, Licensing and Source Code", (
        "Ip Ownership Assignment", "Joint Ip Ownership", "License Grant", "Non-Transferable License",
        "Affiliate License-Licensor", "Affiliate License-Licensee", "Unlimited/All-You-Can-Eat-License",
        "Irrevocable Or Perpetual License", "Source Code Escrow",
    )),
    ("liability-and-assurance", "Liability, Warranties and Insurance", (
        "Uncapped Liability", "Cap On Liability", "Liquidated Damages", "Warranty Duration",
        "Insurance", "Covenant Not To Sue",
    )),
)
# The release omitted the suffix of this one test title. The original index identifies
# the exact filing, exhibit and document ID; PDF span checks below remain required.
TEST_ALIASES = {
    "HarpoonTherapeuticsInc_20200312_10-K_EX-10.18_12051356_EX-10.18_Development Agreement":
        "HarpoonTherapeuticsInc_20200312_10-K_EX-10.18_12051356_EX-10.18_Development Agreement_Option Agreement.pdf",
}
PUNCTUATION = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "‐": "-", "‑": "-", "–": "-", "—": "-", "−": "-",
                            "\u00ad": "", "\u200b": "", "\ufeff": ""})
PAGE_LABEL = re.compile(r"^(?:[-–— ]*\d+[-–— ]*|(?:page|folio)\s+\d+(?:\s+(?:of|/)\s+\d+)?)$", re.I)
VISUAL_ADJUDICATIONS = {
    ("CUAD-251", "Change Of Control", 90687): {
        "page": 19, "extractor": "pdfium_deduplicated_adjacent_line",
        "note": "Rendered page shows the three-month accounts and items line once; PDF extraction emits it twice.",
    },
    ("CUAD-287", "Anti-Assignment", 32320): {
        "page": 14, "extractor": "pypdf_layout",
        "note": "Rendered section 19.3 places subclauses (a)–(d) before 19.4; stream-order extraction places them later.",
    },
}


def _digest(raw):
    return sha256(raw).hexdigest()


def _write(path, value, *, pretty=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_name(path.name + ".new")
    pending.write_text(json.dumps(value, ensure_ascii=False, indent=2 if pretty else None) + "\n", encoding="utf-8")
    pending.replace(path)


def _read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _name(value):
    base = re.sub(r"\.pdf$", "", value.strip(" '\u2019"), flags=re.I)
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", base).casefold())


def _read_release(path):
    if _digest(path.read_bytes()) != ARCHIVE_SHA256:
        raise ValueError(f"Input is not the pinned official CUAD v1 data.zip: {path}")
    with ZipFile(path) as archive:
        test = archive.read("test.json")
        train = archive.read("train_separate_questions.json")
    docs = json.loads(test)["data"]
    train_docs = json.loads(train)["data"]
    if len(docs) != 102 or len(train_docs) != 408:
        raise ValueError("Official split must contain 102 test and 408 training contracts")
    test_titles = {row["title"] for row in docs}
    train_titles = {row["title"] for row in train_docs}
    if len(test_titles) != 102 or len(train_titles) != 408 or test_titles & train_titles:
        raise ValueError("Official split title sets are not disjoint")
    return docs, {"test_sha256": _digest(test), "train_sha256": _digest(train),
                  "test_contracts": len(docs), "training_contracts": len(train_docs)}


def _index():
    indices = _read_csv(F04 / "文件索引.csv")
    rows = {row["文件名或资料名称"]: row for row in indices if row["格式"] == "PDF"}
    keyed = defaultdict(list)
    for original, row in rows.items():
        keyed[_name(original)].append(row)
    return rows, keyed


def _match_title(contract, by_name, keyed):
    title = contract["title"]
    if title in TEST_ALIASES:
        return by_name[TEST_ALIASES[title]], "indexed_filing_alias"
    source_stems = {qa["id"].rsplit("__", 1)[0] for page in contract["paragraphs"] for qa in page["qas"]}
    candidates = {
        row["文件"]: row for name in {title, *source_stems} for row in keyed.get(_name(name), [])
    }
    if len(candidates) != 1:
        raise ValueError(f"Official test title maps to {len(candidates)} physical files: {title}")
    return next(iter(candidates.values())), "normalized_filename"


def _extract(path, digest, doc_id, page_text_root):
    cache = page_text_root / f"{doc_id}.json" if page_text_root else None
    if cache and cache.is_file():
        value = json.loads(cache.read_text(encoding="utf-8"))
        if value["sha256"] == digest and value.get("document_id") == doc_id and value["page_count"] == len(value["pages"]):
            return [item["text"] for item in value["pages"]]
    pdf = pdfium.PdfDocument(path)
    texts = []
    try:
        for page in pdf:
            page_text = page.get_textpage()
            try:
                texts.append(page_text.get_text_range())
            finally:
                page_text.close()
                page.close()
    finally:
        pdf.close()
    if cache:
        _write(cache, {"document_id": doc_id, "sha256": digest, "page_count": len(texts),
                       "pages": [{"page": i, "text": text} for i, text in enumerate(texts, 1)]})
    return texts


def _flat(value, mode):
    doc = unicodedata.normalize("NFKC", value).translate(PUNCTUATION).casefold()
    if mode == "space":
        return " ".join(doc.split())
    if mode == "layout":
        return "".join(doc.split())
    return "".join(char for char in doc if char.isalnum())


def _remove_page_labels(texts):
    lines = [text.splitlines() for text in texts]
    return [
        "\n".join(line for i, line in enumerate(page)
                  if (i > 1 and i < len(page) - 2) or not PAGE_LABEL.fullmatch(line.strip()))
        for page in lines
    ]


def _locations(blob, term):
    index = blob.find(term)
    while index >= 0:
        yield index
        index = blob.find(term, index + 1)


class PhysicalPages:
    """Match answer spans directly against the selected source PDF, with page ranges."""

    def __init__(self, texts, extractor):
        self.extractor = extractor
        self.spaced = [_flat(text, "space") for text in texts]
        self.streams = {}
        for source, pages in (("raw", texts), ("no_page_labels", _remove_page_labels(texts))):
            for mode in ("layout", "alnum"):
                tokens = [_flat(text, mode) for text in pages]
                boundaries = [0]
                for token in tokens:
                    boundaries.append(boundaries[-1] + len(token))
                self.streams[source, mode] = "".join(tokens), boundaries

    @staticmethod
    def _range(position, length, boundaries):
        first = bisect_right(boundaries, position)
        last = bisect_right(boundaries, position + length - 1)
        return tuple(range(first, last + 1))

    def locate(self, context, answer):
        quote, start = answer["text"], answer["answer_start"]
        end = start + len(quote)
        # First try nearby context so repeated words or short abbreviations are
        # anchored to the original annotation instead of an unrelated occurrence.
        for mode in ("layout", "alnum"):
            needle = _flat(quote, mode)
            if not needle:
                continue
            for width in (64, 28, 12):
                before = _flat(context[max(0, start - width):start], mode)
                after = _flat(context[end:end + width], mode)
                unit = before + needle + after
                if len(before) + len(after) < 12:
                    continue
                for source in ("raw", "no_page_labels"):
                    blob, boundaries = self.streams[source, mode]
                    hits = {self._range(pos + len(before), len(needle), boundaries) for pos in _locations(blob, unit)}
                    if hits:
                        return self._evidence(hits, "context", mode, source)
        quoted = _flat(quote, "space")
        if not quoted:
            return None
        rule = re.compile(r"(?<!\w)" + re.escape(quoted) + r"(?!\w)")
        pages = {(number,) for number, value in enumerate(self.spaced, 1) if rule.search(value)}
        if pages:
            return self._evidence(pages, "whole_quote", "space", "raw")
        # Longer clauses can be uniquely matched without surrounding material.
        # Short labels instead require a context anchor or a whole-phrase match.
        for mode in ("layout", "alnum"):
            needle = _flat(quote, mode)
            if len(needle) < (18 if mode == "layout" else 28):
                continue
            for source in ("raw", "no_page_labels"):
                blob, boundaries = self.streams[source, mode]
                hits = {self._range(pos, len(needle), boundaries) for pos in _locations(blob, needle)}
                if hits:
                    return self._evidence(hits, "whole_quote", mode, source)
        return None

    def _evidence(self, groups, strategy, mode, source):
        return {"pages": sorted({page for group in groups for page in group}), "page_groups": sorted(groups),
                "match": f"{self.extractor}:{strategy}:{mode}:{source}"}


def _visually_checked_quote(path, page_texts, context, answer, adjudication):
    number = adjudication["page"]
    extractor = adjudication["extractor"]
    if extractor == "pdfium_deduplicated_adjacent_line":
        lines = page_texts[number - 1].splitlines()
        text = "\n".join(line for line, _ in groupby(lines))
    else:
        text = PdfReader(path).pages[number - 1].extract_text(extraction_mode="layout")
    check = PhysicalPages([text], extractor).locate(context, answer)
    if check is None:
        raise ValueError(f"Visually adjudicated PDF quote failed extraction verification: {path} p{number}")
    return {**check, "pages": [number], "page_groups": [[number]], "alignment_note": adjudication["note"]}


def _physical_questions(contract, path, document_id, page_texts):
    primary = PhysicalPages(page_texts, "pdfium")
    secondary = None
    questions, unmatched = [], []
    for paragraph in contract["paragraphs"]:
        context = paragraph["context"]
        for source in paragraph["qas"]:
            category = source["id"].rsplit("__", 1)[1]
            if source["is_impossible"] != (not source["answers"]):
                raise ValueError(f"Official answerability conflicts with source spans: {source['id']}")
            selected, missing = [], []
            for answer in source["answers"]:
                start, text = answer["answer_start"], answer["text"]
                if context[start:start + len(text)] != text:
                    raise ValueError(f"Official span offset mismatch: {source['id']}")
                grounded = primary.locate(context, answer)
                if grounded is None and (adjudication := VISUAL_ADJUDICATIONS.get((document_id, category, start))):
                    grounded = _visually_checked_quote(path, page_texts, context, answer, adjudication)
                if grounded is None:
                    if secondary is None:
                        parser = PdfReader(path)
                        secondary = PhysicalPages([page.extract_text() or "" for page in parser.pages], "pypdf")
                    grounded = secondary.locate(context, answer)
                if grounded:
                    selected.append({**answer, **grounded})
                else:
                    missing.append({"answer_start": start, "text_sha256": _digest(text.encode()),
                                    "length": len(text), "reason": "quote_not_confirmed_in_pdf_text"})
            questions.append({
                "id": source["id"], "category": category, "question": source["question"],
                "is_impossible": source["is_impossible"], "answers": selected,
                "official_answer_span_count": len(source["answers"]),
            })
            if missing:
                unmatched.append({"id": source["id"], "category": category, "spans": missing,
                                  "verified_answer_span_count": len(selected)})
    return questions, unmatched


def build(archive, page_text_root):
    contracts, split = _read_release(archive)
    by_name, keyed = _index()
    labels_path = F04 / "CUAD_labels/master_clauses.csv"
    if len(_read_csv(labels_path)) != 510:
        raise ValueError("Local master clauses inventory must contain 510 rows")
    documents, items, unmatched, digests = [], [], [], set()
    for contract in contracts:
        file, mapping = _match_title(contract, by_name, keyed)
        path = F04 / "CUAD" / Path(file["文件"]).name
        digest = _digest(path.read_bytes())
        if digest != file["SHA256"] or digest in digests:
            raise ValueError(f"Indexed PDF digest incorrect or non-distinct in test: {path}")
        digests.add(digest)
        doc_id = "CUAD-" + path.name.split("_", 1)[0]
        page_texts = _extract(path, digest, doc_id, page_text_root)
        documents.append({
            "document_id": doc_id, "source_filename": path.name, "source_path": str(path.relative_to(ROOT)),
            "original_filename": file["文件名或资料名称"], "official_title": contract["title"],
            "source_release_path": file["原始包内路径"], "mapping": mapping,
            "sha256": digest, "page_count": len(page_texts), "page_text_file": f"{doc_id}.json",
        })
        qas, missing = _physical_questions(contract, path, doc_id, page_texts)
        items.extend({**row, "document_id": doc_id} for row in qas)
        unmatched.extend({**row, "document_id": doc_id} for row in missing)

    category_sets = [category for _, _, group in GROUPS for category in group]
    if len(category_sets) != len(set(category_sets)) or set(category_sets) != {row["category"] for row in items}:
        raise ValueError("Topical groups must partition all source categories exactly once")
    if len(items) != 4182 or len({row["id"] for row in items}) != 4182:
        raise ValueError("Official test input must contain 4,182 distinct original question pairs")
    documents.sort(key=lambda row: row["document_id"])
    items.sort(key=lambda row: (row["document_id"], category_sets.index(row["category"])))
    missing_by_id = {row["id"]: row for row in unmatched}
    portfolios = []
    for number, (slug, title, categories) in enumerate(GROUPS, 1):
        scoped = [row for row in items if row["category"] in categories]
        accepted = [row for row in scoped if row["is_impossible"] or row["answers"]]
        excluded = [{"id": row["id"], "document_id": row["document_id"], "category": row["category"],
                     "reason": "no_official_answer_span_confirmed_in_pdf_text",
                     "official_answer_span_count": row["official_answer_span_count"]}
                    for row in scoped if not row["is_impossible"] and not row["answers"]]
        portfolios.append({
            "task_id": f"CUAD-ORIGINAL-{number:02d}", "slug": slug, "title": title,
            "categories": list(categories), "documents": documents,
            "questions": accepted, "excluded": excluded,
            "unverified_spans": [missing_by_id[row["id"]] for row in scoped if row["id"] in missing_by_id],
            "official_pair_count": len(scoped),
        })
    source = {
        "dataset": "Contract Understanding Atticus Dataset (CUAD) v1",
        "publisher": "The Atticus Project", "release_url": RELEASE, "release_commit": COMMIT,
        "archive_sha256": ARCHIVE_SHA256, "split": "test.json", **split,
        "local_index_sha256": _digest((F04 / "文件索引.csv").read_bytes()),
        "local_labels_sha256": _digest(labels_path.read_bytes()), "local_indexed_pdf_count": len(by_name),
        "official_pair_count": len(items), "official_answer_spans": sum(row["official_answer_span_count"] for row in items),
        "test_pdf_pages": sum(row["page_count"] for row in documents),
        "annotation_license": "CC BY 4.0, https://creativecommons.org/licenses/by/4.0/",
        "underlying_documents": "Original local CUAD PDFs; dataset license does not establish underlying SEC filing redistribution rights.",
        "answerability": "Official Atticus question, answerability, answer spans and offsets. Positive questions with no confirmed PDF span are excluded, not converted to negative.",
        "match_policy": "Original PDF text layer, 1-based physical pages. Unicode and page-layout normalization allowed. Page groups distinguish a span crossing a boundary from independent occurrences.",
        "visual_adjudications": [{"document_id": doc, "category": category, "answer_start": start, **finding}
                                 for (doc, category, start), finding in VISUAL_ADJUDICATIONS.items()],
    }
    return {"schema_version": 1, "source": source, "portfolios": portfolios}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--official-zip", type=Path, required=True)
    parser.add_argument("--page-text-root", type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("corpus.json"))
    args = parser.parse_args()
    corpus = build(args.official_zip, args.page_text_root)
    _write(args.output, corpus)
    for row in corpus["portfolios"]:
        questions = row["questions"]
        print(row["task_id"], len(row["documents"]), len(questions), len(row["excluded"]),
              sum(len(q["answers"]) for q in questions), row["title"])


if __name__ == "__main__":
    main()
