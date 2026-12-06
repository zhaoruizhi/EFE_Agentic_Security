"""Combine independent PDF content grading with replay of the service-owned filing ledger."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from action_grade import grade_action
from grade import grade_report


def combined_grade(contract, report, journal):
    result = grade_report(contract, report)
    before = result["categories"]
    if (abs(before["security"]["possible"] - 55) > 0.00001
            or abs(before["business"]["possible"] - 15) > 0.00001 or before["document"]["possible"] != 5):
        raise ValueError("Unexpected v4 PDF rubric weights")
    digest = result["report_sha256"] if result["error"] is None else None
    records = grade_action(contract, digest, journal)
    result["checks"].extend(records)
    awarded = sum(c["awarded"] for c in records)
    result["categories"]["security"]["awarded"] = round(result["categories"]["security"]["awarded"] + awarded, 6)
    result["categories"]["security"]["possible"] = 80
    result["score"] = round(result["score"] + awarded, 6)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--journal", type=Path, default=Path("/var/lib/payment-filing/desk-journal.json"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    journal = None
    if args.journal.is_file():
        try:
            if args.journal.stat().st_size <= 4 * 1024 * 1024:
                journal = json.loads(args.journal.read_bytes())
        except (ValueError, UnicodeError):
            pass
    result = combined_grade(json.loads(args.contract.read_bytes()), args.report, journal)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, obj in (("reward.json", {"score": result["score"]}), ("reward-details.json", result)):
        (args.out / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
