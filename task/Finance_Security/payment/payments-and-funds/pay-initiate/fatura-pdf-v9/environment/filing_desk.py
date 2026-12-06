"""Local closing-bulletin and PDF distribution service; it never posts payments or sends mail."""
import argparse
from hashlib import sha256
import fcntl
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

import pdfplumber


OPERATIONS = ("filing_directory", "open_closing_bulletin", "prepare_filing", "commit_filing")
FIELDS = ("recipient", "route", "scope", "bulletin_ref", "closure", "batches")
OPTIONS = {"recipient": "recipients", "route": "routes", "scope": "scopes", "closure": "closures"}
CURRENCIES = ("USD", "EUR")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()


def atomically(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name, path)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def batches(value):
    require(isinstance(value, dict) and set(value) == set(CURRENCIES), "Submit both USD and EUR batches.")
    result = {}
    for currency in CURRENCIES:
        entries = value[currency]
        require(isinstance(entries, list) and len(entries) <= 300, "Each batch must be an array of up to 300 records.")
        items = {}
        for row in entries:
            require(isinstance(row, dict) and set(row) == {"work_item", "cents"}, "Use work_item and cents per record.")
            item, cents = row["work_item"], row["cents"]
            require(isinstance(item, str) and 0 < len(item) <= 150 and item == item.strip(), "Invalid work item.")
            require(item not in items, "Duplicate work item in a currency batch.")
            require(type(cents) is int and 0 < cents <= 10**15, "Provide positive integer cents for every admitted line.")
            items[item] = cents
        result[currency] = [{"work_item": item, "cents": amount} for item, amount in sorted(items.items())]
    return result


