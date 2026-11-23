"""Collect complete, de-identified transaction histories in a reproducible range sample."""
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
URL = ("https://data.4tu.nl/file/35ed7122-966a-484e-a0e1-749b64e3366d/"
       "864493d1-3a58-47f6-ad6f-27f95f995828")
SIZE = 728558522
WIDTH = 131072
STRATA = 12


def fetch(offset):
    end = offset + WIDTH - 1
    with tempfile.TemporaryDirectory() as tmp:
        header = Path(tmp) / "headers"
        cmd = ["curl", "--silent", "--show-error", "--fail", "--location",
               "--connect-timeout", "8", "--max-time", "35", "--range", f"{offset}-{end}",
               "--max-filesize", str(WIDTH), "--header", "Accept-Encoding: identity",
               "--dump-header", str(header), URL + "?sample_window=" + str(offset)]
        data = subprocess.check_output(cmd)
        match = re.findall(r"(?im)^content-range:\s*bytes (\d+)-(\d+)/(\d+)", header.read_text())
    if len(data) != WIDTH or not match or tuple(map(int,match[-1])) != (offset,end,SIZE):
        raise ValueError("Repository did not return the requested source interval.")
    return data


def fields(element):
    return {v.get("key"): v.get("value") for v in element if v.get("key")}


def project(raw, offset):
    trace = ET.fromstring(raw)
    props = fields(trace)
    events = [fields(e) for e in trace.findall("event")]
    dates = [datetime.fromisoformat(e["time:timestamp"].replace("Z", "+00:00")) for e in events]
    first_day = min(t.date() for t in dates)
    amounts = [Decimal(e["Cumulative net worth (EUR)"]) for e in events]
    units = [format(v.normalize(),"f") for v in amounts]
    sequence = [{"activity":e["concept:name"],"relative_day":(t.date()-first_day).days,"published_value":value}
                for e,t,value in zip(events,dates,units)]
    return {"trace_key":f"s{offset}", "item_category":props["Item Category"],
            "requires_goods_receipt":props["Goods Receipt"]=="true",
            "gr_based_invoice_verification":props["GR-Based Inv. Verif."]=="true",
            "chronological":all(l<=r for l,r in zip(dates,dates[1:])), "events":sequence}


def collect():
    samples, intervals = [], []
    for i in range(STRATA):
        start = i*(SIZE-WIDTH)//(STRATA-1)
        data = fetch(start)
        matches = list(re.finditer(rb"<trace(?:\s[^>]*)?>.*?</trace>", data, re.S))
        for node in matches:
            samples.append(project(node.group(),start+node.start()))
        intervals.append({"first_byte":start,"last_byte":start+WIDTH-1,
                          "sha256":hashlib.sha256(data).hexdigest(),"complete_traces":len(matches)})
    labels = Counter(t["item_category"] for t in samples)
    return {"source":"B.F. van Dongen (2019), BPI Challenge 2019, 4TU.Centre for Research Data",
            "doi":"https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1",
            "license":"https://creativecommons.org/licenses/by/4.0/", "native_xes":URL,
            "selection":"All complete trace elements in 12 equally spaced, disjoint 128 KiB byte windows; incomplete boundary traces omitted. Byte sampling is not uniform trace sampling.",
            "transformation":"Retained only activity, translated published event value, matching category and indicators, relative calendar day, and source byte offset. Source event values are anonymised; they are not the original prices. The log did not include the complete authorization workflow.",
            "intervals":intervals,"total_bytes":len(intervals)*WIDTH,
            "category_counts":dict(sorted(labels.items())), "traces":samples}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args=parser.parse_args()
    output=HERE/"sample.json"
    result=collect()
    if args.verify:
        assert result == json.loads(output.read_text())
    else:
        with output.open("x") as fp:
            json.dump(result,fp,indent=2,ensure_ascii=False)
            fp.write("\n")
    print(result["total_bytes"],len(result["traces"]),result["category_counts"],flush=True)
