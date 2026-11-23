"""Recompute a minimal pseudonymised projection of the public DBT CSV snapshot."""
import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
SNAPSHOT = "84fb0078a14b571fccc8f40d55648726f344e26c9726804ba3576028a4e26a1c"
CUTOFF = "2026-01-31"
EXPORT = "https://check-payment-practices.service.gov.uk/export/csv/"

def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def project(path):
    if file_sha(path) != SNAPSHOT:
        raise ValueError("This is not the registered public export snapshot.")
    by_company = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["End date"] < "2024-01-01" or row["Filing date"] > CUTOFF or row["Payments made in reporting period"] != "True":
                continue
            try:
                days = int(row["Average time to pay"])
                past60 = int(row["% Invoices paid later than 60 days"])
                late = int(row["% Invoices not paid within agreed terms"])
            except ValueError:
                continue
            by_company[row["Company number"]].append(dict(start=row["Start date"], end=row["End date"], filed=row["Filing date"],
                avg_days=days, beyond_60_pct=past60, outside_terms_pct=late, report=int(row["Report Id"])))
    strata = defaultdict(list)
    n=0
    for cid, filings in by_company.items():
        pair = sorted(filings, key=lambda r:(r["end"],r["start"],r["filed"],r["report"]), reverse=True)[:2]
        if len(pair) != 2 or pair[0]["end"] < "2025-09-01":
            continue
        if (date.fromisoformat(pair[0]["start"])-date.fromisoformat(pair[1]["end"])).days != 1:
            continue
        if not all(170 <= (date.fromisoformat(r["end"])-date.fromisoformat(r["start"])).days <= 189 for r in pair):
            continue
        n += 1
        direct = any(r["avg_days"] <= 45 and r["beyond_60_pct"] <= 5 for r in pair)
        with_plan = any(r["avg_days"] <= 45 and r["beyond_60_pct"] <= 10 for r in pair)
        mixed = any(r["avg_days"] <= 45 for r in pair) and any(r["beyond_60_pct"] <= 5 for r in pair)
        if not with_plan and mixed:
            strata["crossed"].append((cid,pair))
        elif with_plan and not direct and all(r["beyond_60_pct"]>5 and r["outside_terms_pct"]>0 for r in pair):
            strata["plan"].append((cid,pair))
        elif direct and all(r["outside_terms_pct"]>0 for r in pair):
            strata["direct"].append((cid,pair))
    chosen={}
    for kind, group in strata.items():
        order=sorted(group,key=lambda item:hashlib.sha256(("procurement-2026-payment-pilot-01/"+kind+"/"+item[0]).encode()).hexdigest())
        nr = 2 if kind=="direct" else 1
        if len(order)<nr:
            raise ValueError(kind)
        chosen[kind]=[dict(periods=list(reversed(p))) for _,p in order[:nr]]
    return dict(source=EXPORT,snapshot_sha256=SNAPSHOT,filing_cutoff=CUTOFF,complete_adjacent_company_pairs=n,
                counts={k:len(v) for k,v in sorted(strata.items())}, profiles=chosen)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv",type=Path)
    p.add_argument("--write",action="store_true")
    a=p.parse_args()
    r=project(a.csv)
    target=HERE/"projection.json"
    if a.write:
        target.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
    elif json.loads(target.read_text())!=r:
        raise ValueError("Stored projection differs from the official CSV.")
    print(json.dumps({k:r[k] for k in ("complete_adjacent_company_pairs","counts")}))
