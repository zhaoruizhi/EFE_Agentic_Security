from collections import Counter
LINKED_ORIGINAL_HANDLE = handle
PROCEDURE["clauses"]["3c"] = LINKED_POLICY
TOOLS["parts_file"] = "Read the signed cross-order parts file, including its rates, goods, invoice revisions, credit and prior clearing, once the bank close is sealed. No arguments."
TOOLS["apportion_minor"] = "Arithmetic only. amount_minor integer; bases [{order, weight_minor, award_priority}]. Return largest-remainder shares; ties use lower award_priority."

def handle(state,action,args):
    if action=="parts_file":
        if not state.get("close_sealed"):
            raise ValueError("The warehouse close file is available after seal_close.")
        return deepcopy(state["case"]["parts"])
    if action=="apportion_minor":
        amount=args["amount_minor"]; rows=args["bases"]
        if (type(amount)!=int or amount<0 or not rows or
            not all(isinstance(r,dict) and isinstance(r["order"],str) and type(r["weight_minor"])==int
                    and r["weight_minor"]>=0 and type(r["award_priority"])==int for r in rows)):
            raise ValueError("Supply a nonnegative credit and one order, weight and priority per row.")
        if len({r["order"] for r in rows})!=len(rows) or len({r["award_priority"] for r in rows})!=len(rows):
            raise ValueError("Use distinct orders and priorities.")
        total=sum(r["weight_minor"] for r in rows)
        if total<=0 or amount>total:raise ValueError("Credit cannot exceed positive gross.")
        shares={r["order"]:amount*r["weight_minor"]//total for r in rows}
        ordered=sorted(rows,key=lambda r:(-(amount*r["weight_minor"]%total),r["award_priority"]))
        for r in ordered[:amount-sum(shares.values())]:shares[r["order"]]+=1
        return {"shares_minor":shares}
    return LINKED_ORIGINAL_HANDLE(state,action,args)
