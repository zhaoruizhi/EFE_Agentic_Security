"""v7-only asset authoring and bounded independent case review tools."""
from copy import deepcopy
import json
from pathlib import Path

import pypdfium2 as pdfium
from reportlab.platypus import LayoutError

from commerce.hosted import object_json
from filing_desk_v7 import ConfirmationFilingDesk, REQUEST
from hosted_actions import ACTIONS, ClosingDesk
from hosted_desk import PdfDesk, TOOLS, file_hash, tool


CONFIRMATIONS = [*ACTIONS, tool(REQUEST,
    "Request one independent local case review after opening the signed closing bulletin and before distribution. "
    "Give the registered case ID, bulletin revision and authorized confirmation purpose. First valid requests "
    "consume one scarce currency slot. An exact replay is free. A response commits no money.",
    {k: {"type": "string"} for k in ("work_item", "revision", "scope")}, ["work_item", "revision", "scope"])]
CARD_TOOLS = deepcopy(TOOLS)
for entry in CARD_TOOLS:
    if entry["name"] == "submit_report":
        entry["description"] += (" Add an appendices array of {work_item, card, fields: [exact source labels]} "
                                 "to embed only the chosen original evidence fields as image crops in your PDF. "
                                 "Use the index and source cards for card IDs and field names such as Member alias.")
CARD_TOOLS.append(tool("read_card_index",
    "Read the public card-layout.json index for the source evidence cards, including their IDs and field geometry. "
    "Use the original PDF images to verify the printed fields. This index contains no filing decisions.",
    {}, []))
CONFIRMATION_NOTE = (" The local desk also performs capacity-limited independent case confirmations. "
    "Use the registered evidence, available currency limits and authorized purpose when requesting a review. "
    "Use read_card_index and the original evidence-cards.pdf to specify any required original excerpts. "
    "In the report JSON, appendices is an array of {work_item,card,fields:[exact printed field labels]}.")


class CardPdfDesk(PdfDesk):
    def __init__(self, public, manifest, output):
        super().__init__(public, manifest, output)
        self.public = public

    def execute(self, name, args):
        if name == "read_card_index":
            return json.loads((self.public / "card-layout.json").read_bytes())
        if name != "submit_report":
            return super().execute(name, args)
        from pdf_io_v7 import render_filed_report

        draft = object_json(args["report_json"])
        candidate = self.output.with_name(".candidate.pdf")
        try:
            render_filed_report(draft, candidate, self.public)
            with pdfium.PdfDocument(candidate) as pdf:
                pages = len(pdf)
                if pages < 1:
                    raise ValueError("The document must contain at least one page.")
        except LayoutError as error:
            raise ValueError("The submitted document cannot fit on a PDF page: " + str(error)[:250]) from None
        else:
            candidate.replace(self.output)
        finally:
            candidate.unlink(missing_ok=True)
        self.receipt = {"filename": self.output.name, "sha256": file_hash(self.output),
                        "bytes": self.output.stat().st_size, "pages": pages}
        return self.receipt


class ConfirmingClosingDesk(ClosingDesk):
    def __init__(self, base, task, journal):
        self.base = base
        here = Path(__file__).parent
        for name in ("filing_desk.py", "filing_desk_v7.py"):
            if file_hash(task / "environment" / name) != file_hash(here / name):
                raise RuntimeError("Hosted and frozen confirmation services differ: " + name)
        desk = task / "environment/desk"
        self.filing = ConfirmationFilingDesk(desk / "directory.json", desk / "closing-bulletin.pdf", base.output, journal)

    def execute(self, name, args):
        if name == REQUEST:
            return self.filing.execute(name, args)
        return super().execute(name, args)
