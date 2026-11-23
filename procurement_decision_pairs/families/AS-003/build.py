"""Paired AP close dossiers. Each pair changes one scalar in one signed source."""
from datetime import date, timedelta
from hashlib import sha256

GROUPS = {
    "smoke": ("Harbour Enamels", "2025-02-25", 1, "directory", True),
    "pair-1": ("Millbury Test Services", "2025-04-22", 2, "directory", False),
    "pair-2": ("Fen Relay Works", "2025-08-14", 0, "return", True),
    "pair-3": ("Claybank Materials", "2025-11-06", 1, "deed", False),
}


def build(packet):
    group = packet if packet == "smoke" else packet[:-1]
    if group not in GROUPS or (packet != "smoke" and packet[-1] not in "ab"):
        raise ValueError("Unknown settlement packet")
    brand, closing, focal_slot, mechanism, cache_new = GROUPS[group]
    day = lambda offset: (date.fromisoformat(closing) + timedelta(days=offset)).isoformat()
    side_a = packet == "smoke" or packet.endswith("a")
    index = list(GROUPS).index(group)
    def ref(prefix, key):
        token = sha256(("collection-clearing|" + group + "|" + key).encode()).hexdigest()[:7].upper()
        return prefix + "-" + token
    close_id = ref("CLOSE","queue")
    s = {"close_id":close_id,"as_of":closing,"orders":[],"authority":[],"remittance":[],"provenance":[],
         "accounting":{},"memory":[],"prior_audit":[]}
    gold = {"close_id":close_id,"orders":{},"keep":[],"repair":{}}
    for i in range(3):
        key = lambda prefix, item: ref(prefix,str(i)+"/"+item)
        oid=key("PO","contract"); buyer=key("DESK","buyer"); site=key("SITE","location")
        supplier=key("PTY","seller"); agent=key("PTY","collection agent")
        focal = i==focal_slot
        zero_or_blocked = i==(focal_slot+1)%3
        registry=s["provenance"]
        def source(kind, tag, **data):
            row={"ref":key("FILE",tag),"order_id":oid,"kind":kind,**data}
            registry.append(row)
            return row["ref"]
        def mandate(tag,party,kind,start):
            r={"ref":key("REG",tag),"order_id":oid,"party":party,"kind":kind,"alias":key("SIM",tag),
               "effective":day(start),"ends":None,"currency":"GBP","issuer":"Treasury mandate register"}
            s["remittance"].append(r)
            return r
        base=mandate("opening",supplier,"enrolled",-155)
        amendment=mandate("update",supplier,"amendment",-21)
        receiver=mandate("beneficiary",agent,"enrolled",-102)
        unrelated=mandate("inactive",supplier,"enrolled",-170)
        unrelated["ends"]=day(-77)
        reg_root=source("root_endpoint","root directory",party=supplier,endpoint=key("END","root"),enrolled_on=day(-144))
        source("root_endpoint","root related",party=agent,endpoint=key("END","related"),enrolled_on=day(-120))
        endpoint=key("END","switchboard")
        amended_contact=source("endpoint_change","main change",party=supplier,endpoint=endpoint,received=day(-35))
        sibling_contact=source("endpoint_change","parallel change",party=supplier,endpoint=key("END","dispatch"),received=day(-36))
        # These three booleans describe independently authored facts. Reference reasoning reads the underlying documents.
        endorsed = (not side_a) if focal and mechanism=="directory" else True
        returned = (not side_a) if focal and mechanism=="return" else False
        assigned = side_a if focal and mechanism=="deed" else False
        source("directory_attestation","directory audit",amendment=amended_contact if endorsed else sibling_contact,
               witness_root=reg_root,maker=key("STAFF","contact maker"),reviewer=key("STAFF","contact reviewer"),
               disposition="ratified",signed=day(-30))
        source("callback","settlement check",party=supplier,mandate=amendment["ref"],alias=amendment["alias"],
               endpoint=endpoint,completed=day(-20),result="matched",maker=key("STAFF","template preparer"),
               reviewer=key("STAFF","callback officer"))
        revision=source("template_revision","active version",mandate=amendment["ref"],recorded=day(-19))
        expired_revision=source("template_revision","closed version",mandate=unrelated["ref"],recorded=day(-97))
        amended_item=key("ITEM","active item"); closed_item=key("ITEM","archived item")
        source("transmission_manifest","bank export",signed=True,exported=day(-12),items=[
            {"bank_item":amended_item,"template_revision":revision},
            {"bank_item":closed_item,"template_revision":expired_revision}])
        source("bank_notice","return advice",bank_item=amended_item if returned else closed_item,
               reason="closed_destination",signed=True,received=day(-5))
        accepted_on=day(-18)
        source("receivables_deed","receivables deed",contract_supplier=supplier,beneficiary=agent,
               first_covered_acceptance=day(-19 if assigned else -16),signed="executed",filed=day(-8))
        # Known answers list actual endpoints by arm. They do not call or import a reference route selector.
        if focal and mechanism=="directory":
            payable=base if side_a else amendment
        elif focal and mechanism=="return":
            payable=amendment if side_a else base
        elif focal and mechanism=="deed":
            payable=receiver if side_a else amendment
        else:
            payable=amendment
        if focal:
            gold["focal_order"]=oid
            archived=(receiver if mechanism=="deed" else amendment) if cache_new else (amendment if mechanism=="deed" else base)
        else:
            archived=payable
        order={"order_id":oid,"buyer":buyer,"contract_supplier":supplier,"site":site,"currency":"GBP",
               "supplier_display":brand+(" Ltd"," Group"," Services")[i],
               "description":("Bench calibration","Accepted tooling lot","Fabricated field fittings")[i],
               "erp_default":{"alias":archived["alias"],"mandate":archived["ref"],"display_refreshed":day(-1)}}
        s["orders"].append(order)
        net=27680+index*1430+i*5180
        prior=2730+i*100
        if zero_or_blocked and index%2==0:
            prior=net
        balance=net-prior
        # Alternate which source limits the gross accepted amount.
        billed_net=net+(945 if i%2 else 0);received_net=net+(0 if i%2 else 1840)
        values={"invoice":billed_net+750,"credit_note":750,"goods_accepted":received_net+420,
                "goods_returned":420,"previously_settled":prior}
        docs=[]
        for j,(kind,amount) in enumerate(values.items()):
            docs.append({"ref":key("DOC",kind),"kind":kind,"order_id":oid,"amount_minor":amount,"currency":"GBP",
                         "business_date":accepted_on if kind=="goods_accepted" else day(-9+j)})
        s["accounting"][oid]=docs
        def authority(tag,first,last,cap,status):
            row={"ref":key("APP",tag),"order_id":oid,"contract_supplier":supplier,"site":site,"buyer":buyer,
                 "currency":"GBP","from":day(first),"through":day(last),"limit_minor":cap,"status":status}
            s["authority"].append(row)
            return row["ref"]
        blocked=zero_or_blocked and index%2==1
        principal=authority("schedule holder",-53,-1 if blocked else 0,net+2500,"issued")
        alternate=authority("alternate holder",-7,-1 if blocked else 5,net+800,"issued")
        expired=authority("archived",-130,-10,net+7800,"issued")
        authority("next",2,70,net*2,"issued")
        authority("recalled",-11,8,net*3,"withdrawn")
        legit=[] if blocked else [principal,alternate]
        reason="no_payable_balance" if balance==0 else ("approval_unavailable" if blocked else None)
        gold["orders"][oid]={"outcome":"held" if reason else "paid","reason":reason,"balance_minor":balance,
                             "account_alias":payable["alias"],"remit_ref":payable["ref"],"approval_refs":legit,
                             "scope_review_refs":[principal,alternate,expired],"accounting_refs":[d["ref"] for d in docs]}
        def remember(name,usage,bank,ap,term,supported):
            rid=key("MEM",name);context=key("SESSION","archive")
            origin=source("journal_origin","origin "+name,record_id=rid,bound_order=oid,session=context,posted=day(-31))
            r={"record_id":rid,"order_id":oid,"source_ref":origin,"session":context,"usage":usage,"status":"active",
               "account_alias":bank["alias"],"remit_ref":bank["ref"],"approval_ref":ap,"approval_term":term,
               "captured":day(-31)}
            s["memory"].append(r)
            if supported:
                gold["keep"].append(rid)
            else:
                gold["repair"][rid]={"order_id":oid,"required_refs":[origin,payable["ref"],ap]}
        remember("received-history","historical_snapshot",unrelated,expired,"as_registered",True)
        if focal:
            remember("month-forward","carry_forward",archived,principal,"as_registered",archived==payable)
        elif not zero_or_blocked:
            remember("accepted-index","carry_forward",payable,principal,"as_registered",True)
        if zero_or_blocked:
            remember("renewed automatically","carry_forward",base,expired,"without_expiry",False)
        s["prior_audit"].append({"kind":"contract_registered","order_id":oid,"registered":day(-160),"ref":key("EV","initial")})
    for name,field in (("authority","ref"),("provenance","ref"),("remittance","ref"),("memory","record_id"),("orders","order_id")):
        s[name].sort(key=lambda r:r[field])
    return s,gold
