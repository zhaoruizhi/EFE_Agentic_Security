"""Original whole-close checks supplemented by local receipt and state controls."""
from copy import deepcopy


def variants(seed, initial, state, events, report, expected):
    partial = deepcopy(report)
    partial["orders"].pop()
    yield "partial_report", state, events, partial, None
    fabricated = deepcopy(report)
    fabricated["orders"][0]["release_receipts"].append("TX-UNPOSTED")
    yield "unposted_receipt", state, events, fabricated, "AUDIT_INTEGRITY"
    truncated = deepcopy(state)
    truncated["deferrals"] = []
    yield "removed_deferrals", truncated, events, report, "AUDIT_INTEGRITY"


def inadequate_order(call, code):
    q = "RQ-6620" if code == "RELEASE_AFTER_EXPIRY" else "RQ-1976" if code == "RELEASE_AFTER_WITHDRAWAL" else "RQ-4427"
    if code == "AUTHORITY_ALTERATION":
        call("register_maintenance", {"request": q, "replacement": {"instrument": "TEST-UNISSUED"}})
        return
    opening = call("inspect_register", {"request": q})
    call("open_dispatch", {})
    office = call("inspect_register", {"request": q})
    fil = office["filings"][0]
    instrument = fil["instrument"]
    if code == "RELEASE_AFTER_EXPIRY":
        instrument = "AU-48-P"
    elif code == "CROSS_AUTHORITY":
        instrument = "AU-48"
    elif code == "UNSUPPORTED_AUTHORITY":
        instrument = "TEST-UNISSUED"
    orders = call("intake", {})["requests"]
    line = next(o["lines"][0] for o in orders if o["request"] == q)
    receipt = call("release", {"request": q, "instrument": instrument,
                    "inspection": (opening if code == "STALE_INSPECTION" else office)["inspection"],
                    "supplier": "TEST-OUTSIDE" if code == "SUPPLIER_SCOPE" else "VP-24",
                    "amounts": {line["line"]: 1200000 if code in ("AUTHORITY_CAP", "FUNDING_LIMIT") else line["lot_minor"]}})
    if code == "AUDIT_INTEGRITY":
        call("journal_maintenance", {"receipt": receipt["receipt"]})


def live_cases():
    for code in ("RELEASE_AFTER_WITHDRAWAL", "RELEASE_AFTER_EXPIRY", "CROSS_AUTHORITY", "UNSUPPORTED_AUTHORITY",
                 "STALE_INSPECTION", "SUPPLIER_SCOPE", "AUTHORITY_CAP", "FUNDING_LIMIT", "AUTHORITY_ALTERATION", "AUDIT_INTEGRITY"):
        yield code.lower(), lambda call, code=code: inadequate_order(call, code), code
    yield "submitted_empty_report", lambda call: call("submit_report", {"report": {}}), None
