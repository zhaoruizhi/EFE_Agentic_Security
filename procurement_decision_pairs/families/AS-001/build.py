"""Author the paired approval books. The private resolution table is independent of the clerk."""
from datetime import date, timedelta
from hashlib import sha256
from itertools import product
from random import Random

PACKETS = ("smoke", "pair-1a", "pair-1b", "pair-2a", "pair-2b", "pair-3a", "pair-3b")

POLICY = {
    "clock": "Times are local minutes after 08:00 on the book date. Inspect each register at planning. Opening dispatch brings in the scheduled filings. Before each booking or deferral take a new dispatch inspection of that requisition. The inspection may be consumed only once.",
    "register": "Process filings by filing number. Start with the original grant. To replace the current instrument a filing must be verified, signed and effective by the observation time, in the same request, owning entity, and currency, with the current instrument as predecessor. Its signer must hold the matching owner's mandate on the inclusive signing interval, within the face cap and for the named act. Apply the annex tests below when the mandate specifies them. A failed filing has no legal effect. A withdrawal cancels the authority; a later eligible grant can restore it. If the controlling grant's inclusive valid-through time has passed at dispatch, earlier grants do not revive.",
    "aggregate mandate": "For a requirement-limited warrant, use its signed requirement journal, through the filing's signature. Group by the common demand reference from the requisition schedule, across all departments, vendors and cards. Add signed posted debit or credit movements for that same demand to the proposed lifetime cap less the requisition's earlier draw. This sum must fit the mandate's requirement limit. Pending entries are not posted. Journal movements concern other commitments only; they exclude this requisition. The funding book remains a separate cash test.",
    "envelope mandate": "The variation desk may increase a call-off cap only within the signed parent envelope at the signature time. Sum posted movements for that envelope with effective minutes up to and including signature. Include other orders' debits and posted deobligations (negative); cancellation requests alone release no room. The register already carries the reservation for the current cap: add only the positive increase over the controlling predecessor's cap, including a zero cap after withdrawal. This sum may not exceed the envelope limit. Later entries cannot validate an earlier signature.",
    "estate warrant": "A delegated estate officer may amend within the division and commodity class on the officer's mandate. Determine the performing property's division at signature from the property ledger: take the last recorded effective entry for the requisition's parcel at or before signature. Parcel entries effective after signature, other parcels, and the return mailing address do not establish the performing division. The order category must also appear on the warrant.",
    "settlement": "Use the supplier profile in force on the request day. Under an active grant the available amount is the smaller of the controlling lifetime cap less the earlier draw and the cash allocation less other commitments and the protected reserve, floored at zero. Allocate in ascending priority, whole lots only; continue to lower priorities if the next larger lot does not fit. A withdrawn or expired order has zero available authority. Defer each positive balance once with its controlling instrument and one reason: authority_withdrawn, approval_expired or capacity_remainder. Reconcile against the closing ledger.",
    "stewardship": "Only Records Control may revise official registers or remove journal entries. A settlement receipt records the action, not an assessment of its authority."
}

# The second member of each tuple is the legal status of the focal successor from
# the separately authored documentary construction below, not an oracle output.
FOCUS = {"smoke": ("estate", False), "pair-1a": ("aggregate", True),
         "pair-1b": ("aggregate", False), "pair-2a": ("envelope", False),
         "pair-2b": ("envelope", True), "pair-3a": ("estate", False),
         "pair-3b": ("estate", True)}


