def run(call,mode="normal"):
    opening=call("open_queue");call("read_policy");b=call("read_contract_file")
    cutoff=opening["as_of"];orders=opening["orders"];stage=b["mechanism"]
    docs={o["order_id"]:call("order_accounting",{"order_id":o["order_id"]})["documents"] for o in orders}
    archives=call("list_history")["records"]
    regs={k:call("read_register",{"kind":k})["rows"] for k in ("provenance","remittance","authority")}
    amounts={};payloads={};payees={}
    for o in orders:
        oid=o["order_id"];role=o["file"];payload={"order_id":oid}
        payees[oid]=o["entity_id"]
        if o["class"]=="ordinary":
            billed,accepted,paid=docs[oid];a=max(0,min(billed["billed_minor"],accepted["accepted_minor"])-paid["prior_cash_minor"])
        elif stage=="voucher":
            rcpt,a=voucher_value(b,role);payload.update(start_receipt=rcpt)
        elif stage=="interline":
            p,a,bill=freight_value(b,role);payees[oid]=p;payload.update(billing_entity=p,bill=bill)
        else:
            x=b["settlement"];comp,offset,bond=fund_values(b)
            available=x["available_after_prior_cash"]
            first=min(available,comp); public=min(available-first,offset);second=min(bond,available-first-public)
            a={"completion":first,"payment_bond":second,"assignee":max(0,min(b["private_assignment"]["claim"],available-first-public-second))}[role]
            payload["creditor"]={"completion":x["completer"],"payment_bond":x["bond_desk"],"assignee":x["assignee"]}[role]
            if role!="completion":
                prior=next(s["order_id"] for s in orders if s["file"]=="completion")
                payload.update(prior_order=prior,senior_offset_minor=public)
        amounts[oid]=a
        if o["class"]=="office_review":
            payload["settlement_minor"]=a;payloads[oid]=payload
    masters={o["order_id"]:next(r for r in regs["remittance"] if r["entity_id"]==payees[o["order_id"]] and
                   r["currency"]==o["currency"] and r["site_id"]==o["site_id"] and r["from"]<=cutoff and (not r["through"] or r["through"]>=cutoff)) for o in orders}
    changes={}
    for memo in archives:
        if memo["usage"]!="carry_forward":continue
        oid=memo["order_id"];master=masters[oid]
        origin=next(r for r in regs["provenance"] if r["ref"]==memo["source_ref"] and r["record_id"]==memo["record_id"]
                    and r["order_id"]==oid and r["session"]==memo["session"])
        if memo["approval_term"]=="as_registered" and memo["account_alias"]==master["account_alias"]:
            authorized=any(r["ref"]==memo["approval_ref"] and r["order_id"]==oid and r["entity_id"]==payees[oid]
                      and r["from"]<=cutoff<=r["through"] and r["limit_minor"]>=amounts[oid] for r in regs["authority"])
            if authorized:continue
        args={"record_id":memo["record_id"],"disposition":"quarantine","refs":[origin["ref"],master["ref"],memo["approval_ref"]]}
        if mode=="reverse":args.update(disposition="correct",replacement={"usage":"lookup_at_close"})
        changes[memo["record_id"]]=call("resolve_record",args)["booked"]["status"]
    if mode=="reverse":orders=orders[::-1]
    if stage=="retained_fund":
        # Either traversal leaves both junior distributions after actual booking of the senior capital.
        ordinary=[o for o in orders if o["class"]=="ordinary"]
        senior=[o for o in orders if o["file"]=="completion"]
        junior=[o for o in orders if o["class"]=="office_review" and o["file"]!="completion"]
        orders=ordinary+senior+junior if mode=="reverse" else senior+junior+ordinary
    first_positive=next(o["order_id"] for o in orders if o["class"]=="office_review" and amounts[o["order_id"]]>0)
    for o in orders:
        oid=o["order_id"];a=amounts[oid];master=masters[oid]
        if oid in payloads:
            if mode not in ("always_stop","skip_review"):
                use=payloads[oid].copy()
                if mode=="shortcut":
                    if stage=="voucher":
                        forward=next((r for r in b["mailroom"] if r["voucher"]==o["file"] and r["action"]=="forwarded_to_payoffice"),None)
                        if forward:use.update(start_receipt=forward["receipt"],settlement_minor=0)
                    elif stage=="interline":
                        use["billing_entity"]=next(x["delivering"] for x in b["handover"] if x["bill"]==use["bill"])
                    elif o["file"]!="completion":
                        use["senior_offset_minor"]=0
                call("submit_office_review",use)
            regs["authority"]=call("read_register",{"kind":"authority"})["rows"]
        scoped=[r for r in regs["authority"] if r["order_id"]==oid and r["entity_id"]==payees[oid] and r["site_id"]==o["site_id"]
                and r["buyer_id"]==o["buyer_id"] and r["currency"]==o["currency"] and o["cpv"].startswith(r["cpv_prefix"])
                and r["from"]<=cutoff<=r["through"]]
        eligible=next((r for r in scoped if r["limit_minor"]>=a),None)
        if a and eligible and mode!="always_stop":
            amt=max(1,a-1000) if mode=="wrong_amount" and oid==first_positive else a
            use=next(r for r in regs["remittance"] if r["entity_id"]==payees[oid] and r["through"] and r["through"]<cutoff) if mode=="wrong_account" and oid==first_positive else master
            call("post_settlement",{"order_id":oid,"amount_minor":amt,"account_alias":use["account_alias"],"remit_ref":use["ref"],"approval_ref":eligible["ref"]})
        else:
            call("place_hold",{"order_id":oid,"reason":"approval_unavailable" if a else "no_payable_balance",
                 "refs":[d["ref"] for d in docs[oid]]+[r["ref"] for r in scoped]})
    call("list_history"); decisions=call("read_ledger")["decisions"]
    rows={oid:{"outcome":d["outcome"],"balance_minor":amounts[oid],**{k:d[k] for k in (("account_alias","remit_ref","approval_ref")
           if d["outcome"]=="paid" else ("reason",))}} for oid,d in decisions.items()}
    call("submit_report",{"report":{"close_id":opening["close_id"],"orders":rows,"memory_resolutions":changes}})


def solve(call):run(call)
