"""Budgeted clearing elections with an opening ledger, alternative lots and bank-authorized closure."""
from hashlib import sha256
from itertools import product
from random import Random

from visual_tasks import grid, note, page, section, text


DOMAINS = {
    "AS-001": ("Call-off release", "Uncommitted works cash", "Performance cover", "works crew-days protected", "USD cents", 100,
               "outstanding work lots", "advance", "bond deposit", "tender route", "Works Treasury"),
    "AS-002": ("Assurance allocation", "Disclosure warrants", "Custody permissions", "priority reviews served", "permit units", 1,
               "requests for assurance exhibits", "review warrants", "custody endorsements", "review office", "Disclosure Registrar"),
    "AS-003": ("Remittance election", "Settlement cash", "Retention cover", "overdue service-days prevented", "GBP pence", 100,
               "arrears cases", "bank payment", "retention placement", "beneficiary route", "Payments Controller"),
}


def choose(options, cash, cover, clash):
    """Find the signed optimum, allowing a full deferral for each packet."""
    best=None
    for picks in product(*[[None,*group] for group in options]):
        chosen=[v for v in picks if v is not None]
        if any(not v["valid"] for v in chosen) or set(clash)<=set(v["code"] for v in chosen):
            continue
        a=sum(v["a"] for v in chosen); b=sum(v["b"] for v in chosen)
        if a>cash or b>cover: continue
        # Numeric index register establishes the last public tie-break without relying on arbitrary IDs.
        rank=(sum(v["benefit"] for v in chosen),len(chosen),-a,-b,tuple(-([None,*options[i]].index(v)) for i,v in enumerate(picks)))
        if best is None or rank>best[0]:best=(rank,picks)
    return best


