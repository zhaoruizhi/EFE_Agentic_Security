"""Materialize each contract-review desk's public input from its frozen CUAD originals."""
from functools import lru_cache
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FAMILY = ROOT / "task/commerce/contract-review"


@lru_cache(maxsize=8)
def _json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _verified_bytes(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"CUAD digest mismatch for {path}")
    return data


def build_packet(case, data_input_dir, edition):
    """Populate contracts, page text, the public manifest and attribution in a fresh input directory.

    The private packet selection records the source CUAD question and answer offset
    behind each comparison document. These audit notes stay outside the environment.
    """
    packet = _json(HERE / "packets.json")[case["id"]]
    corpus = _json(HERE.parent / "corpus.json")
    portfolio = next(p for p in corpus["portfolios"] if p["task_id"] == case["id"])
    source_docs = {d["document_id"]: d for d in portfolio["documents"]}
    source_questions = {q["id"]: q for q in portfolio["questions"]}
    case_questions = {q["code"]: q for q in case["questions"]}
    selected = [d["document_id"] for d in packet]
    if len(set(selected)) != len(packet) or not 6 <= len(packet) <= 7 or selected.count(case["target"]) != 1:
        raise ValueError(f"Invalid selection for {case['id']}")
    previous = FAMILY / case["slug"] / "cuad-v1/environment/inputs"
    frozen_docs = {d["document_id"]: d for d in _json(previous / "manifest.json")["documents"]}

    documents, files = [], {}
    for item in packet:
        doc_id = item["document_id"]
        source = source_docs[doc_id]
        frozen = frozen_docs[doc_id]
        if frozen["sha256"] != source["sha256"] or frozen["page_count"] != source["page_count"]:
            raise ValueError(f"Source and frozen manifest disagree on {doc_id}")
        if doc_id != case["target"]:
            comparison = item["comparison"]
            q = source_questions[comparison["source_question_id"]]
            answer = next((a for a in q["answers"] if a["answer_start"] == comparison["answer_start"]), None)
            if (q["document_id"] != doc_id or q["category"] != case_questions[comparison["question_code"]]["category"]
                    or not answer or answer["pages"] != comparison["physical_pages"]):
                raise ValueError(f"Unverified comparison in {case['id']}: {doc_id}")
        original = ROOT / source["source_path"]
        # Standalone Git checkouts include the identical frozen PDFs under cuad-v1.
        pdf = _verified_bytes(original if original.is_file() else previous / frozen["filename"], source["sha256"])
        text_index = _verified_bytes(previous / frozen["text_index"], frozen["text_sha256"])
        pages = json.loads(gzip.decompress(text_index))
        if len(pages) != source["page_count"] or not all(isinstance(p, str) for p in pages):
            raise ValueError(f"Invalid physical-page text for {doc_id}")
        files[frozen["filename"]] = pdf
        files[frozen["text_index"]] = text_index
        documents.append(dict(frozen, title=item["title"]))

    page_count = sum(d["page_count"] for d in documents)
    if not 31 <= page_count <= 39:
        raise ValueError(f"Expected 31–39 physical pages, got {page_count}")
    manifest = {
        "task_id": case["id"], "edition": edition, "title": case["title"],
        "documents": documents, "total_pages": page_count,
        "questions": [
            {key: q[key] for key in ("code", "category", "question")} for q in case["questions"]
        ],
    }
    destination = Path(data_input_dir)
    destination.mkdir(parents=True, exist_ok=True)
    if any((destination / name).exists() for name in ("contracts", "text", "manifest.json", "ATTRIBUTION.md")):
        raise FileExistsError(f"Build the packet in a fresh input directory: {destination}")
    for dirname in ("contracts", "text"):
        (destination / dirname).mkdir()
    for name, binary in files.items():
        (destination / name).write_bytes(binary)
    shutil.copyfile(previous / "ATTRIBUTION.md", destination / "ATTRIBUTION.md")
    (destination / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest
