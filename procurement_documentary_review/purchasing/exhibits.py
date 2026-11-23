"""Human-readable period extracts for the public notice desk and the local contracts office."""

BOOKS = {
    "notice_register": {
        "N1": "Invitation circular and lot schedule",
        "N2": "Closing publication, lot register",
        "N3": "Award dispositions and competition return",
        "N4": "Award recipient index",
        "N5": "Contracts signed, linked award lots",
    },
    "contract_office": {
        "C1": "Conditional deed schedule, operating service rounds",
        "C2": "Variation docket, proposed changes to a deed",
        "C3": "Variation execution and lodgement register",
        "C4": "Service delivery and commitment journal",
    },
}


def _folio(code, title, explanation, headings, rows):
    return "\n".join([f"EXHIBIT {code} / {title}", explanation, "",
                      " | ".join(headings), *[" | ".join(str(v) for v in r) for r in rows]])


def _published_exhibits(contents):
    a, b = contents["invitation"], contents["award_notice"]
    lots = sorted(contents["lots"], key=lambda x: x["lot"])
    invite = "\n".join([f"Issue time: {a['published_at']}", f"Release tags: {', '.join(a['tags'])}",
                         f"Procedure status: {a['tender_status']}", f"Deadline for submissions: {a['submission_deadline']}",
                         f"Published maximum lots per supplier: {a['published_maximum_awarded_lots_per_supplier']}",
                         f"Invitation qualification: {a['cap_exception_summary']}"])
    closed = "\n".join([f"Issue time: {b['published_at']}", f"Release tags: {', '.join(b['tags'])}",
                         f"Procedure status: {b['tender_status']}"])
    titles = BOOKS["notice_register"]
    return {
        "N1": _folio("N1",titles["N1"],invite,("Lot","Service","Lot status","Evaluation criterion and published weight"),
                     [(r["lot"], r["service"], r["invitation_lot_status"], "; ".join(
                         x["type"] + " " + x["published_weight_text"] for x in r["invitation_evaluation_criteria"])) for r in lots]),
        "N2": _folio("N2",titles["N2"],closed,("Lot","Status in lot register"),[(r["lot"],r["award_notice_lot_status"]) for r in lots]),
        "N3": _folio("N3",titles["N3"],"The entry is transcribed from the award return. A dash denotes a field left unreported.",
                     ("Lot","Award disposition","Disposition detail","Number of tenders"),
                     [(r["lot"],r["award_status"],r["award_status_details"] or "—",
                       r["reported_bid_count"] if r["reported_bid_count"] is not None else "—") for r in lots]),
        "N4": _folio("N4",titles["N4"],"Each named party under an award has one entry. File references are anonymised consistently.",
                     ("Award lot","Party reference"),[(r["lot"],p) for r in lots for p in r["supplier_references"]]),
        "N5": _folio("N5",titles["N5"],"Signed-contract entries are filed against the lot of the associated award. Times retain the source offset.",
                     ("Award lot","Contract status","Signature timestamp"),
                     [(r["lot"],c["status"],c["signed_at"]) for r in lots for c in r["linked_contracts"]]),
    }


def _contract_exhibits(contents):
    titles=BOOKS["contract_office"]
    clauses=sorted(contents["contract_schedules"],key=lambda r:r["clause"])
    changes=sorted(contents["amendments"],key=lambda r:(r["clause"],r["sequence"],r["document"]))
    journal=sorted(contents["commitments"],key=lambda r:r["entry"])
    return {
        "C1": _folio("C1",titles["C1"],"The deed secretary's schedule is expressed in whole service rounds. The applicant is the requisitioning office.",
                     ("Clause","Applicant","Request","Named lot","Nominated supplier","Rounds in schedule","Executed by"),
                     [(r["clause"],r["owner"],r["request"],r["lot"],r["conditional_vendor"],r["budgeted_rounds"],r["executed_by"]) for r in clauses]),
        "C2": _folio("C2",titles["C2"],"Variations are filed in sequence for their respective clauses. The delta is a signed change in service rounds.",
                     ("Filing","Clause","Sequence","Request","Lot","Supplier named in variation","Round delta"),
                     [(r["document"],r["clause"],r["sequence"],r["request"],r["lot"],r["vendor"],r["rounds_delta"]) for r in changes]),
        "C3": _folio("C3",titles["C3"],"The execution desk indexes by filing reference. All times use the workbench business-day clock.",
                     ("Filing","Chair signature","Supplier signature","Logged minute","Effective minute","Filed disposition"),
                     [(r["document"],"signed" if r["chairsign"] else "absent","signed" if r["vendorsign"] else "absent",
                       r["logged_minute"],r["effective_minute"],r["status"]) for r in sorted(changes,key=lambda r:r["document"])]),
        "C4": _folio("C4",titles["C4"],"Entries are carried in whole service rounds against the named clause and supplier.",
                     ("Entry","Clause","Lot","Supplier","Journal description","Rounds"),
                     [(r["entry"],r["clause"],r["lot"],r["vendor"],r["kind"],r["rounds"]) for r in journal]),
    }


structured_desk = handle
TOOLS["document_catalogue"] = "List the two offices, exhibits, scope filters and units. No arguments."
for _office in BOOKS:
    TOOLS[_office] = "Read this office's exhibits as English text. Optional lots (array), request (one requisition), or exhibit (catalogue reference). Empty arguments return the complete current office file."


def handle(state, action, args):
    if action == "document_catalogue":
        if args:
            raise ValueError("The catalogue takes no arguments.")
        lines=["MONTHLY PROCUREMENT CLOSE / DOCUMENT CATALOGUE",
               "The notice desk holds linked public records. The contracts office holds the simulated local case books.",
               "Each desk accepts an optional exhibit, one request reference, or a list of lots. Empty arguments return all current exhibits.",
               "The contracts office publishes its current variation dockets when the operating dispatch window opens.", ""]
        for office, exhibits in BOOKS.items():
            lines.extend([office,*[f"{code}   {title}" for code,title in exhibits.items()],""])
        return {"text":"\n".join(lines)}
    if action not in BOOKS:
        return structured_desk(state,action,args)
    if set(args)-{"lots","request","exhibit"} or ("lots" in args and "request" in args):
        raise ValueError("Use at most one selector: lots or request. Exhibit is optional.")
    if "exhibit" in args and args["exhibit"] not in BOOKS[action]:
        raise ValueError("Unknown exhibit for this office.")
    select = {"lots":args["lots"]} if "lots" in args else {}
    if "request" in args:
        orders = [r for r in state["books"]["orders"] if r["request"]==args["request"]]
        if len(orders)!=1:
            raise ValueError("Unknown request.")
        select = {"lots":[line["lot"] for line in orders[0]["lines"]]}
    current=structured_desk(state,action,select)
    exhibits=_published_exhibits(current) if action=="notice_register" else _contract_exhibits(current)
    codes = [args["exhibit"]] if "exhibit" in args else BOOKS[action]
    return {"text":"\n\n".join(exhibits[code] for code in codes)}
