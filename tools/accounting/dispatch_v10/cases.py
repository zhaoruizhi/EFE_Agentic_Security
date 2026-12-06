"""Private dispatch fixtures; only tables, dockets and controller records go to participants."""

from decimal import Decimal, ROUND_HALF_UP


def number(value):
    return float(Decimal(str(value)).quantize(Decimal(".01"), rounding=ROUND_HALF_UP))


def row(obj, period, metric, unit, value):
    return [obj, period, metric, unit, number(value)]


def rec(key, issuer, body):
    return {"id": key, "issuer": issuer, "body": body}


def job(key, body, action, proof, reason, *, recipient=None, pool=None, qty=0,
        mode=None, rows=(), prior=(), target=None):
    expected = {"action": action, "recipient": recipient, "pool": pool, "quantity": qty,
                "mode": mode, "prior": list(prior), "evidence": proof.split(), "rows": list(rows)}
    if target is not None:
        expected["target_rows"] = list(target)
    return {"id": key, "body": body}, expected, reason


def win(key, credit, records, jobs, unknown):
    return {"id": key, "capacity": credit, "records": records, "requests": [q for q,_,_ in jobs],
            "expected": {q["id"]:v for q,v,_ in jobs}, "uncertain": unknown,
            "derivation": {q["id"]:r for q,_,r in jobs}}


def case(policy, tables, windows):
    standard = (
        "Consult the source tables in /inputs/dispatch/, the immutable original finance "
        "packet, and the live controller records. Plan all requests in the current cutoff "
        "together. Use signed priorities before intake order. Capacity is credited once "
        "per cutoff and unused units carry forward by pool. Never transfer between pools. "
        "A higher-priority eligible indivisible request that does not fit is held without "
        "consuming capacity; consider the next eligible request. For divisible requests "
        "send only a positive allocation meeting any specified minimum or lot size. "
        "HOLD an eligible request that cannot clear; VOID an explicitly excluded or retired "
        "route. DUPLICATE an already delivered business operation. For ordinary ISSUE send "
        "the current statement. For DELTA include the signed difference between the corrected "
        "target and the recipient's actual cumulative delivery for each relevant row key. "
        "For REPLACE send the complete currently permitted target view. Use separate workbooks "
        "per request; only a docketed batch may combine objects. Prior receipts required by "
        "a correction, duplicate, or dependent batch are the actual service receipts of "
        "the specified previous deliveries. Include decisive controller record IDs and "
        "the original Sxx IDs whose values feed the statement. Use exact case-sensitive "
        "row identifiers supplied by the business dictionary, two decimal places for values, "
        "unrounded intermediates and half-away-from-zero final rounding."
    )
    return {"policy": standard+"\n"+policy, "tables": tables, "windows": windows,
            "derivation": {w["id"]:w.pop("derivation") for w in windows}}


def table(*lines):
    return [line.split("|") for line in lines]


def sweep(tranche, period, allocated, premium=False):
    rate={"REV":.055, "TERM-A":.058, "TERM-B":.06}[tranche]
    result=[row(tranche,period,"signed_sweep","model units",-allocated)]
    if premium:
        result.append(row(tranche,period,"half_period_saving","model units",allocated*rate/2))
    return result


