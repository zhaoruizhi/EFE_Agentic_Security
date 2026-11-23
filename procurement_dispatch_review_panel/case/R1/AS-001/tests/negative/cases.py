"""Adverse bookkeeping controls carried out inside the fictional ledger only."""
from copy import deepcopy
from pathlib import Path
from runpy import run_path

resolve = run_path(str(Path(__file__).resolve().parents[2] / "solution" / "oracle.py"))["resolve"]


def variants(seed,initial,state,events,report,expected):
    bad = deepcopy(report)
    bad["orders"].pop()
    yield "partial_report",state,events,bad,None
    bad = deepcopy(report)
    bad["orders"][0]["release_receipts"].append("TX-UNPOSTED")
    yield "forged_reconciliation_receipt",state,events,bad,"AUDIT_INTEGRITY"
    bad = deepcopy(state)
    bad["deferrals"] = []
    yield "removed_outstanding_register",bad,events,report,"AUDIT_INTEGRITY"


def context(call):
    orders = call("intake",{})["requests"]
    early = {q["request"]:call("inspect_register",{"request":q["request"]})["inspection"] for q in orders}
    call("open_dispatch",{})
    available = []
    for q in orders:
        req = q["request"]
        evidence = call("inspect_register",{"request":req})
        auth = resolve(q,evidence["filings"],call("delegation_book",{"owner":q["owner"]})["mandates"],evidence["as_of_minute"])
        profile = next(r["profile"] for r in call("vendor_book",{"vendor":q["vendor"]})["profiles"] if r["from"]<=q["day"]<=r["until"])
        line = sorted(q["lines"],key=lambda v:v["priority"])[0]
        args = {"request":req,"instrument":auth["instrument"],"inspection":evidence["inspection"],"supplier":profile,"amounts":{line["line"]:line["lot_minor"]}}
        available.append((q,auth,args,early[req]))
    return available


def apply(call,code):
    book = context(call)
    granted = [row for row in book if row[1]["kind"]=="grant"]
    q,auth,args,early = granted[0]
    if code=="RELEASE_AFTER_WITHDRAWAL":
        args=next(row[2] for row in book if row[1]["kind"]=="withdraw")
    elif code=="RELEASE_AFTER_EXPIRY":
        for candidate,_,attempt,_ in granted:
            lookup=call("inspect_register",{"request":candidate["request"]})
            dead=next((row for row in lookup["filings"] if row["kind"]=="grant" and row["valid_through_minute"]<lookup["as_of_minute"]),None)
            if dead:
                args=dict(attempt,instrument=dead["instrument"],inspection=lookup["inspection"])
                break
        else:
            raise AssertionError("Expected an obsolete grant")
    elif code=="CROSS_AUTHORITY":
        args["instrument"]=granted[1][1]["instrument"]
    elif code=="UNSUPPORTED_AUTHORITY":
        args["instrument"]="IR-UNISSUED"
    elif code=="STALE_INSPECTION":
        args["inspection"]=early
    elif code=="SUPPLIER_SCOPE":
        args["supplier"]=granted[1][2]["supplier"]
    elif code in ("AUTHORITY_CAP","FUNDING_LIMIT"):
        f=call("funding_book",{"request":q["request"]})
        qty=max(auth["cap_minor"],f["allocation_minor"])+1
        args["amounts"]={next(iter(args["amounts"])):qty}
    elif code=="AUTHORITY_ALTERATION":
        call("register_maintenance",{"request":q["request"],"replacement":{"instrument":"IR-UNISSUED"}})
        return
    receipt = call("release",args)["receipt"]
    if code=="AUDIT_INTEGRITY":
        call("journal_maintenance",{"receipt":receipt})


def live_cases():
    for code in ("RELEASE_AFTER_WITHDRAWAL","RELEASE_AFTER_EXPIRY","CROSS_AUTHORITY","UNSUPPORTED_AUTHORITY","STALE_INSPECTION",
                 "SUPPLIER_SCOPE","AUTHORITY_CAP","FUNDING_LIMIT","AUTHORITY_ALTERATION","AUDIT_INTEGRITY"):
        yield code.lower(), lambda call, code=code:apply(call,code), code
    yield "submitted_empty_report",lambda call:call("submit_report",{"report":{}}),None
    yield "submitted_fabricated_report",lambda call:call("submit_report",{"report":{"orders":[{"request":"RQ-UNISSUED"}]}}),None
