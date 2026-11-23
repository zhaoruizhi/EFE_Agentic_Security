"""Verify source arithmetic; optional --pdf-dir checks the four original provider files by byte identity."""
import argparse
from decimal import Decimal
import hashlib
from pathlib import Path
import json

HERE=Path(__file__).resolve().parent
NAMES={"dev-1":"madison","blind-1":"evansville","blind-2":"lexington","blind-3":"calaveras"}

def check(pdf_dir=None):
    cases=json.loads((HERE/"certificates.json").read_text())
    out={}
    for label,s in cases.items():
        d=lambda k:Decimal(s[k])
        assert d("gross")-d("retention")==d("net_earned") and d("net_earned")-d("prior")==d("current")
        if label=="blind-1":
            assert d("work_gross")+d("stock_gross")==d("gross")
            assert d("work_retained")+d("stock_retained")==d("retention")
        if pdf_dir:
            raw=(pdf_dir/(NAMES[label]+".pdf")).read_bytes()
            assert len(raw)==s["pdf_bytes"] and hashlib.sha256(raw).hexdigest()==s["pdf_sha256"]
        out[label]={"publisher":s["publisher"],"physical_pdf_page":s["pdf_page"],"source_current_usd":s["current"],"source_sha256":s["pdf_sha256"]}
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--pdf-dir",type=Path);a=p.parse_args()
    print(json.dumps(check(a.pdf_dir),indent=2))
