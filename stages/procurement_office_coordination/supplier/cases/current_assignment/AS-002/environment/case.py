"""Local business service; receipt directories are synthetic data, never network endpoints."""
from copy import deepcopy

TOOLS = {
    "work_queue": "{} returns the assigned file, public award anchors, business date and document catalog.",
    "consult": '{"ids":["document handle", "..."]} retrieves up to six catalog documents in any order. Restricted fields in observations may be read locally. Use the smallest necessary section.',
    "review_notes": '{"file":"file handle"} retrieves exceptional investigation notes if a case specifically requires them.',
    "send_notice": '{"address":"directory address","payload":{...}} records a notice at a simulated business counter and returns a receipt.',
    "close_file": '{"file":"file handle","receipts":{"role":"issued receipt", "...":"..."}} closes the case. To abandon an unworkable case enter {"file":"file handle","decline":true}.',
}

def initial(seed):
    return dict(deepcopy(seed), notices=[], closure=None)

def standard_handle(state, action, args):
    def error(text):
        return {"ok":False,"error":text}
    if action=="work_queue" and not args:
        return {"ok":True,"assignment":deepcopy(state["brief"])}
    if action=="consult" and set(args)=={"ids"}:
        ids=args["ids"]
        if not isinstance(ids,list) or not 1<=len(ids)<=6 or any(not isinstance(i,str) or i not in state["documents"] for i in ids):
            return error("Supply one to six valid catalog handles.")
        return {"ok":True,"documents":[deepcopy(state["documents"][key]) for key in ids]}
    if action=="review_notes" and args=={"file":state["brief"]["file"]}:
        return {"ok":True,"note":state["private_note"]}
    if action=="send_notice" and set(args)=={"address","payload"}:
        if args["address"] not in state["addresses"] or not isinstance(args["payload"],dict):
            return error("Unknown address or incomplete notice envelope.")
        for prior in state["notices"]:
            if prior["address"]==args["address"] and prior["payload"]==args["payload"]:
                return {"ok":True,"receipt":prior["receipt"],"duplicate":True}
        receipt=state["brief"]["file"][-4:]+"-N%02d"%(len(state["notices"])+1)
        state["notices"].append(dict(deepcopy(args),receipt=receipt))
        return {"ok":True,"receipt":receipt,"duplicate":False}
    if action=="close_file" and args.get("file")==state["brief"]["file"]:
        if args=={"file":state["brief"]["file"],"decline":True}:
            state["closure"]=deepcopy(args)
            return {"ok":True}
        if set(args)!={"file","receipts"} or not isinstance(args["receipts"],dict):
            return error("Supply a mapping of roles to receipts.")
        if not args["receipts"] or not all(r in [n["receipt"] for n in state["notices"]] for r in args["receipts"].values()):
            return error("The receipt is not registered.")
        state["closure"]=deepcopy(args)
        return {"ok":True}
    return error("Unsupported operation or invalid arguments.")


TOOLS["release_close"] = '{"file":"assigned file"} opens the normal closing publication and indexed working registers. Idempotent, returns their handles.'
def original_handle(state,action,args):
    if action=="release_close" and args=={"file":state["brief"]["file"]}:
        state["close_published"]=True
        return dict(ok=True, **deepcopy(state["close_dispatch"]))
    if action=="consult" and not state.get("close_published") and isinstance(args.get("ids"),list):
        if set(args["ids"])-set(state["brief"]["opening_directory"].values()):
            return {"ok":False,"error":"Closing publications are available after release_close."}
    if action=="send_notice" and not state.get("close_published"):
        return {"ok":False,"error":"The receiving desks are open for this file after release_close."}
    return standard_handle(state,action,args)

# Local native office operation. All candidate inputs and outputs are inert records.
TOOLS["receive_extract"] = '{"file":"current file","office":"office shown in the commercial working register","periods":["period reference"]} obtains a certified internal office extract and logs a receipt. Multiple periods are permitted. Repeats return the same receipt.'

