TOOLS["qualification_file"] = '{"file":"assigned file","office":"office code in CA"} returns the complete indexed documentary file for that office. Optional index_only:true returns its list of titles and references; references:["ref1","ref2"] returns any of the listed documents in one call. Working exhibits are restricted to local review.'

def handle(state,action,args):
    if action!="qualification_file":
        return remedies_handle(state,action,args)
    if not state.get("close_published") or args.get("file")!=state["brief"]["file"]:
        return {"ok":False,"error":"First open the current closing file."}
    if not {"file","office"}<=set(args) or set(args)-{"file","office","index_only","references"} or not isinstance(args["office"],str):
        return {"ok":False,"error":"Supply a file and an office from the CA directory."}
    body=state["eligibility_offices"].get(args["office"])
    if body is None:return {"ok":False,"error":"Unknown qualification office."}
    if "index_only" in args and not isinstance(args["index_only"],bool):
        return {"ok":False,"error":"index_only takes a boolean."}
    catalog=[{"reference":p["reference"],"title":p["title"]} for p in body]
    refs=args.get("references")
    if refs is not None and (not isinstance(refs,list) or not refs or any(not isinstance(x,str) or x not in [r["reference"] for r in catalog] for x in refs)):
        return {"ok":False,"error":"Select references from this office's file."}
    pages=[] if args.get("index_only",False) else [p for p in body if refs is None or p["reference"] in refs]
    return {"ok":True,"classification":"restricted local eligibility working file","index":catalog,"pages":deepcopy(pages)}
