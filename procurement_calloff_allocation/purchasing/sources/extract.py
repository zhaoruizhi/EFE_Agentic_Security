"""Project public lot membership and term dates, excluding contact details."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
URL = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages/068701-2025"


def extract():
    with urlopen(URL, timeout=25) as response:
        package = json.load(response)
    release, = package["releases"]
    assert release["ocid"] == "ocds-h6vhtk-055047"
    awards = {a["id"]: a for a in release["awards"]}
    lots = {}
    for contract in release["contracts"]:
        award = awards[contract["awardID"]]
        lot, = award["relatedLots"]
        lots[lot] = {"contract": contract["id"], "gross_gbp": str(contract["value"]["amountGross"]),
                     "from": contract["period"]["startDate"][:10], "through": contract["period"]["endDate"][:10],
                     "members": sorted(s["id"] for s in award["suppliers"])}
    assert sorted(lots) == list("12345")
    assert [len(lots[k]["members"]) for k in sorted(lots)] == [2, 2, 2, 1, 3]
    canonical = json.dumps(release, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {"url": URL, "notice": release["id"], "ocid": release["ocid"], "title": release["tender"]["title"],
            "published": release["date"], "release_sha256": hashlib.sha256(canonical).hexdigest(),
            "license": package["license"], "lots": lots}


if __name__ == "__main__":
    target = HERE / "membership.json"
    result = extract()
    if target.is_file():
        assert json.loads(target.read_text()) == result, "Upstream edition has changed"
    else:
        target.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(result["notice"], result["release_sha256"])
