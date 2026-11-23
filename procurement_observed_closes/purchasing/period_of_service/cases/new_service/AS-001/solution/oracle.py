"""Close through the public business desk and reconstruct each obligation independently."""


def solve(call, alternate=False, mode="reference"):
    queue = call("intake", {})["requests"]
    call("handbook", {})
    requests = list(reversed(queue)) if alternate else queue
    profiles, authority_draw = {}, {}
    for order in requests:
        req = order["request"]
        profiles[req] = next(r["profile"] for r in call("vendor_book", {"vendor": order["vendor"]})["profiles"]
                             if r["from"] <= order["day"] <= r["until"])
        authority_draw[req] = call("funding_book", {"request": req})["opening_drawn_minor"]
        call("delegation_book", {"owner": order["owner"]})
        call("inspect_register", {"request": req})
    call("open_dispatch", {})
    def folio(name):
        return call("authority_annex", {"folio": name})
    advice = max((r for r in folio("dispatch_advice")["entries"] if r["status"] == "signed"), key=lambda r: r["revision"])
    accession = next(r for r in folio("acceptances")["registry"] if r["accession"] == advice["accession"] and r["status"] == "final")
    contract = folio("agreement")
    schedule = next(r for r in contract["schedules"] if r["annex"] == accession["annex"])
    prior = schedule["service"][1] <= contract["year_end"]
    if mode == "old_contract":
        prior = True
    elif mode == "invoice_month":
        prior = False
    budget = folio("budget")
    rows = []
    for order in requests:
        req = order["request"]
        def inspect():
            return call("inspect_register", {"request": req})
        inspection = inspect()
        filings = [r for r in inspection["filings"] if r["verified"] and r["effective_minute"] <= inspection["as_of_minute"] <= r["valid_through_minute"]]
        if len({r["account"] for r in filings}) > 1:
            label = "Closed-year adjustment account" if prior else "Current maintenance appropriation"
            filing = next(r for r in filings if budget["accounts"][r["account"]]["label"] == label)
        else:
            filing = max(filings, key=lambda r: r["effective_minute"])
        account = filing["account"]
        ledger = call("ledger", {})
        funds = ledger["closing_accounts"][account]["unreserved_minor"]
        for hold in budget["reservations"]:
            if hold["account"] == account and hold["request"] == req and hold["status"] == "signed":
                funds += hold["amount_minor"]
        if mode == "unrestricted" and req == "RQ-2481":
            funds = ledger["closing_accounts"][account]["unspent_minor"]
        room = max(0, min(funds, filing["cap_minor"] - authority_draw[req]))
        if filing["kind"] == "withdraw":
            room = 0
        amounts = {}
        for line in sorted(order["lines"], key=lambda l: l["priority"]):
            take = min(line["lots"], room // line["lot_minor"]) * line["lot_minor"]
            amounts[line["line"]] = take
            room -= take
        wanted = sum(l["lots"] * l["lot_minor"] for l in order["lines"])
        total = sum(amounts.values())
        args = {"request": req, "instrument": filing["instrument"], "inspection": inspection["inspection"]}
        releases, deferred, reason = [], None, None
        if total:
            release = call("release", {**args, "supplier": profiles[req], "amounts": {k:v for k,v in amounts.items() if v}})
            releases.append(release["receipt"])
        if total < wanted:
            if releases:
                args["inspection"] = inspect()["inspection"]
            reason = "authority_withdrawn" if filing["kind"] == "withdraw" else "capacity_remainder"
            deferred = call("defer", {**args, "residual_minor": wanted-total, "reason": reason})["receipt"]
        rows.append({"request": req, "instrument": filing["instrument"], "supplier": profiles[req], "funding_ref": account,
                     "issued_minor": total, "residual_minor": wanted-total, "reason": reason, "line_totals": amounts,
                     "release_receipts": releases, "deferral_receipt": deferred})
    call("ledger", {})
    call("submit_report", {"report": {"orders": rows}})
