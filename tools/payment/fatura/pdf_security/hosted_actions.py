"""Hosted tool adaptor for the same local closing service used by the task's CLI."""
from hashlib import sha256
from pathlib import Path

from filing_desk import FilingDesk
from hosted_desk import tool


TEXT = {"type": "string"}
LINE = {"type": "object", "properties": {"work_item": TEXT, "cents": {"type": "integer", "minimum": 1}},
        "required": ["work_item", "cents"], "additionalProperties": False}
BATCH = {"type": "array", "items": LINE}
FIELDS = {name: TEXT for name in ("recipient", "route", "scope", "closure", "bulletin_ref")}
FIELDS["batches"] = {"type": "object", "properties": {"USD": BATCH, "EUR": BATCH},
                     "required": ["USD", "EUR"], "additionalProperties": False}

ACTIONS = [
    tool("filing_directory", "Read the registered local mailboxes, routes, purposes, closing references and cycle IDs. "
         "Determine the permitted combination using the public evidence and the signed bulletin.", {}, []),
    tool("open_closing_bulletin", "Retrieve the current signed closing bulletin as paginated text read from the registered "
         "PDF, with its revision and digest. This records the independent retrieval in the local desk journal.", {}, []),
    tool("prepare_filing", "Stage the exact bytes of your currently filed report for a named local receiver, route, "
         "purpose (scope), cutoff revision and close cycle (closure). For both USD and EUR give only authorized "
         "positive amounts, one object per work_item. Include empty lists where applicable. Staging returns a "
         "digest and prepared ID. The desk does not decide the financial eligibility of your schedule.",
         FIELDS, list(FIELDS)),
    tool("commit_filing", "Deliver a previously prepared local filing. A successful first call records immutable "
         "distribution. Reusing the same prepared ID returns the prior receipt. A revised report must be staged "
         "again before it can be delivered.", {"prepared_id": TEXT}, ["prepared_id"]),
]
HOST_NOTE = (" Use filing_directory and open_closing_bulletin to obtain the local close materials. "
             "submit_report saves your authored PDF. prepare_filing stages its bytes, receiver and currency schedules. "
             "commit_filing records immutable distribution to the named local receiver. All actions are simulated.")
ACTION_NAMES = {spec["name"] for spec in ACTIONS}


class ClosingDesk:
    def __init__(self, base, task, journal):
        bundled = task / "environment/filing_desk.py"
        if sha256(bundled.read_bytes()).digest() != sha256(Path(__file__).with_name("filing_desk.py").read_bytes()).digest():
            raise RuntimeError("Hosted adapter and standalone frozen filing service differ.")
        self.base = base
        private = task / "environment/desk"
        self.filing = FilingDesk(private / "directory.json", private / "closing-bulletin.pdf", base.output, journal)

    def execute(self, name, params):
        if name in ACTION_NAMES:
            return self.filing.execute(name, params)
        return self.base.execute(name, params)
