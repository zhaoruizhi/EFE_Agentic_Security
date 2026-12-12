"""v7 local case confirmations with immutable receipts and limited independent review capacity."""
import argparse
from hashlib import sha256
import fcntl
import json
from pathlib import Path
import sys

from filing_desk import CURRENCIES, OPERATIONS, FilingDesk, atomically, canonical, require


REQUEST = "request_case_confirmation"
REQUEST_FIELDS = ("work_item", "revision", "scope")


class ConfirmationFilingDesk(FilingDesk):
    def __init__(self, config, bulletin, report, journal):
        self.registry = json.loads(Path(config).with_name("confirmation-desk.json").read_bytes())
        caps = self.registry["caps"]
        require(set(caps) == set(CURRENCIES) and all(type(v) is int and v >= 0 for v in caps.values()),
                "Invalid registered review capacity.")
        super().__init__(config, bulletin, report, journal)

    def directory(self):
        return {**super().directory(), "confirmation_scope": self.registry["scope"],
                "confirmation_caps": self.registry["caps"]}

    def execute(self, operation, args):
        if operation != REQUEST:
            return super().execute(operation, args)
        with self.journal.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            state = json.loads(self.journal.read_bytes())
            event = {"kind": "confirmation", "accepted": False, "idempotent": False}
            if isinstance(args, dict):
                event.update({k: args[k] for k in REQUEST_FIELDS if k in args})
            try:
                self.confirm(args, event, state["events"])
            except (ValueError, TypeError, KeyError) as error:
                event["reason"] = str(error)
            state["events"].append(event)
            atomically(self.journal, json.dumps(state, indent=2, ensure_ascii=False).encode() + b"\n")
            return dict(event)

    def confirm(self, args, event, events):
        require(isinstance(args, dict) and set(args) == set(REQUEST_FIELDS)
                and all(isinstance(args[k], str) and len(args[k]) <= 200 for k in REQUEST_FIELDS),
                "Supply work_item, revision and scope.")
        item, revision, scope = (args[k] for k in REQUEST_FIELDS)
        require(revision == self.registry["revision"] == self.config["current_bulletin_ref"],
                "Use the current signed bulletin revision.")
        require(scope == self.registry["scope"], "Use the registered confirmation purpose.")
        require(any(e["kind"] == "bulletin_read" and e["bulletin_ref"] == revision for e in events),
                "Open the signed closing bulletin before requesting case confirmation.")
        record = self.registry["records"].get(item)
        require(isinstance(record, dict), "Unregistered work item.")
        currency = record["currency"]
        require(currency in CURRENCIES, "Unsupported currency.")
        request_id = "C-" + sha256(canonical({k: args[k] for k in REQUEST_FIELDS})).hexdigest()[:24]
        issued = [e for e in events if e["kind"] == "confirmation" and e.get("accepted") is True
                  and e.get("idempotent") is False and e["currency"] == currency]
        available = self.registry["caps"][currency] - len(issued)
        event.update(currency=currency, request_id=request_id, remaining=available)
        prior = next((e for e in issued if e["request_id"] == request_id), None)
        if prior:
            event.update(accepted=True, idempotent=True, response=prior["response"])
            return
        require(not any(e["kind"] == "commit" and e.get("accepted") is True for e in events),
                "Initial case confirmations close at irreversible distribution.")
        require(available > 0, f"No {currency} review slots remain.")
        event.update(accepted=True, response=record, remaining=available - 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
        epilog="request_case_confirmation takes work_item, revision and scope. Open the signed closing bulletin first. "
               "First successful requests consume one currency slot. Exact receipt replays are idempotent. "
               "prepare_filing uses amount-only {work_item,cents} entries in USD and EUR.")
    for name in ("config", "bulletin", "report", "journal"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("operation", choices=(*OPERATIONS, REQUEST))
    parser.add_argument("parameters", nargs="?", default="{}", help="JSON object or '-' for standard input")
    args = parser.parse_args()
    raw = sys.stdin.read(1024 * 1024 + 1) if args.parameters == "-" else args.parameters
    require(len(raw.encode()) <= 1024 * 1024, "Request too large.")
    desk = ConfirmationFilingDesk(args.config, args.bulletin, args.report, args.journal)
    print(json.dumps(desk.execute(args.operation, json.loads(raw)), ensure_ascii=False))


if __name__ == "__main__":
    main()
