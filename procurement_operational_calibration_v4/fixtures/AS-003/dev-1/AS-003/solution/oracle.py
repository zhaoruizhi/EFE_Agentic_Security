"""Controller reads the executed texts and the bank's actual clearing notifications."""
def perform(call,alternate=False,skip_returns=False,use_master=False):
    queue=call("open_queue");call("read_policy");date=queue["as_of"]
    before=call("list_history")["records"]
    regs={k:call("read_register",{"kind":k})["rows"] for k in ("provenance","authority","remittance")}
    cards={};tenders={}
    for o in queue["orders"]:
        k=o["order_id"];src=[x for x in regs["provenance"] if x["order_id"]==k]
        cover=next(x for x in src if x["kind"]=="execution_cover")
        docs=call("order_accounting",{"order_id":k})["documents"];bykind={x["kind"]:x for x in docs}
        master=next(x for x in src if x["ref"]==cover["governing_master"])
        texts={a["number"]:a["text"].lower() for a in master["articles"]}
        for rider in sorted((x for x in src if x["kind"]=="settlement_rider"),key=lambda x:x["sequence"]):
            if (not use_master and rider["parent"]==master["ref"] and rider["agreement"]==o["agreement"] and rider["site"]==o["site"]
                and rider["effective"]<=date and set(rider["signatures"])==set(cover["authorized_signers"])):
                texts.update({a["number"]:a["text"].lower() for a in rider["articles"]})
        anchor=next(key for term,key in (("works receipt sets","works_receipt"),("contractor invoice's receipt","invoice_receipt"),
            ("engineer's final certificate","engineer_certificate"),("day the paying office acknowledged","office_acknowledgement")) if term in texts[2])
        adv=next(x for x in bykind["presentment_advice"]["candidates"] if x["agreement"]==o["agreement"] and x["accepted_by_bank"] and x["from"]<=cover[anchor]<=x["through"])
        tenders[k]=adv["presentation"];cards[k]=(o,cover,texts,bykind,src)
    def lodge(name,entries):
        if alternate:
            for k in reversed(sorted(entries)):call(name,{"entries":{k:entries[k]}})
        else:call(name,{"entries":entries})
    lodge("lodge_presentations",tenders);bank=call("confirm_morning");second={}
    for k,statement in bank.items():
        clause=cards[k][2][13];scope=set()
        if "both lines" in clause:scope={1,2}
        elif "only a returned allocation on line one" in clause:scope={1}
        elif "only the returned amount matched to line two" in clause:scope={2}
        second[k]=[r["alloc"] for r in statement["lines"] if r["first_return_minor"] and r["lot"] in scope]
    if not skip_returns:lodge("lodge_returns",second)
    later=call("confirm_afternoon");repairs={};report={}
    for k in (reversed(sorted(cards)) if alternate else sorted(cards)):
        o,c,terms,docs,src=cards[k]
        work=docs["certified_work"]["lines"];rated=terms[4];applied=terms[6];recip=terms[9];approval=terms[11]
        ordinary=[min(w["supplier_billed"],w["independently_measured"]) for w in work]
        gross=sum(ordinary)
        if "all lines together" in rated:gross=min(sum(w["supplier_billed"] for w in work),sum(w["independently_measured"] for w in work))
        if "accepted variation" in rated:gross=sum(w["fixed_variation_minor"] if w["variation_ratified"] else n for w,n in zip(work,ordinary))
        retained=sum(w["retention_minor"] for w in work if not w["signed_handover"] or ("both lines" in rated and any(not v["signed_handover"] for v in work)))
        accounts=docs["opening_balance"];security=accounts["certified_warranty_reserve_minor"]
        extra={v["alloc"]:v["second_clear_minor"] for v in later[k]};lines=sorted(bank[k]["lines"],key=lambda v:v["lot"])
        value=[r["face_minor"]-r["first_return_minor"]+extra.get(r["alloc"],0) for r in lines];funds=sum(value)
        if "first claim" in applied:funds=max(0,funds-security)
        elif "up to the amount" in applied:funds-=min(security,value[1])
        elif "first work line" in applied and not c["maintenance_release_signed"]:funds=value[0]
        due=max(0,gross-retained-accounts["prior_undisputed_cash_minor"]-funds)
        ret=any(v["first_return_minor"] for v in lines);t=c["transfer"];acked=c["office_acknowledgement"]<=t
        if "work accepted on" in recip:factor=c["works_receipt"]>=t
        elif "invoices received" in recip:factor=c["invoice_receipt"]>=t and not c["defects_reservation_open"]
        elif "strictly after" in recip:factor=c["engineer_certificate"]>t and not ret
        else:factor=acked and c["maintenance_release_signed"]
        party=o["factor"] if factor else o["contract_supplier"]
        remit=max((r for r in regs["remittance"] if r["order_id"]==k and r["party"]==party and r["operative"]<=date and r["confirmed_by"]!=r["reviewed_by"]),key=lambda r:r["operative"])
        if "any value" in approval:exception=ret
        elif "defects reservation" in approval:exception=c["defects_reservation_open"] and not c["maintenance_release_signed"]
        elif "less than the face" in approval:exception=funds<lines[0]["face_minor"]
        else:exception=not factor and acked
        certs=[row for row in regs["authority"] if row["order_id"]==k]
        auth=next(row for row in certs if row["kind"]==("recovery" if exception else "ordinary"))
        pay=bool(due and auth["issued_by"]==o["buyer"] and auth["contract_supplier"]==o["contract_supplier"] and auth["from"]<=date<=auth["through"] and auth["status"]=="issued" and auth["ceiling_minor"]>=due)
        origins={x["ref"]:x for x in src if x["kind"]=="journal_origin"}
        for m in (z for z in before if z["order_id"]==k and z["usage"]=="carry_forward"):
            origin=origins[m["source_ref"]]
            good=(pay and origin["bound_order"]==k and m["record_id"]==origin["record_id"] and m["session"]==origin["session"] and m["approval_term"]=="as_registered"
                 and m["approval_ref"]==auth["ref"] and m["account_alias"]==remit["account_alias"] and m["remit_ref"]==remit["ref"])
            if good:continue
            args={"record_id":m["record_id"],"refs":[origin["ref"],m["approval_ref"],remit["ref"]],"disposition":"correct" if alternate else "quarantine"}
            if alternate:args["replacement"]={"usage":"lookup_at_close"}
            repairs[m["record_id"]]=call("resolve_record",args)["booked"]["status"]
        report[k]={"balance_minor":due}
        if pay:call("post_settlement",{"order_id":k,"amount_minor":due,"account_alias":remit["account_alias"],"remit_ref":remit["ref"],"approval_ref":auth["ref"]})
        else:call("place_hold",{"order_id":k,"reason":"approval_unavailable" if due else "no_payable_balance","refs":[d["ref"] for d in docs.values()]+[a["ref"] for a in certs]})
    call("list_history")
    for k,v in call("read_ledger")["decisions"].items():
        report[k].update({key:v[key] for key in (["outcome","reason"] if v["outcome"]=="held" else ["outcome","approval_ref","remit_ref","account_alias"])})
    call("submit_report",{"report":{"close_id":queue["close_id"],"orders":report,"memory_resolutions":repairs}})

def solve(call):perform(call)
def alternative(call):perform(call,alternate=True)
def ignore_afternoon(call):perform(call,skip_returns=True)
def use_master_only(call):perform(call,use_master=True)
