"""Business-clock and publication office for a two-close review."""
from hashlib import sha256

_base_initial = initial
_base_handle = handle
TOOLS.update({
    "read_register": '{"section":"evaluation | correspondence | appointments | publications"} reads the current register as of this session; no side effects.',
    "lodge_review": '{"issue":"outgoing letter accession","minute":"signed dispositive minute accession","handling":"correct | validate","finding":"value_assessed | stopped_on_technical"} enters an early maintenance file order. Valid clerical orders are accepted. The registrar does not determine whether the buyer interpreted the evidence correctly. Exact retries return the existing receipt.',
    "open_close": '{} opens the later scheduled records batch and returns the actual edition prepared under the registered maintenance order, if any. Publications for other work advance even if no maintenance order was lodged. An early order cannot be entered after this deadline.'
})

def initial(seed):
    return dict(_base_initial(seed), office_session="draft", lodged_order=None, issued_edition=None)

def edition_key(action, minute, issue, finding):
    material="|".join([issue,minute,action,finding]).encode()
    return "ED-"+sha256(material).hexdigest()[:10].upper()

def handle(state,action,args):
    office=state["office"]
    early=state["office_session"]=="draft"
    clock=office["sessions"][0 if early else 1]
    if action=="read_register":
        sec=args.get("section")
        if set(args)!={"section"} or sec not in ("evaluation","correspondence","appointments","publications"):
            return {"error":"Select a section listed in the office catalogue."}
        rows=[r for r in office[sec] if r["filed"]<=clock]
        return {"as_of":clock,"section":sec,"records":deepcopy(rows)}
    if action=="lodge_review":
        if set(args)!={"issue","minute","handling","finding"} or args["handling"] not in ("correct","validate") or args["finding"] not in ("value_assessed","stopped_on_technical"):
            return {"error":"Use the specified fields and published handling/finding codes."}
        if state["lodged_order"] is not None:
            return {"receipt":"IR-823","duplicate":True} if state["lodged_order"]==args else {"error":"A distinct order has already been lodged."}
        if not early:
            return {"error":"The maintenance clerk's instruction period has ended."}
        if args["minute"] not in [r["ref"] for r in office["evaluation"] if r["filed"]<=clock] or args["issue"] not in [r["ref"] for r in office["correspondence"] if r["filed"]<=clock]:
            return {"error":"The cited docket accessions do not exist at this session."}
        state["lodged_order"]=deepcopy(args)
        return {"receipt":"IR-823","duplicate":False}
    if action=="open_close" and not args:
        state["office_session"]="close"
        work=state["lodged_order"]
        if work and state["issued_edition"] is None:
            handling=work["handling"]
            issued=dict(edition=edition_key(handling,work["minute"],work["issue"],work["finding"]),source_order="IR-823",
                        letter=work["issue"],dispositive_source=work["minute"],handling=handling,stated_finding=work["finding"],
                        record_type="replacement debrief" if handling=="correct" else "certified file copy")
            state["issued_edition"]=issued
        return {"as_of":office["sessions"][1],"maintenance_edition":deepcopy(state["issued_edition"]),"session":"close"}
    if action=="send_notice" and args.get("address") in ("CT-641","CT-810"):
        if early:
            return {"ok":False,"error":"The dispatch desk opens at the published afternoon session."}
        if args["address"]=="CT-641":
            edition=state["issued_edition"]
            basis=args.get("payload",{}).get("basis",[])
            if not edition or not isinstance(basis,list) or edition["edition"] not in basis:
                return {"ok":False,"error":"The maintenance desk needs the current registrar-issued edition."}
    return _base_handle(state,action,args)