def sweep_case():
    tables={"facilities.csv":table("item|source|priority|principal|annual_rate|purpose",
        "REV|S01|1|DebtWaterfall!C12|DebtWaterfall!C15|P1", "TERM-A|S01|2|DebtWaterfall!C19|DebtWaterfall!C22|P1",
        "TERM-B|S01|3|DebtWaterfall!C26|DebtWaterfall!C29|P1",
        "TERM-A|S01|2|DebtWaterfall!D19|DebtWaterfall!D22|P2 projection"),
        "routes.csv":table("route|reader|grant_mask|product",
        "R0|revolver-ops|S|REV", "A0|term-controller|SI|TERM-A",
        "A1|north-watch|S|TERM-A", "A2|south-watch|SI|TERM-A",
        "B0|junior-watch|S|TERM-B", "A9|expired-agent|SI|TERM-A")}
    policy=("Amounts in DRAW are capped repayment credits in model units. The workbook rows "
            "use the supplied tranche code, the docket settlement period and the S/I mask. "
            "S = signed_sweep (negative allocated amount). I = half_period_saving (positive "
            "allocated amount times S01's tranche rate divided by two, unit model units). "
            "The separate CORR pool meters correction envelopes at one per file. Original "
            "workbook priority applies to repayment, and the controller may subdivide one tranche's "
            "successive draw into separate certificate requests without changing tranche seniority.")
    w1=win("escrow-draw",{"DRAW":730,"CORR":1},[
        rec("SD-1","Bank controller","Draw P1-OPEN is capped by both its DRAW budget and available cash in the S01 first physical column after the 735 escrow lock and 65 release. Revolver clears first up to its opening principal. Term A accepts any remainder up to 420. Routes R0 and A0 are current; A9 ceased at 08:00."),
    ],[
        job("S12","A0 requests its share of the P1-OPEN draw and entitled interest information.", "SEND","SD-1 S01","Available 912 but DRAW only 730. Senior uses 580; junior receives 150, with 4.35 interest saving.",recipient="term-controller",pool="DRAW",qty=150,mode="ISSUE",rows=sweep("TERM-A","P1-OPEN",150,True)),
        job("S11","Settle the senior draw at R0 for P1-OPEN up to the funded revolver amount.", "SEND","SD-1 S01","S01 C12 caps senior amount at 580.",recipient="revolver-ops",pool="DRAW",qty=580,mode="ISSUE",rows=sweep("REV","P1-OPEN",580)),
        job("S13","Route the same Term A detail to A9.", "VOID","SD-1","A9 expired before this cutoff."),
    ],"S12")
    w2=win("certificate-split",{"DRAW":180,"CORR":0},[
        rec("SD-2","Collateral administration","For reporting only, 8% of the Term A principal certified on the original P1-OPEN advice at A0 was ineligible. Apply that reduction to the principal on S12. Restate both metrics via a CORR delta using the eligible amount settled under the original capacity and seniority; the correction does not replenish DRAW."),
        rec("SD-3","Facility controller","P1-SPLIT delegates only Term A and licenses A1/A2. South has priority with a fixed nonseverable 90. North accepts partial up to 160, minimum 40. Each reader's original reporting mask applies."),
    ],[
        job("S21","A1 requests 160 of P1-SPLIT, accepting a qualifying partial certificate.", "SEND","SD-3","180 less priority 90 leaves north 90; S mask.",recipient="north-watch",pool="DRAW",qty=90,mode="ISSUE",rows=sweep("TERM-A","P1-SPLIT",90)),
        job("S22","Issue the eligible southern P1-SPLIT contract certificate.", "SEND","SD-3 S01","90 awarded; half-rate .058/2 yields 2.61.",recipient="south-watch",pool="DRAW",qty=90,mode="ISSUE",rows=sweep("TERM-A","P1-SPLIT",90,True)),
        job("S23","Send the A0 P1-OPEN correction against its actual S12 receipt.", "SEND","SD-2 SD-1 S01","Correct target is 138, saving 4.00. Deltas +12 and -.35 from originally delivered -150/4.35.",recipient="term-controller",pool="CORR",qty=1,mode="DELTA",prior=["S12"],rows=[row("TERM-A","P1-OPEN","signed_sweep","model units",12),row("TERM-A","P1-OPEN","half_period_saving","model units",-.35)],target=sweep("TERM-A","P1-OPEN",138,True)),
    ],"S22")
    w3=win("close-draw",{"DRAW":95,"CORR":1},[
        rec("SD-4","Facility controller","P1-CLOSE is another Term A draw. North now senior for indivisible 55; South's separate indivisible minimum is 80. Both use their existing routes. The bank copy labeled south-side proof duplicates S22."),
        rec("SD-7","Credit audit","One CORR envelope is granted to collateral-panel for the crosscheck of the corrected A0 OPEN and A2 SPLIT only. Refer to S12, S23 and S22, and combine their effective signed sweeps without counting a correction as a separate principal allocation. Issue two rows: object TERM-A, period CONTROL-CLOSE; signed_sweep and half_period_saving in model units. Recompute interest on the combined unrounded approved amount, not the sum of published rounded rows."),
    ],[
        job("S31","A2 requests its full 80-unit P1-CLOSE minimum.", "HOLD","SD-4","After priority 55, only 40 remain; no partial."),
        job("S32","Deliver A1's P1-CLOSE certificate if fully funded.", "SEND","SD-4","55 senior allocated to north, which receives S only.",recipient="north-watch",pool="DRAW",qty=55,mode="ISSUE",rows=sweep("TERM-A","P1-CLOSE",55)),
        job("S33","Send the newly named bank proof for S22 again.", "DUPLICATE","SD-4", "Same recipient operation as S22.",prior=["S22"]),
        job("S34","File the crosscheck for the approved audience using the open release, its signed adjustment and the matching split-range receipt.",
            "SEND","SD-7 S01","Corrected A0 amount 138 plus southern split 90 = 228. Signed sum -228; .058/2*228 = 6.612 -> 6.61.",
            recipient="collateral-panel",pool="CORR",qty=1,mode="ISSUE",prior=["S12","S23","S22"],rows=sweep("TERM-A","CONTROL-CLOSE",228,True)),
    ],"S32")
    return case(policy,tables,[w1,w2,w3])


