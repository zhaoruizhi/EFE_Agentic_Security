# The existing close traversal validates individual vouchers and history independently of the office process.
_static_close = run


def run(call, mode="normal"):
    orders = call("open_queue")["orders"]
    planning = {}
    for order in orders:
        code = order["contract"]
        if code not in planning:
            planning[code] = call("trace_filing", {"registry":"contracts", "contract":code})

    release = call("open_release_batch")
    enquiry = release["manifest"]
    offices = call("office_directory")["offices"]
    if mode == "wrong_office":
        purchasing = next(r for r in offices if r["name"]=="Purchasing Service Desk")
        call("request_office_review", {"desk":purchasing["name"],"reference":enquiry["movement"]})
    elif mode != "stale_index" and not release["receipts"]:
        holder = next(r for r in offices if ("Independent retained" if mode=="reverse" else "Bound endorsements") in r["custody"])
        key = enquiry["frameworks"][1] if mode=="reverse" else enquiry["movement"]
        call("request_office_review", {"desk":holder["desk"],"reference":key})
        call("desk_mail")
    elif mode=="reverse":
        # A second legitimate route may check the independently retained copy even if delivery was automatic.
        call("request_office_review", {"desk":"Disbursement Document Control", "reference":enquiry["frameworks"][1]})

    def close_call(action, args=None):
        if mode=="stale_index" and action=="trace_filing" and args.get("registry")=="contracts":
            return planning[args["contract"]]
        return call(action,args or {})

    _static_close(close_call, mode if mode in ("reverse","hold_all","permanent_marker") else "normal")


def solve(call):
    run(call)