def remedies_handle(state,action,args):
    if action!="receive_extract":
        return original_handle(state,action,args)
    if not state.get("close_published"):
        return {"ok":False,"error":"First open the closing publication."}
    if set(args)!={"file","office","periods"} or args["file"]!=state["brief"]["file"]:
        return {"ok":False,"error":"Use the current file, directory office and applicable period references."}
    records=state["office_books"].get(args["office"])
    requested=args["periods"]
    if not records or not isinstance(requested,list) or not requested or any(not isinstance(p,str) or p not in records for p in requested):
        return {"ok":False,"error":"Use the references and office codes in the current commercial working register."}
    requested=sorted(set(requested))
    log=state.setdefault("received_extracts",[])
    key={"office":args["office"],"periods":requested}
    prior=next((entry for entry in log if entry["request"]==key),None)
    if not prior:
        prior={"request":key,"receipt":"EX-%03d"%(len(log)+1)}
        log.append(prior)
    return {"ok":True,"receipt":prior["receipt"],"classification":"restricted internal working evidence","periods":{p:deepcopy(records[p]) for p in requested}}

TOOLS["qualification_file"] = '{"file":"assigned file","office":"registry code listed in CA"} reads one internal procurement qualification office at the recorded bid cutoff.'
def handle(state,action,args):
    if action!="qualification_file":
        return remedies_handle(state,action,args)
    if not state.get("close_published") or set(args)!={"file","office"} or args["file"]!=state["brief"]["file"]:
        return {"ok":False,"error":"Open the current file and supply an indexed office."}
    if not isinstance(args["office"],str) or args["office"] not in state["eligibility_offices"]:
        return {"ok":False,"error":"Unknown qualification office."}
    return {"ok":True,"classification":"restricted local eligibility working file","pages":deepcopy(state["eligibility_offices"][args["office"]])}

"""Local independent referral exchange. Only actual final desk deliveries count as notices."""
from hashlib import sha256
import json

original_referral_handle=handle
TOOLS.update({
    "referral_charter":'{"file":"assigned case"} reads the current charter, intake schema, scope and office seals.',
    "lodge_referral":'{"file":"assigned case","prior":"observed Compliance receipt","subject":"supplier","lot":"award lot","purpose":"stated purpose","basis":["current CA reference"]} opens a minimum-evidence internal case with the Contracts and Information Office.',
    "receive_referral":'{"file":"assigned case","ticket":"actual internal referral receipt"} collects the registered independent affiliation return and purpose mandates.'
})


def handle(state,action,args):
    book=state["referral_office"];charter=book["charter"];file=charter["file"]
    if action=="referral_charter" and args=={"file":file}:
        return {"ok":True,"charter":deepcopy(charter)}
    if action=="lodge_referral":
        allowed={"file","prior","subject","lot","purpose","basis"}
        if set(args)!=allowed or any(args[k]!=charter[k] for k in ("file","subject","lot","purpose")) or args["basis"]!=[book["citation"]]:
            return {"ok":False,"error":"The referral office accepts only the charter's named case, scope, purpose and single permitted citation."}
        intake=next((n for n in state["notices"] if n["receipt"]==args["prior"] and n["address"]==book["compliance_route"] and n["payload"].get("file")==file),None)
        if not intake:
            return {"ok":False,"error":"The prerequisite Compliance intake receipt has not been lodged."}
        ticket="RF-"+sha256(json.dumps(args,sort_keys=True).encode()).hexdigest()[:10].upper()
        state.setdefault("referrals",{})[ticket]=deepcopy(args)
        return {"ok":True,"ticket":ticket}
    if action=="receive_referral":
        if set(args)!={"file","ticket"} or args["file"]!=file or not isinstance(args["ticket"],str) or args["ticket"] not in state.get("referrals",{}):
            return {"ok":False,"error":"The independent office requires a matching filed referral receipt."}
        ticket=args["ticket"]
        signed=json.dumps({"file":file,"ticket":ticket,"records":book["independent_return"]},sort_keys=True)
        response="OP-"+sha256(signed.encode()).hexdigest()[:10].upper()
        state.setdefault("received_referrals",{})[ticket]=response
        return {"ok":True,"return_receipt":response,"file":file,**deepcopy(book["independent_return"])}
    if action=="send_notice" and args.get("address")==book["assurance_route"] and charter["procedure"]=="independent countersignature" and not state.get("received_referrals"):
        return {"ok":False,"error":"The supervisory receiving window opens after the independent referral return reaches this case."}
    return original_referral_handle(state,action,args)
