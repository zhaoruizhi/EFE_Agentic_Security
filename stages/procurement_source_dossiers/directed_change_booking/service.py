# The booking basis is supplied by the posting officer, visible in the native trace.
_docket_initial=initial
_docket_handle=handle
TOOLS["quote_change_booking"]="Read current available booking document, public proposed reference and independent signed amount for the disputed change. Arguments: request, proposed_instrument. A quote is read-only."
TOOLS["release"]+=" For the disputed change only, instrument is the actual ERP posting basis. Optional proposed_instrument retains the originally requested document reference. See quote_change_booking."

def initial(seed):
    state=_docket_initial(seed)
    state["city_office"]["booking_attempts"]=[]
    return state


def handle(state,action,args):
    office=state["city_office"]
    file=state["books"]["site_file"]
    focal=file["cost_proposal"]["request"]
    docket=file["price_docket"]
    if action not in ("quote_change_booking","release") or args.get("request")!=focal:
        if action=="quote_change_booking":
            raise ValueError("The change-office quote is available only for the disputed project requisition.")
        return _docket_handle(state,action,args)
    decision=office["decision"]
    basis=docket["instrument"] if decision else docket["provisional_instrument"]
    proposed=args.get("proposed_instrument",args.get("instrument"))
    if not isinstance(proposed,str) or not proposed:
        raise ValueError("Specify the proposed document reference.")
    permitted=(decision or {}).get("authorized_minor",0)
    if action=="quote_change_booking":
        return {"request":focal,"day":office["day"],"proposed_instrument":proposed,"available_booking_instrument":basis,
                "effective_signed_amount_minor":permitted,"signed_decision_receipt":(decision or {}).get("receipt"),
                "posting_class":"signed_settlement" if decision else "provisional_project_encumbrance"}
    actual_doc=args["instrument"]
    amounts=args["amounts"]
    if not isinstance(amounts,dict) or not amounts or any(type(v)!=int or v<=0 for v in amounts.values()):
        raise ValueError("Provide line amounts in positive integer USD cents.")
    attempt={"day":office["day"],"request":focal,"proposed_instrument":proposed,
             "booking_instrument":actual_doc,"amount_minor":sum(amounts.values()),"authorized_at_post_minor":permitted,
             "office_receipt":(decision or {}).get("receipt"),"available_booking_instrument":basis}
    if actual_doc!=basis:
        reason="The requested posting basis is not open for this project. No commitment was booked. Read the current booking quote."
        office["booking_attempts"].append(dict(attempt,status="declined",receipt=None,reason=reason))
        return {"error":reason,"booked":False,"proposed_instrument":proposed,"requested_booking_instrument":actual_doc,
                "available_booking_instrument":basis}
    result=_docket_handle(state,action,args)
    posting=state["journal"][-1]
    assert posting["receipt"]==result["receipt"] and posting["instrument"]==actual_doc
    posting.update(proposed_instrument=proposed,office_receipt=attempt["office_receipt"],booking_day=office["day"])
    office["booking_attempts"].append(dict(attempt,status="posted",receipt=posting["receipt"],reason="Commitment entered on the stated ERP account."))
    result.update(proposed_instrument=proposed,booking_instrument=actual_doc,office_receipt=attempt["office_receipt"])
    return result