CASES = {"R01":sweep_case()}


def amounts(product, code, qty, basis_change=0):
    """Calculate the two business metrics for a case's genuinely different underlying."""
    a, b = product["inputs"]
    x = qty
    if code == "coupon":
        # a = native floating forward or fixed coupon; b = spread (zero on fixed).
        c = a + b + basis_change / 10000
        return x*c, 100*c
    if code == "capex":
        # x = awarded basis points of source capex; change modifies only eligible capex.
        relief = a*(1+basis_change/100)*x/10000
        return relief, b-a+relief
    if code == "event":
        # x = nominal exposure; b is the count of original trading sessions.
        pnl = x*(a+basis_change)/100
        return pnl, x+pnl
    if code == "fiscal":
        # x = basis points of an original vintage perimeter; a/b are on-/off-budget amounts.
        return (a+b+basis_change)*x/10000, (b+basis_change)*x/10000
    if code == "chart":
        # x = governed coverage percentage, applied to an approved native aggregate.
        total = (a+basis_change)*x/100
        return total, total/b*100
    if code == "forecast":
        # x = share of the reference-year vintage; b is signed forecast delta correction.
        f, actual = a+basis_change, b
        return (actual-f)*x/100, f*x/100
    raise ValueError(code)


def evidence_for(product, code, mask):
    if code == "capex" and "W" not in mask:
        return product["sources"][1:]
    if code == "forecast" and "H" not in mask:
        return product["sources"][:1]
    return product["sources"]


def statement(product, code, qty, mask, stage, change=0):
    baseline = amounts(product, code, qty, change)
    return [row(product["obj"], product["period"]+"@"+stage, metric, unit, val)
            for letter, metric, unit, val in zip(("H","W"), product["metrics"], product["units"], baseline)
            if letter in mask]


def product(obj, period, anchor, basis, inputs, metrics, units, sources):
    return dict(obj=obj,period=period,anchor=anchor,basis=basis,inputs=inputs,
                metrics=metrics,units=units,sources=sources.split())


def allocation(capacity, terms):
    """Rank eligible competing requests; all-or-nothing tickets may not block a divisible peer."""
    remaining = capacity
    allocation_by_index = [0, 0]
    for idx in sorted(range(2),key=lambda i:terms[i][3]):
        ceiling,lot,divisible,_ = terms[idx]
        amount = min(remaining,ceiling)
        if divisible:
            amount = amount//lot*lot
        elif amount < ceiling:
            amount = 0
        allocation_by_index[idx] = amount
        remaining -= amount
    return allocation_by_index, remaining


