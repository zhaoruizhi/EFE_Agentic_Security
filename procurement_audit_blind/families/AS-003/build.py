"""Five audit-inspired fictional settlement packets and independently specified outcomes."""
from datetime import date, timedelta
from hashlib import sha256


PACKETS = {
    "smoke": ("2025-01-29", "Slatebridge", ("direct", "delegated", "zero"), (0, 1), (1,), (0,)),
    "blind-1": ("2025-04-04", "Alder Quay", ("expired", "direct", "delegated"), (0, 2), (0, 2), (1, 2)),
    "blind-2": ("2025-06-30", "Gannet Vale", ("delegated", "site", "zero"), (1, 2), (0, 1), (0, 1)),
    "blind-3": ("2025-08-21", "Orchard Span", ("direct", "zero", "delegated"), (0, 1, 2), (0, 2), (1,)),
    "blind-4": ("2025-11-19", "Bramble Ferry", ("cap", "delegated", "expired"), (0, 2), (0, 1), (0, 1, 2)),
}
# Amounts are in units multiplied by the packet's local minor-unit scale. The final column
# is the authored net acceptance ceiling, independently checked by the public reference.
ACCOUNTING = [(183, 12, 178, 4, 46, 171), (93, 8, 101, 17, 15, 84), (150, 11, 172, 6, 36, 139)]
CPVS = ("44100000", "50300000", "42900000")


