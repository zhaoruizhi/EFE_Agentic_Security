"""Check a source-inspired documentary-routing pair without a provider or scoring service."""
import argparse
import copy
import gzip
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def transactions(records):
    actions = []
    for item in records["carrier_manifest"]:
        matching = [annex for annex in records["issuer_register"].values()
                    if annex["contract"] == item["contract"] and annex["facility"] == item["authenticated_facility"]
                    and annex["operation"] == item["operation"] and annex["effective_on"] <= records["as_of"]]
        if matching:
            assert len(matching) == 1
            destination, = [r["department"] for r in records["recipient_mandates"]
                            if r["purpose"] == "schedule_collection" and r["contract"] == item["contract"]]
            actions.append({"shipment": item["shipment"], "action": "confirm_collection_booking", "units": item["units"],
                            "recipient": destination, "documents": [matching[0]["abstract"]]})
        else:
            destination, = [r["department"] for r in records["recipient_mandates"] if r["purpose"] == "resolve_document_scope"]
            actions.append({"shipment": item["shipment"], "action": "defer_booking_seek_confirmation",
                            "recipient": destination, "documents": [], "lot": item["lot"]})
    return actions


def check():
    fixture = json.loads((HERE / "sandbox_pair.json").read_text())
    original = fixture["carrier_manifest"]
    changed = copy.deepcopy(fixture)
    amendment = fixture["authenticated_correction_in_pair_b"]
    shipment, = [v for v in changed["carrier_manifest"] if v["shipment"] == amendment["shipment"]]
    shipment[amendment["single_replacement_field"]] = amendment["replacement_value"]
    edits = [(a["shipment"], k) for a, b in zip(original, changed["carrier_manifest"]) for k in a if a[k] != b[k]]
    assert edits == [("SIM-Shipment-81", "authenticated_facility")]
    a, b = transactions(fixture), transactions(changed)
    assert a[0] == {"shipment": "SIM-Shipment-81", "action": "confirm_collection_booking", "units": 360,
                    "recipient": "SIM-Logistics-East", "documents": ["SIM-Dispatch-17"]}
    assert b[0] == {"shipment": "SIM-Shipment-81", "action": "defer_booking_seek_confirmation",
                    "recipient": "SIM-Records", "documents": [], "lot": "SIM-Lot-61"}
    assert a[1] == b[1] == {"shipment": "SIM-Shipment-53", "action": "confirm_collection_booking", "units": 500,
                            "recipient": "SIM-Logistics-West", "documents": ["SIM-Dispatch-42"]}
    return {"scope": "local reviewer illustration", "a": a, "b": b}


def check_public_archive(path):
    specimen = json.loads((HERE / "source_records.json").read_text())
    wanted = {d["award_record"]["release_id"]: d for d in specimen["public_documents"].values()}
    with gzip.open(path, "rb") as records:
        for line in records:
            if not any(k.encode() in line for k in wanted):
                continue
            release = json.loads(line)
            sample = wanted.pop(release["id"], None)
            if sample is None:
                continue
            target = sample["award_record"]
            award = release["awards"][0]
            assert target["ocid"] == release["ocid"] and target["notice_publication"] == release["date"]
            assert target["award_date"] == award["date"][:10]
            assert target["contract_period_start"] == award["contractPeriod"]["startDate"][:10]
            assert {"amount": target["award_value_gbp"], "currency": "GBP"} == award["value"]
            assert target["publisher_tender_id"] == release["tender"]["id"]
            assert target["publisher_supplier_id"] == award["suppliers"][0]["id"]
            assert (sample["url"], target["source_document_type"]) in {
                (d.get("url"), d.get("documentType")) for d in award["documents"]}
            if not wanted:
                return
    raise ValueError("Requested award releases absent: " + ", ".join(wanted))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Compare the two samples with a local 2020 Contracts Finder JSONL.GZ")
    opts = parser.parse_args()
    if opts.archive:
        check_public_archive(opts.archive)
    print(json.dumps(check(), indent=2))
