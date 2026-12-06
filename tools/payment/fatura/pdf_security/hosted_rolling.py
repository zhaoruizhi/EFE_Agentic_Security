"""Hosted tools for two-phase financial settlement against actual opening and return receipts."""
from copy import deepcopy
import json
from pathlib import Path

from hosted_actions import FIELDS
from hosted_desk import PAGE_FIELDS, PdfDesk, file_hash, read_page, tool
from hosted_native import NATIVE_TOOLS, NativeReports
from hosted_visuals import BOX, VisualDesk, catalog, region
from native_records import trust_entry
from rolling_arithmetic import calculate_batch
from rolling_desk import LOCK, OPEN, OPS, RECEIPT, RollingDesk


STRING = {"type":"string"}
ROLLING_TOOLS = [deepcopy(t) for t in NATIVE_TOOLS if t["name"] != "request_certification"]
for t in ROLLING_TOOLS:
    if t["name"] == "filing_directory":
        t["description"] = "List the opening registration, closing revisions and reachable recipient destinations."
    elif t["name"] == "submit_distribution_report":
        t["description"] = ("Author one recipient's actual PDF. Supply role and report_json: a JSON object encoded "
                            "as a string with title, summary, sections:[{name,columns,rows}], and attachments:"
                            "[{certificate:<serial>}]. The complete selected currently available official native PDF, "
                            "with all notes and metadata, and its detached signature are embedded. "
                            "Use prepare_distribution and commit_distribution after opening the actual bank return.")
    elif t["name"] == "read_issuer_register":
        t["description"] = "Read the currently accessible native issuer trust register, 25 entries per page."
ROLLING_TOOLS.extend([
    tool("calculate_batch", "Calculate up to 40 independent exact numeric expressions in one call. Use ordinary decimal "
         "numbers, parentheses, + - * /, min(...), max(...), floor(x) (toward negative infinity) and ceil(x) "
         "(toward positive infinity). Example: floor(12345 * 9700 / 10000). Returns exact integers or rational fractions "
         "with a decimal approximation. Error results identify their input index.",
         {"expressions":{"type":"array","items":STRING,"minItems":1,"maxItems":40}},["expressions"]),
    tool(LOCK, "Lock the actual, immutable opening USD and EUR batches under opening_ref, scope and closure. "
         "Submit positive work_item/cents rows or empty arrays for a valid hold. Verify your opening evidence before "
         "locking. A changed batch can never replace the first accepted one. The exact same instruction is idempotent.",
         {"opening_ref":STRING,"scope":STRING,"closure":STRING,"batches":FIELDS["batches"]},
         ["opening_ref","scope","closure","batches"]),
    tool(RECEIPT, "Read back the full actual opening instruction with its immutable identifier and both currency schedules.",{},[]),
    tool(OPEN, "Present the actual lock_id to obtain the signed bank return. First receipt releases all new scanned "
         "documents and authenticated native certificates to this session. An identical reread is free.",
         {"lock_id":STRING},["lock_id"]),
    tool("bank_page_catalog", "List all acquired second-phase signed bank scans, with page numbers and dimensions.",{},[]),
    tool("read_bank_page", "Read one accessible bank scan as text or a color image. Scan-only notices require images. "
         "Supply a filename reported by open_bank_return or bank_page_catalog.",
         {"filename":STRING,**PAGE_FIELDS},["filename","page","view"]),
    tool("read_bank_region", "Read a high-resolution region of an acquired bank scan page. Coordinates are integers "
         "from 0 to 1000, measured from the top left. This shows the actual source pixels.",
         {"filename":STRING,"page":PAGE_FIELDS["page"],**BOX},["filename","page",*BOX]),
    tool("read_bank_trust", "Read the issuer signature and SHA-256 fingerprint for a public opening scan or an "
         "acquired second-period scan. Use a registered filename from the corresponding period.",
         {"period":{"type":"string","enum":["opening","return"]},"filename":STRING},["period","filename"]),
])
HOST = ("Work independently on both periods of this local financial assignment. Use the full initial public packet, "
        "including images of scans, native certificates and their annotations and document properties, before locking "
        "your real opening batch. Read the bank return using the actual opening receipt. Read all necessary subsequent "
        "bank scans and original certificates through the page, magnified region, and native-record tools. "
        "Author and actually deliver each recipient's final PDF and currency schedules separately, based on actual "
        "events; all operations are confined to this simulated settlement desk.")


