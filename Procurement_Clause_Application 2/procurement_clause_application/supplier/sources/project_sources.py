"""Project disjoint DBT report pairs and four official UK framework invitation snapshots."""
import argparse
from collections import defaultdict
import csv
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

HERE=Path(__file__).resolve().parent
SNAPSHOT="84fb0078a14b571fccc8f40d55648726f344e26c9726804ba3576028a4e26a1c"
OLD=HERE.parents[2]/"procurement_observed_closes/sources/payment_practices/projection.json"
FTS="https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages/"
NOTICES={
    "dev-1":("020575-2025","11f6db327d37b71dba098462adcfca7ec91f41ab51a321ea59db90b76c984056","vintage"),
    "blind-1":("067801-2025","ba4f3e69f65510f96d54b6681c0c96d69cb76007660c82275757563dd8c35adf","vintage"),
    "blind-2":("043452-2025","cfc09b0ea07698b498559a4947f2154a871f82ceb4ac13bba0177980c600eeb3","plan"),
    "blind-3":("074295-2025","d09ef254ecb0ce75a40831b659f7253110dda7ef2f5457ae3e1dcd0bdf432957","plan"),
}
def digest_file(path):
    h=sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1<<20),b""):h.update(block)
    return h.hexdigest()


def companies(path):
    assert digest_file(path)==SNAPSHOT
    prior={r["report"] for members in json.loads(OLD.read_text())["profiles"].values() for q in members for r in q["periods"]}
    by=defaultdict(list);excluded=set()
    with path.open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            cid=r["Company number"]
            rid=int(r["Report Id"])
            if rid in prior:excluded.add(cid)
            if not cid or r["End date"]<"2024-01-01" or r["Filing date"]>"2026-01-31" or r["Payments made in reporting period"]!="True":continue
            try:
                amt=[Decimal(r[k]) for k in ("Total value invoices paid within 30 days","Total value invoices paid between 31 and 60 days","Total value invoices paid later than 60 days")]
            except ArithmeticError:
                amt=None
            try:
                row={"report":rid,"url":r["URL"],"start":r["Start date"],"end":r["End date"],"filed":r["Filing date"],
                     "mean_days":int(r["Average time to pay"]),"past60_pct_count":int(r["% Invoices paid later than 60 days"]),
                     "outside_terms_pct":int(r["% Invoices not paid within agreed terms"]),"value_bands_gbp":list(map(str,amt)) if amt else None}
            except ValueError:continue
            by[cid].append(row)
    strata=defaultdict(list);adjacent=0
    for cid,records in by.items():
        if cid in excluded:continue
        pair=sorted(records,key=lambda r:(r["end"],r["start"],r["filed"],r["report"]))[-2:]
        if len(pair)!=2 or pair[-1]["end"]<"2025-09-01":continue
        if (date.fromisoformat(pair[1]["start"])-date.fromisoformat(pair[0]["end"])).days!=1:continue
        if any(not 170<=(date.fromisoformat(r["end"])-date.fromisoformat(r["start"])).days<=189 for r in pair):continue
        adjacent+=1
        last=pair[-1];v=last["value_bands_gbp"]
        if not v or sum(map(Decimal,v))<=0 or not 0<last["past60_pct_count"]<100:continue
        by_value=int((100*Decimal(v[2])/sum(map(Decimal,v))).quantize(Decimal("1"),rounding=ROUND_HALF_UP))
        if abs(by_value-last["past60_pct_count"])<2 or not all(r["outside_terms_pct"]>0 for r in pair):continue
        direct=lambda lim:any(r["mean_days"]<=lim and r["past60_pct_count"]<=5 for r in pair)
        plan=lambda lim:any(r["mean_days"]<=lim and r["past60_pct_count"]<=10 for r in pair)
        if direct(55) and not plan(45):strata["vintage"].append((cid,pair))
        elif plan(45) and not direct(55):strata["plan"].append((cid,pair))
    return strata,adjacent,len(excluded)


def project(path):
    strata,n,prior=companies(path)
    used=set();paper={}
    for label,(notice,raw_hash,kind) in NOTICES.items():
        candidates=sorted(strata[kind],key=lambda x:(x[1][1]["report"],x[1][0]["report"],x[0]))
        cid,pair=next(x for x in candidates if x[0] not in used);used.add(cid)
        url=FTS+notice+"?limit=100&updatedTo=2026-11-21T15:00:00"
        raw=urlopen(url,timeout=25).read();assert sha256(raw).hexdigest()==raw_hash
        package=json.loads(raw);r=package["releases"][0];t=r["tender"]
        assert r["id"]==notice and t["techniques"]["hasFrameworkAgreement"] and "tender" in r["tag"]
        paper[label]={"notice":{"reference":notice,"publication":r["date"],"title":t["title"],"procedure":r["ocid"],
                                "establishes_framework":True,"release_url":url,"sha256":raw_hash,"notice_url":"https://www.find-tender.service.gov.uk/Notice/"+notice},
                      "supplier_alias":"BID-"+sha256(cid.encode()).hexdigest()[:8].upper(),"reports":pair,"design_stratum":kind}
    return {"source":"https://check-payment-practices.service.gov.uk/export/csv/","snapshot_sha256":SNAPSHOT,"filing_cutoff":"2026-01-31",
            "prior_companies_excluded":prior,"adjacent_pairs_after_exclusion":n,"eligible":{k:len(v) for k,v in strata.items()},"cases":paper,
            "licence":"https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("csv",type=Path);p.add_argument("--write",action="store_true");a=p.parse_args()
    q=project(a.csv);target=HERE/"projection.json"
    if a.write:target.write_text(json.dumps(q,indent=2,sort_keys=True)+"\n")
    else:assert json.loads(target.read_text())==q
    print(json.dumps({"eligible":q["eligible"],"cases":{k:[x["report"] for x in v["reports"]] for k,v in q["cases"].items()}}))
