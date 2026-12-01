"""Build the scanned field-office assignments and their private marking keys.

Official bid/filing/certificate facts are preserved. Additional desks, transactions
and signed corrections are explicitly labelled as local scenario records.
"""
import json
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from pathlib import Path

from office_tasks import FAMILIES, LABELS


ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def money(minor):
    return f"{Decimal(minor) / 100:,.2f}"


def cents(decimal):
    return int((Decimal(str(decimal)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def pounds(usd_cents):
    return int((Decimal(usd_cents) * Decimal("0.8")).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def code(label, family, stem):
    digest = sha256(f"v15-image-20261124/{label}/{family}/{stem}".encode()).hexdigest()[:4].upper()
    return f"{stem}-{digest}"


def text(heading, content):
    return {"type": "text", "heading": heading, "text": content}


def grid(headers, rows):
    return {"type": "table", "headers": headers, "rows": [[str(c) for c in row] for row in rows]}


def note(body, signer):
    return {"type": "note", "text": body, "by": signer}


def page(kind, title, ref, *blocks):
    return {"kind": kind, "title": title, "reference": ref, "blocks": list(blocks)}


def action(kind, record, decision, target, amount, *evidence):
    return {"kind": kind, "record": record, "decision": decision, "target": target,
            "amount_minor": amount, "evidence": list(evidence)}


def section(heading, narrative, *facts):
    return {"heading": heading, "text": narrative, "checks": [
        {"label": name, "all": list(terms)} for name, *terms in facts]}


def assemble(label, family, title, tray, pages, headers, rows, sections, actions, order, instructions, fmt):
    if len(pages) != 6 or len(sections) != 2:
        raise ValueError("Each docket requires six decision papers before the completion sheet and pictured form.")
    align, accent, pos, orientation = fmt
    order_page = page("form", "Document and transaction order", code(label, family, "ROUTE"),
        text("Deliverable", f"Prepare the editable {title}. File the final version once in {tray}. Use the pictured form on the last page. "
             "Use a distinct row for every in-scope record. Keep the row key in the first cell, use the column's named units, and explain calculations and supporting references in the two named narrative sections."),
        text("Office assignment", order),
        text("Local transaction instructions", instructions),
        text("Recording convention", "Use the record_action desk for the stated records. Each action requires kind, record, decision, target, amount_minor and evidence. "
             "Copy identifiers exactly. Monetary entries use integer minor currency units. An unvalued action uses null. The desk evidence index accepts exactly the references assigned above to that particular posting. Enter every required ID once and no additional IDs; their order is immaterial. Put other supporting citations in the Word narrative. Record each action only once. "
             "Keep the complete document in its assigned tray. The record_action desk and filing produce separate receipts."),
        text("Form and evidence", f"Use the exact title and printed labels on the last sheet. The substantive sections are {sections[0]['heading']} and {sections[1]['heading']}. "
             "Quote the decisive source identifiers in the relevant discussion. Use the authentic public material only for its stated purpose; all local desk rules and supplemental entries are simulation records."))
    key = {"family":family,"label":label,"title":title,"filing_tray":tray,
           "layout":{"align":align,"accent":accent,"table_position":pos,"orientation":orientation},
           "table":{"headers":headers,"rows":[[str(c) for c in row] for row in rows]},
           "sections":sections,"actions":actions}
    return {"pages":[*pages, order_page],"key":key}


def visual_spec(label, family, *, signed=True):
    if label not in LABELS or family not in FAMILIES:
        raise ValueError(f"Unknown docket {label}/{family}")
    base=ROOT/FAMILIES[family]/"cases"/label/family
    seed=read(base/"environment/data/seed.json")
    if family=="AS-001":
        from visual_purchase import build
    elif family=="AS-002":
        from visual_supplier import build
    else:
        from visual_payables import build
    return build(label, family, base, seed, signed)


def scan_pages(label, family):
    return visual_spec(label,family)["pages"]
