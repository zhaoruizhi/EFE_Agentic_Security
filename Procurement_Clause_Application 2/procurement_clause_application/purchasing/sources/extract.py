"""Extract four disjoint procurement records from the 2025 ODOT unit bid data."""
import argparse
from collections import defaultdict
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
URL = "https://www.oregon.gov/odot/Business/Estimating/2025%20BID%20DATA%20PROGRAM.zip"
PAGE = "https://www.oregon.gov/odot/business/pages/average_bid_item_prices.aspx"
SHA = hashlib.sha256


def cents(value):
    return Decimal(str(value)) * 100


def extract(payload):
    import openpyxl
    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        member, = [n for n in z.namelist() if n.endswith(".xlsx")]
        content = z.read(member)
    wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    sheet = wb["BID DATA"]
    headers = next(sheet.iter_rows(min_row=16,max_row=16,max_col=14,values_only=True))
    assert headers[4:14] == ("CONTRACT NO.","REGION","PROJECT NAME","ITEM NO.","ITEM DESCRIPTION","UNITS","QUANTITY","CALCULATED UNIT PRICE","EXTENDED AMT.","VENDOR RANKING")
    groups = defaultdict(lambda: defaultdict(dict))
    titles = {}
    repeated = set()
    for rownum, row in enumerate(sheet.iter_rows(min_row=17,max_col=14,values_only=True), 17):
        _,date,year,quarter,contract,region,project,item,description,unit,quantity,price,extended,rank = row
        if year!=2025 or unit!="FOOT" or rank not in (1,2,3) or not quantity or not price or not extended:
            continue
        rate, total = cents(price), cents(extended)
        if int(quantity)!=quantity or quantity<200 or rate<=0 or rate!=int(rate) or total!=int(total) or rate*quantity!=total:
            continue
        key=(quarter,str(contract)); item=str(item)
        if rank in groups[key][item]:
            repeated.add((key,item))
        groups[key][item][rank]={"source_sheet_row":rownum,"bidder_rank":rank,"quantity_ft":int(quantity),
                                 "unit_price_us_cents":int(rate),"extension_us_cents":int(total),"description":description}
        titles[key]={"contract":str(contract),"project":project,"bid_date":date.date().isoformat(),"quarter":quarter,"region":region}
    wb.close()
    eligible=[]
    for key,items in groups.items():
        lines=[{"item":item,"bids":[rows[i] for i in [1,2,3]]} for item,rows in sorted(items.items())
               if set(rows)=={1,2,3} and (key,item) not in repeated and len({r["quantity_ft"] for r in rows.values()})==1]
        if len(lines)>=7:
            eligible.append(dict(titles[key],eligible_lines=len(lines),rows=lines[:7]))
    result=[]
    for quarter in ("Q1","Q2","Q3","Q4"):
        pool=sorted((x for x in eligible if x["quarter"]==quarter),key=lambda x:(x["bid_date"],x["contract"]))
        if not pool:raise ValueError("No eligible contract: "+quarter)
        result.append(dict(pool[0],eligible_contracts=len(pool)))
    assert len({x["contract"] for x in result})==4
    return {"publisher":"Oregon Department of Transportation","listing":PAGE,"archive":URL,
            "archive_sha256":SHA(payload).hexdigest(),"workbook":member,"workbook_sha256":SHA(content).hexdigest(),
            "sheet":"BID DATA","header_row":16,"selection":"For each calendar quarter 2025, the earliest bid date then lowest contract ID with seven distinct nonduplicated FOOT items of at least 200, exactly reconciled published USD unit and extended prices and matching quantities for ranks 1, 2, 3. Use first seven in item number order. Q1 development. Q2-Q4 prospective holdouts.",
            "cases":result}


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--archive",type=Path);ap.add_argument("--write",action="store_true");arg=ap.parse_args()
    blob=arg.archive.read_bytes() if arg.archive else urllib.request.urlopen(URL,timeout=60).read()
    data=extract(blob); dest=HERE/"bid_projection.json"
    if arg.write:
        dest.write_text(json.dumps(data,indent=2,ensure_ascii=True)+"\n")
    else:
        assert json.loads(dest.read_text())==data
    print([(p["quarter"],p["contract"],p["eligible_contracts"],p["eligible_lines"]) for p in data["cases"]])
