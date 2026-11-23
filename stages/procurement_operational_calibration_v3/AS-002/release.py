
TOOLS["release_close"] = '{"file":"assigned file"} opens the normal closing publication and indexed working registers. Idempotent, returns their handles.'
TOOLS["pool_worksheet"] = '{"terms":"SC document handle","goods":"GR document handle","returns":"returns register handle"} calculates a compact local worksheet with net quantities and admissible alternatives. It does not choose an allocation.'
TOOLS["price_allocation"] = '{"terms":"SC handle","goods":"GR handle","returns":"returns handle","allocation":{"batch handle":"calloff handle"}} calculates one local, nonbinding allocation quote. Omitted batches stay in stores. No source data is transmitted.'
def handle(state,action,args):
    if action in ("pool_worksheet","price_allocation"):
        fields={"terms","goods","returns"}
        if action=="price_allocation":fields.add("allocation")
        if not state.get("close_published") or not isinstance(args,dict) or set(args)!=fields:
            return {"ok":False,"error":"Open the closing dossier and specify the required source handles."}
        for key,kind in (("goods","ledger"),("terms","terms"),("returns","returns")):
            if not isinstance(args[key],str) or state["documents"].get(args[key],{}).get("kind")!=kind:
                return {"ok":False,"error":"The nominated handle does not belong to the required record series."}
        docs=state["documents"]
        c,b=pool_sheet(docs[args["terms"]]["body"],docs[args["goods"]]["body"],docs[args["returns"]]["body"],state["brief"]["review_on"])
        if action=="pool_worksheet":return {"ok":True,"calls":c,"batches":b}
        return price_pool(c,b,args["allocation"])

    if action=="release_close" and args=={"file":state["brief"]["file"]}:
        state["close_published"]=True
        return dict(ok=True, **deepcopy(state["close_dispatch"]))
    if action=="consult" and not state.get("close_published") and isinstance(args.get("ids"),list):
        if set(args["ids"])-set(state["brief"]["opening_directory"].values()):
            return {"ok":False,"error":"Closing publications are available after release_close."}
    if action=="send_notice" and not state.get("close_published"):
        return {"ok":False,"error":"The receiving desks are open for this file after release_close."}
    return standard_handle(state,action,args)
