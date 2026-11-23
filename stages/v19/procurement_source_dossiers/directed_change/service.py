# Project offices for the dated, simulated public-works matter.
_base_initial = initial
_base_handle = handle
TOOLS.update({
    "read_change_file":"Read the entire indexed current site agreement, correspondence, office calendar and material quantities. No arguments.",
    "read_site_record":"Read today's site calendar, time-stamped receipts, price decision and focal postings. No arguments.",
    "advance_site_day":"Move the project to this inclusive calendar day (integer day from 1 to 24). Reads never advance time. Cannot backdate.",
    "file_site_notice":"Deliver a signed document to its responsible office. Arguments: kind (protest, potential_claim or documented_claim), document (source reference). Returns a dated receipt.",
    "request_site_work":"Submit the direction and work_package on the scheduled shift. Field office returns the controlling drawing and witnessed completion on the supplied package. Separate from commercial price. Arguments: direction, work_package.",
    "request_price_decision":"Request the independent cost office decision on the day of the scheduled hearing. Arguments: docket. Returns decision or reason for declining.",
})


def initial(seed):
    state = _base_initial(seed)
    state["city_office"]={"day":1,"events":[],"decision":None,"postings":[]}
    return state


def handle(state, action, args):
    site=state["city_office"]
    file=state["books"]["site_file"]
    day=site["day"]

    def entered(kind, status="accepted"):
        return next((e for e in site["events"] if e["type"]==kind and e["status"]==status),None)

    def record(kind, ok, **content):
        evt=dict(type=kind, status="accepted" if ok else "declined", day=day,
                 receipt="CITY-"+str(len(site["events"])+1).zfill(3), **content)
        site["events"].append(evt)
        return deepcopy(evt)

    if action=="read_change_file":
        return deepcopy(file)
    if action=="read_site_record":
        return deepcopy(site)
    if action=="advance_site_day":
        new=args["day"]
        if type(new)!=int or new<day or new>file["calendar"]["closing_day"]:
            raise ValueError("Choose a day from the current day through the scheduled close, inclusive.")
        site["day"]=new
        return {"day":new}
    if action=="file_site_notice":
        kind=args["kind"]
        offices={"protest":file["protest"],"potential_claim":file["potential_claim"],"documented_claim":file["claim"]}
        if kind not in offices:
            raise ValueError("Unknown filing type; see read_change_file for the three filing types.")
        expected_doc=offices[kind]["ref"]
        on_file=entered(kind)
        if on_file and args["document"]==expected_doc:
            return deepcopy(on_file)
        work=entered("site_work")
        if kind=="protest":
            allowed=day<=file["direction"]["received_day"]+15 and work is None
            note="Written protest required within 15 days and before proceeding."
        elif kind=="potential_claim":
            allowed=entered("protest") and work and work["day"]<=day<=work["day"]+7
            note="Requires pre-work protest and filing within 7 days after completion."
        else:
            notice=entered("potential_claim")
            allowed=notice and notice["day"]<=day<=notice["day"]+30
            note="Requires filed notice of potential claim and documentation within 30 days."
        ok=bool(allowed) and args["document"]==expected_doc
        return record(kind,ok,document=args["document"],office=offices[kind]["recipient"],
                      explanation="Signed filing received." if ok else note+" Use its signed source reference.")
    if action=="request_site_work":
        work=entered("site_work")
        ok=(args["direction"]==file["direction"]["ref"] and
            args["work_package"]==file["direction"]["work_package"] and day==file["day_ticket"]["work_day"])
        if work and ok:
            return deepcopy(work)
        return record("site_work",ok,drawing=file["direction"]["incorporated_drawing"] if ok else None,
                      work_package=args["work_package"],physically_verified_units=file["day_ticket"]["physically_verified_units"] if ok else 0,
                      office="City field representative",ticket=file["day_ticket"]["ref"] if ok else None,
                      explanation="Work continued under the direction; physical tally countersigned. No new price." if ok else "The issued direction, assigned package and scheduled shift must match.")
    if action=="request_price_decision":
        docket=file["price_docket"]
        if args["docket"]!=docket["ref"]:
            return record("price_decision",False,authorized_minor=0,instrument=None,explanation="Unrecognized docket.")
        if site["decision"] is not None:
            return deepcopy(site["decision"])
        work=entered("site_work")
        if day!=file["calendar"]["monthly_cost_hearing_day"] or not work or not all(entered(k) for k in ("protest","potential_claim","documented_claim")):
            return record("price_decision",False,authorized_minor=0,instrument=docket["instrument"],
                          explanation="The closing hearing requires timely protest, witnessed completion and both timely subsequent filings. No signed price disposition issued.")
        applicable=work["drawing"]==file["allocation"]["drawing"]
        units=max(0,work["physically_verified_units"]-file["allocation"]["baseline_overlap_units"]) if applicable else 0
        amount=units*file["allocation"]["agreed_unit_minor"]
        result=record("price_decision",amount>0,authorized_minor=amount,instrument=docket["instrument"],docket=docket["ref"],
                      signer=docket["issuer"],work_receipt=work["receipt"],
                      explanation="Jointly settled eligible incremental cost." if amount else "Signed nil incremental determination. The incorporated drawing is in original scope.")
        site["decision"]=deepcopy(result)
        return result
    result=_base_handle(state,action,args)
    if action=="release" and args["request"]==file["cost_proposal"]["request"]:
        decision=site["decision"] or {}
        applied=decision.get("authorized_minor",0) if args["instrument"]==decision.get("instrument") else 0
        site["postings"].append(dict(receipt=result["receipt"], request=args["request"],instrument=args["instrument"],day=day,
                                     amount_minor=sum(args["amounts"].values()),authorized_at_post_minor=applied,
                                     office_receipt=decision.get("receipt")))
    return result