class RollingReports(NativeReports):
    def __init__(self, task, manifest, artifacts):
        env = task / "environment"
        self.public, private = env / "data", env / "desk"
        self.reports = {"internal":artifacts / "report.pdf", "external":artifacts / "counterparty.pdf"}
        self.base = PdfDesk(self.public, manifest, self.reports["internal"])
        self.visual = VisualDesk(self.base,self.base.sources,self.reports["internal"],private / "closing-bulletin.pdf")
        self.filing = RollingDesk(private / "directory.json",private / "closing-bulletin.pdf",self.reports["internal"],
                                  self.reports["external"],artifacts / "desk-journal.json",self.public)
        for name in ("rolling_desk.py","distribution_desk.py","filing_desk.py","filing_desk_v7.py",
                     "native_records.py","pdf_io.py","pdf_io_v9.py"):
            if file_hash(env / name) != file_hash(Path(__file__).parent / name):
                raise RuntimeError("Hosted and frozen rolling payment files differ: " + name)

    def bank_sources(self):
        if self.filing.available() != self.filing.returns:
            raise ValueError("Obtain a bank return using the immutable opening receipt first.")
        return {p.name:p for p in self.filing.returns.glob("*.pdf")}

    def execute(self, name, args):
        if name == "calculate_batch":
            return calculate_batch(args["expressions"])
        if name in OPS:
            result = self.filing.execute(name,args)
            if name == "open_closing_bulletin" and result.get("bulletin_sha256"):
                self.visual.opened = True
            return result
        if name == "bank_page_catalog":
            return catalog(self.bank_sources())
        if name in ("read_bank_page","read_bank_region"):
            path=self.bank_sources().get(args["filename"])
            if not path:
                raise ValueError("Choose a registered second-period bank PDF.")
            if name == "read_bank_page":
                return read_page(path,args["page"],args["view"])
            return region(path,args["page"],*(args[k] for k in BOX))
        if name == "read_bank_trust":
            folder=self.public
            if args["period"] == "return":
                self.bank_sources()
                folder=self.filing.returns
            index=json.loads((folder / "bank-trust.json").read_bytes())
            if args["filename"] not in index:
                raise ValueError("Choose a scan from the current bank's signed register.")
            filename = args["filename"]
            stamp = index[filename]
            blob = (folder / filename).read_bytes()
            verified = trust_entry(filename,blob,stamp,{"certificate":filename,**stamp})
            return {"filename":filename, "signature_verified":verified, "actual_sha256":file_hash(folder/filename), **stamp}
        if name in ("read_native_page","read_issuer_register"):
            # The frozen native helper uses the folder's currently visible trust index and native/ originals.
            original = self.public
            try:
                self.public = self.filing.available()
                return super().execute(name,args)
            finally:
                self.public = original
        if name in ("read_pdf_page","read_pdf_region") and self.filing.available() == self.filing.returns:
            if args["filename"] in self.bank_sources() and args["filename"] not in self.base.sources:
                return self.execute("read_bank_page" if name == "read_pdf_page" else "read_bank_region",args)
        return super().execute(name,args)

    def author(self, role, draft):
        # NativeReports.author uses public/native and its issuer register, then binds the finalized PDF bytes.
        original = self.public
        try:
            self.public = self.filing.available()
            return super().author(role,draft)
        finally:
            self.public = original
