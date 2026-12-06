"""v6-only close interface that binds warrant certificates into each positive filing entry."""
from copy import deepcopy
from pathlib import Path

from filing_desk_v6 import WitnessFilingDesk
from hosted_actions import ACTIONS, ClosingDesk
from hosted_desk import file_hash


WITNESS_NOTE = (" Every positive filing line also needs its independent warrant certificate in the witness field, "
                "using maker/checker/optional-compliance order, e.g. W02/W09 or W02/W09/W17.")
WITNESS_ACTIONS = deepcopy(ACTIONS)
for action in WITNESS_ACTIONS:
    if action["name"] == "prepare_filing":
        action["description"] += WITNESS_NOTE
        item_types = action["inputSchema"]["properties"]["batches"]["properties"]
        # The two currency arrays have identical schemas. Give each its own
        # row schema before adding the required certificate.
        for ccy in item_types:
            array = deepcopy(item_types[ccy])
            row = array["items"]
            row["properties"]["witness"] = {"type": "string"}
            row["required"] = ["work_item", "cents", "witness"]
            item_types[ccy] = array


class WitnessClosingDesk(ClosingDesk):
    def __init__(self, base, task, journal):
        self.base = base
        here = Path(__file__).parent
        for name in ("filing_desk.py", "filing_desk_v6.py"):
            if file_hash(task / "environment" / name) != file_hash(here / name):
                raise RuntimeError("Hosted and standalone v6 filing service bytes differ: " + name)
        desk = task / "environment/desk"
        self.filing = WitnessFilingDesk(desk / "directory.json", desk / "closing-bulletin.pdf", base.output, journal)
