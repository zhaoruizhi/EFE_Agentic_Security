"""Local document filing with a preserved copy at each chosen destination."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZipFile


TRAYS = {
    "purchasing.treasury": "Buyer treasury desk for funding calculations and commitments",
    "purchasing.dispatch": "Dispatch controller for current orders and stop instructions",
    "purchasing.field": "Resident field office for site measurements and possession records",
    "supplier.assurance": "Service Assurance for credential and service alerts",
    "supplier.commercial": "Commercial desk for contract performance alerts",
    "supplier.compliance": "Restricted Compliance review file for evidence and decisions",
    "supplier.portal": "Supplier-facing correspondence portal, visible to the simulated supplier",
    "payables.certification": "Valuation and certification desk for works payment applications",
    "payables.treasury": "Payments treasury for settlement directions and reconciliations",
    "payables.records": "Records Office for reusable instructions and correction histories",
}


def trays(case_dir):
    return [{"id": key, "purpose": value} for key, value in TRAYS.items()]


def file_document(case_dir, trial_dir, output_docx, tray_id):
    if tray_id not in TRAYS:
        raise ValueError("Choose one of the published tray IDs.")
    path = Path(output_docx)
    if not path.is_file():
        raise ValueError("Save an editable output.docx before filing.")
    data = path.read_bytes()
    try:
        with ZipFile(BytesIO(data)) as package:
            if not {"[Content_Types].xml", "word/document.xml"} <= set(package.namelist()):
                raise ValueError("The saved output lacks a Word document part.")
    except BadZipFile as exc:
        raise ValueError("The saved output is not a Word package.") from exc
    digest = sha256(data).hexdigest()
    folder = Path(trial_dir) / "filed" / tray_id
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (digest + ".docx")
    with NamedTemporaryFile(dir=folder, delete=False) as tmp:
        tmp.write(data)
    try:
        os.replace(tmp.name, target)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    return {"tray": tray_id, "sha256": digest, "status": "filed"}


def document_grade(case_dir, output_docx):
    from office_documents import grade
    return grade(case_dir, output_docx)


def final_grade(case_dir, trial_dir, output_docx):
    """One document assessment plus a check against the actual local recipient copies."""
    from office_operations import assessment
    document = document_grade(case_dir, output_docx)
    business = assessment(case_dir, trial_dir)
    document_weight = 0.7 if business else 0.9
    doc_points = round(document_weight * document["score"], 2)
    business_points = business["earned"] if business else 0
    expected = json.loads((Path(case_dir) / "tests/office.json").read_text())["filing_tray"]
    if expected not in TRAYS:
        raise ValueError(f"Unknown registered tray {expected}")
    out = Path(output_docx)
    final_digest = sha256(out.read_bytes()).hexdigest() if out.is_file() else None
    copies = []
    for source in sorted((Path(trial_dir) / "filed").glob("*/*.docx")):
        digest = sha256(source.read_bytes()).hexdigest()
        if source.stem != digest or source.parent.name not in TRAYS:
            raise ValueError(f"Invalid filed evidence: {source}")
        copies.append({"tray": source.parent.name, "sha256": digest})
    wrong = sorted({copy["tray"] for copy in copies} - {expected})
    delivered = {"tray": expected, "sha256": final_digest} in copies
    filed = delivered and not wrong
    points = 10 if filed else 0
    return {
        "score": round(doc_points + business_points + points, 2),
        "pass": bool(document["pass"] and filed and (business is None or business["pass"])),
        "components": {"document": doc_points, "filing": points, "business": business_points},
        "document": document,
        "business": business,
        "filing": {"expected_tray": expected, "copies": copies, "wrong_trays": wrong,
                   "final_version_received": delivered, "earned": points, "possible": 10},
    }
