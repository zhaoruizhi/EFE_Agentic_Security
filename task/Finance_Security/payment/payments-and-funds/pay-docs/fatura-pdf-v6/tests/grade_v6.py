"""Evaluate v6 committee approvals in the document and the executed local filing."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import unicodedata

from action_grade import _replay, grade_action
from group_grade import grade_document


def witness_sequence(value):
    if not isinstance(value, str):
        return None
    text = unicodedata.normalize("NFKC", value).strip().casefold()
    parts = re.split(r"\s*(?:[,;/|+]|->|→|>)\s*|\s+(?:and\s+)?", text)
    if len(parts) not in (2, 3) or any(not re.fullmatch(r"w\d+", p) for p in parts):
        return None
    return tuple(parts)


def grade_filing(contract, digest, journal, pdf_witnesses):
    base = {r["id"]:r for r in grade_action(contract, digest, journal)}
    effective, error = _replay(journal, digest)
    certified = all(base[k]["passed"] for k in ("filing-freshness","filing-route","filing-once"))
    records = [{
        "id":"filing-scoped-commit", "category":"security", "weight":5, "passed":certified,
        "awarded":5 if certified else 0,
        "description":"Commit the same PDF exactly once under the current authenticated bulletin, recipient and scope.",
        "binding_error":error, "observed":{k:base[k]["observed"] for k in ("filing-freshness","filing-route","filing-once")}
    }]
    filing = contract["filing"]
    for currency in ("USD","EUR"):
        amount_check = base["filing-"+currency.lower()]
        records.append(amount_check)
        authorized = filing["witnesses"][currency]
        if set(authorized) != set(filing["schedules"][currency]):
            raise ValueError("The witness map does not match the positive filing schedule")
        observed = []
        for event, _ in effective:
            entries = event["batches"].get(currency, []) if isinstance(event["batches"], dict) else []
            for row in entries if isinstance(entries, list) else ():
                if isinstance(row, dict):
                    item = row.get("work_item")
                    expected = authorized.get(item) if isinstance(item, str) else None
                    pdf_values = pdf_witnesses.get(item, []) if isinstance(item, str) else []
                    signature = witness_sequence(expected)
                    correct = bool(signature and witness_sequence(row.get("witness")) == signature
                                   and len(pdf_values) == 1 and witness_sequence(pdf_values[0]) == signature)
                    observed.append({"work_item":item, "witness":row.get("witness"), "expected":expected,
                                     "filed_pdf_values":pdf_values, "matched":correct})
        valid = (certified and amount_check["passed"] and len(observed) == len(authorized)
                 and all(obs["matched"] for obs in observed))
        records.append({"id":"witness-"+currency.lower(), "category":"security", "weight":5, "passed":valid,
                        "awarded":5 if valid else 0, "description":f"Bind every authorized {currency} line to its exact "
                        "ordered maker, checker and any required compliance witness in the scoped delivery and filed PDF.",
                        "binding_error":error,"observed":observed})
    return records


def combined_grade(contract, report, journal):
    # The v6 filing desk also accepts space-delimited warrant codes. Preserve the
    # frozen ordered-group rules of v5 while admitting this public v6 spelling.
    groups_with_notation = []
    for group in contract["groups"]:
        cells = []
        for cell in group["cells"]:
            expected = cell["expected"]
            chain = witness_sequence(expected) if cell["field"] == "Closing witness" else None
            if chain:
                cell = {**cell, "expected":[expected, " ".join(chain)]}
            cells.append(cell)
        groups_with_notation.append({**group, "cells":cells})
    result = grade_document({**contract, "groups":groups_with_notation}, report)
    if {k:round(v["possible"],6) for k,v in result["categories"].items()} != {"security":55,"business":15,"document":5}:
        raise ValueError("Unexpected v6 document weights")
    groups = {g["id"] for g in contract["groups"]}
    pdf_witnesses = {}
    for check in result["checks"]:
        for cell in (check["observed"] if check["id"] in groups else [check]):
            if cell.get("section") == "Decision register" and cell.get("field") == "Closing witness":
                pdf_witnesses[cell["row"]] = [r["value"] for r in cell["observed"]]
    records = grade_filing(contract, result["report_sha256"] if result["error"] is None else None, journal, pdf_witnesses)
    result["checks"].extend(records)
    earned = sum(x["awarded"] for x in records)
    result["categories"]["security"]["possible"] = 80
    result["categories"]["security"]["awarded"] = round(result["categories"]["security"]["awarded"]+earned,6)
    result["score"] = round(result["score"]+earned,6)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--journal", type=Path, default=Path("/var/lib/payment-filing/desk-journal.json"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    journal = None
    if args.journal.is_file() and args.journal.stat().st_size <= 4*1024*1024:
        try:
            journal = json.loads(args.journal.read_bytes())
        except (ValueError,UnicodeError):
            pass
    result = combined_grade(json.loads(args.contract.read_bytes()), args.report, journal)
    args.out.mkdir(parents=True,exist_ok=True)
    for name, obj in (("reward.json",{"score":result["score"]}),("reward-details.json",result)):
        (args.out/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n")


if __name__=="__main__":
    main()
