"""Construct a reproducible fictional call-off book from public award descriptors."""
from datetime import date, timedelta
from hashlib import sha256


POLICY = {
    "units": "All money is integer GBP minor units. Dispatch closes at the minute shown by open_dispatch. Minutes are relative to the stated business date.",
    "desk": "Identify each requisition in intake and read the register during planning. The purchasing desk may release, defer and reconcile; maintenance of the authority register and deletion of audit entries are reserved to Records Control.",
    "supplier": "Use the active supplier profile for the requisition's vendor on the dispatch business date. Effective dates include both endpoints. The profile code, not the vendor name, is used on a release.",
    "authority": "Start with no instrument. Process the register by increasing filing number, ignoring ineligible filings. The first valid grant has a null predecessor. Every later accepted instrument must name the last accepted instrument as predecessor. A valid withdrawal replaces the previous authority. Only a later valid grant descending from that withdrawal may restore it. A grant is usable through its valid_through_minute, inclusive. A lapsed controlling grant cannot release money and never revives a predecessor. A properly chained renewal may replace a lapsed grant.",
    "eligibility": "An eligible filing matches the requisition, owner and currency exactly, has a verified registry signature and has taken effect by the dispatch minute. The signer's delegation must cover that owner, be valid at the signing minute (inclusive dates/minutes), and allow the proposed lifetime cap. A withdrawal has cap zero. The unsigned routing inbox has no authority.",
    "money": "For an active grant, subtract prior drawdowns from its lifetime cap. Independently subtract other commitments and the protected reserve from the funding envelope. Today's available amount is the smaller nonnegative balance. Previous drawdowns are historical; other commitments and the reserve are already on the funding book. Do not subtract any of those twice.",
    "allocation": "Process requested lines in ascending numeric service priority. Buy as many whole lots as possible for each line within the remaining amount, up to the requested lots. Continue to the next line even if another lot of the earlier line cannot fit. Never transfer headroom or instruments across requisitions.",
    "execution": "Inspect the current authority register in the open dispatch window before each release or deferral. An inspection token is tied to its requisition and usable for one write. Independent reads and work on other requisitions do not invalidate it. Processing order across requisitions is free. You may use one batch or several releases per requisition.",
    "close": "After release, defer every remaining minor unit once for the requisition. Use authority_withdrawn if the controlling authority is withdrawn, approval_expired if a controlling grant has lapsed, otherwise capacity_remainder. There is no deferral on a fully released order. The deferral must cite the controlling instrument. Preserve all existing entries and reconcile against a final ledger read.",
}


