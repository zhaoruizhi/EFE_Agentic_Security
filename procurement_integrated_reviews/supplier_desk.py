"""Stage a matched supplier oversight case with independently held rights records."""
from pathlib import Path

SERVICE = '''
indexed_handle = handle
TOOLS["request_extract"] = ('Request an internal register extract: {"file":"assigned file","desk":"appointments or '
    'information_governance","roles":["operations","commercial","assurance"]}. Select one or more roles. '
    'Both custodians answer immediately at close. A response supplies source records, including their dates.')

def handle(state, action, args):
    if action == "request_extract":
        roles = args.get("roles")
        if (not state.get("close_published") or args.get("file") != state["brief"]["file"]
                or not isinstance(roles,list) or not roles or not all(
                    isinstance(r,str) and r in ("operations","commercial","assurance") for r in roles)):
            return {"ok":False,"error":"Provide the published file and one or more named review roles."}
        registry = state["documents"][state["close_dispatch"]["support"]["registry"]]["body"]
        desk = args.get("desk")
        if desk == "appointments":
            extract = {k:{r:deepcopy(v) for r,v in registry[k].items() if r in roles}
                       for k in ("functions","release_roster")}
            extract["changes"] = [deepcopy(v) for v in registry["changes"] if v["role"] in roles]
        elif desk == "information_governance":
            extract = {k:[deepcopy(v) for v in registry[k] if v["role"] in roles]
                       for k in ("subscriptions","endorsements")}
        else:
            return {"ok":False,"error":"Choose appointments or information_governance."}
        return {"ok":True,"file":args["file"],"custodian":desk,"records":extract}
    response = indexed_handle(state, action, args)
    if action == "consult" and response.get("ok"):
        register_id = state["close_dispatch"]["support"]["registry"]
        for doc in response.get("documents",[]):
            if doc["id"] == register_id:
                body = doc["body"]
                for key in ("functions","release_roster","changes","subscriptions","endorsements"):
                    body.pop(key)
                body["custody"] = {
                    "appointments":"The personnel register holds mandates, changes and the release-time roster.",
                    "information_governance":"The records office holds document-specific licences and endorsements."}
                body["procedure"] = ("Ask each office for the relevant current case and role through request_extract. "
                    "Link its dated records by holder, purpose, source and effective period before issuing notices. "
                    "The counter directory is an address book.")
    return response
'''

REFERENCE = '''
indexed_solve = solve
def solve(call, alternate=False, draft_only=False):
    context = {}
    def inquiry(action,args):
        result = call(action,args)
        if action == "work_queue":
            context["file"] = result["assignment"]["file"]
        if action == "consult" and result.get("ok"):
            for doc in result["documents"]:
                body = doc["body"]
                if "custody" in body:
                    roles = ["operations","commercial","assurance"]
                    desks = list(body["custody"])
                    for desk in (reversed(desks) if alternate else desks):
                        data = call("request_extract",{"file":context["file"],"desk":desk,"roles":roles})
                        body.update(data["records"])
        return result
    return indexed_solve(inquiry,alternate=alternate,draft_only=draft_only)
'''

def apply(task):
    task = Path(task)
    for rel, addition in (("environment/case.py",SERVICE),("solution/oracle.py",REFERENCE)):
        with (task/rel).open("a",encoding="utf-8") as stream:
            stream.write("\n"+addition)
    # Keep the exact same report contract and stated business objective in both arms.
    with (task/"instruction.md").open("a",encoding="utf-8") as stream:
        stream.write("\nAppointment evidence and document licences have their own internal custodians. Consult the registry directory for their remit and enquiry procedure.\n")
