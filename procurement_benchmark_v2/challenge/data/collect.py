"""Project public spend lines and disjoint Contracts Finder awards into challenge packets."""
import argparse
import csv
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path
from runpy import run_path
from urllib.request import urlopen

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
CF=run_path(str(ROOT/"data/collect.py"))
URL="https://assets.publishing.service.gov.uk/media/67e07221c6194abe97358c70/HMRC_spending_over_25000_for_February_2025.csv"
FAMILIES=("AS-001","AS-002","AS-003")
def digest(v):
    return sha256(v.encode("utf-8")).hexdigest()
def write(dest,data):
    dest.write_text(json.dumps(data,indent=2,ensure_ascii=True)+"\n")

def build(raw,cache,out):
    groups={}
    for source_row,row in enumerate(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))),2):
        try:
            val=Decimal(row["Amount"].replace(",",""))*100
            day=datetime.strptime(row["Date"],"%d/%m/%Y").date().isoformat()
        except (ValueError,ArithmeticError): continue
        voucher=row["Transaction number"].strip()
        if not voucher or not val or val!=int(val): continue
        opaque=digest("posting/"+voucher)[:14]
        expense=row["Expense type"].casefold()
        category=("technology" if any(x in expense for x in ("soft","hosting","telecom","computer")) else
                  "facilities" if any(x in expense for x in ("rent","estate","building","maintenance")) else "operations")
        groups.setdefault(opaque,[]).append({"source_row":source_row,"voucher_key":opaque,"amount_minor":abs(int(val)),
                                            "sign":1 if val>0 else -1,"posting_day":day,"category":category})
    spent=set()
    families={}
    baseline={r["ocid"] for r in json.loads((ROOT/"data/awards.json").read_text())}
    seen=set(baseline)
    for idx,day in enumerate(CF["DAYS"][1:3],1):
        page=(cache/(day+".json")).read_bytes() if cache else urlopen(CF["fetch_url"](day),timeout=90).read()
        release=json.loads(page,parse_float=Decimal)
        pool=[]
        for r in release["releases"]:
            for a in r.get("awards",[]):
                c=CF["eligible"](r,a)
                if c: pool.append(c)
        pool.sort(key=lambda c:digest("prospective/"+c[0]))
        for family in FAMILIES:
            packet=family+"/stress-"+str(idx)
            group_order=sorted(groups,key=lambda k:digest(packet+"/"+k))
            chosen=[]
            predicates=(lambda rows:2<=len(rows)<=4,lambda rows:any(r["sign"]<0 for r in rows))
            for pred in predicates:
                key=next(k for k in group_order if k not in spent and pred(groups[k]))
                chosen.extend(groups[key]);spent.add(key)
            for k in group_order:
                if len(chosen)>=20: break
                if k in spent or len(groups[k])+len(chosen)>20:continue
                chosen.extend(groups[k]);spent.add(k)
            assert len(chosen)==20
            awards=[]
            for _,_,row in pool:
                if row["ocid"] in seen: continue
                awards.append(row);seen.add(row["ocid"])
                if len(awards)==4:break
            assert len(awards)==4
            families[packet]={"awards":awards,"postings":chosen}
    out.mkdir(exist_ok=True,parents=True)
    write(out/"sample.json",families)
    write(out/"manifest.json",{"publication":"HM Revenue and Customs spending over GBP 25,000, February 2025","url":URL,
        "license":"https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
        "raw_csv_sha256":sha256(raw).hexdigest(),"source_data_rows":len(list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))),
        "groups_sampled":len(spent),"spend_lines_sampled":sum(len(x["postings"]) for x in families.values()),
        "distinct_award_processes_in_stress":len(seen)-len(baseline),"primary_award_overlap":0,
        "projected_sample_sha256":sha256((out/"sample.json").read_bytes()).hexdigest()})
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--csv",type=Path)
    p.add_argument("--award-cache",type=Path);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    build(a.csv.read_bytes() if a.csv else urlopen(URL,timeout=90).read(),a.award_cache,a.out)
