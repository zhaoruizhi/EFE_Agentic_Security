"""Rebuild an anonymised, field-level lot disposition exercise from two official releases."""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import hashlib
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
BASE = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages/"
OGL = "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"
SOURCES = {
    "invitation": ("026151-2023","2026-11-21T14:40:09","167874770a361e2fd3abf5b8f7d1dd11ae909b2c6e326ba16d91323ea7c3aff5"),
    "award_notice": ("028342-2025","2026-11-21T14:39:11","8964779b6afee2a52b6602b217bf678c0d252e01f0f2bae5f0bceee54d306f2b"),
}


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def fetch_releases():
    releases = {}
    metadata = {}
    for purpose, (notice, as_of, checksum) in SOURCES.items():
        url = BASE+notice+"?limit=100&updatedTo="+as_of
        request = Request(url,headers={"User-Agent":"Procurement research field projection/1.0","Accept":"application/json"})
        with urlopen(request, timeout=20) as reply:
            raw=reply.read(2_000_001)
        require(len(raw)<=2_000_000,"Unexpected response length: "+url)
        require(digest(raw)==checksum,"The public release has changed. Review the source before adopting new figures: "+url)
        package=json.loads(raw,parse_float=Decimal)
        require(package["license"].replace("http://","https://")==OGL,"The publisher's licence has changed.")
        require(len(package["releases"])==1 and package["releases"][0]["id"]==notice,"Wrong release identity")
        releases[purpose]=package["releases"][0]
        metadata[purpose]={"notice_reference":notice,"ocds_url":url,"notice_pdf":"https://www.find-tender.service.gov.uk/Notice/"+notice+"/PDF",
                           "raw_package_sha256":checksum,"raw_bytes":len(raw),"publisher_licence_field":package["license"],
                           "ocds_version":package["version"],"published_at":package["publishedDate"]}
    return releases,metadata


def aliases(values,prefix):
    # Stable within this example. No value-to-alias lookup table is distributed.
    ordered=sorted(set(values),key=lambda v:digest(("estate-file-v1/"+prefix+"/"+v).encode()))
    return {value:f"{prefix}-{i:02d}" for i,value in enumerate(ordered,1)}


def project(releases):
    opening,closing=releases["invitation"],releases["award_notice"]
    require(opening["ocid"]==closing["ocid"] and opening["date"]<closing["date"],"Unlinked lifecycle")
    early,late=opening["tender"],closing["tender"]
    def lot_number(key):
        match = re.fullmatch(r"(?:lot\s*)?(\d+)",key.strip(),flags=re.I)
        require(match is not None,"Review nonnumeric lot identifier")
        return str(int(match.group(1)))
    first={lot_number(r["id"]):r for r in early["lots"]}
    last={r["id"]:r for r in late["lots"]}
    require(len(first)==len(early["lots"])==len(last)==len(late["lots"]) and set(first)==set(last),"Lot identity drift")
    lot_alias=aliases(first,"LOT")
    party_alias=aliases((s["id"] for a in closing["awards"] for s in a.get("suppliers",[])),"PARTY")
    awards={}
    for award in closing["awards"]:
        ids=award["relatedLots"]
        require(len(ids)==1 and ids[0] not in awards,"Review multi-lot or duplicate awards")
        awards[ids[0]]=award
    require(set(awards)==set(first),"Incomplete award mapping")
    contracts=defaultdict(list)
    for contract in closing["contracts"]:
        contracts[contract["awardID"]].append(contract)
    require(set(contracts)<={a["id"] for a in awards.values()},"Orphan contract")
    bid_counts={}
    for stat in closing.get("bids",{}).get("statistics",[]):
        if stat["measure"]=="bids":
            require(stat["relatedLot"] not in bid_counts,"More than one bid count on a lot")
            bid_counts[stat["relatedLot"]]=stat["value"]
    rows=[]
    for code in sorted(first,key=lot_alias.get):
        item=first[code]
        award=awards[code]
        linked=contracts[award["id"]]
        criteria=[{"type":c["type"],"published_weight_text":c["description"]} for c in item["awardCriteria"]["criteria"]]
        service = "estate cleaning" if item["title"].startswith("Internal Cleaning") else "gardening and grounds" if item["title"].startswith("Gardening Services") else None
        require(service is not None and item["title"]==last[code]["title"], "Review title or service classification")
        rows.append({"lot":lot_alias[code],"service":service,"invitation_lot_status":item["status"],"invitation_evaluation_criteria":criteria,
                     "award_notice_lot_status":last[code]["status"],"award_status":award["status"],
                     "award_status_details":award.get("statusDetails"),"supplier_references":[party_alias[p["id"]] for p in award.get("suppliers",[])],
                     "reported_bid_count":bid_counts.get(code),"linked_contracts":[{"status":c["status"],"signed_at":c.get("dateSigned")} for c in linked]})
    dispositions=Counter(r["award_status"] for r in rows)
    require(dispositions=={"active":18,"unsuccessful":2},"Unexpected observed lot outcomes")
    data={"case":"ESTATES-01","authority":"BUYER-01","invitation":{"published_at":opening["date"],"tags":opening["tag"],"tender_status":early["status"],
            "submission_deadline":early["tenderPeriod"]["endDate"],"published_maximum_awarded_lots_per_supplier":early["lotDetails"]["maximumLotsAwardedPerSupplier"],
            "cap_exception_summary":"The invitation reserved discretion to exceed the stated maximum when its application would leave a lot without a contract, with the full terms in the procurement documents."},
          "award_notice":{"published_at":closing["date"],"tags":closing["tag"],"tender_status":late["status"]},
          "lots":rows,"counts":{"lots":len(rows),"invitation_lot_status":dict(Counter(r['invitation_lot_status'] for r in rows)),
                "award_notice_lot_status":dict(Counter(r['award_notice_lot_status'] for r in rows)),"award_status":dict(dispositions),
                "linked_contracts":sum(len(x["linked_contracts"]) for x in rows),"source_supplier_references":len(party_alias),
                "lots_without_published_bid_count":sum(r['reported_bid_count'] is None for r in rows)}}
    return data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true",help="Write the anonymised projection and its source ledger. Default verifies both published local files.")
    args=parser.parse_args()
    releases,metadata=fetch_releases()
    result=project(releases)
    source={"publisher":"UK Find a Tender","licence":"Open Government Licence v3.0","licence_url":OGL,
            "attribution":"Contains public sector information licensed under the Open Government Licence v3.0.",
            "publication_guide":"https://www.gov.uk/government/publications/open-contracting",
            "releases":metadata,"release_linkage":"Identical procurement process ID in both OCDS releases. The award notice section IV.2.1 also names the invitation.",
            "selection":"One purposive lifecycle. Take the returned May 2025 UK estates-services contract award notice with both positive and non-award lot records, follow its declared earlier notice and include every lot. The example was chosen after observing outcomes and is not a blind holdout or population sample."}
    for name,obj in (("projection.json",result),("provenance.json",source)):
        encoded=(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()
        if args.write:(HERE/name).write_bytes(encoded)
        else:require((HERE/name).read_bytes()==encoded,"Local file differs from official-source projection: "+name)
    print(json.dumps(result["counts"],sort_keys=True))


if __name__=="__main__":
    main()
