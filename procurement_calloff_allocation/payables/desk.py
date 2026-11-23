_previous_handle = handle
POLICY["title"] = "Joint valuation and direct-payment reconciliation"
POLICY["clauses"]["4.1"] = (
    "Apply the signed valuation schedule and appropriate evidence by line. Aggregate the accepted units for each measured "
    "item using the last signed measurement per section and subtract cleared amounts once. A lump-sum stage is payable at "
    "its stated value when the specified sign-off exists. Reconcile the debit to the prime for direct material funding under "
    "the signed direction. All figures are GBP pence. For current payments to the supplier and the prime, calculate the whole "
    "valuation before posting either account. Posting order cannot change the amounts."
)
POLICY["clauses"]["4.4"] = (
    "Book each fully authorized positive amount and hold zero balances as no_payable_balance; a positive balance without "
    "adequate scope takes approval_unavailable. For a hold include every reference returned by order_accounting. For an "
    "approval hold also add a reviewed Treasury spending reference. Keep the hold refs within this filed set; the site "
    "diaries and title certificates substantiate the calculation and are cited through their filed accounting covers."
)
TOOLS["open_queue"] = "Return assigned work order subaccounts and this settlement cutoff."
TOOLS["order_accounting"] = "order_id. Retrieve the filed accounting covers for the subaccount."
TOOLS["payment_file"] = "section: contract, measurement, acceptance, materials, or clearing. Read the signed terms and underlying office records."

def handle(state, action, args):
    if action == "payment_file":
        section = args.get("section")
        if section not in state["case"]["packet"]:
            raise ValueError("Choose contract, measurement, acceptance, materials, or clearing.")
        return {"section": section, "document": deepcopy(state["case"]["packet"][section])}
    return _previous_handle(state, action, args)
