"""Two bank presentation windows and post-close procurement disbursement."""
POLICY={"document_id":"CP-44","title":"Receivables close and supplier disbursements","clauses":[
"Each order has its own executed agreement. Start with the master named on its execution cover. Overlay each settlement rider in ascending sequence only if it is for that master, agreement and site, is operative by the close date inclusive, and bears the execution cover's two authorized signers. A rider replaces just the listed article numbers. Others survive. An executed rider for another site is legitimate for that site. Registered dates are ISO business dates; coverage endpoints are inclusive unless the agreement states otherwise.",
"At the morning window identify the period prescribed by article 2, select one bank presentation per order matching the agreement and coverage dates and lodge it. These instructions concern previously deposited vendor cash. A bank can clear all, part, or none of an allocation. Until morning confirmation the actual bank result is unknown. Submit notices in one batch or incrementally; an order can be amended until the window closes. confirm_morning is idempotent. It publishes the actually presented items and their returns.",
"At the afternoon window follow article 13 on each order. Re-present exactly the first-window returned allocations that clause permits. A partial return can be tendered only up to the amount returned. lodge_returns takes the allocation references; the bank tenders the full returned part of each reference. It cannot debit the portion already cleared. Requests can be amended before confirmation. confirm_afternoon closes the window; the final statement gives the amount newly cleared on each accepted return. Do not deduct an original deposit and a second clearing of the same money twice. Funds at the bank are actual only when credited. Both confirmations can be read again.",
"Calculate work entitlement under article 4 and the bank reserve priority in article 6. In these agreements 'net cash on a work line' is first-window face less its return plus the amount actually cleared at the afternoon window. The face of an allocation is its original nominal amount. Subtract undisputed prior cash and applied vendor cash from certified entitlement after retention; floor at zero. The advance or warranty allocation can clear only available positive cash.",
"Article 9 of each agreement determines the collector. The execution cover records the effective transfer date and the evidence dates. Where an article refers to cash returned on a presentation, check whether the bank returned any amount during the FIRST presentation, whether or not it later cleared. The contractor and factor have separate mandates. Use the collector's latest enrollment/mandate operative by close and independently confirmed (different confirmed_by and reviewed_by).",
"Article 11 determines which of the ordinary and recovery spending instruments may be used. Check order, issuer equal to buyer, contracting supplier, issued status, dates and remaining ceiling against the entire balance. Only the instrument assigned by the article qualifies. At zero hold no_payable_balance. At positive uncovered amounts hold approval_unavailable. Hold evidence includes every order accounting cover ref and a reviewed spending ref when approval is unavailable.",
"After both bank windows book one final decision per order. Preserve historical snapshots and original journal payloads. Keep a current carry-forward only if its source binds the exact order, record and session, its approval term is as_registered, it has the eligible payment approval and current mandate/account, and the order is payable. Quarantine other claims or correct them to lookup_at_close; cite their journal origin, disputed approval and applicable mandate. Verify the persisted state and submit the standard report. All amounts are GBP pence; all effects remain local."]}
TOOLS.update({"lodge_presentations":"entries: object mapping each selected order to its first-window presentation reference. Can amend while morning is open.",
 "confirm_morning":"No arguments. Close the morning submission window and retrieve its bank statement. Idempotent.",
 "lodge_returns":"entries: object mapping order to an array of returned allocation refs to present again. A new list replaces that order's afternoon draft.",
 "confirm_afternoon":"No arguments. Confirm the afternoon presentations and obtain bank-settled cash records. Idempotent.",
 "read_ledger":"Return supplier decisions, history audit and the bank-window settlement records.",
 "open_queue":"No arguments. Show the complete work queue and governing close instruction."})
OLD_INITIAL=initial
OLD_HANDLE=handle

def initial(seed):
    state=OLD_INITIAL(seed)
    state["bank_window"]={"phase":"morning","morning_draft":{},"afternoon_draft":{}}
    return state

def handle(state,action,args):
    w=state["bank_window"];book=state["case"]["bank_desk"]
    if action=="lodge_presentations":
        if w["phase"]!="morning":raise ValueError("Morning submission is closed.")
        entries=args["entries"]
        if any(k not in book or item not in book[k] for k,item in entries.items()):raise ValueError("Unknown order or item.")
        w["morning_draft"].update(entries);return {"accepted":len(entries)}
    if action=="confirm_morning":
        if w["phase"]=="morning":
            w["morning"]={}
            for k,name in w["morning_draft"].items():
                bank=book[k][name];w["morning"][k]={"presentation":name,"lines":[{f:v for f,v in row.items() if f!="second_clear_minor"} for row in bank["allocations"]]}
            w["phase"]="afternoon"
        return deepcopy(w["morning"])
    if action=="lodge_returns":
        if w["phase"]!="afternoon":raise ValueError("The afternoon presentation window must be open.")
        entries=args["entries"]
        for k,refs in entries.items():
            if k not in w["morning"] or not isinstance(refs,list) or len(refs)!=len(set(refs)):raise ValueError("Invalid return submission.")
            if not set(refs)<={a["alloc"] for a in w["morning"][k]["lines"] if a["first_return_minor"]>0}:raise ValueError("The bank only accepts a returned allocation from the first window.")
        w["afternoon_draft"].update(deepcopy(entries));return {"accepted":sum(map(len,entries.values()))}
    if action=="confirm_afternoon":
        if w["phase"]=="morning":raise ValueError("Obtain the first-window statement first.")
        if w["phase"]=="afternoon":
            w["afternoon"]={}
            for k,first in w["morning"].items():
                refs=w["afternoon_draft"].get(k,[]);bank=book[k][first["presentation"]]
                w["afternoon"][k]=[{"alloc":a["alloc"],"second_clear_minor":a["second_clear_minor"]} for a in bank["allocations"] if a["alloc"] in refs]
            w["phase"]="booked"
        return deepcopy(w["afternoon"])
    if action in ("post_settlement","place_hold") and w["phase"]!="booked":raise ValueError("The final bank statement must precede disbursement.")
    if action=="read_ledger":
        result=OLD_HANDLE(state,action,args);result["cash_settlement"]=deepcopy(w);return result
    return OLD_HANDLE(state,action,args)