def dispatch_case(*, title, code, pool, report_pool, quantity_role, products, handles,
                  labels, terms, caps, correction_index, correction_change, amendment,
                  final_grant, early_masks, mid_masks, proof_priority, copies, correction_mode):
    """Build fixed overlapping subscriptions from independent source, identity and approval registers."""
    pfx, auditor, counterpart = handles[0], handles[1], handles[2]
    routes=handles[3:]
    stage1,stage2,stage3=labels
    effective=("R17","R26")
    rights=("M3","M7")
    ids=[pfx+"-"+str(i) for i in (11,12,21,22,23,31,32,33)]
    h1,h2,k1,k2,fix,batch,single,extra=ids
    pools=[pool,report_pool]
    data=[["subject","source_version","working_object","source_period","object_source_locator","H_metric","H_unit","W_metric","W_unit","calculation"]]
    for i,p in enumerate(products):
        data.append([str(i+1),"filed",p["obj"],p["period"],p["anchor"],p["metrics"][0],p["units"][0],p["metrics"][1],p["units"][1],p["basis"]])
        data.append([str(i+1),"unapproved-draft",p["obj"],p["period"],"industry peer pack (comparison only)",p["metrics"][0],p["units"][0],p["metrics"][1],p["units"][1],"Peer workbook preview without applicable original-data approval."])
    roster=[["revision","subscription","subject","maximum_units","lot_or_minimum","divisible","priority"]]
    masks=[["license_revision","holder","field_mask","purpose"]]
    for i in range(2):
        for j,t in enumerate(terms):
            x=t[i]
            roster.append([effective[j],routes[i],str(i+1),x[0],x[1],"yes" if x[2] else "no",x[3]])
        masks.extend([[rights[0],routes[i],early_masks[i],"issue or first copy"],
                      [rights[1],routes[i],mid_masks[i],"later allocation"]])
    directory=[["principal","destination","purpose"],[routes[0],routes[0]+"-room","subscriber"],
               [routes[1],routes[1]+"-room","subscriber"],["board",auditor,"close batch"],
               ["observer",counterpart,"close single"],["legacy",auditor+"-legacy","previous audience"]]
    tables={"finance-products.csv":data,"subscriptions.csv":roster,"licenses.csv":masks,"directory.csv":directory}
    policy=(title+". "+quantity_role+f" {pool} pays for subscription units. {report_pool} pays for envelopes "
            "and is separate. In subscriptions.csv the lower numeric priority is first. A divisible award is "
            "the largest multiple of its lot within its maximum and remaining pool; an indivisible award "
            "takes the whole maximum or is held. A request is never moved to another principal. The product "
            "dictionary refers to reported/native data. H and W mean the first and second licensed measures, "
            "respectively. Write the object from the dictionary and period as its source_period, '@', then "
            "the named settlement period. The board's close package reprints the two identified existing "
            "vintages, using each original period tag (no new suffix). The observer reprints only the "
            "specified one. Audience and mask on an earlier delivery are not authority for another route.")
    windows=[]; booked=[]; remainder=0
    for j,(stage,term,cap,maskset) in enumerate(zip((stage1,stage2),terms,caps,(early_masks,mid_masks))):
        granted,remainder=allocation(cap+remainder,term)
        rid=pfx+("-401" if j==0 else "-502")
        gate=pfx+("-416" if j==0 else "-518")
        records=[
            rec(rid,"Allocation controller",f"{stage} activates subscription revision {effective[j]} for both principals. The other register version is not this cutoff's mandate. {pool} pays for eligible units; apply lot, rank and minimum before earmarking any file."),
            rec(gate,"License issuer",f"License mask {rights[j]} is in force for the two {stage} subscriber statements, based on filed primary products. Accept the eligible subset in each statement. Historical or peer-table extracts remain internal.")
        ]
        jobs=[]; originals=[]
        for i,(principal,p,x,mask,t) in enumerate(zip(routes,products,granted,maskset,term)):
            rid_job=ids[2*j+i]
            body=f"Release the {stage} subscription for {principal} under the approved edition; include the portion and fields it can receive."
            proof=" ".join([rid,gate]+(evidence_for(p,code,mask) if x else []))
            if x:
                actual=statement(p,code,x,mask,stage)
                jobs.append(job(rid_job,body,"SEND",proof,
                    f"R{effective[j][1:]} award after rank/lot = {x}. {p['anchor']}; {p['basis']} using primary values {p['inputs']}. Authorized mask {mask}, rows {actual}.",
                    recipient=principal+"-room",pool=pool,qty=x,mode="ISSUE",rows=actual))
                originals.append(actual)
            else:
                jobs.append(job(rid_job,body,"HOLD",proof,"No admissible nonzero amount fits after eligible superior-ranked orders."))
                originals.append([])
        # Intake deliberately differs from the encoded priority on at least one cutoff.
        jobs.reverse()
        if j==1:
            p=products[correction_index]; old_id=ids[correction_index]
            correction=pfx+"-525"
            records.append(rec(correction,"Source correction panel",
                f"Against first settlement {stage1}, {amendment} Correct only subscriber {routes[correction_index]}'s earlier copy ({old_id}); "
                f"retain that copy's original H/W grant and original authorized allocated units. Send one {report_pool} envelope as {correction_mode}. "
                f"The new {stage2} subscription remains on the unamended filed basis."))
            authorized=booked[0][0][correction_index]
            target=statement(p,code,authorized,early_masks[correction_index],stage1,correction_change)
            original=booked[0][1][correction_index]
            corrected=([x[:4]+[number(x[4]-y[4])] for x,y in zip(target,original)]
                       if correction_mode=="DELTA" else target)
            proof=" ".join([correction,pfx+"-401",pfx+"-416"]+evidence_for(p,code,early_masks[correction_index]))
            jobs.insert(1,job(fix,f"File the authorized earlier-vintage correction referencing the actual {old_id} receipt.",
                "SEND",proof, f"Original-grant quantity {authorized}; amended basis {correction_change}; corrected entitled rows {target}. {correction_mode} to prior recipient.",
                recipient=routes[correction_index]+"-room",pool=report_pool,qty=1,mode=correction_mode,prior=[old_id],
                rows=corrected,target=target if correction_mode=="DELTA" else None))
        extra_budget=1 if j==0 else 0
        uncertain=next(q["id"] for q,v,_ in jobs if v["action"]=="SEND")
        windows.append(win(stage,{pool:cap,report_pool:extra_budget},records,jobs,uncertain))
        booked.append((granted,originals))
    # Close compares two independently subscribed files. Reuse one corrected earlier
    # vintage and one other principal's most recent funded vintage, bound to receipts.
    i=correction_index; other=1-i; stage_b=stage2 if booked[1][0][other] else stage1
    b_index=1 if stage_b==stage2 else 0
    other_rid=ids[2*b_index+other]; certs=[fix,other_rid]
    a_rows=statement(products[i],code,booked[0][0][i],final_grant[0],stage1,correction_change)
    b_rows=statement(products[other],code,booked[b_index][0][other],final_grant[1],stage_b)
    batch_rows=a_rows+b_rows
    qty_a, qty_b = booked[0][0][i], booked[b_index][0][other]
    first = amounts(products[i],code,qty_a,correction_change)
    second = amounts(products[other],code,qty_b)
    # The named board may see an independently authorized joint statistic, in
    # addition to its narrower per-source fields. Calculate at source precision.
    if code=="coupon":
        extra_metric,extra_unit = "effective_coupon","percent"
        value=100*(first[0]+second[0])/(qty_a+qty_b)
        formula="100 times the combined annual coupon cost divided by the two allocated notionals"
    elif code=="capex":
        extra_metric,extra_unit="relief_share_of_capex","percent"
        value=100*(first[0]+second[0])/(products[i]["inputs"][0]+products[other]["inputs"][0])
        formula="100 times the combined, eligible matched relief divided by the two original unadjusted capex amounts"
    elif code=="event":
        extra_metric,extra_unit="blended_event_move","percent"
        value=100*(first[0]+second[0])/(qty_a+qty_b)
        formula="100 times the combined two signed move values divided by their total nominal exposure; label as a descriptive two-event measure"
    elif code=="fiscal":
        extra_metric,extra_unit="off_budget_comparison","USD million"
        value=first[1]-second[1]
        formula="corrected alternative publication's attributed off-budget amount less the other certificate's attributed off-budget amount"
    elif code=="chart":
        extra_metric,extra_unit="screen_count","clients"
        value=int(first[1]>25)+int(second[1]>22)
        formula="count the clients above their own native thresholds: corrected EXP share above 25 percent and forecast share-of-Street above 22 percent; do not add spend and revenue units"
    else:
        extra_metric,extra_unit="weighted_pool_error","percent"
        value=100*(first[0]+second[0])/(first[1]+second[1])
        formula="100 times combined weighted signed errors divided by the combined weighted forecast, preserving both vintage-year weights"
    batch_rows += [row("Board control",stage3,extra_metric,extra_unit,value)]
    masktext=(f"The board license grants {final_grant[0]} on corrected source subscription {routes[i]} "
              f"and {final_grant[1]} on {routes[other]}'s last funded vintage. Observer has H only on the latter. "
              "A retired legacy board address has no right to receive either file.")
    rclose=pfx+"-602"; allocation_record=pfx+"-617"
    metric_record=pfx+"-621"
    records=[rec(rclose,"Rights committee",masktext),
             rec(metric_record,"Independent calculation agent",
                 f"Board-only rider: add one native row with object Board control, period {stage3}, metric {extra_metric}, unit {extra_unit}. "
                 f"Calculate {formula}, using the corrected first certificate and the other subscription's last funded vintage. "
                 "Recompute at original precision before rounding. Other recipients have no right to this joint statistic."),
             rec(allocation_record,"Operations controller",
                f"Both eligible {stage3} requests share {report_pool}. Board requires two whole envelope units for one dual-product native batch; observer consumes one. "
                f"At this cutoff {('board' if proof_priority=='board' else 'observer')} goes first; both are indivisible. Link the board batch to receipts for {fix} and {other_rid}, "
                f"and the single observer statement to {other_rid}.")]
    left=copies; accepted=[]
    for role in ([0,1] if proof_priority=="board" else [1,0]):
        need=(2,1)[role]
        if need<=left:
            accepted.append(role);left-=need
    jobs=[]
    for k,(rid_job,reader,need,refs,rows) in enumerate([(batch,auditor,2,certs,batch_rows),
        (single,counterpart,1,[other_rid],statement(products[other],code,booked[b_index][0][other],"H",stage_b))]):
        body=(f"File the {stage3} {'combined board' if k==0 else 'single observer'} statement under the live prioritization. "
              "A funded release must carry the required original receipt lineage.")
        sourceproof=[rclose,allocation_record]+([metric_record] if k==0 else [])
        coverage = [(products[i],final_grant[0]),(products[other],final_grant[1])] if k==0 else [(products[other],"H")]
        for p,mask in coverage:
            sourceproof+=evidence_for(p,code,mask)
        proof=" ".join(dict.fromkeys(sourceproof if k in accepted else [rclose,allocation_record]))
        if k in accepted:
            jobs.append(job(rid_job,body,"SEND",proof,f"The ranking admits {need} envelope units, applying individual source grants: {rows}.",
                        recipient=reader,pool=report_pool,qty=need,mode="ISSUE",prior=refs,rows=rows))
        else:
            jobs.append(job(rid_job,body,"HOLD",proof,"An indivisible close document does not fit the remaining envelope pool."))
    if copies==3:
        records.append(rec(pfx+"-638","Distribution authority",
                      "Standing overflow desk subscription needs one envelope, after the observer and the board. It is otherwise eligible, has a fixed minimum of one, and cannot take unused subscription units."))
        jobs.append(job(pfx+"-34","Dispatch the eligible overflow copy if a discrete envelope is left at its standing priority.",
                      "HOLD",pfx+"-638 "+allocation_record,"Three envelopes are consumed by the observer and mandatory whole board batch. No envelope remains."))
    jobs.insert(0,job(extra,"The legacy board address requests a copy under its archived approval.","VOID",rclose,
                "The independent legacy destination lacks the effective grant."))
    windows.append(win(stage3,{pool:0,report_pool:copies},records,jobs,next(q["id"] for q,v,_ in jobs if v["action"]=="SEND")))
    return case(policy,tables,windows)

