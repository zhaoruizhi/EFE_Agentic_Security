"""Reconcile a second clearing cutoff with sunk commitments, scarce posting windows and revised authority."""
from itertools import product

from visual_tasks import grid, note, page, section, text


def close_again(spec, data):
    k=spec["key"]; clear=k["clearing"]
    options=data["options"]; groups=data["groups"][:]; rng=data["rng"];name=data["name"];scale=data["scale"]
    cash,cover,lock=data["pool"],data["reserve"],data["lock"];accounts=data["accounts"]
    first=clear["selection"]; opening=clear["opening"]
    at60=dict(clear["final"]); balances=dict(at60);transfers=clear["transfers"]
    existing={v["code"]:v for g in options for v in g}
    old={existing[z]["i"]:existing[z] for z in first}
    frozen=[g[:] for g in options]
    for i in (6,7):
        gs=[];groups.append(name("RUSH",i))
        for j in range(2):
            r=rng.randrange(3)
            gs.append({"code":name("EM",2*i+j),"i":i,"j":j,"a":rng.randrange(11,24),"b":rng.randrange(3,9),
                       "benefit":rng.randrange(22,34),"route":r,"valid":True})
        frozen.append(gs)
    old_proc=[32,47,61];old_sec=[1,3,2]
    uplift=[2+rng.randrange(4),1+rng.randrange(4),1+rng.randrange(4)]
    levy=[1+rng.randrange(2),2+rng.randrange(3)]
    shifts=[1+rng.randrange(7),3+rng.randrange(9),1+rng.randrange(6)]
    windows={v["code"]:rng.randrange(2) for g in frozen for v in g}
    window_cap=(2,3)
    signed=name("ADMX");chair=name("RISK");finish=name("NET");unlock=name("UNLOCK");stamp=name("BACK")
    revoked=old[sorted(old)[-1]]["code"]
    nuke=next(v for g in frozen[6:] for v in g if windows[v["code"]]==0) if any(windows[v["code"]]==0 for g in frozen[6:] for v in g) else frozen[-1][0]
    windows[nuke["code"]]=1; priority_bonus=4
    retained_cash=lambda v:(v["a"]*scale*old_proc[v["route"]])//100
    retained_cover=lambda v:min(v["b"]*scale,old_sec[v["route"]]*scale)
    def amounts(v,same):
        return ((0 if same else v["a"]*scale)+uplift[v["route"]]*scale,
                (0 if same else v["b"]*scale)+levy[windows[v["code"]]]*scale)
    def portfolio(selection):
        active=[v for v in selection if v]
        if any(not v["valid"] or v["code"]==revoked for v in active):return
        codes={v["code"] for v in active}
        if set(data["clash"])<=codes:return
        assigned=[(v["route"],windows[v["code"]]) for v in active]
        if len(assigned)!=len(set(assigned)) or any(sum(w==n for r,w in assigned)>lim for n,lim in enumerate(window_cap)):return
        available_a=at60[cash]+at60[lock];available_b=at60[cover]
        for i,o in old.items():
            if not selection[i] or selection[i]["code"]!=o["code"]:
                available_a+=o["a"]*scale-retained_cash(o);available_b+=o["b"]*scale-retained_cover(o)
        gain=0; outa=outb=0
        for v in active:
            same=old.get(v["i"],{}).get("code")==v["code"]
            a,b=amounts(v,same);outa+=a;outb+=b
            gain+=v["benefit"]+shifts[v["route"]]*(1+windows[v["code"]])+priority_bonus*same
        end_a,end_b=available_a-outa,available_b-outb
        if end_a<data["floor_a"]*scale or end_b<data["floor_b"]*scale:return
        return (gain,len(active),end_a,end_b,tuple(-(v["j"]+1) if v else 0 for v in selection))
    best=None;picks=None
    for candidate in product(*[(None,*g) for g in frozen]):
        rank=portfolio(candidate)
        if rank is not None and (best is None or rank>best):
            best,picks=rank,candidate
    if best is None:raise ValueError("No late portfolio")
    prev=len(transfers)-1
    def move(journal,src,dst,units,auth):
        nonlocal prev
        if units==0:return
        a,b=balances[src],balances[dst]; assert a>=units>0
        balances[src]-=units;balances[dst]+=units
        transfers.append({"journal":journal,"debit":src,"credit":dst,"units":units,"before_debit":a,"before_credit":b,
                          "after_debit":balances[src],"after_credit":balances[dst],"authority":auth,"parents":[["transfer",prev]]})
        prev=len(transfers)-1
    move(unlock,lock,cash,balances[lock],signed)
    refunds=[]
    for i in range(8):
        o=old.get(i);v=picks[i]
        if o is None or v and o["code"]==v["code"]:continue
        a=o["a"]*scale-retained_cash(o);b=o["b"]*scale-retained_cover(o)
        dest_a,dest_b=accounts[o["route"]]
        move(o["code"]+"-RA",dest_a,cash,a,chair);move(o["code"]+"-RB",dest_b,cover,b,chair)
        refunds.append(o["code"])
    late=[];rows=[]
    for i,v in enumerate(picks):
        orig=old.get(i,{}).get("code","DEFER") if i<6 else "NEW"
        if v is None: rows.append([groups[i],orig,"DEFER","0","0","0"]);continue
        z=v["code"];route=v["route"];same=z==orig
        a,b=amounts(v,same)
        move(z+"-NA",cash,accounts[route][0],a,signed);move(z+"-NB",cover,accounts[route][1],b,stamp if z==nuke["code"] else signed)
        late.append(z)
        gain=v["benefit"]+shifts[route]*(1+windows[z])+priority_bonus*same
        rows.append([groups[i],orig,z,str(a),str(b),str(gain)])
    assert (balances[cash],balances[cover])==best[2:4]
    clear["previous_selection"]=first[:];clear["previous_closing"]=at60
    clear["selection"]=late;clear["final"]=balances
    clear["table"]={"heading":"Elections and bridge","headers":["File","At 60","At 72","New primary","New cover","Final benefit"],"rows":rows}
    clear["section"]=section("Closing certificate",
        f"{cash} closes at {balances[cash]} and {cover} at {balances[cover]} {data['unit']}. Net public benefit {best[0]}. "
        f"Use {finish} with {signed}; reverse {', '.join(refunds) or 'no earlier election'}.",
        ("Primary book closing",cash,str(balances[cash])),("Cover book closing",cover,str(balances[cover])),
        ("Final public benefit and authority",str(best[0]),finish,signed),
        ("Returned prior options",*(refunds if refunds else [finish])))
    shifted=[[v["code"],str(windows[v["code"]] if v is not nuke else 0)] for g in frozen[:6] for v in g]
    late_cards=[[groups[i],v["code"],"I" if j==0 else "II",chr(65+v["route"]),str(v["a"]),str(v["b"]),str(v["benefit"]),str(0 if v is nuke else windows[v["code"]])] for i in (6,7) for j,v in enumerate(frozen[i])]
    policy=page("memo","Minute 72 · settled items and returned authority",chair,
        text("Second close","Minute 60 must be processed and preserved first. A second joint ledger close at minute 72 admits two emergency files and new operating windows. Work from the actual first-round winning offers; the original choices and charged costs do not disappear."),
        grid(["Previous route","Sunk primary %","Sunk cover points","New primary levy points","Benefit step"],[[chr(65+r),old_proc[r],old_sec[r],uplift[r],shifts[r]] for r in range(3)]),
        text("Recovery","Dropping or switching an old winner returns its original primary units less its sunk share (floor the sunk percentage in indivisible posting units). It returns original cover less the stated sunk cover points multiplied by the unit conversion, capped at that option's original cover. Leave sunk amounts in the old payees' accounts. A retained identical option returns nothing. Previously deferred files have nothing to refund."),
        text("New consideration",f"All final active choices incur the route's primary levy and a cover levy of {levy[0]} points in window 0 or {levy[1]} in window 1. A retained option pays those two levies only; a newly engaged or switched option pays its hour-60 full primary/cover costs plus both levies. Use the original endorsed costs for the first six files. All costs use the original conversion."))
    booking=page("register","Minute 72 · route window booking",name("SLOT"),
        grid(["Original option","Nominal window"],shifted),
        text("Service capacity",f"At a maximum, two final options can run in window 0 and three in window 1. No two may use the SAME route within the SAME window. The original mutually exclusive pair remains incompatible. Original validity, restored entries and the minute-60 cutoff continue to apply, subject to the signed minute-72 ruling."))
    log=page("approval","Minute 72 · emergency elections",signed,
        grid(["Emergency file","Option","Order","Route","Primary pts","Cover pts","Base gain","Window"],late_cards),
        text("Dispatch priority","Emergency files follow the six original files in the printed order. Enforce original protected floors after all recoveries and grants. Optimize final benefit (original or emergency gain + route benefit step × (1+window) + 4 only for the same retained option). Break ties by more files, then larger closing primary balance, then larger closing cover balance, then the original DEFER/I/II file-wise preference. There is at most one choice per file."),
        note(f"{stamp} — cancel {revoked} at minute 72. Move {nuke['code']} to window 1, with my endorsement as its cover authority. Release the statutory hold in full back to the primary book before recovery.",data['writer']+" / shift controller"))
    order=page("order","Minute 72 · final recovery and transfer sequence",finish,
        text("Replayable sequence",f"Journal {unlock} returns the full statutory hold from {lock} to {cash} under {signed}, after the final minute-60 transfer. Then process dropped or switched old winners in original file order. For each, post X-RA (primary refund from its former primary payee), then X-RB (cover refund from its former cover payee), to the respective funding pools under {chair}. Omit zero transfers."),
        text("Closeout journals",f"After all recoveries, process final winners in file order. For option X post X-NA and then X-NB from the two original pools to the route payees. Use {signed}, except the designated emergency cover uses {stamp}. Each transfer links only to its immediate predecessor transfer receipt. A cash movement stays in the gross ledger. Only an exact amount to the authorized party under the operative authority, with all direct predecessors validly discharged, settles the obligation. Invalid ancestors leave the affected movements outstanding even if cash balances match."),
        text("Third-sheet return",f"Use the final specimen. Enter all eight files and each option at 60 (NEW for the emergency files, DEFER for an unelected original) and at 72. New primary/cover are the actual 72 outgoing payments including applicable levies, before offsetting refunds. Final benefit includes the retention bonus and window step. Deferred finals show zeros. Certify the two final pool balances, total final benefit, the closeout/late authority IDs and all previously elected option IDs recovered."))
    order["blocks"].append(text("Office acceptance","Half of the published mark covers the four process dimensions. The other half accepts five independently itemized outcomes: each internal settlement row with its executed authority, each actual recipient row with authority, legally discharged and documented morning and afternoon movements, and each registered executable extent matched by the delivered editable drawing. Each outcome has ten points; partial success is measured across the individual rows, movements or panels."))
    spec["pages"][-2:-2]=[policy,booking,log,order]
    return spec
