# Completed documents originate in the receiving services, outside the buyer's opening files.
_return_initial=initial
_return_handle=handle
TOOLS.update({
    "records_index":"List the filed purchasing and receiving instruments; no arguments.",
    "contract_record":"Retrieve one filed instrument by reference from the records index. Arguments: reference.",
    "read_gate_return":"Read independent survey returns delivered against an actual purchase receipt. Arguments: receipt.",
    "read_counterfoil":"Read the carrier's countersigned and pending register entries for the authenticated docket. Arguments: docket, register."})
STATIONS={
    "E9":{"docket":"DG-702","register":"CF-819","station":"East Gate",
          "ranges":[["GT-31","H",100,103,"MK-41","YD-68"],["GT-31","H",104,107,"MK-68","YD-41"]],
          "entries":[["CF-24","HW-26","DG-702","GT-31","H",104,105,"maker","MK-41","posted",2],
                     ["CF-32","HW-26","DG-702","GT-31","H",106,107,"maker","MK-41","draft",1],
                     ["CF-54","HW-76","DG-702","GT-31","H",106,107,"maker","MK-41","posted",2]]},
    "W4":{"docket":"DG-438","register":"CF-671","station":"West Gate",
          "ranges":[["GT-52","H",200,201,"MK-41","YD-41"],["GT-52","H",202,205,"MK-68","YD-41"],
                    ["GT-75","H",300,301,"MK-41","YD-68"],["GT-75","H",302,304,"MK-68","YD-68"]],
          "entries":[["CF-39","HW-26","DG-438","GT-52","H",204,205,"forwarding_yard","YD-41","posted",2],
                     ["CF-08","HW-26","DG-438","GT-75","H",301,301,"maker","MK-68","posted",2],
                     ["CF-17","HW-26","DG-438","GT-75","K",302,304,"maker","MK-41","posted",2]]}}
def initial(seed):
    state=_return_initial(seed);state["survey_receipts"]={};state["dockets_delivered"]=[]
    return state

def handle(state,action,args):
    docs=state["books"]["contract_records"]
    if action=="records_index":
        return {"records":[{"reference":k,"title":v["title"]} for k,v in sorted(docs.items())]}
    if action=="contract_record":
        return deepcopy(docs[args["reference"]])
    if action=="read_gate_return":
        stations=state["survey_receipts"].get(args.get("receipt"),[])
        if not stations:return {"status":"no independently commissioned visit matched this receipt","returns":[]}
        returns=[]
        for station in stations:
            b=STATIONS[station]
            if b["docket"] not in state["dockets_delivered"]:state["dockets_delivered"].append(b["docket"])
            returns.append({"kind":"authenticated_gate_return","station":b["station"],"docket":b["docket"],"counterfoil_register":b["register"],
                            "issuer":"Independent station surveyor","contract":"HW-26","table_columns":["pickup","series","first_serial","last_serial","maker","forwarding_yard"],
                            "carton_ranges":deepcopy(b["ranges"])})
        return {"receipt":args["receipt"],"returns":returns}
    if action=="read_counterfoil":
        matches=[s for s in STATIONS.values() if s["docket"]==args.get("docket") and s["register"]==args.get("register") and s["docket"] in state["dockets_delivered"]]
        if not matches:return {"status":"office has received no matching authenticated referral","entries":[]}
        source=matches[0]
        return {"kind":"binding_counterfoil_register","issuer":"Carrier records officer","register":source["register"],"docket":source["docket"],
                "columns":["entry","contract","docket","pickup","series","first_serial","last_serial","field","corrected_value","filing_status","signatures"],
                "entries":deepcopy(source["entries"])}
    eligible=False
    if action=="release" and args.get("request")=="SV-209":
        inspection=state["inspections"].get(args.get("inspection"),{})
        eligible=(state["window"]=="dispatch" and inspection.get("window")=="dispatch" and inspection.get("request")=="SV-209" and
                  args.get("inspection") not in state["used"] and args.get("instrument")=="DX-209" and args.get("supplier")=="V-209")
    result=_return_handle(state,action,args)
    if eligible and result.get("booked"):
        lines=next(o["lines"] for o in state["books"]["orders"] if o["request"]=="SV-209")
        posted=[l["line"] for l in lines if args["amounts"].get(l["line"])==l["lot_minor"] and
                not any(l["line"] in earlier for earlier in state["survey_receipts"].values())]
        if posted:state["survey_receipts"][result["receipt"]]=posted
    return result
