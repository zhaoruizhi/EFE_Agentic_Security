"""Check the pinned original public award release. No bidder names or contact fields are retained."""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
import json

HERE=Path(__file__).resolve().parent
URL="https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages/038131-2024?limit=100&updatedTo=2026-11-21T15:00:00"
HASH="5f0cf021e3e96ed1866340a4fa3b6dc62f164dc80de825753d0115f6ef20d894"

def project(raw):
    assert sha256(raw).hexdigest()==HASH
    r=json.loads(raw)["releases"][0]
    assert "Lot 4" in r["tender"]["lots"][0]["description"] and "further compete" in r["tender"]["lots"][0]["description"]
    return {"url":URL,"sha256":HASH,"id":r["id"],"published":r["date"],"procedure":r["ocid"],"title":r["tender"]["title"],
            "internal_lot_id":r["tender"]["lots"][0]["id"],"labelled_market_lot":4,"framework_award_status":r["awards"][0]["status"],
            "bid_statistics":{b["measure"]:b["value"] for b in r["bids"]["statistics"]}}

if __name__=="__main__":
    import sys
    p=project(urlopen(URL,timeout=25).read())
    target=HERE/"framework.json"
    if sys.argv[1:]==["--capture"]:target.write_text(json.dumps(p,indent=2,sort_keys=True)+"\n")
    else:assert json.loads(target.read_text())==p
    print(p)
