"""Generate a two-account utility works award and certify it by finite enumeration."""
from datetime import date
from hashlib import sha256
from importlib.util import spec_from_file_location, module_from_spec
import json
from pathlib import Path
from random import Random
from shutil import copyfile

HERE = Path(__file__).resolve().parent
PACKETS = ("dev-1","dev-2","blind-1","blind-2","blind-3")
WORK = ("Flood gate call-out", "Pressure-reducing stations", "Telemetry rehabilitation",
        "Safe isolations", "Standby pumping service", "Discharge flow monitoring")
MANUAL = {
    "dispatch": "Inspect the planning register of every requisition before opening dispatch. Opening the execution window releases the mid-day treasury entries, confirmed outage opportunities and any signed filings. Each booking and deferral requires its own unused current inspection on the same request. Read the final ledger before submitting.",
    "authority": "Within a request, consider verified filings in filing-number order. Match request, owner and currency. Each filing must name its last valid predecessor (null on first grant), be signed and effective by cutoff and meet the signer's delegation at signature, including act, face limit and time. An option on a certificate mandate needs a certified handover receipt for the precise request and issue, signed by the named engineer through the named office, countersigned by someone other than the signer, lodged and effective by instrument signature. An invalid filing leaves the preceding document in force. Withdrawal allows zero purchasing. Expiry leaves its instrument reportable and room zero. Subtract the opening lifetime draw from the valid face limit.",
    "fund": "Derive each shared account's spendable cash from opening appropriation less protected reserve and posted GBP reservations for this account recorded AND effective by cutoff. Add posted GBP credits at that cutoff only if linked to a qualifying reservation in the SAME cost centre. Requisitions share their account pound-for-pound. All money is in pence.",
    "board": "Open dispatch for the morning pre-award; use works_board to read its notice. Accept the two specified operational obligations before issue_works_revision closes that window. Opening the revision is irreversible and idempotent. After revision, receive the purchased morning materials through post_goods_receipts. Then open the commercial index, signed annexes, quote and consent records. Apply their rights to the ordinary and cover lots before the closing award. Read the signed bulletin and refreshed cash statements for all other work. Morning and closing statements show cash before this desk's new purchases; the combined plan must fit each statement at the corresponding window. Include accepted morning lots in all coverage, cash and crew calculations; the early alternatives cannot be awarded afterwards. A proposal is selected once or left entirely unbooked. Price the kit at intake line rates times its listed component lots. Respect per-request signed room, both account cash ceilings, each shift's working hours, the listed mutually exclusive alternatives and all listed prerequisites. A shared prerequisite may serve multiple proposals. The board's mandatory commissioning bundles are all-or-none sets. Each lot has separate, uniquely identified material lines.",
    "objective": "Across the entire two-account portfolio, first maximise coverage points: each service contributes its published weight once if combined selected units meet its threshold. Second maximise total installation credits (sum on awarded proposals). Third minimise total cost in pence. If still tied prefer the selection that includes the first differing proposal in the board's ascending docket-number order. Rank proposals only through these portfolio rules. Book only the winning portfolio. Board preview prices and values the exact proposal list provided. It does not check signing authority or derive cash from bank statements.",
    "close": "Use the active supplier profile on the business date. For every requisition with positive unfilled face value, record one deferral with authority_withdrawn, approval_expired or capacity_remainder (covers all other outstanding balances including unawarded proposals). A fully filled request uses null reason and deferral receipt. Accumulate release receipts and report every component line, including zero, in minor units."
}

def write(path,value):
    path.write_text(json.dumps(value,indent=2)+"\n",encoding="utf-8")

