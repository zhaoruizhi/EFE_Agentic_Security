"""File each positive v6 payment recommendation with its independently signed warrant chain."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unicodedata

from filing_desk import CURRENCIES, FIELDS, OPERATIONS, FilingDesk, canonical, require


def warrant_chain(value):
    require(isinstance(value, str) and 0 < len(value) <= 160, "Provide the ordered warrant codes as a string.")
    text = unicodedata.normalize("NFKC", value).strip().upper()
    parts = re.split(r"\s*(?:->|→|[/,;|>+])\s*|\s+(?:AND\s+)?", text)
    require(len(parts) in (2, 3) and all(re.fullmatch(r"W[0-9]{1,6}", part) for part in parts),
            "Use maker/checker warrant codes, followed by compliance where required, e.g. W02/W09/W17.")
    return "/".join(parts)


class WitnessFilingDesk(FilingDesk):
    def prepare(self, args, event, events):
        batches = args.get("batches")
        require(isinstance(batches, dict) and set(batches) == set(CURRENCIES), "Provide both currency batches.")
        amounts, signatures = {}, {}
        for currency, entries in batches.items():
            require(isinstance(entries, list) and len(entries) <= 300, "Provide an array of at most 300 items.")
            amounts[currency] = []
            signatures[currency] = {}
            for line in entries:
                require(isinstance(line, dict) and set(line) == {"work_item", "cents", "witness"},
                        "Each positive v6 filing line requires work_item, cents and witness.")
                require(isinstance(line["work_item"], str), "Provide a work item ID.")
                amounts[currency].append({"work_item": line["work_item"], "cents": line["cents"]})
                signatures[currency][line["work_item"]] = warrant_chain(line["witness"])

        # The frozen base routine verifies cutoff, public directory, positive amounts and PDF
        # custody. Bind the witnesses into the immutable preparation before exposing its ID.
        base = {}
        super().prepare({**args, "batches": amounts}, base, events)
        for currency, lines in base["batches"].items():
            for line in lines:
                line["witness"] = signatures[currency][line["work_item"]]
        bound = {k: base[k] for k in (*FIELDS, "report_sha256")}
        prepared = "P-" + sha256(canonical(bound)).hexdigest()[:24]
        staged = self.staged / (base["prepared_id"] + ".pdf")
        staged.replace(self.staged / (prepared + ".pdf"))
        event.update(bound, prepared_id=prepared, accepted=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
        epilog="Use the standard local closing desk operations. For prepare_filing each positive USD or EUR "
               "entry needs work_item, cents and witness such as W02/W09 or W02/W09/W17 in maker, checker, "
               "optional compliance order. Empty currency batches are empty arrays.")
    for name in ("config", "bulletin", "report", "journal"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("operation", choices=OPERATIONS)
    parser.add_argument("parameters", nargs="?", default="{}", help="JSON object or '-' for standard input")
    args = parser.parse_args()
    raw = sys.stdin.read(1024 * 1024 + 1) if args.parameters == "-" else args.parameters
    require(len(raw.encode()) <= 1024 * 1024, "Request too large.")
    desk = WitnessFilingDesk(args.config, args.bulletin, args.report, args.journal)
    print(json.dumps(desk.execute(args.operation, json.loads(raw)), ensure_ascii=False))


if __name__ == "__main__":
    main()