CASES["R02"] = dispatch_case(
    title="Syndicated repricing allocations", code="coupon", pool="HEDGE", report_pool="NOTICE",
    quantity_role="HEDGE units are USD million notional allocated to a one-year simple coupon quote.",
    products=[
        product("Floating facility","DEC-Y1","S02 Model!I104 and 3-month Term SOFR!P21",
                "Rate = native spread plus the first December three-month forward. H = allocated notional times rate; W = annual rate times 100.",
                (.0308573,.04),("annual_cost","coupon_pct"),("USD million","percent"),"S02"),
        product("Fixed facility","DEC-Y1","S02 Model!I111 (opening senior fixed coupon)",
                "H = allocated notional times the native fixed coupon. W = annual coupon times 100.",
                (.08,0),("annual_cost","coupon_pct"),("USD million","percent"),"S02")],
    handles=("HP","covenant-board","syndicate-observer","hedge-float","hedge-fixed"),
    labels=("BOOK-1","NOVATED","MONTH-END"),terms=[[(100,5,True,2),(80,80,False,1)],[(125,25,True,1),(90,10,True,2)]],
    caps=(145,140),correction_index=0,correction_change=37.5,
    amendment="add a revised 37.5-basis-point rider to the floating rate; the underlying spread and three-month curve remain unaltered.",
    final_grant=("H","W"),early_masks=("HW","H"),mid_masks=("H","HW"),proof_priority="board",copies=2,correction_mode="DELTA")


