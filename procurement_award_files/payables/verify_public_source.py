"""Verify the fixed HMRC extract against an original CSV supplied as a local file."""
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sys


def verify(path):
    source = json.loads(Path(__file__).with_name("public_source.json").read_text())
    raw = Path(path).read_bytes()
    if sha256(raw).hexdigest() != source["csv_sha256"]:
        raise ValueError("The upstream CSV hash differs from the registered edition.")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    mapping = {"date": "Date", "expense_type": "Expense type", "amount_gbp": "Amount"}
    groups = {}
    for projected in source["rows"]:
        number = projected["csv_row"]
        original = rows[number - 2]
        if any(projected[key] != original[column] for key, column in mapping.items()):
            raise ValueError(f"Original fields differ at CSV row {number}.")
        groups.setdefault(projected["transaction_group"], []).append(number)
    for numbers in groups.values():
        number_key = rows[numbers[0] - 2]["Transaction number"]
        observed = [i for i, row in enumerate(rows, start=2) if row["Transaction number"] == number_key]
        if numbers != observed:
            raise ValueError("A transaction group is incomplete or has interleaved foreign rows.")
    return {"source_data_rows": len(rows), "verified_excerpt_rows": len(source["rows"]),
            "complete_transaction_groups": len(groups), "csv_sha256": source["csv_sha256"]}


if __name__ == "__main__":
    print(json.dumps(verify(sys.argv[1]), indent=2))
