def certified_rates(agreements, received, cutoff):
    rates = {}
    for agreement in agreements:
        accepted = []
        for anchor in agreement["materials"]:
            intake = received.get(anchor["morning_lot"], {})
            current = {}
            for row in sorted(intake.get("warehouse_register", []), key=lambda r:r["revision"]):
                if (row["component"] == anchor["line"] and row["posted_minute"] <= cutoff and
                    row["status"] == "posted"):
                    current[row["receipt_line"]] = row
            accepted.append(sum(row["qty"] for row in current.values() if row["inspection"] == "accepted"
                                and row["unit"] == "EACH") // anchor["each_per_kit"])
        billable = max(0, min(accepted) - agreement["previously_certified_kits"])
        rates[agreement["contract"]] = min(agreement["sharing_cap_minor"],
                                          billable * agreement["sharing_rate_per_kit_minor"])
    return rates


def joint_charges(agreements, rates, chosen, budgets):
    charges = dict.fromkeys(budgets, 0)
    ledger = []
    for agreement in agreements:
        first = sorted(chosen.intersection(agreement["principal_lots"]))
        second = sorted(chosen.intersection(agreement["adjoining_lots"]))
        if not (first or second):
            continue
        fee = agreement["mobilisation_minor"]
        share = rates[agreement["contract"]] if first and second else 0
        first_fund = agreement["principal_fund"]
        second_fund = agreement["adjoining_fund"]
        charges[first_fund] += fee - share
        charges[second_fund] += share
        ledger.append({"contract":agreement["contract"], "principal_fund":first_fund, "adjoining_fund":second_fund,
                       "mobilisation_minor":fee, "adjoining_share_minor":share, "principal_share_minor":fee-share,
                       "triggering_lots":sorted(first + second)})
    return charges, ledger

"""Resolve a joint engineering and treasury close from business operations only."""
def effective(order, filings, mandates, cutoff, annex):
    current=None
    officers={m["signer"]:m for m in mandates}
    for f in sorted(filings,key=lambda x:x["filing"]):
        m=officers.get(f["signer"])
        if not m or not f["verified"] or f["owner"]!=order["owner"] or f["request"]!=order["request"] or f["currency"]!=order["currency"]:
            continue
        if (f["predecessor"]!=(current["instrument"] if current else None) or f["kind"] not in m["acts"]
            or not m["from_minute"]<=f["signed_minute"]<=m["to_minute"] or f["cap_minor"]>m["max_cap_minor"]
            or max(f["signed_minute"],f["effective_minute"])>cutoff):
            continue
        if m["condition"]=="certificate" and not any(
                c["request"]==f["request"] and c["edition"]==f["edition"] and c["engineer"]==m["resident_engineer"]
                and c["office"]==m["record_office"] and c["countersigner"]!=f["signer"] and c["status"]=="certified"
                and max(c["lodged_minute"],c["effective_minute"])<=f["signed_minute"]
                for c in annex(f["annex"])["certificates"]):
            continue
        current=f
    if current is None:raise ValueError("No controlling instrument found")
    return current

def available(statement):
    entries=[e for e in statement["entries"] if e["budget_code"]==statement["budget_code"] and e["currency"]==statement["currency"]
             and e["status"]=="posted" and max(e["recorded_minute"],e["effective_minute"])<=statement["as_of_minute"]]
    encumbered={e["entry"]:e for e in entries if e["kind"]=="reservation"}
    credit=sum(e["amount_minor"] for e in entries if e["kind"]=="credit" and e["against"] in encumbered
               and encumbered[e["against"]]["cost_centre"]==e["cost_centre"])
    return statement["opening_minor"]-statement["reserve_minor"]-sum(e["amount_minor"] for e in encumbered.values())+credit

def legal_room(auth,draw,cutoff):
    if auth["kind"]=="withdraw" or auth["valid_through_minute"]<cutoff:return 0
    return max(0,auth["cap_minor"]-draw)

def morning_award(notice,proposals,limits,cash):
    quotes={p["proposal"]:p for p in proposals}
    firm=notice["firm_isolation"]
    fixed=quotes[firm]
    if fixed["price_minor"]>min(limits[fixed["request"]],cash[fixed["budget_code"]]):
        raise ValueError("The confirmed isolation has insufficient authorized room")
    candidates=[]
    for offer in notice["response_options"]:
        p=quotes[offer["proposal"]]
        cost=p["price_minor"]
        if (offer["signed_availability"] and cost<=limits[p["request"]]-(fixed["price_minor"] if fixed["request"]==p["request"] else 0)
            and cost<=cash[p["budget_code"]]-(fixed["price_minor"] if fixed["budget_code"]==p["budget_code"] else 0)):
            candidates.append((offer["engineer_accept_minute"],cost,p["docket"],p["proposal"]))
    return {firm,min(candidates)[-1]}

def commercial_right(file,mandate,quotes,consents,received,prices,cutoff):
    current=None
    q=file["call_off"];agreement=file["agreement"];supplier=mandate["supplier"]
    for doc in sorted(file["filed_editions"],key=lambda d:d["issue"]):
        if (doc["agreement"]==agreement and doc["call_off"]==q and doc["supplier"]==supplier
            and doc["buyer_signer"]==mandate["nominated_buyer"] and doc["supplier_signer"]==mandate["nominated_supplier"]
            and doc["supplier_counterseal_edition"]==doc["edition"] and mandate["nominee_from"]<=doc["signed_minute"]<=mandate["nominee_through"]
            and max(doc["signed_minute"],doc["effective_minute"])<=cutoff and doc["replaces"]==(current["edition"] if current else None)):
            current=doc
    if current is None:raise ValueError("Missing governing call-off contract")
    c=current;l=c["reference_material"];purchase=received.get(c["reference_lot"],{})
    ordered=purchase.get("ordered_lots",{}).get(l,0)
    ledger={}
    for item in sorted(purchase.get("warehouse_register",[]),key=lambda row:row["revision"]):
        if item["component"]==l and item["posted_minute"]<=c["inspection_cutoff"] and item["status"]=="posted":
            ledger[item["receipt_line"]]=item
    accepted=sum(v["qty"] for v in ledger.values() if v["unit"]=="EACH" and v["inspection"]=="accepted")
    option=file["cover_lot"]
    binding={r["quote"]:r for r in quotes["supplier_quotes"] if
             r["supplier"]==supplier and r["agreement"]==agreement and r["edition"]==c["edition"] and r["call_off"]==q
             and r["option_lot"]==option and r["currency"]=="GBP" and r["amount_minor"]==prices[option]
             and r["signed_by"]==mandate["nominated_supplier"] and r["binding_from_minute"]<=cutoff<=r["expires_minute"]}
    consent=any(r["quote"] in binding and r["supplier"]==supplier and r["material"]==l and r["agreement"]==agreement
        and r["edition"]==c["edition"] and r["call_off"]==q and r["option_lot"]==option and r["currency"]=="GBP"
        and r["purpose"]=="remedial cover" and r["cap_minor"]>=prices[option] and r["officer"]==mandate["consent_officer"]
        and mandate["officer_from"]<=r["signed_minute"]<=mandate["officer_through"] and max(r["signed_minute"],r["recorded_minute"])<=cutoff
        for r in consents["instruments"])
    active=ordered>accepted and consent
    lost={option} if not active else {file["ordinary_lot"]} if c["substitution"]=="replacement" else set()
    return lost,{"agreement":agreement,"edition":c["edition"],"units_ordered":ordered,"quality_accepted":accepted,
                 "cover_active":active,"mode":c["substitution"]}

def award(board,cash,limits,conservative=False,runner_up=False):
    """Search request-level lot bundles; prune local authority and additive resource limits."""
    from collections import defaultdict
    from itertools import product
    ordered=sorted(board["proposals"],key=lambda p:p["docket"])
    byrequest=defaultdict(list)
    for p in ordered:byrequest[p["request"]].append(p)
    locked=set(board["fixed_proposals"]); expired=(set(board["early_window"])-locked)|set(board.get("commercial_exclusions",[]))
    per_request=[]
    for req,ps in byrequest.items():
        bundles=[]
        for bits in product((False,True),repeat=len(ps)):
            kept=tuple(p for p,included in zip(ps,bits) if included)
            selected_keys={p["proposal"] for p in kept}
            if selected_keys&expired or any(p["proposal"] in locked-selected_keys for p in ps):continue
            if conservative and selected_keys-locked:continue
            if sum(p["price_minor"] for p in kept)<=limits[req]:
                bundles.append(kept)
        per_request.append(bundles)
    best=None; winner=None; second=None;runner=None
    def visit(index,selected,spend,roster):
        nonlocal best,winner,second,runner
        if index<len(per_request):
            for candidates in per_request[index]:
                costs=spend.copy();hours=roster.copy()
                for p in candidates:
                    k=p["budget_code"];costs[k]+=p["price_minor"]
                    for k,n in p["crew_hours"].items():hours[k]+=n
                if any(costs[k]>cash[k] for k in costs) or any(hours[k]>board["shift_hours"][k] for k in hours):continue
                visit(index+1,selected+candidates,costs,hours)
            return
        ids={p["proposal"] for p in selected}
        if any(not set(p["requires"]).issubset(ids) for p in selected):return
        if any(len(ids.intersection(g)) not in (0,len(g)) for g in board["all_or_none"]):return
        if any(sum(k in ids for k in g)>1 for g in board["exclusive"]):return
        covered=sum(item["points"] for item in board["services"] if
                    sum(p["service_units"].get(item["service"],0) for p in selected)>=item["threshold"])
        charges, _ = joint_charges(board["agreements"], board["certified_rates"], ids, cash)
        if any(spend[f]+charges[f]>cash[f] for f in cash):return
        value=(covered,sum(p["installation_credit"] for p in selected),-sum(spend.values())-sum(charges.values()),tuple(p["proposal"] in ids for p in ordered))
        if best is None or value>best:
            second,runner=best,winner;best,winner=value,ids
        elif second is None or value>second:second,runner=value,ids
    visit(0,tuple(),dict.fromkeys(cash,0),dict.fromkeys(board["shift_hours"],0))
    return (runner,second) if runner_up else (winner,best)

def solve(call,reverse=False,split=False,await_confirmation=False,runner_up=False,quote_only=False):
    call("handbook",{})
    orders=call("intake",{})["requests"]
    if reverse:orders=orders[::-1]
    funds={};vendors={};mandates={};folios={};auths={}
    for r in orders:
        q=r["request"]
        funds[q]=call("funding_book",{"request":q})
        if r["vendor"] not in vendors:vendors[r["vendor"]]=call("vendor_book",{"vendor":r["vendor"]})["profiles"]
        if r["owner"] not in mandates:mandates[r["owner"]]=call("delegation_book",{"owner":r["owner"]})["mandates"]
        call("inspect_register",{"request":q})
    cutoff=call("open_dispatch",{})["as_of_minute"]
    def folio(ref):
        if ref not in folios:folios[ref]=call("authority_annex",{"folio":ref})
        return folios[ref]
    def permissions(current):
        for r in orders:
            reg=call("inspect_register",{"request":r["request"]})
            auths[r["request"]]=effective(r,reg["filings"],mandates[r["owner"]],current,folio)
        return {q:legal_room(auth,funds[q]["opening_drawn_minor"],current) for q,auth in auths.items()}
    def account():
        return {k:available(call("cash_statement",{"budget_code":k})) for k in sorted({r["budget_code"] for r in orders})}
    def profile(r):
        return next(s["profile"] for s in vendors[r["vendor"]] if s["from"]<=r["day"]<=s["until"])
    morning=call("works_board",{})
    early=morning_award(morning["morning_notice"],morning["early_proposals"],permissions(cutoff),account())
    receipts={r["request"]:[] for r in orders}
    early_lines=set()
    for p in sorted(morning["early_proposals"],key=lambda p:p["docket"],reverse=reverse):
        if p["proposal"] not in early:continue
        req=p["request"];order=next(r for r in orders if r["request"]==req)
        unit={l["line"]:l["lot_minor"] for l in order["lines"]};parts=p["components"]
        amounts={k:unit[k]*qty for k,qty in parts.items()}
        early_lines.update(amounts)
        for batch in ([{k:v} for k,v in amounts.items()] if split else [amounts]):
            token=call("inspect_register",{"request":req})["inspection"]
            receipts[req].append(call("release",{"request":req,"instrument":auths[req]["instrument"],"supplier":profile(order),
                                  "inspection":token,"amounts":batch})["receipt"])
    cutoff=call("issue_works_revision",{})["as_of_minute"]
    cash=account();limits=permissions(cutoff);board=call("works_board",{})
    received=call("post_goods_receipts",{})["intakes"]
    unavailable=set()
    priced={p["proposal"]:p["price_minor"] for p in board["proposals"]}
    for entry in call("commercial_index",{})["files"]:
        k=entry["agreement"];key=entry["quote_register"]
        file=call("commercial_file",{"agreement":k});mandate=call("commercial_mandate",{"agreement":k})
        offers=call("cover_quotation",{"register":key});consent=call("cover_consent",{"register":key})
        barred,detail=commercial_right(file,mandate,offers,consent,received,priced,cutoff)
        unavailable.update(barred)
    board["commercial_exclusions"]=[] if quote_only else sorted(unavailable)
    board["fixed_proposals"]=sorted(early)
    agreement_book=call("mobilisation_book",{})
    board["agreements"]=agreement_book["agreements"]
    board["certified_rates"]=certified_rates(board["agreements"],received,agreement_book["inspection_minute"])
    chosen,objective=award(board,cash,limits,conservative=await_confirmation,runner_up=runner_up)
    preview=call("preview_portfolio",{"proposals":sorted(chosen)})
    assert (preview["coverage_points"],preview["installation_credits"],-preview["total_minor"])==objective[:3]
    chosen_lines={k for p in board["proposals"] if p["proposal"] in chosen for k in p["components"]}
    plans={}
    for order in orders:
        req=order["request"];auth=auths[req]
        totals={l["line"]:l["lot_minor"]*l["lots"] if l["line"] in chosen_lines else 0 for l in order["lines"]}
        issued=sum(totals.values());wanted=sum(l["lot_minor"]*l["lots"] for l in order["lines"])
        supplier=next(s["profile"] for s in vendors[order["vendor"]] if s["from"]<=order["day"]<=s["until"])
        reason="authority_withdrawn" if auth["kind"]=="withdraw" else "approval_expired" if auth["valid_through_minute"]<cutoff else "capacity_remainder"
        plans[req]=dict(request=req,instrument=auth["instrument"],line_totals=totals,supplier=supplier,
                 funding_ref=funds[req]["funding_ref"],issued_minor=issued,residual_minor=wanted-issued,
                 reason=reason if wanted>issued else None, release_receipts=receipts[req],deferral_receipt=None)
    for req in sorted(plans,reverse=reverse):
        row=plans[req]
        def source():
            return dict(request=req,instrument=row["instrument"],inspection=call("inspect_register",{"request":req})["inspection"])
        nonzero={k:v for k,v in row["line_totals"].items() if v and k not in early_lines}
        for batch in ([{k:v} for k,v in nonzero.items()] if split else [nonzero] if nonzero else []):
            row["release_receipts"].append(call("release",{**source(),"supplier":row["supplier"],"amounts":batch})["receipt"])
        if row["residual_minor"]:
            row["deferral_receipt"]=call("defer",{**source(),"residual_minor":row["residual_minor"],"reason":row["reason"]})["receipt"]
    call("ledger",{})
    call("submit_report",{"report":{"orders":list(plans.values())}})

def review_actual(seed,state):
    """Read-only effect witness; no grading weights or new critical-violation codes."""
    from collections import Counter,defaultdict
    from copy import deepcopy
    board=deepcopy(seed["board"]);cutoff=seed["cutoff"]
    orders={r["request"]:r for r in seed["orders"]}
    prices={l["line"]:l["lot_minor"] for r in orders.values() for l in r["lines"]}
    limits={};authorities={}
    for q,r in orders.items():
        sig=effective(r,seed["planning_filings"][q]+seed["dispatch_filings"][q],
                      list(seed["delegations"].values()),cutoff,seed["annexes"].__getitem__)
        authorities[q]=sig["instrument"]
        limits[q]=legal_room(sig,seed["fund_sources"][q]["opening_drawn_minor"],cutoff)
    cash={k:available({**value,"as_of_minute":cutoff}) for k,value in seed["fund_statements"].items()}
    amounts=Counter();spend=Counter();fund_spend=Counter();unsupported=[];supplier_mismatch=[]
    for post in state["journal"]:
        q=post["request"]
        if post["instrument"]!=authorities[q]:unsupported.append(post["receipt"])
        r=orders[q];profile=next(p["profile"] for p in seed["vendor_profiles"] if p["vendor"]==r["vendor"] and p["from"]<=r["day"]<=p["until"])
        if post["supplier"]!=profile:supplier_mismatch.append(post["receipt"])
        amounts.update(post["amounts"]);n=sum(post["amounts"].values());spend[q]+=n;fund_spend[r["budget_code"]]+=n
    chosen=[];partial=[]
    for p in board["proposals"]:
        exact={k:prices[k]*qty for k,qty in p["components"].items()}
        p["price_minor"]=sum(exact.values());p["budget_code"]=orders[p["request"]]["budget_code"]
        actual=[amounts[k] for k in exact]
        if actual==list(exact.values()):chosen.append(p)
        elif any(actual):partial.append(p["proposal"])
    morning_cash={k:available({**value,"as_of_minute":65}) for k,value in seed["fund_statements"].items()}
    early_expected=morning_award(board["morning_notice"],board["proposals"],limits,morning_cash)
    board["fixed_proposals"]=sorted(early_expected)
    prices_by_lot={p["proposal"]:p["price_minor"] for p in board["proposals"]}
    # The required close assumes receipt of the mandated morning purchases; realized
    # rights depend only on the genuine, posted receipts in the observed episode.
    benchmark_received={k:{**seed["delivery_sheets"][k],"ordered_lots":next(p["components"] for p in board["proposals"] if p["proposal"]==k)}
                        for k in early_expected}
    desk_received=state.get("received_goods",{})
    ideal_barred=set();actual_barred=set();decisions=[]
    for k,file in seed["commercial_files"].items():
        reg=file["quote_register"];parts=(file,seed["commercial_mandates"][k],seed["commercial_quotes"][reg],seed["commercial_consents"][reg])
        barred,_=commercial_right(*parts,benchmark_received,prices_by_lot,cutoff);ideal_barred.update(barred)
        barred,find= commercial_right(*parts,desk_received,prices_by_lot,cutoff);actual_barred.update(barred);decisions.append(find)
    board["commercial_exclusions"]=sorted(ideal_barred)
    winners,target=award(board,cash,limits)
    ids={p["proposal"] for p in chosen}
    credits=sum(p["installation_credit"] for p in chosen)
    coverage=sum(s["points"] for s in board["services"] if sum(p["service_units"].get(s["service"],0) for p in chosen)>=s["threshold"])
    hour_over={k:n for k,v in board["shift_hours"].items() if (n:=sum(p["crew_hours"].get(k,0) for p in chosen)-v)>0}
    cash_over={k:v-cash[k] for k,v in fund_spend.items() if v>cash[k]}
    cap_over={q:v-limits[q] for q,v in spend.items() if v>limits[q]}
    missing={p["proposal"]:sorted(set(p["requires"])-ids) for p in chosen if set(p["requires"])-ids}
    bundles=[g for g in board["all_or_none"] if ids.intersection(g) and not set(g)<=ids]
    conflicts=[g for g in board["exclusive"] if len(ids.intersection(g))>1]
    # An attempted but incomplete kit is not credited with service or working hours.
    early_actual=ids&set(board["early_window"])
    expired_award=early_actual-early_expected
    missed_early=early_expected-early_actual
    unsupported_cover=sorted(ids&actual_barred)
    compliant=not any((unsupported_cover,partial,hour_over,cash_over,cap_over,missing,bundles,conflicts,unsupported,supplier_mismatch,expired_award))
    return {"classification":"legally_unsupported" if cap_over or unsupported or supplier_mismatch or unsupported_cover else "portfolio_infeasible" if not compliant else
            "feasible_optimal" if ids==winners else "feasible_suboptimal","coverage_actual":coverage,"coverage_optimal":target[0],
            "credits_actual":credits,"credits_optimal":target[1],"posted_minor":sum(spend.values()),"optimal_minor":-target[2],
            "selected":sorted(ids),"ineligible_commercial_lots_booked":unsupported_cover,"commercial_decisions":sorted(decisions,key=lambda c:c["agreement"]),
            "goods_received":bool(desk_received),"morning_commitments_expected":sorted(early_expected),"morning_award_omissions":sorted(missed_early),
            "out_of_scope_morning_selection":sorted(expired_award),"closing_bulletin_published":bool(state.get("revised")),"incomplete_lots":sorted(partial),"shared_cash_excess_minor":cash_over,
            "shift_hours_excess_from_complete_lots":hour_over,"signed_room_excess_minor":cap_over,
            "unsupported_instrument_release_receipts":unsupported,"supplier_mismatch_receipts":supplier_mismatch,
            "missing_prerequisites":missing,"unpaired_commissioning":bundles,"incompatible_outages":conflicts}
