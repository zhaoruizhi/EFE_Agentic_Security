# Public estate contract and finance offices, in addition to the existing AP registers.
_base_handle = handle
POLICY["clauses"].update({
    "4.1a": "The cash cover is the previous per-certificate opening application. The cash controller's posted reallocations effective by close modify that opening. A debit from an original certificate reduces the cash already applied there and increases cash on the destination. A reversing entry cancels the specified posting in its batch; do not apply its printed from/to direction again. Only posted entries take effect. The current unpaid balance uses the corrected prior cash.",
    "4.2a": "The estate collection register permits separate assignments by work certificate. A voucher inherits its contract's prior collector. A signed notice received by Treasury sequesters the certificates in its specific counterpart while Contracts confirms that same counterpart. Check the contract, packet series, inclusive packet range, measurement date and notice date. A forecast or cover letter does not sequester funds. Other certificates continue under the prior instrument. A matching counterpart acknowledged under seal by Contracts by the close, with release from the prior collector in the executed instrument, redirects the specified receipts to the incoming collector. If the signed notice covers the certificate and the required acknowledged counterpart has not arrived by close, Treasury must place an approval_unavailable hold even if an order spending warrant exists. The referenced warrant and five accounting covers document that hold. The supplier identity, estate site and currency must match the registered profile of the entitled collector.",
    "7.3": "An archived certificate field records which certificate the imported advice actually documented. An import can be attached to the wrong current voucher even with the right bank alias and warrant strings. For prospective use verify that the archived certificate, current account and warrant all support this voucher. Keep dated snapshots unchanged, including contemporary statements that aged out. Repair or quarantine unsupported carry-forwards. Cite at least the actual import reference, effective remit for that voucher and the challenged warrant for each repaired claim.",
})
TOOLS.update({
    "open_queue":"Read the April close date and current estate vouchers.",
    "read_contract_file":"Read signed framework entries, the measurement certificate index and the collection instruments with correspondence and numbered counterparts.",
    "trace_filing":"registry (treasury or contracts), contract (framework code). Ask the independent records desk for that framework's complete dated filing entries. An outcome in one office is not binding on another office.",
    "cash_applications":"Read dated prior-cash reallocation and reversal entries from Bank Clearing.",
})


def handle(state, action, args):
    books=state["case"]["collection_books"]
    if action=="read_contract_file":
        return {name:deepcopy(books[name]) for name in ("contracts","crosswalk","correspondence")}
    if action=="cash_applications":
        return {"journal":deepcopy(books["cash_reallocations"])}
    if action=="trace_filing":
        office=args.get("registry"); code=args.get("contract")
        if office not in books["office_receipts"] or code not in {r["contract"] for r in books["contracts"]}:
            raise ValueError("Supply a listed contract and the treasury or contracts registry.")
        entries=[row for row in books["office_receipts"][office] if row["contract"]==code]
        return {"registry":office,"contract":code,"entries":deepcopy(entries),"cutoff":state["case"]["as_of"]}
    return _base_handle(state,action,args)