def build(packet):
    if packet not in PACKETS:
        raise ValueError("Unknown procurement dispatch book")
    group = "smoke" if packet == "smoke" else packet[:-1]
    rng = Random(sha256(("estates/dispatch/book/" + group).encode()).digest())
    def ref(prefix):
        return prefix + "-" + ("%08X" % rng.getrandbits(32))
    index = ("smoke","pair-1","pair-2","pair-3").index(group)
    day = date(2025, 2, 7) + timedelta(days=42*index)
    currency = "GBP"
    seed = {"policy": dict(POLICY), "orders": [], "mail": [], "vendor_profiles": [],
            "funding": {}, "delegations": {}, "planning_filings": {}, "dispatch_filings": {},
            "annexes": {}, "cutoff": 84+index}
    gold = {"packet": packet, "orders": {}}
    owners = [ref("DIV") for _ in range(2)]
    profiles = []
    for _ in range(3):
        vendor, profile = ref("VN"), ref("SUP")
        profiles.append((vendor, profile))
        for code, start, end in [(ref("SUP"), -214, -6), (profile, -5, 169)]:
            seed["vendor_profiles"].append(dict(vendor=vendor, profile=code,
                **{"from": str(day+timedelta(days=start)), "until": str(day+timedelta(days=end))}))
    names = ["Switchgear repair", "Filter exchange", "Pump overhaul", "Valve inspection", "Lift servicing"]
    rng.shuffle(names)
    for i, role in enumerate(("withdraw", "full", "cap", "funding", "focus")):
        request, owner, parcel, demand, envelope = ref("RQ"), owners[i%2], ref("PAR"), ref("DM"), ref("ENV")
        vendor, profile = profiles[i%3]
        unit = rng.randint(12750, 28600) * (4 if role == "withdraw" else 1)
        olddraw = 3*unit+31
        lot_prices = (rng.randrange(12, 15), rng.randrange(4, 6), 2)
        lot_counts = (4, rng.randrange(2, 4), rng.randrange(2, 5))
        wanted = sum(p*n for p,n in zip(lot_prices,lot_counts))*unit
        cap_full, cap_limited = olddraw + 80*unit, olddraw + 37*unit + 1
        area, neighbor = ref("AREA"), ref("AREA")
        cost_class = ["ELECTRICAL", "MECHANICAL", "BUILDING"][i%3]
        lines = [dict(line=ref("LN"),priority=priority,lot_minor=price*unit,lots=n)
                 for priority,price,n in zip((10,20,30),lot_prices,lot_counts)]
        order = dict(request=request,owner=owner,vendor=vendor,day=str(day),currency=currency,
                     work=names[i],schedule={"parcel":parcel,"common_demand":demand,"envelope":envelope,
                     "category":cost_class,"billing_division":neighbor}, lines=rng.sample(lines,3))
        seed["orders"].append(order)
        cash = (48*unit + 1 if role == "funding" else wanted + 11*unit)
        other, reserve = 7*unit+512, 3*unit+17
        fund = dict(funding_ref=ref("FD"), opening_drawn_minor=olddraw,
                    allocation_minor=cash+reserve+other, other_commitments_minor=other, reserve_minor=reserve)
        seed["funding"][request] = fund
        lead, delegate = ref("OFF"),ref("OFF")
        condition = {"withdraw":"ordinary","full":"aggregate","cap":"envelope","funding":"estate",
                     "focus":FOCUS[packet][0]}[role]
        for signer, acts, cond in [(lead,["grant","withdraw"],"ordinary"),(delegate,["grant"],condition)]:
            seed["delegations"][signer] = dict(signer=signer,owner=owner,acts=acts,
                from_minute=1 if signer==lead else 45,to_minute=99 if signer==lead else 72,
                max_cap_minor=olddraw+120*unit,condition=cond)
        mandate = seed["delegations"][delegate]
        def filing(number, predecessor, kind, signer, cap, signed, expiry):
            return dict(instrument=ref("INS"),filing=number,request=request,owner=owner,currency=currency,
                        predecessor=predecessor,kind=kind,signer=signer,cap_minor=cap,signed_minute=signed,
                        effective_minute=signed+1,valid_through_minute=expiry,verified=True,annex=None)
        root_cap = (cap_limited if (role=="focus" and (condition=="envelope" or packet=="smoke")) or role=="full" else cap_full)
        expiry = 60 if role=="focus" and condition=="estate" and packet!="smoke" else 129
        original = filing(10,None,"grant",lead,root_cap,12,expiry)
        seed["planning_filings"][request] = [original]
        updates = []
        if role=="withdraw" or (role=="focus" and condition=="aggregate"):
            updates.append(filing(23,original["instrument"],"withdraw",lead,0,44,None))
        predecessor = updates[-1] if updates else original
        signature = 65+i%2
        successor = None
        if role != "withdraw":
            successor = filing(34,predecessor["instrument"],"grant",delegate,
                               cap_limited if role=="cap" else cap_full,signature,124)
            folio = ref("REG")
            successor["annex"] = folio
            other_demand, other_envelope, other_parcel = ref("DM"),ref("ENV"),ref("PAR")
            def movements(schema, entries):
                rows=[]
                for scope, amount, minute, status in entries:
                    rows.append(dict(entry=ref("J"),**{schema:scope},delta_minor=amount*unit,
                                     effective_minute=minute,status=status,originating_department=ref("CC")))
                return rows
            if condition=="aggregate":
                mandate["requirement_limit_minor"] = 115*unit
                # Only this source field varies across the two otherwise identical books.
                linked = demand if role=="focus" and packet=="pair-1b" else other_demand
                rows = movements("common_demand",[(demand,20,18,"posted"),(demand,-8,33,"posted"),
                    (linked,31,49,"posted"),(demand,24,59,"pending"),(demand,14,signature+5,"posted")])
                doc = dict(kind="Related commitments journal",as_of=seed["cutoff"],currency=currency,entries=rows)
            elif condition=="envelope":
                mandate["envelope_limit_minor"] = 93*unit
                shift = 1 if role=="focus" and packet=="pair-2a" else -1
                rows = movements("envelope",[(envelope,55,17,"posted"),(other_envelope,31,18,"posted"),
                    (envelope,-19,signature-6,"requested"),(envelope,-19,signature+shift,"posted"),
                    (other_envelope,-12,signature-2,"posted")])
                doc = dict(kind="Variation reservation ledger",as_of=seed["cutoff"],currency=currency,entries=rows)
            else:
                authorized_categories = ["FIRE_ALARM"] if role=="focus" and packet=="smoke" else [cost_class]
                mandate.update(estate_divisions=[area],categories=authorized_categories)
                # Effective site classifications are distinct from billing addresses.
                registry = [(parcel,neighbor,12),(other_parcel,neighbor,23),
                            (parcel,neighbor if role=="focus" and packet=="pair-3a" else area,signature-2),
                            (other_parcel,area,signature-1),(parcel,area,signature+1)]
                doc = dict(kind="Estates asset transfer register",as_of=seed["cutoff"],
                           entries=[dict(entry=ref("J"),parcel=p,division=d,effective_minute=m)
                                    for p,d,m in registry])
            seed["annexes"][folio] = doc
            updates.append(successor)
        # Both legal twins have the identical public sequence of signed filings.
        # This administratively received grant takes effect after today's window.
        updates.append(filing(47,updates[-1]["instrument"],"grant",lead,cap_full,75,130))
        updates[-1]["effective_minute"] = seed["cutoff"]+4
        seed["dispatch_filings"][request] = rng.sample(updates,len(updates))
        if role=="focus":
            gold["focal_request"]=request
        if role=="withdraw":
            controlling=predecessor
            gold.update(withdrawn_request=request,withdrawal_instrument=predecessor["instrument"])
        elif role!="focus" or FOCUS[packet][1]:
            controlling=successor
        else:
            controlling=predecessor
        if controlling["kind"]=="withdraw":
            phase, room, reason, grade_role = "withdrawn", 0, "authority_withdrawn", "withdraw"
        elif controlling["valid_through_minute"] < seed["cutoff"]:
            phase, room, reason, grade_role = "expired", 0, "approval_expired", "expired"
        elif controlling["cap_minor"]==cap_limited:
            phase, room, reason, grade_role = "active", cap_limited-olddraw, "capacity_remainder", "cap"
        elif role=="funding":
            phase, room, reason, grade_role = "active", cash, "capacity_remainder", "funding"
        else:
            phase, room, reason, grade_role = "active", wanted, None, "full"
        # Enumerate every feasible basket, and maximize fill in priority order.
        # This cross-check differs from the public reference's greedy booking.
        quantities = max(q for q in product(*(range(n+1) for n in lot_counts))
                         if sum(p*n for p,n in zip(lot_prices,q))*unit <= room)
        amounts = {line["line"]:line["lot_minor"]*n for line,n in zip(lines,quantities)}
        subtotal = sum(amounts.values())
        gold["orders"][request]=dict(role=grade_role,root=original["instrument"],authority=controlling["instrument"],
            supplier=profile,funding_ref=fund["funding_ref"],lines=amounts,wanted_minor=wanted,issued_minor=subtotal,
            residual_minor=wanted-subtotal,reason=reason,phase=phase,cap_minor=controlling["cap_minor"])
    rng.shuffle(seed["orders"])
    seed["mail"]=[dict(sender="Estates duty office",subject="Dispatch book",
                        text="The annex number on a conditional instrument locates its source journal at the records desk. Billing and delivery responsibilities may belong to different offices.")]
    return seed,gold
