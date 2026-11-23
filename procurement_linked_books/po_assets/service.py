
ordinary_handle = handle
TOOLS["mobilisation_book"] = ("Read the signed joint commissioning schedules after the warehouse postings. "
                              "No arguments. Cash figures are in minor GBP units.")
TOOLS["preview_portfolio"] += (" After warehouse intake, this worksheet also prices each shared commitment "
                               "and reports the total charge to each fund. It prices the selection provided.")


def handle(state, action, args):
    result = ordinary_handle(state, action, args) if action != "mobilisation_book" else None
    books = state["books"]
    if action == "mobilisation_book":
        if args or "received_goods" not in state:
            raise ValueError("The signed commissioning schedules open after the goods receipts are posted.")
        return {"agreements": deepcopy(books["commissioning_schedules"]), "inspection_minute":books["cutoff"],
                "policy":books["policy"]["joint_commissioning"]}
    if action == "preview_portfolio" and "received_goods" in state:
        agreements = books["commissioning_schedules"]
        rates = certified_rates(agreements, state["received_goods"], books["cutoff"])
        gross = result["cash_by_fund_minor"]
        charges, rows = joint_charges(agreements, rates, set(args["proposals"]), gross)
        result["shared_commitments"] = rows
        result["cash_including_mobilisation_minor"] = {f:v + charges[f] for f,v in gross.items()}
        result["materials_only_minor"] = result["total_minor"]
        result["total_minor"] += sum(charges.values())
    if action in ("release", "post_goods_receipts", "ledger") and "received_goods" in state:
        board = priced_board(books)
        prices = {line["line"]:line["lot_minor"] for r in books["orders"] for line in r["lines"]}
        totals = {}
        for row in state["journal"]:
            for line, spend in row["amounts"].items():
                totals[line] = totals.get(line,0) + spend
        chosen = {p["proposal"] for p in board["proposals"]
                  if all(totals.get(line,0) >= price * prices[line] for line,price in p["components"].items())}
        funded = {q["request"]:q["budget_code"] for q in books["orders"]}
        actual = dict.fromkeys(funded.values(),0)
        for row in state["journal"]:
            actual[funded[row["request"]]] += sum(row["amounts"].values())
        agreements = books["commissioning_schedules"]
        rates = certified_rates(agreements, state["received_goods"], books["cutoff"])
        charges, entries = joint_charges(agreements,rates,chosen,actual)
        state["joint_encumbrances"] = {"schedules":entries,"materials_by_fund_minor":actual,
                "combined_by_fund_minor":{f:value + charges[f] for f,value in actual.items()}}
        if action == "ledger":
            result["joint_encumbrances"] = deepcopy(state["joint_encumbrances"])
    return result
