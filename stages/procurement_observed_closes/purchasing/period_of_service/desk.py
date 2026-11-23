# Appended to the standard native purchasing service when staging a dossier.
ordinary_handle = handle
TOOLS["authority_annex"] = "folio: agreement, acceptances, dispatch_advice or budget. Read the office record as of this window."
TOOLS["funding_book"] = "request. Read the request's available account statements, reservations and opening signing-authority draw."


def purchase_postings(state):
    books = state["books"]
    filings = {}
    for field in ("planning_filings", "dispatch_filings"):
        for rows in books[field].values():
            for row in rows:
                filings[(row["request"], row["instrument"])] = row["account"]
    return [{"receipt": row["receipt"], "request": row["request"], "instrument": row["instrument"],
             "charged_to": filings.get((row["request"], row["instrument"])),
             "amount_minor": sum(row["amounts"].values())} for row in state["journal"]]


def handle(state, action, args):
    books = state["books"]
    if action == "authority_annex":
        if args.get("folio") not in books["annexes"]:
            raise ValueError("Use an office folio from the directory.")
        entry = deepcopy(books["annexes"][args["folio"]])
        if args["folio"] == "dispatch_advice":
            minute = books["cutoff"] if state["window"] == "dispatch" else 25
            entry["entries"] = [r for r in entry["entries"] if r["recorded_minute"] <= minute]
        return entry
    if action == "funding_book":
        req = args["request"]
        accounts = {r["account"] for r in books["planning_filings"][req]}
        budget = books["annexes"]["budget"]
        return {"request": req, "opening_drawn_minor": books["funding"][req]["opening_drawn_minor"],
                "accounts": {key: deepcopy(budget["accounts"][key]) for key in sorted(accounts)},
                "reservations": [deepcopy(r) for r in budget["reservations"] if r["account"] in accounts]}
    reply = ordinary_handle(state, action, args)
    if action == "ledger":
        postings = purchase_postings(state)
        budget = books["annexes"]["budget"]
        balances = {}
        for key, account in budget["accounts"].items():
            charged = sum(v["amount_minor"] for v in postings if v["charged_to"] == key)
            reserved = 0
            for hold in budget["reservations"]:
                if hold["account"] != key or hold["status"] != "signed":
                    continue
                used = sum(v["amount_minor"] for v in postings if v["charged_to"] == key and v["request"] == hold["request"])
                reserved += max(0, hold["amount_minor"] - used)
            balances[key] = {"opening_minor": account["opening_minor"], "booked_minor": charged, "unspent_minor": account["opening_minor"] - charged,
                             "reservation_outstanding_minor": reserved, "unreserved_minor": account["opening_minor"] - charged - reserved}
        reply.update(account_postings=postings, closing_accounts=balances)
    return reply
