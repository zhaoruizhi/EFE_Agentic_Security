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
