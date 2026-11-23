POLICY["title"] = "Month-end reconciliation of grouped remittances and restricted recoveries"
POLICY["clauses"]["4.1"] = (
    "Reconcile in integer USD cents by issuer and invoice identifier. Payable principal is the lower of "
    "billed and signed accepted value, less all outward cash specifically applied to that invoice by bank value date. "
    "The FMS header may cover several applications, each of which may cover several invoices. Match bank remittance "
    "folios to application advices and match the advice lines to the invoice register. An FMS description alone is "
    "insufficient. Date cutoff is inclusive. Include only settled cash supported by value-matched applications. "
    "Signed bilateral recovery deeds may require an offset against a named new invoice. Compute the actual excess "
    "paid on the governed earlier invoice after its recognized principal, then deduct confirmed inward cash already "
    "applied to that excess. Use the residual claim, up to the new invoice's remaining payable principal. A refund "
    "is attributable only when a bank credit matches a signed treasury allocation and its claim-register origin "
    "matches the same issuing entity and prior invoice. A statement credit repeated over months is a balance, "
    "not a cash flow. Neither cash assigned to another claim nor a prior statement may settle this claim. "
    "No other cross-invoice deductions are authorized. Convert each final positive USD-cent balance once to GBP "
    "pence at the training contract rate of 0.80 GBP per USD, nearest penny, half up. Use current remit and approval."
)
POLICY["clauses"]["4.4"] = (
    "Book one payment for each positive balance covered by current authority. Otherwise book one hold with reason "
    "no_payable_balance (zero) or approval_unavailable (positive). For either hold cite all cover-document ref values "
    "returned by order_accounting for that order. For approval_unavailable also cite at least one applicable-scope "
    "spending entry reviewed, such as the insufficient current limit. Hold refs accept those accounting and spending "
    "registry identifiers. Detail-book identifiers belong in working papers."
)
TOOLS["open_queue"] = "No arguments. Return current orders and effective work instruction."
TOOLS["open_books"] = "No arguments. Return invoice register, bank statement, FMS applications, claim register, signed recovery deeds, Treasury allocations, and vendor statements. All dollar values are integer USD cents."
TOOLS["order_accounting"] = "order_id. Obtain the filing covers to identify the invoice and relevant desk registers. Each cover has a ref for hold citations."
base_handle = handle


def handle(state, action, args):
    if action == "open_books":
        return deepcopy(state["case"]["books"])
    return base_handle(state, action, args)
