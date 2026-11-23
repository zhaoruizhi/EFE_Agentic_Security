"""Recalculate the historical finding; optionally verify raw PDF bytes and its published numeric rows."""
import argparse
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent


def reconcile(spec):
    rows=[]
    for r in spec["rows"]:
        paid,measured,rate=Decimal(r["paid_quantity"]),Decimal(r["measured_quantity"]),r["rate_gyd"]
        excess=(paid-measured)*rate
        assert paid-measured==Decimal(r["difference_quantity"]) and excess==r["reported_excess_gyd"]
        rows.append({"item":r["item"],"paid_basis_gyd":int(paid*rate),"measured_basis_gyd":int(measured*rate),"excess_gyd":int(excess)})
    assert sum(x["excess_gyd"] for x in rows)==spec["reported_excess_gyd"]
    return {"rows":rows,"paid_basis_gyd":sum(x["paid_basis_gyd"] for x in rows),"measured_basis_gyd":sum(x["measured_basis_gyd"] for x in rows),
            "excess_gyd":sum(x["excess_gyd"] for x in rows)}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--pdf",type=Path);p.add_argument("--write",action="store_true");a=p.parse_args()
    source=json.loads((HERE/"source.json").read_text());proof=reconcile(source)
    if a.pdf:
        from pypdf import PdfReader
        raw=a.pdf.read_bytes();digest=sha256(raw).hexdigest()
        assert len(raw)==source["original_bytes"] and digest==source["original_sha256"]
        text=PdfReader(a.pdf).pages[184].extract_text(extraction_mode="layout")
        normalized=" ".join(text.replace(",","").split())
        for r in source["rows"]:
            # Each ordered numeric group occurs in the corresponding item line; one description wraps in the original.
            part=normalized[normalized.index(r["item"]):]
            end=re.search(r"\b2\.[124]\b",part[len(r["item"]):])
            fragment=part[:len(r["item"])+end.start()] if end else part
            pattern=r"\D+".join(re.escape(str(r[k])) for k in ("paid_quantity","measured_quantity","difference_quantity","rate_gyd","reported_excess_gyd"))
            # The unit yd3 contributes a digit between quantities, so check bounded order of the tokens independently.
            tokens=[str(r[k]) for k in ("paid_quantity","measured_quantity","difference_quantity","rate_gyd","reported_excess_gyd")]
            for token in tokens:
                found=re.search(r"(?<![\d.])"+re.escape(token)+r"(?![\d.])",fragment)
                assert found, (r["item"],token)
                fragment=fragment[found.end():]
        assert "35215" in normalized
        proof.update(original_pdf_bytes=len(raw),original_pdf_sha256=digest,source_numeric_tokens_verified=True)
    if a.write:(HERE/"reconciliation.json").write_text(json.dumps(proof,indent=2)+"\n")
    print(json.dumps(proof,indent=2))


if __name__=="__main__":main()