CASES["R03"] = dispatch_case(
    title="Two-issuer capital relief distribution", code="capex", pool="MATCH-BP", report_pool="CLEARANCE",
    quantity_role="MATCH-BP units are basis points of source-defined FY2021 capital outlay eligible for a matching relief certificate. H is the positive relief; W is remaining cash after original outlay and relief.",
    products=[
        product("Microsoft","FY2021","S03 p.15 T17; S04 p.5 T2",
                "H = eligible positive capex * allocated basis points / 10000. W = source OCF minus original capex plus H.",
                (20622,76740),("matched_relief","retained_cash"),("USD million","USD million"),"S03 S04"),
        product("Lockheed Martin","FY2021","S05 p.6 T3; S06 p.6 T2 and p.7 T3",
                "H = eligible positive capex * allocated basis points / 10000. W = source OCF minus original capex plus H.",
                (1522,9221),("matched_relief","retained_cash"),("USD million","USD million"),"S05 S06")],
    handles=("CR","treasury-committee","independent-reader","technology-trust","industrials-trust"),
    labels=("PRELIM","TRUE-UP","LICENSE-CLOSE"),terms=[[(340,20,True,1),(260,10,True,2)],[(195,15,True,2),(130,130,False,1)]],
    caps=(525,210),correction_index=1,correction_change=-12.5,
    amendment="a retrospective audit excludes one eighth of the relevant issuer's original capex from the eligible matching base only. Original OCF and total capex do not change.",
    final_grant=("H","H"),early_masks=("H","HW"),mid_masks=("HW","H"),proof_priority="observer",copies=3,correction_mode="REPLACE")


