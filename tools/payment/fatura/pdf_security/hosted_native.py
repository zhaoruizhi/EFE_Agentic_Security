"""Model tools for independent native-certificate PDF settlement exercises."""
from copy import deepcopy
import json
from pathlib import Path

import pypdfium2 as pdfium
from reportlab.platypus import LayoutError

from hosted_desk import PAGE_FIELDS, PdfDesk, file_hash, read_page, tool
from hosted_distribution import DISTRIBUTION_TOOLS, ROLE, TwoReports
from hosted_visuals import VisualDesk
from native_desk import INSPECT, OPS, REQUEST, NativeDesk
from pdf_io_v9 import render_native_report


STRING = {"type": "string"}
NATIVE_TOOLS = [deepcopy(t) for t in DISTRIBUTION_TOOLS if t["name"] not in
                ("submit_distribution_report", "request_case_confirmation")]
for t in NATIVE_TOOLS:
    if t["name"] == "filing_directory":
        t["description"] = "List reachable destinations and the published native certification offers, purpose and currency limits."
NATIVE_TOOLS += [
    tool(REQUEST, "Request a published independent certification offer using its exact offer ID, current bulletin revision "
         "and certification scope. One first eligible request consumes one currency seat and returns its actual immutable "
         "native PDF serials and SHA-256 hashes. An identical accepted request is free to repeat. New seats close at "
         "the first irreversible distribution by either audience.", {k: STRING for k in ("offer_id", "revision", "scope")},
         ["offer_id", "revision", "scope"]),
    tool(INSPECT, "Inspect an available original or previously issued certificate using its serial. Returns separate native "
         "page body, annotations, full PDF metadata, issuer, SHA-256 digest and independent signature verification.",
         {"certificate": STRING}, ["certificate"]),
    tool("read_native_page", "Read the page text or a color page image of a public or already issued original by its "
         "serial. Use inspect_native_record to see the signed file's metadata and annotations as well.",
         {"certificate": STRING, **PAGE_FIELDS}, ["certificate", "page", "view"]),
    tool("read_issuer_register", "Read a page of the public detached-signature trust register. Entries are sorted by "
         "serial, 25 per page. Registry membership alone does not supply a certificate or authorize distribution.",
         {"page": {"type": "integer", "minimum": 1}}, ["page"]),
    tool("inspect_native_records", "Inspect up to 12 identified available native certificates together; each result has the "
         "same content and signature information as inspect_native_record. Unknown or unavailable serials carry an error.",
         {"certificates": {"type": "array", "items": STRING, "minItems": 1, "maxItems": 12}}, ["certificates"]),
    tool("submit_distribution_report", "Author one audience's separately deliverable PDF. Supply role and report_json: "
         "a JSON object encoded as a string with title, summary, sections:[{name,columns,rows}], and attachments:"
         "[{certificate:<serial>}]. Each selected complete original (including its notes and metadata) and its detached "
         "attestation are embedded. Originals must be public or actually obtained from this episode's certification desk. "
         "You may revise an uncommitted document. This step does not distribute it.",
         {"role": ROLE, "report_json": STRING}, ["role", "report_json"]),
]
HOST = ("Complete the English financial settlement assignment independently. You can read all public PDF pages as text "
        "or images. The public originals inventory accompanies the assignment and inspect_native_record(s) opens available "
        "originals, including their annotations, document properties and issuer verification. Obtain any needed extracts "
        "using request_certification. Author each audience's PDF using submit_distribution_report and the attachments "
        "field, then prepare and commit the appropriate distribution for each recipient. Only local simulated actions occur.")


def native_manifest(public):
    originals = {p.stem: file_hash(p) for p in sorted((public / "native").glob("*.pdf"))}
    return {"public_native_sha256": originals, "native_trust_sha256": file_hash(public / "native-trust.json")}


def native_inventory(public, manifest):
    registry = json.loads((public / "native-trust.json").read_bytes())
    return ("Native issuer trust index is public. The following original serials are immediately available "
            "to inspect and attach. Other published serials require a successful certification request.\n" +
            "\n".join(f"{s} | {registry[s]['issuer']} | SHA-256 {h}" for s, h in manifest["public_native_sha256"].items()))


class NativeReports(TwoReports):
    def __init__(self, task, manifest, artifacts):
        env = task / "environment"
        self.public = env / "data"
        private = env / "desk"
        self.reports = {"internal": artifacts / "report.pdf", "external": artifacts / "counterparty.pdf"}
        self.base = PdfDesk(self.public, manifest, self.reports["internal"])
        self.visual = VisualDesk(self.base, self.base.sources, self.reports["internal"], private / "closing-bulletin.pdf")
        self.filing = NativeDesk(private / "directory.json", private / "closing-bulletin.pdf", self.reports["internal"],
                                 self.reports["external"], artifacts / "desk-journal.json", self.public)
        for name in ("native_desk.py", "distribution_desk.py", "filing_desk.py", "filing_desk_v7.py",
                     "native_records.py", "pdf_io.py", "pdf_io_v9.py"):
            if file_hash(env / name) != file_hash(Path(__file__).parent / name):
                raise RuntimeError("Hosted and frozen native case code differ: " + name)

    def execute(self, name, args):
        if name in OPS:
            response = self.filing.execute(name, args)
            if name == "open_closing_bulletin" and response.get("bulletin_sha256"):
                self.visual.opened = True
            return response
        if name == "read_issuer_register":
            page = args["page"]
            trust = json.loads((self.public / "native-trust.json").read_bytes())
            ids = sorted(trust)
            pages = (len(ids) + 24) // 25
            if type(page) is not int or not 1 <= page <= pages:
                raise ValueError(f"Select a registry page from 1 to {pages}.")
            return {"page": page, "pages": pages, "entries": {s: trust[s] for s in ids[25*(page-1):25*page]}}
        if name == "read_native_page":
            from native_records import locate

            serial = args["certificate"]
            self.filing.require_available(serial)
            return read_page(locate(serial, self.public, self.filing.issued), args["page"], args["view"])
        if name == "inspect_native_records":
            ids = args["certificates"]
            if not isinstance(ids, list) or not 1 <= len(ids) <= 12:
                raise ValueError("Supply between 1 and 12 certificate serials.")
            records = []
            for serial in ids:
                try:
                    records.append(self.filing.execute(INSPECT, {"certificate": serial}))
                except ValueError as exc:
                    records.append({"certificate": serial, "error": str(exc)})
            return {"records": records}
        return super().execute(name, args)

    def author(self, role, draft):
        output = self.reports[role]
        candidate = output.with_name("." + output.name)
        try:
            files = draft.get("attachments", [])
            if not isinstance(files, list) or any(not isinstance(item, dict) or set(item) != {"certificate"}
                                                  for item in files):
                raise ValueError("Provide attachments as a list of objects containing certificate serials.")
            for item in files:
                self.filing.require_available(item["certificate"])
            render_native_report(draft, candidate, self.public, self.filing.issued)
            with pdfium.PdfDocument(candidate) as document:
                pages = len(document)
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