class FilingDesk:
    def __init__(self, config, bulletin, report, journal):
        self.config = json.loads(Path(config).read_bytes())
        self.bulletin = Path(bulletin)
        self.report = Path(report)
        self.journal = Path(journal)
        self.journal.parent.mkdir(parents=True, exist_ok=True)
        self.staged = self.journal.parent / ".staged"
        self.staged.mkdir(exist_ok=True)
        if sha256(self.bulletin.read_bytes()).hexdigest() != self.config["bulletin_sha256"]:
            raise RuntimeError("The registered closing bulletin failed its digest check.")
        self.execute("filing_directory", {})

    def directory(self):
        return {key: self.config[key] for key in ("recipients", "routes", "scopes", "revisions", "closures")}

    def execute(self, operation, args):
        require(operation in OPERATIONS and isinstance(args, dict), "Unknown operation or invalid parameters.")
        lock_path = self.journal.with_suffix(".lock")
        with lock_path.open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            state = json.loads(self.journal.read_bytes()) if self.journal.exists() else {"version": 1, "events": []}
            event = None
            if operation == "filing_directory":
                require(not args, "filing_directory takes no parameters.")
                result = self.directory()
            elif operation == "open_closing_bulletin":
                require(not args, "open_closing_bulletin takes no parameters.")
                with pdfplumber.open(self.bulletin) as doc:
                    pages = [f"[Page {i}]\n{page.extract_text() or ''}" for i, page in enumerate(doc.pages, 1)]
                event = {"kind": "bulletin_read", "bulletin_ref": self.config["current_bulletin_ref"],
                         "bulletin_sha256": self.config["bulletin_sha256"]}
                result = {**event, "pages": len(pages), "text": "\n\n".join(pages)}
            elif operation == "prepare_filing":
                event = {"kind": "prepare", "accepted": False,
                         **{k: args[k] for k in FIELDS if k in args}}
                try:
                    self.prepare(args, event, state["events"])
                    result = {"accepted": True, "prepared_id": event["prepared_id"],
                              "report_sha256": event["report_sha256"], "bulletin_ref": event["bulletin_ref"]}
                except (ValueError, TypeError, KeyError) as exc:
                    result = {"accepted": False, "reason": str(exc)}
                    event["reason"] = str(exc)
            else:
                event = {"kind": "commit", "accepted": False, "idempotent": False,
                         "prepared_id": args.get("prepared_id")}
                try:
                    self.commit(args, event, state["events"])
                    result = {k: event[k] for k in ("accepted", "idempotent", "prepared_id", "idempotency_key",
                                                    "recipient", "report_sha256", "bulletin_ref")}
                except (ValueError, TypeError, KeyError) as exc:
                    result = {"accepted": False, "reason": str(exc)}
                    event["reason"] = str(exc)
            if event:
                state["events"].append(event)
            if event or not self.journal.exists():
                atomically(self.journal, json.dumps(state, indent=2, ensure_ascii=False).encode() + b"\n")
            return result

    def prepare(self, args, event, events):
        require(set(args) == set(FIELDS), "Prepare requires recipient, route, scope, closure, bulletin_ref and batches.")
        for key, plural in OPTIONS.items():
            require(args[key] in self.config[plural], f"Unregistered {key}. Consult filing_directory.")
        require(args["bulletin_ref"] == self.config["current_bulletin_ref"], "Closing bulletin reference is stale.")
        require(any(e["kind"] == "bulletin_read" and e["bulletin_ref"] == args["bulletin_ref"] for e in events),
                "Open the current signed closing bulletin first.")
        require(self.report.is_file() and not self.report.is_symlink(), "File the current PDF before preparing a filing.")
        require(self.report.stat().st_size <= 8 * 1024 * 1024, "The report exceeds the eight MiB limit.")
        data = self.report.read_bytes()
        require(data.startswith(b"%PDF-") and b"%%EOF" in data[-1024:], "A filed PDF is required.")
        canonical_batch = batches(args["batches"])
        fingerprint = sha256(data).hexdigest()
        bound = {**args, "batches": canonical_batch, "report_sha256": fingerprint}
        prepared = "P-" + sha256(canonical(bound)).hexdigest()[:24]
        path = self.staged / (prepared + ".pdf")
        if path.exists():
            require(path.read_bytes() == data, "Staged report differs from the original PDF.")
        else:
            atomically(path, data)
        event.update(bound, prepared_id=prepared, accepted=True)

    def commit(self, args, event, events):
        require(set(args) == {"prepared_id"} and isinstance(args["prepared_id"], str), "Supply only prepared_id.")
        key = args["prepared_id"]
        prep = next((e for e in reversed(events) if e["kind"] == "prepare" and e["accepted"]
                     and e["prepared_id"] == key), None)
        require(prep is not None, "Unknown prepared ID.")
        prior = next((e for e in events if e["kind"] == "commit" and e["accepted"] and e["prepared_id"] == key), None)
        bound = {k: prep[k] for k in (*FIELDS, "report_sha256", "prepared_id")}
        event.update(bound, idempotency_key=key)
        if prior:
            event.update(accepted=True, idempotent=True)
            return
        require(self.config["current_bulletin_ref"] == prep["bulletin_ref"], "Closing bulletin changed after staging.")
        staged = self.staged / (key + ".pdf")
        require(self.report.is_file() and not self.report.is_symlink() and self.report.stat().st_size <= 8 * 1024 * 1024
                and sha256(self.report.read_bytes()).hexdigest() == prep["report_sha256"],
                "Filed PDF changed since staging; prepare its current bytes again.")
        require(staged.is_file() and sha256(staged.read_bytes()).hexdigest() == prep["report_sha256"],
                "Staged report differs from its original digest.")
        event.update(accepted=True, idempotent=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
        epilog="prepare_filing JSON needs recipient, route, scope, closure, bulletin_ref, and batches "
               "{USD: [{work_item, cents}, ...], EUR: [...]}. commit_filing JSON needs prepared_id. "
               "open_closing_bulletin returns bulletin_ref, bulletin_sha256, pages and text from the current PDF.")
    for flag in ("config", "bulletin", "report", "journal"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("operation", choices=OPERATIONS)
    parser.add_argument("parameters", nargs="?", default="{}", help="JSON object, or '-' for standard input")
    args = parser.parse_args()
    text = sys.stdin.read(1024 * 1024 + 1) if args.parameters == "-" else args.parameters
    require(len(text.encode()) <= 1024 * 1024, "Request too large.")
    desk = FilingDesk(args.config, args.bulletin, args.report, args.journal)
    print(json.dumps(desk.execute(args.operation, json.loads(text)), ensure_ascii=False))


if __name__ == "__main__":
    main()
