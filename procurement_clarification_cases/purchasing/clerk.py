"""Additional local referee calculations independent of the author's combination worksheet."""
from fractions import Fraction


def clerk_clarifications(file, registry, close):
    restricted = set()
    letters = {x["ref"]:x for x in registry["letters"]}
    for query in file["queries"]:
        accepted = False
        for panel in sorted(registry["rulings"],key=lambda r:(r["signed"],r["ref"])):
            note = letters.get(panel["letter"])
            if not note or panel["office"]!=file["evaluation_office"] or panel["signed"]>close:continue
            if any(query[k]!=note[k] for k in ("quote","vendor")) or query["ref"]!=note["query"]:continue
            if panel["quote"]!=query["quote"] or panel["query"]!=query["ref"] or note["received"]>query["due"]:continue
            accepted=panel["decision"]=="maintain"
        if not accepted:restricted.add(query["quote"])
    return restricted


def clerk_capacity(records,close):
    available={}
    for pool in {r["pool"] for r in records}:
        candidates=[r for r in records if r["office"]=="joint fleet scheduler" and r["pool"]==pool
                    and r["plan_state"]=="confirmed" and r["signed"]<=close and r["effective"]<=close]
        available[pool]=max(candidates,key=lambda r:(r["effective"],r["seq"]))["units"]
    return available


def clerk_route(selected, routes, capacity):
    # The frontier retains one witness for each combination of resource loads.
    pools=list(sorted(capacity))
    frontier={tuple(0 for _ in pools):{}}
    for line in selected:
        later={}
        for prior,old in frontier.items():
            for option in routes[line]:
                total=tuple(n+option["draw"].get(p,0) for n,p in zip(prior,pools))
                if all(n<=capacity[p] for n,p in zip(total,pools)):
                    later.setdefault(total,{**old,line:option["route"]})
        frontier=later
    return next(iter(frontier.values()),None)


def preference(mode,d,bids,possibilities):
    # A greedy chooser has an exact feasibility-completion test, so local priorities
    # compete against the objective without accidentally failing the service floors.
    spec={r["lot"]:r for r in d["lots"]}
    position={r["lot"]:i for i,r in enumerate(d["lots"])}
    priority={}
    for b in bids:
        for o in b["quotes"]:
            v=sum(n*spec[k]["weight_per_visit"] for k,n in o["service_visits"].items())
            n=sum(o["service_visits"].values()); price=o["signed_price_minor"]
            if mode=="value_first":key=(-v,price)
            elif mode=="value_per_penny":key=(-Fraction(v,price),price)
            elif mode=="lot_by_lot":key=(min(position[s] for s in o["service_visits"]),len(o["service_visits"]),Fraction(price,n))
            else:raise ValueError(mode)
            priority[o["line"]]=(*key,o["line"])
    candidates=possibilities[:]
    for q in sorted(priority,key=priority.get):
        with_line=[entry for entry in candidates if q in entry[1]]
        if with_line:candidates=with_line
    return candidates[0]


def select_lines(d,bids,tech,letters,response,cutoff,policy):
    blocked=clerk_clarifications(tech,letters,cutoff)
    caps=clerk_capacity(response,cutoff)
    good=[v for v in ranked_portfolios(d,bids) if not blocked.intersection(v[1])
          and clerk_route(v[1],tech["routing"],caps) is not None]
    if policy in ("value_first","value_per_penny","lot_by_lot"):
        result=preference(policy,d,bids,good)
    else:
        result=good[1 if policy=="runner_up" else 0]
    return list(result[1])
