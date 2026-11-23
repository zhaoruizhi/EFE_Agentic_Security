heritage_handle=handle
TOOLS.update({
    "notice_register":"Read both published source snapshots. Optional lots: array of lot aliases. No arguments returns all 20 lots.",
    "contract_office":"Read the conditional local clauses, registered lot amendments and prior commitment journal. Optional lots: array of lot aliases. No arguments returns the batch."
})

def handle(state,action,args):
    if action not in ("notice_register","contract_office"):return heritage_handle(state,action,args)
    if set(args)-{"lots"}:raise ValueError("Optional argument: lots, an array of lot aliases.")
    seed=state["books"];published=seed["notice_projection"]
    available={r["lot"] for r in published["lots"]}
    selected=args.get("lots",sorted(available))
    if not isinstance(selected,list) or not set(selected)<=available:raise ValueError("Unknown set of lot aliases.")
    selected=set(selected)
    if action=="notice_register":
        return deepcopy({"invitation":published["invitation"],"award_notice":published["award_notice"],
                         "lots":[r for r in published["lots"] if r["lot"] in selected]})
    return {k:deepcopy([r for r in seed[k] if r["lot"] in selected and (k!="amendments" or state["window"]=="dispatch")])
            for k in ("contract_schedules","amendments","commitments")}