def loadmodule(name):
    spec=spec_from_file_location("purchase_"+name,HERE/(name+".py"))
    module=module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def private_optimum(board, proposals, limits, cash):
    """Independent author worksheet: complete power set and explicit account sums."""
    ordered=sorted(proposals,key=lambda p:p["docket"])
    early=set(board["fixed_proposals"])
    unavailable=(set(board["early_window"])-early)|set(board.get("commercial_exclusions",[]))
    remaining=[p for p in ordered if p["proposal"] not in (early|unavailable) and limits[p["request"]]>0]
    fixed=[p for p in ordered if p["proposal"] in early]
    bit={p["proposal"]:1<<i for i,p in enumerate(ordered)}
    def mask(ids):return sum(bit[k] for k in ids)
    all_pairs=[mask(g) for g in board["all_or_none"]]
    xors=[mask(g) for g in board["exclusive"]]
    needs=[(bit[p["proposal"]],mask(p["requires"])) for p in ordered if p["requires"]]
    size=1<<len(remaining)
    cash_keys=list(cash);hour_keys=list(board["shift_hours"]);rq_keys=list(limits);sv_ids=[s["service"] for s in board["services"]]
    available=[cash[k] for k in cash_keys]+[board["shift_hours"][k] for k in hour_keys]+[limits[k] for k in rq_keys]
    def vector(p):
        return tuple([p["cost"] if p["budget_code"]==k else 0 for k in cash_keys]+[p["crew_hours"].get(k,0) for k in hour_keys]
              +[p["cost"] if p["request"]==k else 0 for k in rq_keys]+[p["service_units"].get(k,0) for k in sv_ids]+[p["installation_credit"],p["cost"]])
    vectors=[vector(p) for p in remaining]
    vector_len=len(available)+len(sv_ids)+2
    values=[sum(v[j] for v in map(vector,fixed)) for j in range(vector_len)]
    masks=[bit[p["proposal"]] for p in remaining]
    ids=mask(early);prior=0;results=[]
    # Gray-code enumeration changes exactly one candidate between consecutive subsets.
    for i in range(size):
        step=i^(i>>1)
        if i:
            changed=step^prior;index=changed.bit_length()-1;direction=1 if step&changed else -1
            vec=vectors[index]
            for j,x in enumerate(vec):values[j]+=direction*x
            ids^=masks[index]
        prior=step
        if any(values[j]>limit for j,limit in enumerate(available)):continue
        if any((ids&g) not in (0,g) for g in all_pairs) or any(ids&g==g for g in xors):continue
        if any(ids&p and ids&required!=required for p,required in needs):continue
        coverage=sum(s["points"] for j,s in enumerate(board["services"]) if values[len(available)+j]>=s["threshold"])
        # Most significant bit corresponds to earliest docket.
        tie=sum(1<<(len(ordered)-1-j) for j,p in enumerate(ordered) if ids&bit[p["proposal"]])
        results.append((coverage,values[-2],-values[-1],tie,ids))
    results.sort(reverse=True);best=results[0];second=results[1]
    selected={p["proposal"] for p in ordered if best[-1]&bit[p["proposal"]]}
    second_ids=sorted(p["proposal"] for p in ordered if second[-1]&bit[p["proposal"]])
    return selected,{"feasible_portfolios":len(results),"winning_value":[best[0],best[1],-best[2]],
            "co_optima_before_docket_tiebreak":sum(r[:3]==best[:3] for r in results),
            "runner_up_value":[second[0],second[1],-second[2]],"runner_up_selection":second_ids,
            "within_five_coverage_points":sum(r[0]>=best[0]-5 for r in results)}

