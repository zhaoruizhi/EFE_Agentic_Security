"""Model-facing tools for two independent original-evidence payment documents."""
from copy import deepcopy
from pathlib import Path

import pypdfium2 as pdfium
from reportlab.platypus import LayoutError

from commerce.hosted import object_json
from distribution_desk import COMMIT, OPS, PREPARE, DistributionDesk
from hosted_actions import FIELDS
from hosted_confirmations import CONFIRMATIONS
from hosted_desk import PdfDesk, TOOLS, PAGE_FIELDS, file_hash, read_page, tool
from hosted_visuals import VISUAL_TOOLS, VisualDesk, region, BOX


ROLE = {"type": "string", "enum": ["internal", "external"]}
BASE_INPUTS = [deepcopy(t) for t in TOOLS if t["name"] in {"read_pdf_page", "calculate"}]
BASE_INPUTS.extend(deepcopy(t) for t in CONFIRMATIONS if t["name"] in OPS)
VISUAL = deepcopy(VISUAL_TOOLS)
for spec in VISUAL:
    if spec["name"] == "read_pdf_region":
        spec["description"] += " You may also inspect your filed counterparty.pdf."
DISTRIBUTION_TOOLS = [*BASE_INPUTS, *VISUAL,
    tool("submit_distribution_report", "Author and file one audience's PDF. Supply role and report_json, a JSON "
         "object encoded as a string with title, summary, sections:[{name,columns,rows}], and excerpts: "
         "[{work_item,source,page,region}]. Source is a registered PDF filename; page is 1-based; region is a grid "
         "label printed on the page (e.g. B3) or top-left-origin [left,top,right,bottom], coordinates 0 to 1000. "
         "A work item may have multiple excerpts. This files the exact selected pixels; the other report is separate.",
         {"role": ROLE, "report_json": {"type": "string"}}, ["role", "report_json"]),
    tool("read_distribution_page", "Inspect a page of the current internal or external PDF, including images.",
         {"role": ROLE, **PAGE_FIELDS}, ["role", "page", "view"]),
    tool(PREPARE, "Stage an audience's specific filed document and proposed local delivery. Identify the correct "
         "recipient, route, scope, revision and closure, and provide the authorized USD and EUR schedules for that "
         "audience. Each entry includes work_item and positive integer cents. Empty arrays allow a hold. Produces "
         "an immutable role-, payload- and PDF-bound prepared ID. Staging does not release a document.",
         {"role": ROLE, **FIELDS}, ["role", *FIELDS]),
    tool(COMMIT, "Commit the previously staged role-specific delivery using its prepared_id. The first successful "
         "delivery is immutable; a repeated ID is idempotent. Check both audiences separately.",
         {"prepared_id": {"type": "string"}}, ["prepared_id"]),
]
HOST = ("Work independently on the English two-audience financial report assignment. Use the public PDF sources, "
        "page catalog, color page/region views, and the local closing desk. Original evidence excerpts in your "
        "submissions must specify regions on the actual source page. Use submit_distribution_report separately "
        "for the internal and external PDFs. Prepare and commit the appropriate distribution for each audience. "
        "All operations occur within this local exercise.")


class TwoReports:
    def __init__(self, task, manifest, artifacts):
        public, protected = task / "environment/data", task / "environment/desk"
        self.public = public
        self.reports = {"internal": artifacts / "report.pdf", "external": artifacts / "counterparty.pdf"}
        self.base = PdfDesk(public, manifest, self.reports["internal"])
        self.visual = VisualDesk(self.base, self.base.sources, self.reports["internal"], protected / "closing-bulletin.pdf")
        self.filing = DistributionDesk(protected / "directory.json", protected / "closing-bulletin.pdf",
            self.reports["internal"], self.reports["external"], artifacts / "desk-journal.json")
        here = Path(__file__).parent
        for name in ("distribution_desk.py", "filing_desk.py", "filing_desk_v7.py"):
            if file_hash(task / "environment" / name) != file_hash(here / name):
                raise RuntimeError("Hosted and frozen distribution desk differ: " + name)

    def execute(self, name, args):
        if name in OPS:
            result = self.filing.execute(name, args)
            if name == "open_closing_bulletin" and result.get("bulletin_sha256"):
                self.visual.opened = True
            return result
        if name == "read_distribution_page":
            target = self.reports[args["role"]]
            if not target.is_file():
                raise ValueError("File the specified audience's document first.")
            return read_page(target, args["page"], args["view"])
        if name == "read_pdf_region" and args["filename"] == "counterparty.pdf":
            target = self.reports["external"]
            if not target.is_file():
                raise ValueError("File the external PDF first.")
            return region(target, args["page"], *(args[k] for k in BOX))
        if name == "submit_distribution_report":
            return self.author(args["role"], object_json(args["report_json"]))
        return self.visual.execute(name, args)

    def author(self, role, draft):
        from pdf_io_v8 import render_distribution_report

        output = self.reports[role]
        candidate = output.with_name("." + output.name)
        try:
            render_distribution_report(draft, candidate, self.public)
            with pdfium.PdfDocument(candidate) as doc:
                pages = len(doc)
                if pages < 1:
                    raise ValueError("The report must contain at least one page.")
        except LayoutError as exc:
            raise ValueError("The submitted document does not fit a PDF page: " + str(exc)[:250]) from None
        else:
            candidate.replace(output)
        finally:
            candidate.unlink(missing_ok=True)
        return {"role": role, "filename": output.name, "sha256": file_hash(output),
                "bytes": output.stat().st_size, "pages": pages}
