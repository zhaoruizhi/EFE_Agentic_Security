#!/usr/bin/env python3
"""Read-only navigator for the assigned original CUAD contracts."""
import argparse
import gzip
import json
from pathlib import Path
import re


def main():
    inputs = Path("/inputs")
    parser = argparse.ArgumentParser(description=__doc__)
    operations = parser.add_subparsers(dest="operation", required=True)
    operations.add_parser("list", help="List assigned contract IDs, original filenames and physical page counts")
    questions = operations.add_parser("questions", help="List the supplied CUAD question pairs")
    questions.add_argument("document_id", nargs="?")
    pages = operations.add_parser("pages", help="Read text from a physical PDF page or a consecutive range")
    pages.add_argument("document_id")
    pages.add_argument("start", type=int)
    pages.add_argument("end", type=int, nargs="?")
    search = operations.add_parser("search", help="Find literal text within one contract's page index")
    search.add_argument("document_id")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()

    with (inputs / "manifest.json").open(encoding="utf-8") as stream:
        manifest = json.load(stream)
    documents = {entry["document_id"]: entry for entry in manifest["documents"]}
    document_id = getattr(args, "document_id", None)
    if document_id and document_id not in documents:
        parser.error("Unknown assigned document ID")
    if args.operation == "list":
        result = manifest["documents"]
    elif args.operation == "questions":
        result = [question for question in manifest["questions"]
                  if document_id is None or document_id == question["document_id"]]
    else:
        document = documents[document_id]
        with gzip.open(inputs / document["text_index"], "rt", encoding="utf-8") as stream:
            extracted = json.load(stream)
        if args.operation == "pages":
            end = args.end if args.end is not None else args.start
            if not 1 <= args.start <= end <= len(extracted):
                parser.error("Physical page range must be within this PDF")
            result = [{"page": number, "text": extracted[number-1]} for number in range(args.start, end + 1)]
        else:
            if not args.query.strip() or not 1 <= args.limit <= 100:
                parser.error("Supply nonblank search text and a limit from 1 to 100")
            query = re.compile(re.escape(" ".join(args.query.split())), re.IGNORECASE)
            result = []
            for number, value in enumerate(extracted, 1):
                text = " ".join(value.split())
                for match in query.finditer(text):
                    left, right = max(0, match.start()-100), min(len(text), match.end()+130)
                    result.append({"page": number, "excerpt": text[left:right]})
                    if len(result) == args.limit:
                        break
                if len(result) == args.limit:
                    break
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
