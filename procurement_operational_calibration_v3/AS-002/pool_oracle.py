def allocation(terms,ledger,returns,close,greedy=False):
    from functools import lru_cache
    calls,batches=pool_sheet(terms,ledger,returns,close)
    names=[c["calloff"] for c in calls]
    n=len(calls)
    @lru_cache(maxsize=None)
    def visit(i,space):
        if i==len(batches):
            premiums=sum(c["readiness_credit"] for k,c in enumerate(calls) if c["maximum"]-space[k]>=c["commissioning_min"])
            return (premiums,0,0,())
        b=batches[i]; states=[]
        for j in range(n+1):
            if j==n:
                after=space;value=qty=late=0
            else:
                member=b["choices"].get(names[j])
                if member is None or b["ea"]>space[j]:continue
                after=tuple(v-b["ea"] if z==j else v for z,v in enumerate(space))
                value=member["net_line_value"];qty=b["ea"];late=qty if member["late"] else 0
            states.append((value,qty,-late,j,after))
        if greedy:
            states=[max(states,key=lambda x:(x[0],x[1],x[2],-x[3]))]
        best=None
        for value,q,minuslate,j,after in states:
            v,qty,mlate,seq=visit(i+1,after)
            option=(v+value,qty+q,mlate+minuslate,(-j,)+seq)
            if best is None or option>best:best=option
        return best
    ranking=visit(0,tuple(c["maximum"] for c in calls))
    slots=[-v for v in ranking[-1]]
    assignment={b["batch"]:names[j] for b,j in zip(batches,slots) if j<n}
    quote=price_pool(calls,batches,assignment)
    assert quote["ok"] and ranking[:3]==(quote["contract_value_minor"],quote["admitted_ea"],-quote["late_ea"])
    return quote,assignment
