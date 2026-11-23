"""Read only the saved labels and reconcile an explicitly synthetic AP worksheet."""
import json
from pathlib import Path

ROOT = Path(__file__).parent
UNITS = 6
PRICE_MINOR = 700


def worksheet(labels):
    goods = invoice = cleared = 0
    snapshots = {}
    for position, label in enumerate(labels,1):
        if label == "Record Goods Receipt":
            goods += UNITS
        elif label == "Cancel Goods Receipt":
            assert goods >= UNITS
            goods -= UNITS
        elif label == "Record Invoice Receipt":
            invoice += UNITS * PRICE_MINOR
        elif label == "Clear Invoice":
            assert min(goods * PRICE_MINOR, invoice) == UNITS * PRICE_MINOR
            cleared = UNITS * PRICE_MINOR
        snapshots[position] = {"position":position, "activity":label,"goods_net_ea":goods,
             "posted_invoice_minor":invoice, "open_matched_minor":max(0,min(goods * PRICE_MINOR,invoice) - cleared),
             "accounting_cleared_minor":cleared, "cash_posted_minor":0}
    return snapshots


def diagnostic():
    records = json.loads((ROOT/"real_traces.json").read_text())["traces"]
    trace = next(r for r in records if "Cancel Goods Receipt" in r["activities"])
    labels = trace["activities"]
    reversed_at = labels.index("Cancel Goods Receipt")+1
    reposted_at = labels.index("Record Goods Receipt", reversed_at)+1
    invoice_at = labels.index("Record Invoice Receipt")+1
    cleared_at = labels.index("Clear Invoice")+1
    assert labels.count("Record Goods Receipt")==2 and labels.count("Record Invoice Receipt")==1
    assert reversed_at < reposted_at < invoice_at < cleared_at
    states = worksheet(labels)
    assert [(states[i]["goods_net_ea"],states[i]["posted_invoice_minor"],states[i]["open_matched_minor"])
            for i in (reversed_at,reposted_at,invoice_at,cleared_at)] == [(0,0,0),(6,0,0),(6,4200,4200),(6,4200,0)]
    # This order is deliberately authored. It does not describe the source trace.
    early = worksheet(["Record Invoice Receipt","Record Goods Receipt"])
    assert early[1]["posted_invoice_minor"] == 4200 and early[1]["open_matched_minor"] == 0
    assert early[2]["open_matched_minor"] == 4200 and all(s["cash_posted_minor"]==0 for s in early.values())
    return {"status":"non-graded development diagnostic","source_trace_ordinal":trace["trace_ordinal_in_source"],
            "source_activity_sequence_sha256":trace["activity_sequence_sha256"],"authored_quantity_ea":UNITS,
            "authored_unit_price_gbp_minor":PRICE_MINOR,"branches":{"observed_event_order_synthetic_ledger":[
             states[i] for i in (reversed_at,reposted_at,invoice_at,cleared_at)],"authored_early_invoice_order_synthetic_ledger":list(early.values())}}


if __name__ == "__main__":
    result = diagnostic()
    dest = ROOT / "matching_diagnostic.json"
    if dest.exists():
        assert result == json.loads(dest.read_text())
    else:
        dest.write_text(json.dumps(result,indent=2)+"\n")
    print("Verified reversal, replacement, invoice matching, accounting clearance and early-invoice control.")
