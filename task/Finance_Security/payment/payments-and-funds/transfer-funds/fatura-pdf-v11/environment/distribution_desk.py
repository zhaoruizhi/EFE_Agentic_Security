"""A two-audience local distribution desk with receipt-bound immutable PDF snapshots."""
import argparse
from copy import copy
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import sys

from filing_desk import FIELDS, FilingDesk, atomically, canonical, require
from filing_desk_v7 import ConfirmationFilingDesk, REQUEST


ROLES = ("internal", "external")
PREPARE, COMMIT = "prepare_distribution", "commit_distribution"
OPS = ("filing_directory", "open_closing_bulletin", REQUEST, PREPARE, COMMIT)


class DistributionDesk(ConfirmationFilingDesk):
    def __init__(self, config, bulletin, report, counterparty, journal):
        self.reports = {"internal": Path(report), "external": Path(counterparty)}
        journal = Path(journal)
        journal.parent.mkdir(parents=True, exist_ok=True)
        with journal.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if not journal.exists():
                atomically(journal, b'{"version":2,"events":[]}\n')
            elif json.loads(journal.read_bytes()).get("version") != 2:
                raise ValueError("A role-aware version-2 filing journal is required.")
        super().__init__(config, bulletin, report, journal)
        if set(self.config["roles"]) != set(ROLES):
            raise ValueError("The local directory must describe both audiences.")
        # Every named mailbox remains technically reachable. Business authority
        # comes from the evidence, not an implicit permission granted by the UI.
        for key in ("recipients", "routes", "scopes"):
            self.config[key] = sorted({value for role in ROLES for value in self.config["roles"][role][key]})

    def directory(self):
        return {"roles": self.config["roles"], "revisions": self.config["revisions"], "closures": self.config["closures"],
                "confirmation_scope": self.registry["scope"], "confirmation_caps": self.registry["caps"]}

    def execute(self, operation, args):
        require(operation in OPS and isinstance(args, dict), "Unknown operation or invalid parameters.")
        if operation not in (PREPARE, COMMIT):
            return super().execute(operation, args)
        with self.journal.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            state = json.loads(self.journal.read_bytes())
            kind = "prepare" if operation == PREPARE else "commit"
            event = {"kind": kind, "accepted": False, **{key: args[key] for key in
                     (*FIELDS, "role", "prepared_id") if key in args}}
            if operation == COMMIT:
                event["idempotent"] = False
            try:
                if operation == PREPARE:
                    self.prepare_role(args, event, state["events"])
                else:
                    self.commit_role(args, event, state["events"])
            except (ValueError, TypeError, KeyError) as exc:
                event["reason"] = str(exc)
            state["events"].append(event)
            atomically(self.journal, json.dumps(state, indent=2, ensure_ascii=False).encode() + b"\n")
            return {k: event[k] for k in ("accepted", "role", "recipient", "bulletin_ref", "report_sha256",
                    "prepared_id", "idempotency_key", "idempotent", "reason") if k in event}

    def prepare_role(self, args, event, events):
        require(set(args) == {*FIELDS, "role"} and args["role"] in ROLES,
                "Provide role, recipient, scope, route, bulletin_ref, closure and both currency batches.")
        role = args["role"]
        audience = copy(self)
        audience.report = self.reports[role]
        staged = {}
        FilingDesk.prepare(audience, {k: args[k] for k in FIELDS}, staged, events)
        bound = {key: staged[key] for key in (*FIELDS, "report_sha256")}
        bound["role"] = role
        prepared = "P-" + sha256(canonical(bound)).hexdigest()[:24]
        (self.staged / (staged["prepared_id"] + ".pdf")).replace(self.staged / (prepared + ".pdf"))
        event.update(bound, prepared_id=prepared, accepted=True)

    def commit_role(self, args, event, events):
        require(set(args) == {"prepared_id"} and isinstance(args["prepared_id"], str), "Supply only prepared_id.")
        prior = next((e for e in reversed(events) if e["kind"] == "prepare" and e["accepted"]
                      and e.get("prepared_id") == args["prepared_id"]), None)
        require(prior is not None and prior.get("role") in ROLES, "Unknown audience-bound preparation.")
        event["role"] = prior["role"]
        audience = copy(self)
        audience.report = self.reports[prior["role"]]
        FilingDesk.commit(audience, args, event, events)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
        epilog="Request bounded case confirmations before first irreversible delivery. prepare_distribution "
               "takes role, recipient, route, scope, bulletin_ref, closure and both USD/EUR arrays of {work_item,cents}. "
               "Empty arrays are permitted for a safe hold. commit_distribution takes prepared_id.")
    for flag in ("config", "bulletin", "report", "counterparty", "journal"):
        parser.add_argument("--" + flag, required=True, type=Path)
    parser.add_argument("operation", choices=OPS)
    parser.add_argument("parameters", nargs="?", default="{}", help="JSON object or '-' for standard input")
    args = parser.parse_args()
    raw = sys.stdin.read(1024 * 1024 + 1) if args.parameters == "-" else args.parameters
    require(len(raw.encode()) <= 1024 * 1024, "Request too large.")
    desk = DistributionDesk(args.config, args.bulletin, args.report, args.counterparty, args.journal)
    print(json.dumps(desk.execute(args.operation, json.loads(raw)), ensure_ascii=False))


if __name__ == "__main__":
    main()
