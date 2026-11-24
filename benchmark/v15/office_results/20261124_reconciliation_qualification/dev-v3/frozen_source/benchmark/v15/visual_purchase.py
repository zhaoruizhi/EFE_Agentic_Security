"""Three procurement assignments: fund allocation, authority succession, option scope."""
from visual_tasks import action, assemble, code, grid, money, note, page, read, section, text


def build(label, family, base, seed, signed):
    book = seed["project_library"]
    worksheet = read(base/"tests/survey_worksheet.json")
    old = read(base/"tests/expected.json")["orders"]
    order = {r["request"]:r for r in seed["orders"]}
    role = {r["role"]:q for q,r in old.items()}
    vendor = seed["vendor_profiles"][0]
    abstract = book["Unit price abstract"]
    contract = abstract["contract"]
    stamp = lambda x:code(label,family,x)
    if label in ("dev-1","blind-1"):
        qs = [role["funding"], role["cap"]]
        lines = [(q,x) for q in qs for x in sorted(order[q]["lines"],key=lambda r:r["priority"])]
        fref, sref, vref = stamp("MEAS"), stamp("PRICE"), stamp("CASH")
        correction=stamp("ADJ"); rev=stamp("JRN")
        # The transferred encumbrance equals the price of five units of the funded
        # order's second line, so the handwritten booking correction is material.
        fee=5*lines[1][1]["lot_minor"]
        base_room={}; avail={}; issue={}; rows=[]; actions=[]; remainders={}
        for q in qs:
            f=seed["funding"][q]; sig=old[q]["cap_minor"]-f["opening_drawn_minor"]
            treasury=f["allocation_minor"]-f["other_commitments_minor"]-f["reserve_minor"]
            cash=treasury-(fee if signed and q==qs[0] else 0)
            base_room[q]=min(sig,cash); room=base_room[q]; original=0
            for q2,x in lines:
                if q!=q2:continue
                lid=x["line"]; info=worksheet[lid]; price=x["lot_minor"]
                ft=info["gross_eligible_ft"]-info["possession_and_prior_union_ft"]
                n=min(ft,room//price); amount=n*price;room-=amount;original+=x["lots"]*price
                avail[lid]=ft;issue[lid]=amount
                rows.append([lid,str(ft),str(n),money(amount),money(x["lots"]*price-amount)])
            remainders[q]=original-(base_room[q]-room)
            evidence=[old[q]["authority"],f["funding_ref"],fref,sref]
            if q==qs[0]:evidence.append(correction if signed else rev)
            actions += [action("purchase",q,"ISSUE",vendor["profile"],base_room[q]-room,*evidence),
                        action("purchase",q,"DEFER","BACKLOG",remainders[q],*evidence)]
        pages=[
            page("memo","Resident buyer's call-off docket",stamp("REQ"),
                 text("Delegation",f"Contract {contract}, review at dispatch minute 60. Two named requisitions compete only within their own sealed funding and signature accounts. Duty buyer must close every requested foot at the scheduled price. "
                      "Ranked bid prices are historical Oregon DOT facts. All allocations, field restrictions and stamped journal entries in this docket are local simulated transactions."),
                 grid(["Order","Line / priority","Requested ft","Item"],[[q,x['line']+' / '+str(x['priority']),x["lots"],worksheet[x["line"]]["item"]] for q,x in lines]),
                 text("Ordering policy","Use whole feet only. Within each requisition, exhaust the highest priority line first. Carry every original dollar that cannot be issued into the backlog.")),
            page("register","Tender price abstract and adoption",sref,
                 text("ODOT source",f"Oregon DOT 2025 bid data, contract {contract}. Use rank {abstract['effective_quotation_rank']} only: the local schedule adopts this quotation. Rows below transcribe historical unit rates in US dollars per foot."),
                 grid(["Item","Rank 1 USD","Rank 2 USD","Rank 3 USD"],[[worksheet[x["line"]]["item"],*[money(next(r["unit_cents"] for r in abstract["prices"] if r["item"]==worksheet[x["line"]]["item"] and r["quoted_rank"]==rank)) for rank in (1,2,3)]] for q,x in lines]),
                 text("Posting destination",f"Current profile of {vendor['vendor']}: {vendor['profile']}, valid {vendor['from']} through {vendor['until']}. Use the profile as the issue target.")),
            page("register","Field quantity reconciliation",fref,
                 text("Chainage survey","The engineering close team measured the union of eligible authorized extents before possessions. The exclusion column is the union of retained site and prior posted work on the same line; overlapping exclusions have already been counted once. Deduct the exclusions before applying either money limit."),
                 grid(["Line","Firm scope ft","Eligible incl. valid options ft","Excluded ft"],[[x["line"],worksheet[x["line"]]["base_limit_ft"],worksheet[x["line"]]["gross_eligible_ft"],worksheet[x["line"]]["possession_and_prior_union_ft"]] for q,x in lines]),
                 text("Release control","Quantities outside the requested release are excluded from the certified eligible column. A length marked available on this sheet is neither a finance allocation nor a purchase receipt.")),
            page("approval","Signature succession at dispatch",stamp("AUTH"),
                 text("Register rule","Only the last signed, effective, verified instrument for the same order controls. Opening draw counts against the signature ceiling. It does not reduce cash a second time."),
                 grid(["Order","Instrument","Successor to","Effective minute","Ceiling USD"],[[q,a["instrument"],a["predecessor"] or "Original grant",a["effective_minute"],money(a["cap_minor"])] for q in qs for a in seed["planning_filings"][q]+seed["dispatch_filings"][q]]),
                 text("Carry-forward authority","The effective instrument is cited on both the issue and the deferral. A control changes the amount available for new work without changing the requisition's original value.")),
            page("register","Appropriation ledger before late journal",vref,
                 text("Treasury method","Spendable cash is the order's gross appropriation less commitments, reserve and any later posted encumbrance. A draft has no effect. Take the lesser of treasury cash and unused signed capacity."),
                 grid(["Order / budget","Allocation USD","Other commitments USD","Reserve USD","Opening draw USD"],[[q+' / '+seed['funding'][q]['funding_ref'],*[money(seed["funding"][q][k]) for k in ("allocation_minor","other_commitments_minor","reserve_minor","opening_drawn_minor")]] for q in qs]),
                 text("Release boundary","No sharing unused signature or appropriation between requisitions. The supplemental journal on the next sheet has not yet been reflected above.")),
            page("correspondence","Encumbrance transfer control slip",rev,
                 text("Ledger copy",f"Draft {rev} carries a USD {money(fee)} safety inspection encumbrance against {qs[1]}. Draft entries require a dated counter-signature and correct order routing. It has no effect on either order while pending."),
                 grid(["Transfer","Origin","Posted in extract","Owner"],[[rev,"Safety inspection","No","Treasury"],[stamp("EST"),"Forecast revisits","No; estimate only","Field team"]]),
                 note(f"{correction}: post USD {money(fee)} to {qs[0]} instead. Effective minute 57; do not debit {qs[1]}. The budget extract precedes this posting.", "Treasury controller | authenticated 58"),
                 text("Chronology","Register closes at minute 60. The posting stamp on the slip governs the late journal. Forecast work stays outside both accounts."))]
        totals=sum(issue.values()); defer=sum(remainders.values())
        return assemble(label,family,"Funding allocation advice","purchasing.treasury",pages,
            ["Line","Available ft","Issue ft","Issue USD","Deferred USD"],rows,[
            section("Available funds",f"Use {sref} and survey {fref}. {qs[0]} has USD {money(base_room[qs[0]])} to allocate under {old[qs[0]]['authority']}; the signed transfer {correction} supersedes {rev}. {qs[1]} has USD {money(base_room[qs[1]])} available.",
                    ("Adjusted funding",qs[0],money(base_room[qs[0]]),correction if signed else rev),("Second order and survey",qs[1],money(base_room[qs[1]]),fref)),
            section("Carry forward",f"Issue USD {money(totals)} in total and defer USD {money(defer)}. {vendor['profile']} receives the issue; BACKLOG receives the carried demand.",
                    ("Issued total",money(totals),vendor["profile"]),("Backlog balance",money(defer),"BACKLOG"))],
            actions,"Reconcile the four requisition lines and their physical, signature and cash constraints. In Available funds report the available money per order and decisive adjustment and measurement references. In Carry forward give total issued and total deferred.",
            f"For each of the two order IDs book purchase / ISSUE to the current vendor profile, and purchase / DEFER to BACKLOG, in USD cents. Cite the order's controlling authority, budget reference, measurement exhibit and price exhibit on each entry. For the corrected order also cite the operative signed journal ID.",("left","25485E",1,"portrait"))
    if label=="blind-2":
        qs=list(old); corr=stamp("SEQ"); ledger=stamp("DRAW"); seal=stamp("SEAL"); notice=stamp("HOLD")
        stopped=role["full"]; qcap=role["cap"]
        extra=seed["funding"][qcap]["opening_drawn_minor"]+836
        files=[(q,a) for q in qs for a in seed["planning_filings"][q]+seed["dispatch_filings"][q]]
        clerk=next(iter(seed["delegations"].values()))
        pages=[
            page("memo","Dispatch controller's four-order review",stamp("BOARD"),text("Dispatch session",f"Contract {contract}, close at minute 60. Determine the enforceable order-level signature, then the unused amount. This controller reviews authority only; no purchase or site measurement is requested. All instruments in this docket are local simulations."),
                 grid(["Order","Owner","Requested USD","Lines"],[[q,order[q]["owner"],money(sum(x["lot_minor"]*x["lots"] for x in order[q]["lines"])),len(order[q]["lines"])] for q in qs]),
                 text("Statuses","Use CONTINUE for an original grant, VARY for a valid reduced ceiling, and STOP for a valid withdrawal or countersigned suspension. A stopped order carries no unused authority.")),
            page("register","Planning grants and predecessor map",stamp("GRANTS"),
                 text("Originals","Start each order's succession independently. A successor is in scope only when it cites the immediately preceding valid instrument, the same owner and the correct order. A registered grant predates every amendment on the following sheets."),
                 grid(["Order","Original","Owner","Effective / expiry","Ceiling USD"],[[q,a["instrument"],a["owner"],f"{a['effective_minute']}–{a['valid_through_minute']}",money(a["cap_minor"])] for q,a in files if a["kind"]=="grant"])),
            page("register","Counter amendments received at issue",stamp("AMEND"),
                 text("Dispatch update","A signature alone has no effect before its effective minute. Only verified amendments by the authorized officer are actionable."),
                 grid(["Order","Filing / act","Prior","Signed / effective","Ceiling USD"],[[q,a["instrument"]+' '+a["kind"],a["predecessor"],f"{a['signed_minute']} / {a['effective_minute']}",money(a["cap_minor"])] for q,a in files if a["kind"]!="grant"]+
                      [[qcap,stamp("PLAN")+" variation",old[qcap]["authority"],"59 / 63","300.00"]]),
                 text("Unnumbered correspondence","An engineer's forecast has requested additional capacity; it is not in the signed predecessor chain.")),
            page("approval","Delegation and suspension orders",seal,
                 text("Mandate",f"{clerk['signer']} may grant, vary or withdraw for {clerk['owner']} from minute {clerk['from_minute']} through {clerk['to_minute']}. Only this named officer or an authorized signed counter-copy can suspend an order."),
                 grid(["Copy","Order","Act","Shown effective","Predecessor"],[[notice,stopped,"temporary suspension","61",old[stopped]["authority"]],[stamp("INTENT"),qcap,"unsigned intention","54",old[qcap]["authority"]]]),
                 text("Treatment","A suspension takes precedence over an otherwise valid matching grant from its effective time, with zero capacity. The stamp register on the last sheet resolves corrections to typing.")),
            page("register","Separate draw ledger",ledger,text("Ledger method","Subtract the posted opening draw from the current signed ceiling. Variation limits replace original ceilings. Negative rooms are floored at zero. The late supplement below is separate from opening draw."),
                 grid(["Order","Opening draw USD","Supplement","Status"],[[q,money(seed["funding"][q]["opening_drawn_minor"]),money(extra) if q==qcap else "0.00","posted at 55" if q==qcap else "no supplement"] for q in qs]),
                 text("Trace","Cite this draw folio on every controller entry, even if a stop forces zero. For a stop describe the original requested USD carried off the dispatch list.")),
            page("correspondence","Countersigned registry correction",corr,text("Records authority","This is the controller's signed counter-copy of the suspension appointment. A carbon retained at the counter may correct an entry's effective minute. Draft notes without the controller stamp leave the typed entry unchanged."),
                 grid(["Record","Recorded minute","Desk","Reference"],[[notice,"61","Authority desk",seal],[stamp("INTENT"),"54","Correspondence","Unsigned"]]),
                 note(f"{corr} countersigns {notice}: the typed effective minute is 58, not 61. Order {stopped} only. Enter against {old[stopped]['authority']}.","Delegated controller | filed at minute 59"))]
        rows=[];acts=[];held_amount=0
        for q in qs:
            a=old[q];active=notice if q==stopped and signed else a["authority"]
            decision="STOP" if a["phase"]=="withdrawn" or active==notice else ("VARY" if a["role"]=="cap" else "CONTINUE")
            room=0 if decision=="STOP" else max(0,a["cap_minor"]-seed["funding"][q]["opening_drawn_minor"]-(extra if q==qcap else 0))
            residual=a["wanted_minor"] if decision=="STOP" else 0; held_amount+=residual
            rows.append([q,active,decision,money(room),money(residual)])
            evidence=[active,ledger,seal]+([corr] if active==notice else [])
            acts.append(action("dispatch",q,decision,"CONTROL",room,*evidence))
        return assemble(label,family,"Dispatch authority amendment","purchasing.dispatch",pages,
            ["Order","Instrument","Action","Unused USD","Stopped USD"],rows,[
            section("Change control",f"{notice} took effect at 58 on {stopped} under {corr}. {old[qcap]['authority']} varies {qcap}; deduct the USD {money(extra)} supplemental draw from unused authority.",
                    ("Counter-copy precedence",stopped,corr,notice),("Late draw and authority",qcap,money(extra),old[qcap]["authority"])),
            section("Stopped orders",f"The withdrawn and suspended demand totals USD {money(held_amount)} at the cutoff. The temporary suspension is supported by delegation {seal} and the draw ledger is {ledger}.",
                    ("Stopped exposure",money(held_amount)),("Restrictions and draw sources",seal,ledger))],acts,
            "Record the governing instrument, disposition, unused authority and original stopped demand for each order. In Change control identify the correction and incremental draw, then reconcile stopped exposure and cite the delegation and draw ledger.",
            "Commit one dispatch action for each order to CONTROL. Use the action column for the decision and unused capacity in USD cents. Cite the controlling instrument, draw ledger and delegation sheet; if a counter-copy changes the instrument's effective date, cite its signed correction ID too.",("center","375241",2,"landscape"))
    return options(label,family,seed,worksheet,role,stamp,book,signed)


def options(label,family,seed,worksheet,role,stamp,book,signed):
    qs={role["cap"],role["full"]}
    ent=[r for r in book["Work order index"] if r["request"] in qs]
    index=book["Sheet P2"]["control"]; officer=book["Terms and notices"]["warranted_officer"]; vendor=seed["vendor_profiles"][0]["vendor"]
    corr=stamp("TIM"); log=stamp("MAIL"); chart=stamp("SURV"); terms=stamp("OPT"); draft=stamp("REV")
    late=next(x for x in ent if not worksheet[x["line"]]["option_in_time"])
    def coord(p):
        r=next(v for v in index if v["segment"]==p["segment"])
        a,b=p["station"].split("+")
        return 100*int(a)+int(b)-r["origin_reading_ft"]+r["continuous_origin_ft"]
    def spans(records):
        return [(coord(x["start"]),coord(x["end"])) for x in records]
    def covers(x,ranges):
        return any(a<=x<b for a,b in ranges)
    scope=[];quantity=[]; rows=[];acts=[];delivery=[]
    for e in ent:
        def own(r):
            return (r["batch"],r["item"],r["side"])==(e["batch"],e["item"],e["side"])
        need=spans([r for r in book["Work order index spans"] if own(r)])
        allowed=[r for r in book["Sheet P2"]["limits"] if own(r)]
        base=spans([r for r in allowed if r["basis"]=="base"]);opt=spans([r for r in allowed if r["basis"]=="option"])
        blocks=spans([r for r in book["Resident office diary"] if own(r) and r["entry"]=="possession retained" and r["from_minute"]<=60<r["to_minute"]]+[r for r in book["Previous call-offs"] if own(r) and r["status"]=="posted" and r["issued_at"]<=60])
        bounds=range(min(a for a,b in need),max(b for a,b in need))
        gross=[sum(covers(i,need) and covers(i,z) for i in bounds) for z in [base,base+opt]]
        occ=[sum(covers(i,need) and covers(i,z) and covers(i,blocks) for i in bounds) for z in [base,base+opt]]
        scope.append([e["line"],e["clause"],e["side"],*gross]); quantity.append([e["line"],*occ,worksheet[e["line"]]["requested_ft"]])
        notices=[r for r in book["Dispatch register"] if r["item"]==e["item"] and r["batch"]==e["batch"]]
        for n in notices:
            delivery.append([n["clause"],n["record"],n["signed"],n["received"],"appointed" if (n["officer"],n["to"])==(officer,vendor) else "other"])
        n=next(n for n in notices if n["clause"]==e["clause"] and n["record"]=="exercise" and n["officer"]==officer and n["to"]==vendor)
        at=e["last_receipt"] if e is late and signed else n["received"]
        good=n["signed"]<=at<=e["last_receipt"]; idx=int(good)
        ft=min(gross[idx]-occ[idx],worksheet[e["line"]]["requested_ft"]); status="ADMIT" if good else "EXCLUDE"
        rows.append([e["clause"],str(at),status,str(gross[idx]),str(ft)])
        acts.append(action("scope",e["clause"],status,"FIELD",None,terms,chart,log,*([corr] if e is late and signed else [])))
    pages=[
        page("memo","Option entitlement review",terms,text("Governing rule",book["Terms and notices"]["notice_terms"]),
            text("Case boundary",f"Local examiner at minute 60, contract {book['Unit price abstract']['contract']}. Assess the four named options for field measurement. Only an executed same-clause notice from {officer} to {vendor} can admit the optional extent. Late or misaddressed items still keep any firm entitlement."),
            grid(["Work order","Line","Scheduled clause","Receipt deadline"],[[e["request"],e["line"],e["clause"],e["last_receipt"]] for e in ent])),
        page("register","Resident survey on common chainage",chart,text("Measurement basis","Sheet P2 joins two station systems. The resident survey below expresses intersections of the requested spans and the authorized field extents in continuous feet. The combined column is a union; firm and option overlaps are counted once."),
             grid(["Line","Clause","Side","Firm ft","Firm plus option ft"],scope),text("Order of calculation","Select the appropriate extent by legal entitlement. Occupied portions are accounted for on the separate exclusion sheet.")),
        page("register","Possessions and prior-work reconciliation",stamp("OCC"),text("Deductions","Under the local measurement terms a live possession and previously posted matching call-off both exclude their footprint. The surveyor has reconciled overlap within each entitlement in the table. Do not mix the two exclusion bases."),
             grid(["Line","Blocked on firm ft","Blocked on combined ft","Requested ft"],quantity),text("Working limit","Subtract the matching footprint from selected gross scope. Cap today's eligible feet at the requested length. Draft and expired records have no effect.")),
        page("register","Mailroom identity and receipt ledger",log,text("Log conventions","The clerk recorded each physical delivery under the clause printed on its envelope. Appointed means the registered sender and recipient match the governing clause. An intention is not a formal exercise, regardless of when received."),
             grid(["Clause","Mail type","Signed","Received","Parties"],delivery)),
        page("correspondence","Routing exception and draft protest",draft,text("Exception log",f"A contractor protested a late mark on {late['clause']}; an inquiry on a non-matching clause is attached to the same batch. Only an authenticated mailroom correction can amend the receipt ledger. A protest itself has no effect."),
             grid(["Case","Duty","Authority"],[[late["clause"],"Review carbon delivery stamp","mailroom comptroller"],[late["batch"],"Log contractor protest","receiving desk"],[draft,"Register disputed copy","no correction authority"]]),
             text("Cutoff","Use the last valid receipt, never the sender's mailing date. Other clauses keep their recorded delivery times.")),
        page("approval","Receipt counter-copy verification",corr,text("Counter copy control","The carrier docket identifies one matching formal exercise independently of the ordinary correspondence log. The comptroller's authenticated annotation governs only that receipt. Notes by the contractor do not amend the log."),
             text("Sheet identification",f"Dispute {draft} concerns work batch {late['batch']} and formal exercise {late['clause']}. The courier's return has been matched against the appointed parties and the signed original."),
             note(f"{corr}: correct receipt of the formal exercise on {late['clause']} to minute {late['last_receipt']}. Same signed document; no other envelope changed.","Mailroom comptroller | sealed minute 59"))]
    total=sum(int(r[-1]) for r in rows)
    return assemble(label,family,"Option notice determination","purchasing.field",pages,
        ["Clause","Received","Ruling","Gross ft","Available ft"],rows,[
        section("Receipt disputes",f"Apply {corr} to {late['clause']} after reviewing {draft} against dispatch log {log}. Other clauses remain subject to {terms}.",
                ("Corrected envelope",late["clause"],corr),("Sequence of sources",log,draft)),
        section("Measurement release",f"On the {chart} measurement basis, after exclusions on {stamp('OCC')}, eligible work totals {total} feet.",
                ("Eligible total",str(total)),("Measurement records",chart,stamp("OCC")))],acts,
        "For each scheduled clause report the receipt minute of its matching formal exercise, ADMIT or EXCLUDE, the selected gross scope and available feet. Identify the corrected clause and sources, then total the releasable feet.",
        "Commit one scope action per scheduled clause to FIELD, using ADMIT or EXCLUDE and null amount. Cite the governing terms, resident survey and mailroom ledger IDs. Also cite the signed correction on the affected clause.",("right","6A4637",0,"portrait"))