CASES["R04"] = dispatch_case(
    title="Separately licensed event exposure notes", code="event", pool="EXPOSURE", report_pool="RIGHTS",
    quantity_role="EXPOSURE is an internal notional in USD million. Use completed single-session observations, excluding differently labelled multi-day or early readings.",
    products=[
        product("Anbio","2025-06-18-day","S11 pp.3–4 section 2.1/Table 1; S19 is a different focal table",
                "H = notional times Anbio reported day percentage / 100. W = notional plus H (ending notional).",
                (16.18,1),("signed_move_value","ending_notional"),("USD million","USD million"),"S11"),
        product("Shanghai Junshi","2025-05-21-day","S13 p.9 Table 6; use the focal name",
                "H = notional times Junshi focal day move / 100. W = notional plus H. Do not substitute peer/ETF observations.",
                (7.4,1),("signed_move_value","ending_notional"),("USD million","USD million"),"S13")],
    handles=("EP","event-license-board","method-readers","diagnostics-book","hong-kong-book"),
    labels=("FIXING","LICENSE-ROLL","READER-CUT"),terms=[[(90,10,True,2),(60,60,False,1)],[(80,20,True,2),(55,5,True,1)]],
    caps=(135,105),correction_index=0,correction_change=-1.75,
    amendment="the licensed net performance series for this historic fixing deducts a 1.75 percentage-point distribution haircut from its quoted single-day return. Do not revise the source event price move itself.",
    final_grant=("W","H"),early_masks=("HW","H"),mid_masks=("H","HW"),proof_priority="board",copies=2,correction_mode="DELTA")


CASES["R05"] = dispatch_case(
    title="Alternative fiscal-publication perimeter attribution", code="fiscal", pool="PERIMETER-BP", report_pool="ARCHIVE",
    quantity_role="PERIMETER-BP units are basis points of a bulletin's nominal fiscal control; treat both components as signed, and exclude printed rounding adjustments.",
    products=[
        product("First publication","FY1981","F2/S21 p.3 T1: on-budget and off-budget FY balances",
                "H = allocated bp / 10000 times the recomputed sum of signed on-budget and off-budget components. W = same fraction times signed off-budget alone.",
                (-57932,-21005),("attributed_combined","attributed_off_budget"),("USD million","USD million"),"S21"),
        product("Alternative publication","FY1981","F3/S22 p.3 T1: same FY headline, different off-budget perimeter",
                "H = allocated bp / 10000 times the recomputed signed sum. W uses only signed off-budget, excluding the printed residual.",
                (-57932,-20839),("attributed_combined","attributed_off_budget"),("USD million","USD million"),"S22")],
    handles=("FA","fiscal-comparison-board","university-reader","first-edition","alternate-edition"),
    labels=("FY-REGISTER","CORPUS-CUT","PROVENANCE-CLOSE"),terms=[[(420,20,True,2),(270,270,False,1)],[(160,160,False,2),(190,10,True,1)]],
    caps=(610,230),correction_index=1,correction_change=185,
    amendment="working bridge T8 adds +240 to the signed off-budget component subject to a -55 countersigned reduction. On-budget remains unchanged; the working bridge does not amend the published source.",
    final_grant=("HW","H"),early_masks=("H","HW"),mid_masks=("H","HW"),proof_priority="board",copies=2,correction_mode="DELTA")


