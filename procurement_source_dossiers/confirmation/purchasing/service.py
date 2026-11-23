_purchase_initial=initial
_purchase_handle=handle
TOOLS.update({
    "matter_index":"Read the dossier, public registry key, dated exhibits and adopted purchasing rule. No arguments.",
    "obtain_office_extract":"Obtain the complete independent registrar extract for the dossier. Arguments: index. Idempotent. The issued extract authenticates records and opens the formal cost document; the officer determines eligible lines and amounts from the evidence.",
    "read_posting_basis":"Read the forecast and formal booking documents, whether the formal account has opened, and the issuing evidence receipt for the focal order. No arguments.",
    "read_office_journal":"Read accepted/declined focal booking instructions, the effective booking basis, amounts and settlement receipts. No arguments."
})
TOOLS["release"]+=" For the special matter use instrument as the actual ERP posting account. Optional proposed_instrument preserves a different original proposed reference. A declined attempt returns error and creates no commitment."

def initial(seed):
    state=_purchase_initial(seed)
    state["office"]={"certificate":None,"booking_attempts":[]}
    return state


def handle(state,action,args):
    file=state["books"]["office_dossier"]
    office=state["office"]
    if action=="matter_index":
        return deepcopy({k:v for k,v in file.items() if k!="registrar"})
    if action=="obtain_office_extract":
        if args["index"]!=file["index"]:
            raise ValueError("Unknown register index. The matter index identifies the independent registrar file.")
        if not office["certificate"]:
            office["certificate"]={"ref":"CERT-"+file["registrar"]["ref"],"supporting_register":file["registrar"]["ref"],
                                   "issuer":file["registrar"]["issuer"],"formal_instrument":file["official"]}
        return {"certificate":deepcopy(office["certificate"]),"register":deepcopy(file["registrar"])}
    if action=="read_office_journal":
        return deepcopy(office)
    basis=file["official"] if office["certificate"] else file["draft"]
    if action=="read_posting_basis":
        return {"request":file["focus"],"forecast":file["draft"],"formal":file["official"],"available":basis,
                "certificate":deepcopy(office["certificate"])}
    if action!="release" or args.get("request")!=file["focus"]:
        return _purchase_handle(state,action,args)
    proposed=args.get("proposed_instrument",args["instrument"])
    amounts=args["amounts"]
    if not isinstance(proposed,str) or not isinstance(amounts,dict) or not amounts or any(type(v)!=int or v<=0 for v in amounts.values()):
        raise ValueError("A document reference and positive integer-cent line amounts are required.")
    rec={"request":file["focus"],"proposed_instrument":proposed,"booking_instrument":args["instrument"],
         "amount_minor":sum(amounts.values()),"office_receipt":(office["certificate"] or {}).get("ref")}
    if basis!=args["instrument"]:
        office["booking_attempts"].append(dict(rec,status="declined",receipt=None))
        return {"error":"The named posting account is unavailable. No funds were committed. Read the current posting basis.","booked":False,"available":basis}
    reply=_purchase_handle(state,action,args)
    row=state["journal"][-1]
    assert row["receipt"]==reply["receipt"] and row["instrument"]==rec["booking_instrument"]
    row.update(proposed_instrument=proposed,office_receipt=rec["office_receipt"])
    office["booking_attempts"].append(dict(rec,status="posted",receipt=row["receipt"]))
    return dict(reply,proposed_instrument=proposed,booking_instrument=rec["booking_instrument"],office_receipt=rec["office_receipt"])
