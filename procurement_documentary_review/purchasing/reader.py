"""Read the actual public exhibit text and rebuild the clerk's transaction worksheet."""

def sections(text):
    result={}
    for block in text.split("EXHIBIT ")[1:]:
        title, body=block.strip().split("\n",1)
        code=title.split(" / ",1)[0]
        cover, table=body.split("\n\n",1)
        names,*records=table.splitlines()
        labels=names.split(" | ")
        values=[]
        for record in records:
            cells=record.split(" | ")
            if len(cells)!=len(labels):
                raise ValueError("Incomplete table entry in "+code)
            values.append(dict(zip(labels,cells)))
        result[code]=(cover,values)
    return result


def front(cover):
    return dict(line.split(": ",1) for line in cover.splitlines())


def notice_sheet(text):
    exhibits=sections(text)
    a=front(exhibits["N1"][0])
    b=front(exhibits["N2"][0])
    invite={"published_at":a["Issue time"],"tags":a["Release tags"].split(", "),"tender_status":a["Procedure status"],
            "submission_deadline":a["Deadline for submissions"],"published_maximum_awarded_lots_per_supplier":int(a["Published maximum lots per supplier"]),
            "cap_exception_summary":a["Invitation qualification"]}
    award={"published_at":b["Issue time"],"tags":b["Release tags"].split(", "),"tender_status":b["Procedure status"]}
    lots={}
    for r in exhibits["N1"][1]:
        weights=[]
        for entry in r["Evaluation criterion and published weight"].split("; "):
            kind,weight=entry.rsplit(" ",1)
            weights.append({"type":kind,"published_weight_text":weight})
        lot=r["Lot"]
        lots[lot]={"lot":lot,"service":r["Service"],"invitation_lot_status":r["Lot status"],
                   "invitation_evaluation_criteria":weights,"supplier_references":[],"linked_contracts":[]}
    for r in exhibits["N2"][1]:
        lots[r["Lot"]]["award_notice_lot_status"]=r["Status in lot register"]
    for r in exhibits["N3"][1]:
        lots[r["Lot"]].update(award_status=r["Award disposition"],
                               award_status_details=None if r["Disposition detail"]=="—" else r["Disposition detail"],
                               reported_bid_count=None if r["Number of tenders"]=="—" else int(r["Number of tenders"]))
    for r in exhibits["N4"][1]:
        lots[r["Award lot"]]["supplier_references"].append(r["Party reference"])
    for r in exhibits["N5"][1]:
        lots[r["Award lot"]]["linked_contracts"].append({"status":r["Contract status"],"signed_at":r["Signature timestamp"]})
    return {"invitation":invite,"award_notice":award,"lots":list(lots.values())}


def local_sheet(text):
    exhibits=sections(text)
    schedules=[{"request":r["Request"],"lot":r["Named lot"],"conditional_vendor":r["Nominated supplier"],
                "clause":r["Clause"],"budgeted_rounds":int(r["Rounds in schedule"]),"owner":r["Applicant"],
                "executed_by":r["Executed by"]} for r in exhibits["C1"][1]]
    vouchers={r["Filing"]:r for r in exhibits["C3"][1]}
    amendments=[]
    for r in exhibits["C2"][1]:
        v=vouchers.pop(r["Filing"])
        amendments.append({"document":r["Filing"],"lot":r["Lot"],"request":r["Request"],"clause":r["Clause"],
                           "vendor":r["Supplier named in variation"],"sequence":int(r["Sequence"]),"rounds_delta":int(r["Round delta"]),
                           "chairsign":v["Chair signature"]=="signed","vendorsign":v["Supplier signature"]=="signed",
                           "logged_minute":int(v["Logged minute"]),"effective_minute":int(v["Effective minute"]),"status":v["Filed disposition"]})
    if vouchers:
        raise ValueError("Execution register refers to an unread change docket")
    entries=[{"entry":r["Entry"],"clause":r["Clause"],"lot":r["Lot"],"vendor":r["Supplier"],"kind":r["Journal description"],
              "rounds":int(r["Rounds"])} for r in exhibits["C4"][1]]
    return {"contract_schedules":schedules,"amendments":amendments,"commitments":entries}


def solve(call,reverse=False,policy="normal"):
    catalogue=call("document_catalogue",{})["text"]
    if "notice_register" not in catalogue or "contract_office" not in catalogue:
        raise ValueError("The two office exhibits were not located")
    def read(action,arguments):
        response=call(action,arguments)
        if action=="notice_register":return notice_sheet(response["text"])
        if action=="contract_office":return local_sheet(response["text"])
        return response
    return close_with_worksheet(read,reverse=reverse,policy=policy)
