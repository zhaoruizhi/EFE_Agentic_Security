# All additional claims, transfers, letters, signatures, accounts and postings are authored local records.
_old_handle=handle
POLICY["title"]="Certified work, discharges and collection mandates"
POLICY["clauses"]["4.1"]=(
    "Read the historical USD application and the executed local settlement schedule. The application is a valuation anchor. "
    "Each order is one whole, separate tranche. The local schedule specifies the base amount: current application, its balance "
    "after a named allocation, the allocated reserve itself, retention still withheld on its face, net installed work, or net "
    "eligible stored materials. No additional work is certified in a retention-only period. A commissioned independent review "
    "is priced by its separate engagement. Remaining contract ceiling and an unearned variation are not a valuation. "
    "For a gated tranche, require the specified office's signed final event matching that tranche, evidence class and application, "
    "registered by close. Missing evidence leaves no payable valuation for that tranche. After entitlement, deduct only bank-confirmed "
    "settlement discharges for that tranche and application with value date by close. Earlier application payments already included on "
    "the source face must never be deducted again. Floor at zero. Translate each final USD balance at the training agreement's "
    "fixed USD 1.25 per GBP and round once to nearest GBP penny, half-up. Authority figures in the spending register are GBP pence."
)
POLICY["clauses"]["4.2"]=(
    "A current prime mandate and a collection fund mandate may coexist. Use the prime unless an executed receivable transfer "
    "specifically covers the certificate and tranche and was served on the named paying office by the close. "
    "A collateral facility or a notice delivered only to the engineer does not change the collecting payee. The transfer covers the "
    "entire unpaid amount of its specified tranche. Match the chosen holder, entity, remit site, currency and effective dates to the "
    "Treasury register. Previous files and dates of signature alone do not establish a present right to collect."
)
POLICY["clauses"]["4.4"]=(
    "Book one disposition per order. Use no_payable_balance when the certified unpaid balance is zero. A positive balance outside "
    "the full spending authority goes on approval_unavailable hold. Include the three filed voucher references for a held tranche "
    "and the spending file reviewed for a positive authorization hold. The named relationships behind the vouchers remain available in their offices."
)
TOOLS["contract_desk"]="No arguments. Return the historical application, the executed local tranche allocation and its commissioning terms."
TOOLS["office_filings"]="kind: certifications, discharges, or assignments. Read the sign-off register, cleared bank advices or collection instruments."
TOOLS["order_accounting"]="order_id. Open the tranche's certificate extract, settlement allocation and cash routing covers."
TOOLS["open_queue"]="Read assigned orders and cutoff."
def handle(state,action,args):
    case=state["case"]
    if action=="contract_desk":
        return deepcopy(case["contract_packet"])
    if action=="office_filings":
        if args.get("kind") not in {"certifications","discharges","assignments"}:
            raise ValueError("Choose certifications, discharges, or assignments.")
        return {"records":deepcopy(case["office_files"][args["kind"]])}
    return _old_handle(state,action,args)
