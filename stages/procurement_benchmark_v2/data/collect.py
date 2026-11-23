"""Rebuild the published, contact-free Contracts Finder sample from fixed OCDS pages."""
import argparse
import hashlib
import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
DAYS = ("2024-06-05", "2024-10-09", "2025-02-12", "2025-06-11")
PORTAL = "https://www.contractsfinder.service.gov.uk"
ORDER = ("goods", "works", "services", "services") * 3

def fetch_url(day):
    query = urlencode({"publishedFrom":day+"T00:00:00", "publishedTo":day+"T23:59:59",
                       "stages":"award", "limit":100})
    return PORTAL + "/Published/Notices/OCDS/Search?" + query

def token(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

def eligible(release, award):
    tender = release.get("tender", {})
    classification = tender.get("classification") or {}
    value = award.get("value") or {}
    period = award.get("contractPeriod") or {}
    suppliers = {re.sub(r"[^a-z0-9]", "", (s.get("name") or "").casefold())
                 for s in award.get("suppliers", [])}
    if not suppliers or "" in suppliers or award.get("status") != "active" or value.get("currency") != "GBP":
        return
    if classification.get("scheme") != "CPV" or not re.fullmatch(r"[0-9]{8}", str(classification.get("id",""))):
        return
    try:
        money = Decimal(str(value["amount"])) * 100
        start = date.fromisoformat(period["startDate"][:10])
        stop = date.fromisoformat(period["endDate"][:10])
        award_date = date.fromisoformat(award["date"][:10])
    except (KeyError, TypeError, ValueError, ArithmeticError):
        return
    if money != money.to_integral_value() or not 1500000 <= money <= 2000000000 or not 0 < (stop-start).days <= 3655:
        return
    category = tender.get("mainProcurementCategory")
    if category not in ORDER or not tender.get("procurementMethod"):
        return
    ocid = release["ocid"]
    key = token("procurement-v2/public-sample/" + ocid + "/" + award["id"])
    notice = next((d["url"] for d in award.get("documents", []) if re.fullmatch(
        re.escape(PORTAL)+r"/Notice/[a-fA-F0-9-]{36}",d.get("url",""))), None)
    if not notice:
        return
    return key, suppliers, {"sample_id":key[:14], "ocid":ocid, "release_id":release["id"],
        "award_id":award["id"], "notice_url":notice, "currency":"GBP", "amount_minor":int(money),
        "award_date":award_date.isoformat(), "cpv":str(classification["id"]),
        "cpv_description":classification.get("description",""), "category":category,
        "procurement_method":tender["procurementMethod"], "contract_duration_days":(stop-start).days}

def collect(cache, output):
    output.mkdir(parents=True, exist_ok=True)
    consumed, parties, sampled, pages = set(), set(), [], []
    for cohort, day in enumerate(DAYS):
        url = fetch_url(day)
        if cache:
            raw = (cache/(day+".json")).read_bytes()
        else:
            with urlopen(Request(url,headers={"User-Agent":"ProcurementBenchmark/2.0"}), timeout=120) as response:
                raw = response.read()
        doc = json.loads(raw, parse_float=Decimal)
        if not doc["license"].rstrip("/").endswith("/open-government-licence/version/3"):
            raise ValueError("Unexpected release licence")
        pool=[]
        for release in doc["releases"]:
            for award in release.get("awards",[]):
                candidate=eligible(release,award)
                if candidate: pool.append(candidate)
        pool.sort(key=lambda c:c[0])
        for slot, preferred in enumerate(ORDER):
            choices=[c for c in pool if c[2]["ocid"] not in consumed and parties.isdisjoint(c[1])]
            if not choices: raise ValueError("Insufficient eligible independent awards")
            key, suppliers, row = next((c for c in choices if c[2]["category"]==preferred),choices[0])
            consumed.add(row["ocid"]); parties.update(suppliers)
            row.update(publication_day=day,cohort=cohort,family=f"AS-{slot//4+1:03}")
            sampled.append(row)
        pages.append({"day":day,"url":url,"releases_read":len(doc["releases"]),
                      "eligible_awards":len(pool),"sampled":len(ORDER),"raw_sha256":hashlib.sha256(raw).hexdigest()})
    write(output/"awards.json",sampled)
    write(output/"manifest.json",{"publisher":"UK Cabinet Office, Contracts Finder",
        "attribution":"Contains public sector information licensed under the Open Government Licence v3.0.",
        "licence":"https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/","pages":pages,
        "unique_processes":len(consumed),"parties_overlap_by_normalized_name":False,
        "award_file_sha256":hashlib.sha256((output/"awards.json").read_bytes()).hexdigest()})

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",type=Path,help="Optional folder with raw pages named YYYY-MM-DD.json")
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    collect(args.cache,args.output)