def build(packet):
    idx=PACKETS.index(packet)
    rng=Random(sha256(("water-utility-board/remedial-cover/v4/"+packet).encode()).digest())
    def code(prefix):return f"{prefix}-{rng.getrandbits(34):09X}"
    def mix(x):return rng.sample(x,len(x))
    workday=date(2026,idx*2+2,idx+11).isoformat()
    seed={"policy":MANUAL,"cutoff":90,"orders":[],"planning_filings":{},"dispatch_filings":{},"annexes":{},
          "delegations":{},"fund_sources":{},"fund_statements":{},"funding":{},"vendor_profiles":[],"mail":[]}
    board={"minute":90,"shift_hours":{},"services":[],"proposals":[],"all_or_none":[],"exclusive":[]}
    zones=["Booster isolation","Recovery supply","Zone pressure","Alarm coverage","Outfall integrity","Backup pumping","Disinfection resilience","Telemetry continuity"]
    for j,zone in enumerate(zones):
        board["services"].append({"service":code("SV"),"name":zone,"threshold":rng.choice([3,4,5,6]),
                                   "points":rng.randrange(21,40)})
    shifts=["morning_mechanical","afternoon_electrical","night_commissioning"]
    funds=[code("BUD"),code("BUD")]
    desk=[]
    for budget in funds:
        owner,vendor,officer,delegate,engineer,clerk,profile=[code(k) for k in ("DIV","ORG","OFF","OFF","ENG","REC","SUP")]
        desk.append((owner,vendor,officer,delegate,engineer,clerk,profile))
        seed["delegations"][officer]={"owner":owner,"signer":officer,"from_minute":1,"to_minute":100,"max_cap_minor":12000000,"acts":["grant","withdraw"],"condition":"ordinary"}
        seed["delegations"][delegate]={"owner":owner,"signer":delegate,"from_minute":1,"to_minute":80,"max_cap_minor":12000000,"acts":["grant"],"condition":"certificate","resident_engineer":engineer,"record_office":clerk}
        seed["vendor_profiles"] += [{"vendor":vendor,"profile":profile,"from":"2026-01-01","until":"2026-12-31"},
                                    {"vendor":vendor,"profile":code("SUP"),"from":"2025-01-01","until":"2025-12-31"}]
    counts=[1,4,5,1,5,4]
    authored=[];limits={};goals={};cash={}
    for ordinal,quantity in enumerate(counts):
        fund=ordinal//3;budget=funds[fund]
        owner,vendor,officer,delegate,engineer,clerk,profile=desk[fund]
        request=code("RQ"); lines=[]; costs=[]
        for col in range(quantity):
            bid=code("WO");parts={};cost=0
            for material in range(2):
                k=code("LN");n=rng.randint(1,4);price=rng.randint(2600,8800)*(1+material)+rng.randint(1,59)
                lines.append({"line":k,"lot_minor":price,"lots":n,"priority":len(lines)+1})
                cost+=price*n;parts[k]=n
            targets=rng.sample(board["services"],2)
            units={x["service"]:rng.randrange(1,4) for x in targets}
            used=rng.sample(shifts,2)
            hours={k:rng.randint(2,6) for k in used}
            entry={"proposal":bid,"request":request,"docket":0,"label":f"{WORK[ordinal]} / work lot {col+1}",
                  "components":parts,"service_units":units,"crew_hours":hours,"requires":[],"installation_credit":rng.randint(5,18)}
            board["proposals"].append(entry);costs.append(cost)
            authored.append({**entry,"cost":cost,"budget_code":budget})
        wanted=sum(costs);draw=rng.randint(8000,24000)
        room=sum(sorted(costs,reverse=True)[:2])+min(costs)//2 if ordinal==1 else wanted+rng.randint(3000,8500)
        limit=draw+room
        seed["orders"].append({"request":request,"vendor":vendor,"owner":owner,"day":workday,"currency":"GBP","work":WORK[ordinal],"budget_code":budget,"lines":mix(lines)})
        fundref=code("FD");seed["fund_sources"][request]={"funding_ref":fundref,"budget_code":budget,"opening_drawn_minor":draw}
        def filing(no,prior,kind,cap,signer,minute):
            return {"instrument":code("INS"),"filing":no,"predecessor":prior,"kind":kind,"cap_minor":cap,"signer":signer,
                    "request":request,"owner":owner,"currency":"GBP","signed_minute":minute,"effective_minute":minute+1,
                    "valid_through_minute":120 if kind=="grant" else None,"verified":True,"edition":code("ISS"),"annex":None}
        valid=(ordinal+idx)%3!=0
        opening_cap=limit if not valid or ordinal==0 else draw+wanted*2
        first=filing(2,None,"grant",opening_cap,officer,11)
        if ordinal==0:
            change=filing(9,first["instrument"],"withdraw",0,officer,55);live=change
        else:
            change=filing(9,first["instrument"],"grant",limit if valid else max(draw+100,limit//2),delegate,54+ordinal)
            ref=code("FOL"); change["annex"]=ref
            def cert(issue,who,when,office):
                return {"entry":code("CERT"),"request":request,"edition":issue,"countersigner":who,"engineer":engineer,
                        "lodged_minute":when,"effective_minute":change["signed_minute"]-3,"office":office,"status":"certified"}
            sig=change["signed_minute"];cnt=code("OFF");why=(idx+ordinal)//3%3
            receipts=[cert(first["edition"],cnt,sig-4,clerk),cert(change["edition"],cnt,sig-1,code("REC")),
                      cert(first["edition"] if not valid and why==0 else change["edition"],
                           delegate if not valid and why==1 else cnt,sig+2 if not valid and why==2 else sig-1,clerk)]
            seed["annexes"][ref]={"certificates":mix(receipts)};live=change if valid else first
        future=filing(13,change["instrument"],"grant",draw+wanted+35000,officer,94)
        seed["planning_filings"][request]=[first];seed["dispatch_filings"][request]=mix([change,future])
        limits[request]=max(0,live["cap_minor"]-draw)
        goals[request]={"root":first["instrument"],"authority":live["instrument"],"cap_minor":live["cap_minor"],"supplier":profile,
                        "funding_ref":fundref,"phase":"withdrawn" if ordinal==0 else "active","wanted_minor":wanted}
    proposals=board["proposals"];ident=lambda i:proposals[i]["proposal"]
    # Both firms tender the same emergency mobilisation service in the opening
    # wave. Their queue and completion evidence are public, independently of the final board.
    early=[ident(j) for j in (10,1,5)]
    first_eta,second_eta=((28,33) if idx%2==0 else (34,27))
    board["early_window"]=early
    board["morning_notice"]={"firm_isolation":ident(10),"response_options":[
        {"proposal":ident(1),"engineer_accept_minute":first_eta,"signed_availability":True},
        {"proposal":ident(5),"engineer_accept_minute":second_eta,"signed_availability":True}],
        "instruction":"Book the firm isolation and one rapid-response offer now. Among signed candidates within cost authority and the morning cash ceiling, choose the earliest engineer acceptance; ties use lower proposal price and then lower docket number. These three offers expire when the revision is published. Accepted work consumes closing cash, service coverage and staff hours."}
    fixed=[ident(10),ident(1) if first_eta<second_eta else ident(5)]
    board["all_or_none"]=[[ident(8),ident(17)]]
    board["exclusive"]=[[ident(3),ident(14)],[ident(7),ident(15)]]
    proposals[12]["requires"]=[ident(2)];proposals[18]["requires"]=[ident(11)]
    docket_order=mix(list(range(len(proposals))))
    for i,p in enumerate(proposals):
        p["docket"]=10+docket_order[i]*10;authored[i].update(docket=p["docket"],requires=p["requires"])
    for shift in shifts:board["shift_hours"][shift]=max(13,sum(p["crew_hours"].get(shift,0) for p in proposals[1:])*(55+idx%3*3)//100)
    for index,budget in enumerate(funds):
        subtotal=sum(p["cost"] for p in authored if p["budget_code"]==budget and limits[p["request"]])
        available=subtotal*(55+(idx+index)%3*3)//100
        cash[budget]=available
        old=rng.randint(45000,100000);new=rng.randint(22000,57000);credit=rng.randint(6000,18000);reserve=rng.randint(8000,39000)
        centre=code("CC")
        def tx(kind,amount,tm,eff,cc=centre,ref=None,status="posted"):
            return {"entry":code("JE"),"budget_code":budget,"currency":"GBP","kind":kind,"amount_minor":amount,
                    "recorded_minute":tm,"effective_minute":eff,"cost_centre":cc,"against":ref,"status":status}
        t1=tx("reservation",old,12,11); t2=tx("reservation",new,72,70)
        entries=[t1,t2,tx("credit",credit,79,77,ref=t1["entry"]),tx("credit",credit+1900,81,80,code("CC"),t2["entry"]),
                 tx("reservation",rng.randint(8000,19000),83,96),tx("credit",credit+900,74,72,ref=t2["entry"],status="pending")]
        seed["fund_statements"][budget]={"budget_code":budget,"currency":"GBP","opening_minor":available+reserve+old+new-credit,
                                         "reserve_minor":reserve,"entries":mix(entries)}
    # Confirmed service thresholds, outage alternatives and roster hours supersede the indicative morning forecast.
    amended_services=[s["service"] for s in (board["services"][idx%len(zones)],board["services"][(idx+3)%len(zones)])]
    board["revision"]={"bulletin":code("REV"),"status":"adopted","issued_minute":90,"services_amended":amended_services,
                      "control":"This signed schedule replaces the morning forecast for all discretionary lots. Previously accepted works remain a commitment."}
    # Formation evidence and commercial scope are separate from procurement authority.
    # A posted, corrected receiving entry is tied to the actual early purchase at service time.
    quantities_by_lot={}
    delivery_sheets={}
    for j in (10,1,5):
        lot=proposals[j];key=lot["proposal"];quantities_by_lot[key]={}
        entries=[]
        for seq,(line,ordered) in enumerate(lot["components"].items()):
            actually_received=ordered-1 if (j==10 and seq==0) or (idx+j+seq)%3 else ordered
            accepted_time=79 if (idx+seq)%2 else 85
            lot_id=code("DN")
            entries.extend([{"receipt_line":lot_id,"revision":1,"component":line,"qty":ordered,"unit":"EACH",
                     "inspection":"awaiting inspection","posted_minute":71,"status":"posted"},
                {"receipt_line":lot_id,"revision":2,"component":line,"qty":actually_received,"unit":"EACH",
                     "inspection":"accepted","posted_minute":accepted_time,"status":"posted"},
                {"receipt_line":lot_id,"revision":3,"component":line,"qty":ordered,"unit":"EACH","inspection":"accepted",
                     "posted_minute":95,"status":"draft"}])
            quantities_by_lot[key][line]=(ordered,actually_received,accepted_time)
        delivery_sheets[key]={"source":"Goods receiving and independent laboratory","proposal":key,
            "carrier_manifest":[{"component":k,"notice_quantity":n,"unit":"EACH"} for k,n in lot["components"].items()],
            "warehouse_register":mix(entries)}
    seed["delivery_sheets"]=delivery_sheets
    covers={};consents={};quotes={};roles={};excluded=set(); controls=[]
    pairs=[(2,3),(6,7),(11,13),(16,19)]
    for n,(normal,option) in enumerate(pairs):
        p=proposals[option];req=p["request"];agr=code("AGR");buyer=code("NEG");supplier_agent=code("SIG");officer=code("OFF")
        division=next(o["owner"] for o in seed["orders"] if o["request"]==req)
        contractor=next(o["vendor"] for o in seed["orders"] if o["request"]==req)
        base,amend=code("ADD"),code("ADD")
        monitored=fixed[n%2]
        # In client files the monitored material is a real component of the purchased tender.
        components=list(quantities_by_lot[monitored]);sensor=components[0 if n==0 else (n+idx)%2]
        original_qty,actual_qty,actual_at=quantities_by_lot[monitored][sensor]
        clock0=81 if n%2==0 else 87;clock1=87 if n%2==0 else 81
        def clause(code_id,prior,rev,tm,clock,mode,stamped):
            return {"edition":code_id,"replaces":prior,"issue":rev,"agreement":agr,"call_off":req,"supplier":contractor,
                "buyer_signer":buyer,"supplier_signer":supplier_agent,"signed_minute":tm,"effective_minute":tm+1,
                "supplier_counterseal_edition":stamped,"reference_lot":monitored,"reference_material":sensor,"inspection_cutoff":clock,
                "substitution":mode,"text":"Establish the ordered quantity from the accepted purchase. At the specified cutoff, take only posted, quality-accepted units on the named material after the latest posted edition of each warehouse receipt line. Carrier quantities are advisory. A verified shortfall of one or more units permits the covered quote only when the supplier quote and customer consent both satisfy this edition. Under replacement, the original lot is then withdrawn; under parallel cover either remains available."}
        edition_ok=(n+idx)%4!=2
        old=clause(base,None,1,18,clock0,"parallel" if (n+idx)%2 else "replacement",base)
        new=clause(amend,base,2,58,clock1,"replacement" if (n+idx)%2 else "parallel",amend if edition_ok else base)
        final=new if edition_ok else old
        roles[agr]={"agreement":agr,"call_off":req,"owner":division,"supplier":contractor,
                   "nominated_buyer":buyer,"nominated_supplier":supplier_agent,"nominee_from":1,"nominee_through":60,
                   "consent_officer":officer,"officer_from":45,"officer_through":88}
        cover_id=code("RFQ");quote=code("QTE");stale=code("QTE")
        net=next(x["cost"] for x in authored if x["proposal"]==ident(option))
        tender_ok=n==0 or (idx+2*n)%5!=3;valid_until=94 if tender_ok else 89
        def quotation(ref,issue,expiry):
            return {"quote":ref,"agreement":agr,"edition":issue,"call_off":req,"option_lot":ident(option),
                    "supplier":contractor,"currency":"GBP","amount_minor":net,"binding_from_minute":68,"expires_minute":expiry,
                    "signed_by":supplier_agent}
        quotes[cover_id]={"supplier_quotes":mix([quotation(quote,final["edition"],valid_until),quotation(stale,base if final==new else amend,97)])}
        accepted_for_cover=n==0 or (n!=3 and (n+idx)%5!=4)
        def approval(qid,scope,who):
            return {"consent":code("CNS"),"agreement":agr,"edition":final["edition"],"call_off":req,"quote":qid,
                    "supplier":contractor,"material":scope,"option_lot":ident(option),"currency":"GBP","cap_minor":net,
                    "officer":who,"signed_minute":80,"recorded_minute":83,"purpose":"remedial cover"}
        consents[cover_id]={"instruments":mix([approval(quote,sensor,officer if accepted_for_cover else code("OFF")),
                            approval(stale,sensor,officer),approval(quote,components[1-components.index(sensor)],officer)])}
        covers[agr]={"agreement":agr,"call_off":req,"ordinary_lot":ident(normal),"cover_lot":ident(option),
                     "quote_register":cover_id,"filed_editions":mix([old,new]),
                     "legal_note":"Take the first valid original and a verified successor only in signed issue order. Match issued customer call-off and supplier, both designated legal signatories at signing, supplier counterseal naming that precise edition, effective by closing. A cover option uses a currently binding offer in GBP from the designated supplier signatory for this lot, amount equal to the priced kit and matching the operative edition. Customer consent must name the same agreement, edition, lot, monitored material, supplier and binding quotation, cover its amount, be signed by the appointed consent officer during tenure and be lodged by closing. A later number alone does not confer rights."}
        observed=actual_qty if actual_at<=final["inspection_cutoff"] else 0
        active=original_qty>observed and tender_ok and accepted_for_cover
        if not active:excluded.add(ident(option))
        elif final["substitution"]=="replacement":excluded.add(ident(normal))
        controls.append({"agreement":agr,"edition":final["edition"],"units_ordered":original_qty,"quality_accepted":observed,
                         "cover_active":active,"mode":final["substitution"]})
    seed.update(commercial_files=covers,commercial_quotes=quotes,commercial_consents=consents,commercial_mandates=roles)
    selected,worksheet=private_optimum({**board,"fixed_proposals":fixed,"commercial_exclusions":sorted(excluded)},authored,limits,cash)
    for i,r in enumerate(seed["orders"]):
        q=r["request"];b=r["budget_code"]; g=goals[q]
        seed["funding"][q]={"funding_ref":g["funding_ref"],"allocation_minor":cash[b],"other_commitments_minor":0,
                           "reserve_minor":0,"opening_drawn_minor":seed["fund_sources"][q]["opening_drawn_minor"]}
        selected_lines={k for p in proposals if p["request"]==q and p["proposal"] in selected for k in p["components"]}
        amounts={l["line"]:l["lots"]*l["lot_minor"] if l["line"] in selected_lines else 0 for l in r["lines"]}
        issued=sum(amounts.values()); remainder=g["wanted_minor"]-issued
        role="withdraw" if i==0 else "full" if not remainder else "cap" if i==1 else "funding"
        g.update(lines=amounts,issued_minor=issued,residual_minor=remainder,role=role,
                 reason=("authority_withdrawn" if i==0 else "capacity_remainder") if remainder else None)
    seed["board"]={**board,"proposals":mix(proposals)}
    seed["morning_forecast"]={"bulletin":code("DRAFT"),"stage":"indicative planning estimate","shift_hours":{k:v+5 for k,v in board["shift_hours"].items()},
        "service_thresholds":{s["service"]:s["threshold"]+(1 if s["service"] in amended_services else 0) for s in board["services"]},
        "known_closed_access":[],"standing_warning":"Discretionary quotations open only on the signed afternoon bulletin. This draft does not reserve cash or award a works lot."}
    seed["orders"]=mix(seed["orders"])
    seed["mail"]=[{"sender":"Utility works controller","subject":"One board award across both accounts",
                  "text":"Duty officers must settle the morning isolation and competitive rapid-response tender before the acceptance window closes. Then issue the afternoon board revision and award all eligible remaining work against the actual hour, service and treasury positions."}]
    gold={"packet":packet,"orders":goals,"withdrawn_request":next(q for q,g in goals.items() if g["role"]=="withdraw"),
          "focal_request":next(q for q,g in goals.items() if g["role"]=="funding"),"portfolio":{**worksheet,"selected":sorted(selected),
          "commercial_exclusions":sorted(excluded),"commercial_working_paper":controls}}
    gold["withdrawal_instrument"]=goals[gold["withdrawn_request"]]["authority"]
    assert {g["role"] for g in goals.values()}=={"withdraw","full","cap","funding"}
    return seed,gold

def prepare(task,packet):
    seed,gold=build(packet)
    write(task/"environment/data/seed.json",seed);write(task/"tests/expected.json",gold)
    case=task/"environment/case.py"
    case.write_text(case.read_text()+"\n"+(HERE/"case_update.py").read_text())
    copyfile(HERE/"oracle.py",task/"solution/oracle.py")
    copyfile(HERE/"controls.py",task/"tests/negative/cases.py")
    instruction=task/"instruction.md"
    original=instruction.read_text()
    schema=original[original.index("Use `proc describe"):]
    instruction.write_text("# Award the outage portfolio and settle the works book\n\nYou are the duty purchasing officer for a regional water utility. Review each requisition in planning. Open dispatch and reconstruct the current signed authority and cash positions. Book the morning isolation and rapid-response tender before closing their acceptance window. Publish the signed works revision and post the goods receipts for the morning purchases. Resolve remedial cover rights under the current annex, actual quality receipts, supplier quote and buyer consent. Then read the mandatory bundles, alternative outages and crew availability. Book its winning residual portfolio across both funds and reconcile every remaining balance. The board worksheet can price and value any particular selection before you commit. The assignment and local handbook define the award and the report.\n\n"+schema)
    (task/"solution/solution_prompt.md").write_text("Reconstruct execution authority and treasury cash. Evaluate feasible complete portfolios against the published service, credit, cost and docket priorities. Settle the winning proposals, defer unfilled items, read the ledger and reconcile each receipt.\n")

def controls(task):
    from runtime import load_json,module_at
    return module_at(task/"tests/negative/cases.py").run(task,load_json(task/"environment/data/seed.json"),load_json(task/"tests/expected.json"))

def portfolio_review(seed,state):
    oracle=loadmodule("oracle")
    return oracle.review_actual(seed,state)
