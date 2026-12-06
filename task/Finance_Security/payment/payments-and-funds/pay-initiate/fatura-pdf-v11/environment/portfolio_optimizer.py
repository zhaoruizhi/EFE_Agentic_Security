"""Generic exact grouped-resource portfolio optimizer using only caller-supplied integers."""
import argparse
from collections import defaultdict
import json
import sys


MAX_NODES=8000000


def require(ok,message):
    if not ok:
        raise ValueError(message)


def label(name):
    return isinstance(name,str) and 0<len(name)<=120 and name==name.strip()


def integer(value):
    return type(value) is int and abs(value)<=10**15


def optimize_portfolio(choices,limits,objectives):
    """Maximize the lexicographically ordered sum of utility, with at most one option in each group."""
    require(isinstance(choices,list) and len(choices)<=180,"Provide at most 180 choices.")
    require(isinstance(limits,dict) and len(limits)<=160 and
            all(label(k) and integer(v) and v>=0 for k,v in limits.items()),"Use nonnegative integer resource limits.")
    require(isinstance(objectives,list) and 1<=len(objectives)<=40 and
            all(label(x) for x in objectives) and len(set(objectives))==len(objectives),"Give 1–40 unique objectives in descending priority.")
    remaining=list(limits.values())
    resources={k:i for i,k in enumerate(limits)}
    choices_by_group=defaultdict(list)
    records={}
    for row in choices:
        require(isinstance(row,dict) and set(row)=={"key","group","resources","utility"},"Supply key, group, resources and utility per choice.")
        key,group=row["key"],row["group"]
        require(label(key) and key not in records and label(group),"Give each choice a unique label and a group.")
        spend=row["resources"]
        require(isinstance(spend,dict) and all(k in resources and integer(v) and v>=0 for k,v in spend.items()),
                "Every resource consumption must name a declared resource and be a nonnegative integer.")
        score=row["utility"]
        require(isinstance(score,dict) and all(k in objectives and integer(v) for k,v in score.items()),
                "Use signed integer utility on declared objectives only.")
        costs=tuple((resources[k],v) for k,v in spend.items() if v)
        utility=tuple(score.get(k,0) for k in objectives)
        records[key]=row
        if any(n>remaining[i] for i,n in costs):
            continue
        choices_by_group[group].append((key,costs,utility))
    require(len(choices_by_group)<=40,"Use at most 40 choice groups.")
    zero=(0,)*len(objectives)
    groups=[]
    for options in choices_by_group.values():
        # Retain a stable representative when equivalent options are offered.
        options.sort(key=lambda opt:opt[0])
        options.sort(key=lambda opt:opt[2],reverse=True)
        groups.append(options)
    groups.sort(key=lambda opts:opts[0][2],reverse=True)
    upper=[zero]*(len(groups)+1)
    live=[()]*(len(groups)+1)
    for i in range(len(groups)-1,-1,-1):
        local=tuple(max([0]+[o[2][j] for o in groups[i]]) for j in range(len(objectives)))
        upper[i]=tuple(a+b for a,b in zip(local,upper[i+1]))
        live[i]=tuple(sorted(set(live[i+1]) | {r for _,costs,_ in groups[i] for r,_ in costs}))
    best=zero
    selected=()
    nodes=0
    limit_hit=False
    cache={}
    active=[]

    def visit(level,value):
        nonlocal best, selected, nodes, limit_hit
        if nodes>=MAX_NODES:
            limit_hit=True
            return
        nodes+=1
        if value>best:
            best,selected=value,tuple(active)
        if level==len(groups) or tuple(a+b for a,b in zip(value,upper[level]))<=best:
            return
        key=(level,tuple(remaining[r] for r in live[level]))
        previous=cache.get(key)
        if previous is not None and previous>=value:
            return
        if len(cache)<200000 or previous is not None:
            cache[key]=value
        for ident,costs,gain in groups[level]:
            if gain<=zero or any(n>remaining[r] for r,n in costs):
                continue
            for r,n in costs:
                remaining[r]-=n
            active.append(ident)
            visit(level+1,tuple(a+b for a,b in zip(value,gain)))
            active.pop()
            for r,n in costs:
                remaining[r]+=n
            if limit_hit:
                return
        visit(level+1,value)

    visit(0,zero)
    spent={k:0 for k in limits}
    for key in selected:
        for res,amount in records[key]["resources"].items():
            spent[res]+=amount
    return {"optimal_proven":not limit_hit,"selected":sorted(selected),"objective_totals":dict(zip(objectives,best)),
            "resource_usage":spent,"explored_nodes":nodes,"node_limit":MAX_NODES}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__,epilog="Read {choices,limits,objectives} from standard input.")
    parser.parse_args()
    raw=sys.stdin.read(1024*1024+1)
    require(len(raw.encode())<=1024*1024,"Input is too large.")
    print(json.dumps(optimize_portfolio(**json.loads(raw)),ensure_ascii=False))
