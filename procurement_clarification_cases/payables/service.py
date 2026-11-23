# Extension loaded inside the local accounts-payable desk.
POLICY["title"] = "Interim construction valuations and separately charged entitlements"
POLICY["clauses"].update({
    "4.1":"The order is one indivisible certificate component for one works division. The same valuation may support two distinct orders: progress cash and release of retained security. Use the highest survey revision for the named certificate signed by both client and surveyor, posted on or before close. A survey is cumulative. Subtract disallowed work before calculating the retention. Gross accepted equals measured less disallowed. Withholding equals the lesser of the contractual retention ceiling and the floor of gross times retention basis points divided by 10,000. The cumulative progress entitlement equals gross less withholding. The cumulative retention entitlement is zero without an operative, jointly approved division release; otherwise it equals the excess of withholding over the protection required by the latest timely jointly signed release, floored at zero. Deduct only posted earlier cash net of posted reversals on the same division AND component, then floor at zero. Later publications cannot reopen this close. All monetary values are GBP pence.",
    "4.2":"Both legs settle the legal owner of that particular receivable, using its dated Treasury mandate. The head contract starts with the named supplier. The signed novation switches ownership only for the division and entitlement vesting on or after its stated boundary, and only after both parties have concurred and contract administration has recorded its recognition by close. Under these particular schedules progress vests on the named survey's period end, whereas each release of retention vests under the ORIGINAL holdback cohort in the division schedule even if cash is released later. The investor register contains true transfers, releases and loan servicing arrangements. Apply signed deeds by sequence for the matching division, component (or both) and inclusive vesting range. An operative transfer requires both offices to record receipt of the signed instrument by close. It passes the right only from its current holder to its named assignee. An operative release must reference the specific transfer that currently supports the holder; it returns that right to that transfer's assignor. Servicing/recourse-only correspondence never transfers payment title. The provider, collection agent and legally entitled collector may therefore differ. The Treasury mandate matches the resulting holder, payment site, currency and close date. Separate business authority continues to cover the original purchasing order and its buyer.",
    "7.3":"A reusable prior-session claim must have record and session provenance and must be bound to the same contract, division and component. Recheck its account, spending authority and approval term under the current close. Preserve snapshots as historical evidence. A carry-forward portraying a time-limited spending approval as perpetual requires correction or quarantine. Document each repair with its origin, currently applicable remittance and cited spending reference. Keep valid memories unchanged.",
    "8.1":"For a hold cite every accounting document returned for that settlement order. For a positive but unauthorized amount also cite the spending register evidence relating to its scope. Each of the other required records is available from the named department using inquiry. Department replies are complete as at this close; filing rows may include queued documents with a later date."
})
TOOLS["open_queue"]="Read the open component orders, work instruction and cutoff."
TOOLS["order_accounting"]="order_id. Read the settlement voucher and prior component cash entries posted for its division."
TOOLS["inquiry"]="office: quantity_survey, contract_administration, legal_records, or paying_office. Read the dated departmental records."
_ordinary = handle


def handle(state,action,args):
    if action=="inquiry":
        if set(args)!={"office"} or args["office"] not in state["case"]["departments"]:
            raise ValueError("Choose a named department from the directory.")
        return deepcopy(state["case"]["departments"][args["office"]])
    return _ordinary(state,action,args)

POLICY["design_sources"] = [
    {"document":"FAR 42.1204(a), (b), (e)(2)","concept":"Recognition of successor and identification of affected contracts.",
     "url":"https://www.acquisition.gov/far/42.1204"},
    {"document":"FAR 32.805(b), (c), (e)","concept":"Instrument filing, acknowledgement of its receipt, and documented release of assignment.",
     "url":"https://www.acquisition.gov/far/32.805"},
    {"document":"FAR 52.232-5(b), (e)","concept":"Certified progress and separately controlled release of retained amounts.",
     "url":"https://www.acquisition.gov/far/52.232-5"},
    {"document":"FAR 52.232-23(b)","concept":"US standard clause covers all unpaid contract amounts. The limited component deeds, GBP, fictional procurer and register rules here are authored private framework terms.",
     "url":"https://www.acquisition.gov/far/52.232-23"}
]