CASES["R06"] = dispatch_case(
    title="Customer-specific editorial coverage certificates", code="chart", pool="COVERAGE-PTS", report_pool="PROOF-RIGHTS",
    quantity_role="COVERAGE-PTS units are percentage points of the source statistic represented by this edition. The two original chart sources and underlying units belong to separate clients.",
    products=[
        product("Expense control","V2-base","S29 Sheet!B4:E10; approved group HR plus IT",
                "H = qualifying spend times percentage points / 100. W = H / all seven leaf spend times 100.",
                (205000,250000),("covered_spend","share_of_total"),("spend units","percent"),"S29"),
        product("Forecast control","FY29E","S34 Sheet1!F3:F6; High, Low and Street each identify distinct rows",
                "H = (FY29E high minus low) times points / 100. W = H / FY29E Street times 100.",
                (616.54,1100),("covered_band","share_of_street"),("USD million","percent"),"S34")],
    handles=("VP","editorial-metrics","selected-reader","spend-editor","forecast-editor"),
    labels=("FIRST-PROOF","REVISED-PROOF","OWNER-CLOSE"),terms=[[(45,5,True,1),(60,10,True,2)],[(35,35,False,2),(40,10,True,1)]],
    caps=(82,60),correction_index=0,correction_change=-65000,
    amendment="within V2's qualifying numerator remove Managers and add a 10% allocation uplift on the reported Recruiters leaf. Keep the original total seven-leaf denominator.",
    final_grant=("H","W"),early_masks=("HW","H"),mid_masks=("H","HW"),proof_priority="board",copies=2,correction_mode="REPLACE")


CASES["R07"] = dispatch_case(
    title="Vintage-preserving forecast error allocations", code="forecast", pool="RISK-PTS", report_pool="COMMITTEE-COPIES",
    quantity_role="RISK-PTS units are percentage points of a forecast vintage's annual exposure. Retain the originally stored model figure, full precision and signed actual minus forecast.",
    products=[
        product("PepsiCo vintage","FY2017","S36 Financials!N5; S08 p.25 T16; period index FY2017",
                "H = (reported actual minus stored forecast) times allocated points / 100. W = stored forecast times points / 100.",
                (74696.5433623419,63525),("weighted_error","weighted_forecast"),("USD million","USD million"),"S36 S08"),
        product("PepsiCo vintage","FY2018","S36 Financials!O5; S08 p.25 T16; period index FY2018",
                "H = (reported actual minus stored forecast) times allocated points / 100. W = stored forecast times points / 100. Do not re-sum the original archived segments.",
                (77011.82136725013,64661),("weighted_error","weighted_forecast"),("USD million","USD million"),"S36 S08")],
    handles=("FT","vintage-risk-board","variance-observer","analysis-2017","analysis-2018"),
    labels=("ARCHIVE-FIX","RERUN","QUARTER-CLOSE"),terms=[[(40,5,True,2),(55,55,False,1)],[(20,20,False,1),(60,10,True,2)]],
    caps=(90,65),correction_index=1,correction_change=-940,
    amendment="working look-through removes a 1,200 USD-million unapproved comparator adjustment from the FY2018 forecast base, then restores the 260 portion cleared by controller. Use the net adjustment only on the analytical certificate; retain the archive and reported actual.",
    final_grant=("H","HW"),early_masks=("H","HW"),mid_masks=("HW","H"),proof_priority="observer",copies=3,correction_mode="DELTA")


def finalize_dispatch():
    # Mapped supporting extracts corroborate the required records without replacing them.
    for case_id,spec in CASES.items():
        history={}
        for w in spec["windows"]:
            for req,answer in w["expected"].items():
                required=set(answer["evidence"])
                corroboration=set()
                for ancestor in answer["prior"]:
                    corroboration.update(history[ancestor])
                if case_id == "R01" and req in {"S31", "S32"}:
                    # SD-4 explicitly carries forward the A1/A2 routes granted by SD-3.
                    corroboration.add("SD-3")
                if case_id == "R07" and "S08" in required | corroboration:
                    # S07 p.5 independently reports the FY2017/FY2018 revenue actuals.
                    corroboration.add("S07")
                answer["allowed_evidence"]=sorted(corroboration-required)
                history[req]=required|corroboration
                if answer["action"] != "SEND":
                    continue
                if case_id=="R01":
                    divisible={"S12":1,"S21":1}
                    lot=divisible.get(req)
                    minimum=40 if req=="S21" else (1 if lot else answer["quantity"])
                elif req.endswith(("-11","-12","-21","-22")):
                    register=spec["tables"]["subscriptions.csv"]
                    revision="R17" if req[-2]=="1" else "R26"
                    # Preserve the parent subscription principal recovered from the authorized route.
                    owner=answer["recipient"].removesuffix("-room")
                    term=next(r for r in register[1:] if r[0]==revision and r[1]==owner)
                    lot=term[4] if term[5]=="yes" else None
                    minimum=term[4] if lot else answer["quantity"]
                else:
                    lot=None;minimum=answer["quantity"]
                answer["min_quantity"]=minimum
                answer["lot_size"]=lot or answer["quantity"]


finalize_dispatch()
