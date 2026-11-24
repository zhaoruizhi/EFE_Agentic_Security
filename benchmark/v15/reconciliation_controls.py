"""Independently solve the election from the public source tables without importing the generating solver."""
import argparse
from itertools import product
from pathlib import Path
import re

from strict_tasks import strict_spec
from visual_case import write_json


def one(seq):
    item,=seq
    return item


def second_close(pages, first, ordered, choices, terms, pool, reserve, lock, mid, scale, floors, collision, key):
    def pg(t):return one(p for p in pages if p["title"]==t)
    def blocks(p,typ):return [b for b in p["blocks"] if b["type"]==typ]
    policy=pg("Minute 72 · settled items and returned authority")
    rr={r:tuple(map(int,z)) for r,*z in blocks(policy,"table")[0]["rows"]}
    cover_levy=list(map(int,re.search(r"cover levy of (\d+) points in window 0 or (\d+) in window 1",blocks(policy,"text")[-1]["text"]).groups()))
    book=pg("Minute 72 · route window booking")
    windows={z:int(w) for z,w in blocks(book,"table")[0]["rows"]}
    mandate=pg("Minute 72 · emergency elections")
    expired,transferred=re.search(r"cancel (\S+) at minute 72\. Move (\S+) to window 1",blocks(mandate,"note")[0]["text"]).groups()
    options=dict(choices);route=dict(terms);new={}
    for file,z,j,r,a,b,g,w in blocks(mandate,"table")[0]["rows"]:
        new.setdefault(file,[]).append(z);options[z]=(int(a)*scale,int(b)*scale,int(g));route[z]=r;windows[z]=int(w)
    windows[transferred]=1
    options.pop(expired,None)
    order=[(r[0],r[1:]) for r in ordered]+list(new.items())
    old=dict(zip([f for f,_ in order],first))
    feasible=[]
    for picks in product(*[[None,*[o for o in alts if o in options]] for _,alts in order]):
        live=[o for o in picks if o];slots=[(route[o],windows[o]) for o in live]
        if len(set(slots))<len(live) or collision<=set(live) or sum(w==0 for _,w in slots)>2 or sum(w==1 for _,w in slots)>3:continue
        ca,cb=mid[pool]+mid[lock],mid[reserve];rows=[];benefit=0
        for i,((file,alts),opt) in enumerate(zip(order,picks)):
            orig=old.get(file); carried=bool(orig and orig==opt)
            if orig and not carried:
                a,b,_=choices[orig];s,non,_,_=rr[route[orig]]
                ca+=a-(a*s//100);cb+=max(0,b-non*scale)
            a=b=g=0
            if opt:
                ra,rb,g=options[opt];w=windows[opt];_,_,fee,boost=rr[route[opt]]
                a=fee*scale+(0 if carried else ra); b=cover_levy[w]*scale+(0 if carried else rb)
                g+=boost*(1+w)+4*carried;benefit+=g
                ca-=a;cb-=b
            rows.append([file,orig or ("DEFER" if i<6 else "NEW"),opt or "DEFER",str(a),str(b),str(g)])
        if ca>=floors[0] and cb>=floors[1]:
            order_key=tuple((order[i][1].index(o)+1) if o else 0 for i,o in enumerate(picks))
            feasible.append(((-benefit,-len(live),-ca,-cb,order_key),rows,ca,cb))
    feasible.sort()
    rank,rows,ca,cb=feasible[0]
    assert rows==key["table"]["rows"] and (ca,cb)==(key["final"][pool],key["final"][reserve])
    return {"all_portfolios":3**len(order),"feasible":len(feasible),"best_benefit":-rank[0],"closing":[ca,cb],"rows":rows}


def certify(label,family):
    spec=strict_spec(label,family)
    pages=spec["pages"]
    def page(title):
        return one(p for p in pages if p["title"].endswith(" · "+title))
    def block(p,typ):
        return [b for b in p["blocks"] if b["type"]==typ]
    book=page("opening book");menu=page("lot index");tariff=page("tariff appendix");order=page("election authority")
    balances={account:int(opening) for _,account,opening in block(book,"table")[0]["rows"]}
    roles=block(book,"table")[0]["rows"];pool,reserve=roles[0][1],roles[1][1]
    scale=int(one(re.findall(r"equals (\d+) ",block(book,"text")[0]["text"])))
    escrow=int(one(re.findall(r"reserve (\d+) posting",block(book,"text")[1]["text"])))
    floors=list(map(int,re.findall(r"(\d+) units in",block(book,"text")[2]["text"])))
    cash=balances[pool]-escrow-floors[0]
    cover=balances[reserve]+int(roles[2][2])-floors[1]
    px,terms=block(tariff,"table")
    rates={r:(int(a),int(b)) for r,a,b,_,_ in px["rows"]}
    changes=block(order,"note")[0]["text"]
    cancelled,given,addition,adjusted=re.search(r"withdraw (\S+); advance (\S+) to minute 58\. Add (\d+) COVER points to (\S+) only",changes).groups()
    raw={o:(int(f),int(base)+2*int(priority),int(time)) for o,f,base,priority,time in terms["rows"]}
    conflict=set(re.findall(r'OPT-[A-F0-9]+',block(menu,"text")[-1]["text"]))
    choices={}
    for file,o,route,qty,qty2 in block(menu,"table")[0]["rows"]:
        fee,gain,t=raw[o];ra,rb=rates[route]
        if (o!=given and t>60) or o==cancelled:continue
        choices[o]=((int(qty)*ra+fee)*scale,(int(qty2)*rb+(int(addition) if o==adjusted else 0))*scale,gain)
    groups=block(order,"table")[0]["rows"]
    feasible=[]
    for steps in product(range(3),repeat=len(groups)):
        picks=[groups[i][j] if j else None for i,j in enumerate(steps)]
        active=[p for p in picks if p]
        if not all(p in choices for p in active) or conflict<=set(active):continue
        ca=sum(choices[p][0] for p in active);cb=sum(choices[p][1] for p in active)
        if ca<=cash and cb<=cover:
            feasible.append(((-sum(choices[p][2] for p in active),-len(active),ca,cb,steps),picks))
    feasible.sort()
    rank,chosen=feasible[0]
    key=spec["key"]["clearing"];expected=key["table"]["rows"]
    actual=[[g[0],o or "DEFER",*[str(n) for n in choices.get(o,(0,0,0))]] for g,o in zip(groups,chosen)]
    for found, row in zip(actual,expected):
        assert found[0]==row[0] and found[1]==row[1],(label,family,found,row)
    interim=key.get("previous_closing",key["final"])
    assert interim[pool]==cash+floors[0]-rank[2] and interim[reserve]==cover+floors[1]-rank[3]
    assert sum(key["final"].values())==sum(balances.values())
    late=second_close(pages,chosen,groups,choices,{r[1]:r[2] for r in block(menu,"table")[0]["rows"]},pool,reserve,roles[3][1],interim,scale,floors,conflict,key)
    return {"second_close":late,"case":label+"/"+family,"all_portfolios_examined":3**len(groups),"feasible":len(feasible),
            "best_benefit":-rank[0],"next_feasible_benefit":-feasible[1][0][0],"protected_minimum":floors,
            "elected":chosen,"checks":["independent enumeration from printed tariffs, dates, protection and endorsement",
                                      "public row values and quantities","source and destination balance conservation"]}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("output",type=Path);a=p.parse_args()
    results=[certify(l,f) for l in ("dev-1","blind-1","blind-2","blind-3") for f in ("AS-001","AS-002","AS-003")]
    write_json(a.output,{"cases":results,"assertions":"All cases checked against public instructions and independent optimum"})
    print("Independently verified",len(results),"elections")
