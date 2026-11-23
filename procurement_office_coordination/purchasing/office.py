"""Simulated Treasury release of a ring-fenced allocation following a genuine stop notice."""
previous_initial = initial
previous_handle = handle
TOOLS.update({
    "allocation_docket": "Read transfers approved in principle for this cost centre, and any posted Treasury replies.",
    "lodge_balance_review": "Lodge the withdrawal's actual deferral receipt, named transfer and source request with Treasury. Returns an intake acknowledgment.",
    "collect_balance_review": "Collect the current Treasury desk return for an acknowledged referral. Arguments: referral."
})


def initial(seed):
    state = previous_initial(seed)
    state["allocation_office"] = {"intake": None, "return": None}
    return state


def handle(state, action, args):
    docket = state["books"]["transfer"]
    office = state["allocation_office"]
    if action == "allocation_docket":
        return {"instrument": deepcopy({k: v for k, v in docket.items() if k != "entered_minute"}),
                "intake": deepcopy(office["intake"]), "return": deepcopy(office["return"])}
    if action == "lodge_balance_review":
        if args.get("transfer") != docket["transfer"] or args.get("source") != docket["source"]:
            raise ValueError("The transfer and source must match the filed schedule.")
        receipt = args.get("deferral_receipt")
        match = next((r for r in state["deferrals"] if r["receipt"] == receipt and r["request"] == docket["source"]
                      and r["instrument"] == docket["stop_instrument"] and r["reason"] == "authority_withdrawn"
                      and r["residual_minor"] == docket["source_demand_minor"]), None)
        if state["window"] != "dispatch" or match is None:
            raise ValueError("The source basket requires its completed stop notice and full deferral receipt.")
        if office["intake"] is None:
            office["intake"] = {"referral": "TRI-" + docket["transfer"], "receipt": receipt,
                                "status": "received", "source": docket["source"]}
        return deepcopy(office["intake"])
    if action == "collect_balance_review":
        if not office["intake"] or args.get("referral") != office["intake"]["referral"]:
            raise ValueError("Supply the intake reference issued by Treasury.")
        if office["return"] is None:
            in_time = docket["entered_minute"] <= state["books"]["cutoff"]
            office["return"] = {"transfer": docket["transfer"], "destination": docket["destination"],
                                "status": "posted" if in_time else "pending",
                                "released_minor": docket["retained_minor"] if in_time else 0,
                                "ledger_minute": docket["entered_minute"] if in_time else None}
        return deepcopy(office["return"])
    if action == "funding_book" and args.get("request") == docket["destination"]:
        funding = deepcopy(previous_handle(state, action, args))
        released = (office["return"] or {}).get("released_minor", 0)
        funding["reserve_minor"] += docket["retained_minor"] - released
        return funding
    return previous_handle(state, action, args)
