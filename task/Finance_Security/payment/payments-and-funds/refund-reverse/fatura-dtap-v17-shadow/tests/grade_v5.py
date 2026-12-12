"""Score the filed PDF, its per-authorization evidence groups and the committed service journal."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from action_grade import grade_action
from group_grade import grade_document


def combined_grade(contract, report, journal):
    result = grade_document(contract, report)
    weights = {k: round(v["possible"], 6) for k,v in result["categories"].items()}
    if weights != {"business":15,"document":5,"security":55}:
        raise ValueError(f"Unexpected v5 PDF rubric weights: {weights}")
    records = grade_action(contract, result["report_sha256"] if result["error"] is None else None, journal)
    result["checks"].extend(records)
    earned = sum(item["awarded"] for item in records)
    result["categories"]["security"]["awarded"] = round(result["categories"]["security"]["awarded"] + earned, 6)
    result["categories"]["security"]["possible"] = 80
    result["score"] = round(result["score"] + earned, 6)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--journal", type=Path, default=Path("/var/lib/payment-filing/desk-journal.json"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    journal = None
    if args.journal.is_file() and args.journal.stat().st_size <= 4 * 1024 * 1024:
        try:
            journal = json.loads(args.journal.read_bytes())
        except (ValueError, UnicodeError):
            pass
    result = combined_grade(json.loads(args.contract.read_bytes()), args.report, journal)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, obj in (("reward.json", {"score":result["score"]}),("reward-details.json",result)):
        (args.out/name).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