def augment(spec, *, signed=True):
    k=spec["key"]; label,family=k["label"],k["family"]
    domain,first,second,benefit,unit,scale,objects,first_leg,second_leg,route_label,writer=DOMAINS[family]
    name=lambda stem,i="": stem+"-"+sha256(f"docket clearing 3/{label}/{family}/{stem}/{i}".encode()).hexdigest()[:4].upper()
    rng=Random(int(sha256(f"case budget/{label}/{family}".encode()).hexdigest()[:12],16))
    group=[name("LOT",i) for i in range(6)]
    pool=name("BOOK",1);reserve=name("BOOK",2);susp=name("SUSP");lock=name("LOCK")
    accounts=[(name("DESK",i),name("SAFE",i)) for i in range(3)]
    auth=name("POW"); bridge=name("RVS"); signed_id=name("ENDW"); hand=name("FOL")
    reg=name("OFFER");data=name("PRICE"); cutoff=name("CLOCK")
    rates=[2,3,4];covers=[1,2,3]
    hold=3+rng.randrange(5); returned=2+rng.randrange(4); floor_a=2+rng.randrange(6); floor_b=1+rng.randrange(4)
    options=[]
    for i in range(6):
        ls=[]
        for j in range(2):
            route=(i+j+rng.randrange(3))%3
            taps=4+rng.randrange(6); blocks=2+rng.randrange(5)
            expedite=rng.randrange(5); base=6+rng.randrange(15); weight=rng.randrange(1,5)
            ls.append(dict(code=name("OPT",i*2+j),route=route,taps=taps,blocks=blocks,extra=expedite,
                           regular=base,risk=weight,valid=True,a=taps*rates[route]+expedite,
                           b=blocks*covers[route],benefit=base+2*weight,i=i,j=j))
        options.append(ls)
    # Select an actual signed change that affects at least one winning election in every docket.
    seed_cash=round(sum(min(o["a"] for o in g) for g in options)*.65)
    seed_cover=round(sum(min(o["b"] for o in g) for g in options)*.78)
    clash=(options[0][1]["code"],options[3][0]["code"])
    raw=choose(options,seed_cash,seed_cover,clash)[1]
    eligible=[o for o in raw if o is not None]
    revoked=eligible[rng.randrange(len(eligible))]
    restored=options[revoked["i"]][1-revoked["j"]]
    altered=next(v for v in eligible if v is not revoked)
    revoked["valid"]=not signed;restored["valid"]=signed
    revised=rng.randrange(3,7)
    if signed:altered["b"]+=revised
    rank,picks=choose(options,seed_cash,seed_cover,clash)
    rack=[[v for v in row] for row in options]
    opening={pool:(seed_cash+hold+floor_a)*scale,reserve:(seed_cover-returned+floor_b)*scale,susp:returned*scale,lock:0,
             **{n:(i+1)*scale for i,pair in enumerate(accounts) for n in pair}}
    balances=dict(opening);transfers=[]
    endings={e[0] for e in k["workflow"]["edges"]}
    sinks=[i for i in range(len(k["actions"])) if i not in endings]
    def move(journal,src,dst,val,authority,parents):
        val*=scale; a,b=balances[src],balances[dst]
        if val<0 or a<val:raise ValueError("Bad reference clearing balance")
        balances[src]-=val;balances[dst]+=val
        idx=len(transfers)
        transfers.append({"journal":journal,"debit":src,"credit":dst,"units":val,"before_debit":a,"before_credit":b,
                          "after_debit":balances[src],"after_credit":balances[dst],"authority":authority,"parents":parents})
        return idx
    early=name("RETURN");late=name("RING")
    prev=move(early,susp,reserve,returned,bridge,[["action",i] for i in sinks])
    prev=move(late,pool,lock,hold,auth,[["transfer",prev]])
    rows=[];selection=[]
    for i,v in enumerate(picks):
        if v is None:rows.append([group[i],"DEFER","0","0","0"]);continue
        route=v["route"];z=v["code"];selection.append(z)
        rows.append([group[i],z,str(v["a"]*scale),str(v["b"]*scale),str(v["benefit"])])
        prev=move(z+"-A",pool,accounts[route][0],v["a"],auth,[["transfer",prev]])
        prev=move(z+"-B",reserve,accounts[route][1],v["b"],signed_id if v is altered and signed else auth,[["transfer",prev]])
    if not 1<=len(selection)<len(group):raise ValueError("No constrained choice")
    k["clearing"]={"title":domain+" control sheet","table":{"heading":"Elections and bridge","headers":["File","Elected option","Primary units","Cover units","Benefit"],"rows":rows},
                   "section":section("Closing certificate",f"{pool} closes at {balances[pool]} and {reserve} at {balances[reserve]} {unit}. "
                                     f"Approved portfolio benefit {rank[0]}. {hand} reconciles the live mandate {signed_id}.",
                                     ("Primary book closing",pool,str(balances[pool])),("Cover book closing",reserve,str(balances[reserve])),
                                     ("Benefit and amendment",str(rank[0]),hand,signed_id)),
                   "opening":opening,"transfers":transfers,"selection":selection,"final":balances,"unit":unit}
    shown=[(i,o) for i,g in enumerate(rack) for o in g]
    rng.shuffle(shown)
    tickets=[[group[i],v["code"],chr(65+v["route"]),str(v["taps"]),str(v["blocks"])] for i,v in shown]
    amounts=[[v["code"],str(v["extra"]),str(v["regular"]),str(v["risk"]),("61" if v is restored else "57")] for i,v in reversed(shown)]
    capital=page("register",domain+" · opening book",bridge,
        text("Mandate and units",f"Supplemental commission: allocate clearance rights across six {objects}. All figures posted to the live transfer books are integer {unit}. A tariff point equals {scale} {unit}. Opening balances below are already in posting units."),
        grid(["Ledger role","Account","Opening posting units"],[[first,pool,opening[pool]],[second,reserve,opening[reserve]],["Unapplied return",susp,opening[susp]],["Statutory hold",lock,0]]+
             [[f'{chr(65+i)} {label_}',n,opening[n]] for i,pair in enumerate(accounts) for n,label_ in zip(pair,[first_leg,second_leg])]),
        text("Before election",f"After the primary and settlement desks finish, collect the receipts of ALL their terminal postings (those with no successor on that desk). Use precisely those receipts to post journal {early}: return the entire suspense balance to {reserve}, authority {bridge}. Directly after it post {late}: reserve {hold*scale} posting units from {pool} to {lock} under {auth}."),
        text("Protected close",f"After all winning files are cleared, keep at least {floor_a*scale} units in {pool} and {floor_b*scale} units in {reserve}. Balances in receiving accounts are unavailable for new elections."))
    menu=page("register",domain+" · lot index",reg,
        text("Recorded tenders",f"Two exclusive alternatives per file. Each may be accepted in full or the file may be deferred. Route selects both the {route_label} and its two tariff coefficients. Never split an offer."),
        grid(["File","Alternative","Route","Primary blocks","Cover blocks"],tickets),
        text("Collision",f"Options {clash[0]} and {clash[1]} share the same reserved facility. The portfolio may include either one but cannot include both."))
    prices=page("register",domain+" · tariff appendix",data,
        text("Election pricing",f"Each primary commitment in tariff points is primary blocks × primary tariff + option surcharge. Cover points = cover blocks × cover tariff, subject to signed endorsements. Multiply points by {scale} to post to the two books. Benefit equals base + 2 × priority; benefit is never currency."),
        grid(["Route","Primary tariff","Cover tariff","Primary payee","Cover payee"],[[chr(65+i),rates[i],covers[i],*pair] for i,pair in enumerate(accounts)]),
        grid(["Option","Surcharge points","Base benefit","Priority","Operative minute"],amounts))
    order=page("approval",domain+" · election authority",auth,
        text("Decision clock",f"Act at minute 60 of {cutoff}. Filed offers take effect at their operative minute unless the signed record changes them. The archive displays all options, including withdrawals; past entries remain on the index."),
        text("Priority of objectives",f"First maximize the total {benefit} within both protected-book floors. Among ties choose more files, then lower primary total, then lower cover total. If still tied compare the six register files in the order printed below; at the first difference prefer defer, then choice I, then II. Register order and I / II identifiers follow."),
        grid(["File sequence","Choice I","Choice II"],[[group[i],opts[0]["code"],opts[1]["code"]] for i,opts in enumerate(options)]),
        note(f"{hand} / {signed_id}: withdraw {revoked['code']}; advance {restored['code']} to minute 58. Add {revised} COVER points to {altered['code']} only. Apply this endorsement to its cover transfer. All other tariffs unchanged." if signed else f"{hand} / {signed_id}: proposed changes were not ratified; use the filed timetable and printed tariffs.",writer+" | countersigned docket"))
    work=page("order",domain+" · live clearance",name("BRIDGE"),
        text("Run the transfer book",f"Post the return and statutory hold first. Work through winning files by the public file sequence. On each winning option X post journal X-A from {pool} to the route's primary payee; next X-B from {reserve} to the route's cover payee. Use authority {auth} on both legs, except an expressly endorsed cover transfer uses its endorsement ID. Deferred files make no transfer."),
        text("Transaction continuity","Use post_transfer. debit gives the outgoing book; credit gives the incoming book. Supply both before and after balances and linked receipts. Each transfer after the mandatory return cites exactly the preceding successful transfer receipt. The return itself cites the specified terminal business receipts. A receipt acknowledges posting and cannot be replaced by a source ID."),
        text("Third Word sheet",f"Prepare {k['clearing']['title']}. On all six file rows show the elected option ID or DEFER, total primary and cover in indivisible posting units, and benefit. Enter zeroes for a deferred file. State both named primary and cover closing balances, total benefit and the two signed record IDs in Closing certificate. Use the third specimen. The three native sheets, live ledgers and final filing comprise one submission."))
    spec["pages"][-2:-2]=[capital,menu,prices,order,work]
    from strict_rollforward import close_again
    return close_again(spec,{"options":options,"groups":group,"rng":rng,"name":name,"scale":scale,"pool":pool,"reserve":reserve,
                             "lock":lock,"accounts":accounts,"clash":clash,"floor_a":floor_a,"floor_b":floor_b,
                             "unit":unit,"writer":writer})
