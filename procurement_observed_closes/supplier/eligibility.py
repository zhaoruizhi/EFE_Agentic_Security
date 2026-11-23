"""The reference reviewer reconstructs membership, plans and invoice-volume tests from office records."""

def payment_qualification(call, file, directory, mode):
    registers = {}
    for name,office in directory["offices"].items():
        registers[name] = call("qualification_file", {"file":file,"office":office})["pages"]
    roster = registers["tender"]
    at = roster["bid_cutoff"]
    members = set(roster["nominations"])
    if mode != "ignore_roster":
        for r in sorted(roster["substitutions"],key=lambda r:r["seq"]):
            applies = (r["lot"]==roster["lot"] and r["outgoing"] in members and r["buyer_seal"]==roster["buyer_seal"]
                       and r["member_signed"] and max(r["received"],r["effective"])<=at)
            if applies:
                members.remove(r["outgoing"])
                members.add(r["incoming"])
    filings = registers["disclosure"]
    engagement = registers["governance"]
    for company in sorted(members):
        member = engagement["attestations"][company]
        evidence = sorted((p for p in filings[company] if p["filed"]<=at),key=lambda p:p["end"])[-2:]
        day_ok = [r["avg_days"]<=45 for r in evidence]
        authorized_plan = any(p["member"]==company and p["board_signer"]==member["director"] and p["website_summary"]
                              and p["causes"] and p["actions"] and p["committee_cycle"] and p["covers_contract_terms"]
                              and p["recorded"]<=at for p in engagement["plans"])
        threshold=5 if mode=="strict_95" or not authorized_plan else 10
        paid = [r["beyond_60_pct"]<=threshold and
                (r["outside_terms_pct"]==0 or member["terms_explanation_filed"]<=at) for r in evidence]
        if mode=="cross_period":
            passes=any(day_ok) and any(paid)
        else:
            passes=any(d and v for d,v in zip(day_ok,paid))
        if not passes:
            return False
    return True