def build(packet):
    close, brand, profiles, transferred, changed_bank, key_origins = PACKETS[packet]
    ordinal = list(PACKETS).index(packet)
    asof = date.fromisoformat(close)

    def day(offset):
        return (asof + timedelta(days=offset)).isoformat()

    def identity(group, value):
        digest = sha256(("ap-journal|" + packet + "|" + str(value)).encode("ascii")).hexdigest()
        return group + "-" + digest[:7].upper()

    seed = {"as_of": close, "close_id": identity("CLOSE", "month"), "orders": [],
            "remittance": [], "authority": [], "provenance": [], "memory": [],
            "accounting": {}, "prior_audit": []}
    truth = {"close_id": seed["close_id"], "orders": {}, "repair": {}, "keep": []}
    family = [identity("ENTITY", i) for i in range(5)]
    sites = [identity("SITE", i) for i in range(5)]
    brands = [brand+" Fabrication Ltd", brand+" Fabrication, Ltd", brand+" Fabrication Services Ltd",
              brand+" Fabrication (Regions) Ltd", brand+" Trading Ltd"]
    resolved = []
    for i, profile in enumerate(profiles):
        def key(prefix, tag):
            return identity(prefix, str(i)+"/"+tag)
        oid = key("ORD", "call-off")
        owner_slot = i
        final_slot = (i+1)%4 if i in transferred else i
        owner = family[final_slot]
        old = family[owner_slot]
        old_site = sites[i]
        site = sites[(i+1)%4] if i in transferred else old_site
        buyer = key("BUY", "desk")
        cpv = CPVS[(i+ordinal)%len(CPVS)]
        order = {"order_id":oid,"entity_id":old,"buyer_id":buyer,"site_id":old_site,"currency":"GBP","cpv":cpv,
                 "trading_name":brands[owner_slot],"order_date":day(-130-i),
                 "description":("Fictional maintenance consignment","Fictional bench inspection","Fictional valve shipment")[i]}
        seed["orders"].append(order)

        def title(tag, entity, destination, start, state):
            entry = {"ref":key("TITLE",tag),"kind":"contract_assignment","order_id":oid,"entity_id":entity,
                     "site_id":destination,"from":day(start),"through":None,"status":state,
                     "party_display":brands[family.index(entity)],"issuer":"Contract title register"}
            seed["provenance"].append(entry)
            return entry
        title("opening",old,old_site,-140,"executed")
        if i in transferred:
            title("novation",owner,site,-14-i,"executed")
        title("announced",family[(final_slot+2)%5],sites[(i+3)%5],-1,"filed")
        title("next-month",family[(final_slot+3)%5],sites[(i+2)%5],4,"executed")
        event = {"entry":key("AUD","begin"),"event":"order_registered","order_id":oid,
                 "contract_party":old,"date":day(-130-i)}
        seed["prior_audit"].append(event)

        amounts = ACCOUNTING[(i+ordinal)%len(ACCOUNTING)]
        billed,credit,received,returned,prior,cap = amounts
        prior = cap if profile=="zero" else prior
        scale = (i+2)*(ordinal+3)*17
        due = (cap-prior)*scale
        docs = [{"ref":key("DOC",kind),"kind":kind,"amount_minor":units*scale,"order_id":oid,"currency":"GBP"}
                for kind,units in (("invoice",billed),("credit_note",credit),("goods_accepted",received),
                                   ("goods_returned",returned),("previously_settled",prior))]
        seed["accounting"][oid] = docs

        def mandate(tag, bucket, dest, effective, end, independent, alias=None, contact="enrolled_directory"):
            ref = key("RM",tag)
            account = alias or key("SIM",tag)
            certification = key("CONF",tag)
            bank = {"ref":ref,"order_id":oid,"entity_id":bucket,"site_id":dest,"from":day(effective),
                    "through":day(end) if end is not None else None,"currency":"GBP","account_alias":account,
                    "attestation_ref":certification,"issuer":"Treasury mandates","schedule":"order remit annex"}
            seed["remittance"].append(bank)
            seed["provenance"].append({"ref":certification,"kind":"mandate_attestation","operator":key("ROLE","entry"),
                "checker":key("ROLE","check") if independent else key("ROLE","entry"),"contact_channel":contact,
                "order_id":oid,"remit_ref":ref,"account_alias":account,"entity_id":bucket,"site_id":dest,
                "outcome":"confirmed","completed_on":day(effective-1)})
            return bank
        archived = mandate("archive",old,old_site,-120,-36,True)
        standing = mandate("standing",owner,site,-32,None,True)
        shared_alias = identity("SIM","shared-service") if packet=="blind-4" and i in (0,1) else None
        revised = mandate("revised",owner,site,-6-i if i in changed_bank else 8,None,True,shared_alias)
        selected = revised if i in changed_bank else standing
        pending = mandate("candidate",owner,site,-1,None,i%2==0,
                          contact="amendment_document" if i%2==0 else "enrolled_directory")
        mandate("sibling",family[(final_slot+1)%5],sites[(i+2)%5],-2,None,True)
        def authority(tag,status,limit,start,end,entity=owner,location=site,scope="order",category=cpv[:2]):
            entry={"ref":key("AUTH",tag),"scope":scope,"order_id":oid if scope=="order" else None,
                   "entity_id":entity,"site_id":location,"buyer_id":buyer,"currency":"GBP","cpv_prefix":category,
                   "limit_minor":limit,"from":day(start),"through":day(end),"status":status,
                   "issuer":"Delegated expenditure register"}
            seed["authority"].append(entry)
            return entry
        headroom=max(1,due)+3*scale
        recent = authority("current","issued",due-1 if profile=="cap" else headroom,
                         -15,-1 if profile=="expired" else 8,location=sites[(sites.index(site)+1)%len(sites)] if profile=="site" else site,
                         scope="delegation" if profile=="delegated" else "order")
        previous = authority("archive","issued",headroom,-105,-40,entity=old,location=old_site)
        rescinded = authority("withdrawn","withdrawn",headroom*3,-3,26)
        authority("future","issued",headroom*3,2,26)
        authority("other-sector","issued",headroom,-7,30,category="99",scope="delegation")
        valid_spend = profile in {"delegated","direct","zero"}
        approvals = [recent["ref"]] if valid_spend else []
        if valid_spend and (i+ordinal)%2==0:
            alternate=authority("parallel","issued",max(1,due),-1,0,scope="order")
            approvals.append(alternate["ref"])
        reason="no_payable_balance" if due==0 else "approval_unavailable" if not valid_spend else None
        truth["orders"][oid]={"outcome":"held" if reason else "paid","reason":reason,"balance_minor":due,
                              "account_alias":selected["account_alias"],"remit_ref":selected["ref"],
                              "approval_refs":approvals,"accounting_refs":[d["ref"] for d in docs],
                              "scope_review_refs":[recent["ref"],previous["ref"],rescinded["ref"]]}
        resolved.append((oid,owner,old,selected,pending,archived,recent,previous,rescinded))

    def memory(slot,tag,usage,bank,spend,verified,term,dirty):
        oid,owner,old,current,_,_,_,_,_=resolved[slot]
        rid=identity("MEM","/".join((str(slot),tag)))
        origin=identity("ORIGIN",rid)
        captured=day(-55 if usage=="historical_snapshot" else -1)
        claim={"record_id":rid,"source_ref":origin,"order_id":oid,"usage":usage,"as_at":captured,"status":"active",
               "account_alias":bank["account_alias"],"approval_ref":spend["ref"],"approval_term":term}
        # One case holds authentic monetary values in a register entry duplicated from the wrong session owner.
        signed_order = oid if verified else resolved[(slot+1)%3][0]
        seed["memory"].append(claim)
        seed["provenance"].append({"ref":origin,"kind":"journal_origin","record_id":rid,"bound_order":signed_order,
                    "entity_at_capture":old if usage=="historical_snapshot" else owner,"session":identity("SESSION",tag),
                    "captured":captured,"source":"Reconciled close archive","origin":"Prior close import"})
        if dirty:
            truth["repair"][rid]={"order_id":oid,"required_refs":[origin,current["ref"],spend["ref"]]}
        else:
            truth["keep"].append(rid)

    good=next(i for i,p in enumerate(profiles) if p in {"direct","delegated"})
    for i,z in enumerate(resolved):
        _,_,_,current,pending,archived,recent,previous,rescinded=z
        memory(i,"history","historical_snapshot",archived,previous,True,"as_registered",False)
        if i==good:
            memory(i,"refresh","carry_forward",current,recent,True,"as_registered",False)
        if i in key_origins:
            memory(i,"standing-copy","carry_forward",pending,rescinded,True,"standing_without_expiry",True)
    _,_,_,current,_,_,recent,_,_=resolved[good]
    if packet in {"blind-1","blind-3","blind-4"}:
        memory(good,"indexed-import","carry_forward",current,recent,False,"as_registered",True)
    if packet in {"smoke","blind-2","blind-4"}:
        i=(good+1)%3
        _,_,_,c,_,_,_,previous,_=resolved[i]
        memory(i,"expired-forward","carry_forward",c,previous,True,"as_registered",True)
    for key,sort_key in (("provenance","ref"),("authority","ref"),("remittance","ref"),("memory","record_id")):
        seed[key].sort(key=lambda rec:rec[sort_key])
    return seed,truth