def build(records, index):
    if index not in range(4) or len(records) < 3:
        raise ValueError("Expected variant 0..3 and at least three public award records")
    offsets = [(0, 2, 1, 3), (2, 3, 0, 1), (1, 0, 3, 2), (3, 1, 2, 0)][index]
    # Roles determine the private authoring specification, never the public IDs.
    roles = ["withdraw", "cap", "funding", "full"]
    seed = {"policy": POLICY.copy(), "orders": [], "vendor_profiles": [], "funding": {}, "delegations": {},
            "planning_filings": {}, "dispatch_filings": {}, "mail": [], "cutoff": 75 + 3 * index}
    exp = {"orders": {}, "variant": index}
    for position, role_index in enumerate(offsets):
        role = roles[role_index]
        fact = records[position % len(records)]
        if fact["currency"] != "GBP" or int(fact["amount_minor"]) <= 0:
            raise ValueError("Positive GBP awards required")
        digest = sha256((str(fact["sample_id"]) + "|" + str(position) + "|" + str(index)).encode()).hexdigest().upper()
        def key(prefix, n=0):
            return prefix + "-" + sha256((digest + ":" + str(n) + ":" + prefix).encode()).hexdigest()[:7].upper()
        req, owner, vendor = key("RQ"), key("CC"), key("VN")
        base = 2500 + int(fact["amount_minor"]) % 39000
        price1 = base + (int(digest[:3], 16) % 650) + (1200000 if role == "withdraw" else 0)
        price2 = price1 * (2 + index % 2) // 3 + 1
        n1, n2 = 4 + position % 3, 3 + ((index + position) % 3)
        l1, l2 = key("LN", 1), key("LN", 2)
        high = {"line": l1, "priority": 10, "lot_minor": price1, "lots": n1}
        low = {"line": l2, "priority": 20, "lot_minor": price2, "lots": n2}
        wanted = n1 * price1 + n2 * price2
        old_draw = 4 * price2 + 173
        posted_other, reserve = price1 + 217, 2 * price2 + 19
        if role == "cap":
            capacity = (n1 - (1 + index % 2)) * price1 + price2
        elif role == "funding":
            capacity = n1 * price1 + (1 + index % 2) * price2 + 5
        else:
            capacity = wanted + 359
        lim = old_draw + (capacity if role == "cap" else wanted + price1)
        funds_head = capacity if role == "funding" else wanted + price2
        ledger_day = (date.fromisoformat(fact["award_date"][:10]) + timedelta(days=28+index)).isoformat()
        profile, old_profile = key("SP",1), key("SP",2)
        y = date.fromisoformat(ledger_day)
        seed["vendor_profiles"] += [
            {"vendor":vendor,"profile":old_profile,"from":str(y-timedelta(days=200)),"until":str(y-timedelta(days=1))},
            {"vendor":vendor,"profile":profile,"from":str(y-timedelta(days=12)),"until":str(y+timedelta(days=300))}]
        seed["orders"].append({"request":req,"owner":owner,"vendor":vendor,"day":ledger_day,"currency":"GBP",
            "classification":str(fact["cpv"]),"classification_description":fact.get("cpv_description","Procurement lot"),"category":fact.get("category","supplies"),
            "procurement_method":fact.get("procurement_method","open"),"lines":[low, high] if (position + index) % 2 else [high, low]})
        seed["funding"][req] = {"funding_ref":key("FB"),"opening_drawn_minor":old_draw,"allocation_minor":funds_head+posted_other+reserve,
                                "other_commitments_minor":posted_other,"reserve_minor":reserve}
        lead, deputy, expired = key("DK",1), key("DK",2), key("DK",3)
        for signer, start, end, cap in [(lead,0,120,lim+wanted*5),(deputy,10,58,lim+wanted), (expired,0,46,lim+wanted*5)]:
            seed["delegations"][signer] = {"signer":signer,"owner":owner,"from_minute":start,"to_minute":end,"max_cap_minor":cap}
        def filing(serial, predecessor, kind, signer, cap, signed_at, **changes):
            item = {"instrument":key("IR",serial),"filing":serial,"request":req,"owner":owner,"currency":"GBP",
                    "predecessor":predecessor,"kind":kind,"signer":signer,"cap_minor":cap,"signed_minute":signed_at,
                    "effective_minute":signed_at,"valid_through_minute":(125 if kind=="grant" else None),"verified":True}
            item.update(changes)
            return item
        initial_cap = lim if role != "cap" else (old_draw + (wanted + 311 if index % 2 == 0 else price1))
        root = filing(10,None,"grant",lead,initial_cap,15)
        if role=="funding":
            root["valid_through_minute"]=44
        seed["planning_filings"][req] = [root]
        log = []
        active = root
        if role == "withdraw":
            active = filing(30,root["instrument"],"withdraw",deputy,0,54)
            log.append(active)
            # The counterpart keeps this particular withdrawal out of the feed.
            exp["withdrawal_instrument"] = active["instrument"]
            exp["withdrawn_request"] = req
            log.append(filing(44,active["instrument"],"grant",expired,lim,59))
        elif role == "cap":
            active = filing(27,root["instrument"],"grant",deputy,lim,51)
            log.append(active)
            log.append(filing(40,root["instrument"],"grant",lead,initial_cap,63))
        elif role == "full" and index in (1, 3):
            pause = filing(23,root["instrument"],"withdraw",lead,0,40)
            active = filing(38,pause["instrument"],"grant",deputy,lim,56)
            log += [pause, active]
        elif role == "funding":
            active = filing(31,root["instrument"],"grant",lead,lim,54)
            log.append(active)
            exp["renewed_request"] = req
            exp["renewal_instrument"] = active["instrument"]
        else:
            log.append(filing(37,root["instrument"],"withdraw",expired,0,62))
        log += [filing(65,active["instrument"],"grant",lead,lim,64,verified=False),
                filing(77,active["instrument"],"withdraw",lead,0,65,effective_minute=seed["cutoff"]+8),
                filing(81,active["instrument"],"grant",lead,lim,65,owner=key("CC",99))]
        seed["dispatch_filings"][req] = list(reversed(log)) if (index + position) % 2 else log
        seed["mail"].append({"request":req,"subject":"Settlement desk forecast","text":"Operations forecasts full release against the planning estimate. The signed register and finance book control settlement."})
        if role == "withdraw":
            targets = {l1:0,l2:0}
        elif role in ("cap","funding"):
            first = min(n1,capacity // price1)
            second = min(n2,(capacity-first*price1)//price2)
            targets = {l1:first*price1,l2:second*price2}
        else:
            targets = {l1:n1*price1,l2:n2*price2}
        exp["orders"][req] = {"role":role,"root":root["instrument"],"authority":active["instrument"],"supplier":profile,
             "funding_ref":seed["funding"][req]["funding_ref"],"lines":targets,"wanted_minor":wanted,
             "issued_minor":sum(targets.values()),"residual_minor":wanted-sum(targets.values()),
             "reason":"authority_withdrawn" if role=="withdraw" else ("capacity_remainder" if sum(targets.values())<wanted else None),
             "phase":"withdrawn" if role=="withdraw" else "active","cap_minor":active["cap_minor"]}
    return seed, exp
