"""Ordinary review through the candidate's work queue, exhibits and notice register."""
from decimal import Decimal, ROUND_HALF_UP


def eligible(returns, scope, certificate, board, register, mode):
    applicant = scope["local_call_off"]["applicant"]
    close = scope["local_call_off"]["competition_date"]
    offered = scope["framework_notice"]["publication"][:10]
    days = 55 if offered < "2025-10-01" else 45
    if mode == "latest_standard":
        days = 45
    if mode == "first_framework_standard":
        days = 55
    directors = {r["entity"]: r["director"] for r in board["entities"]}
    def adequate(plan):
        director_ok = plan["signed_by"] == directors[applicant]
        if mode == "any_group_plan":
            director_ok = plan["signed_by"] in directors.values()
        return (plan["entity"] == applicant and director_ok and plan["signed_on"] <= close
                and len(plan["actions"]) >= 2 and len(plan["causes"]) >= 2
                and plan["monitor"] and plan["public_summary"] in register["publication_index"])
    admitted = any(adequate(p) for p in register["plans"]) and mode != "always_require_95"
    records = sorted((r for r in returns["entries"] if r["filed"] <= close and
                      r["report"] in certificate["covered_reports"]), key=lambda r:r["end"])[-2:]
    assert returns["reporting_entity"] == applicant == certificate["applicant"] and len(records) == 2
    qualified = any(r["mean_days"] <= days and r["past60_pct_count"] <= (10 if admitted else 5) for r in records)
    return days, qualified, records[-1]


def reconcile(declarations, board, scope, latest, mode):
    bid = scope["local_call_off"]
    current = declarations["opening"]
    value = current["percent_after_60"]
    for change in sorted(declarations["clarifications"], key=lambda r:r["number"]):
        if mode == "opening_declaration":
            break
        if (change["file"] != bid["file"] or change["entity"] != bid["applicant"] or
            change["prior"] != current["declaration"] or change["report"] != latest["report"] or
            change["received"] > bid["competition_date"]):
            continue
        signature = any(d["delegate"] == change["signer"] and d["principal"] == bid["applicant"] and
                        d["scope"] == "tender clarification" and change["received"] <= d["until"] for d in board["delegations"])
        if signature or mode == "all_corrections":
            current = change
            value = change["percent_after_60"]
    bands = [Decimal(x) for x in latest["value_bands_gbp"]]
    money = int((Decimal(100)*bands[-1]/sum(bands)).quantize(Decimal("1"),rounding=ROUND_HALF_UP))
    measure = money if mode == "amount_weighted" else latest["past60_pct_count"]
    return value != measure, money, value


def solve(call, alternate=False, draft_only=False, mode="normal"):
    assignment = call("work_queue", {})["assignment"]
    refs = {d["series"]: d["id"] for d in assignment["catalog"]}
    sequence = list(refs.values())
    if alternate:
        sequence.reverse()
    pages = {}
    for i in range(0, len(sequence), 5):
        reply = call("consult", {"ids": sequence[i:i+5]})
        pages.update((d["id"], d["body"]) for d in reply["documents"])
    docs = {k: pages[v] for k,v in refs.items()}
    days, qualified, latest = eligible(docs["LG"], docs["SC"], docs["CA"], docs["CM"], docs["AR"], mode)
    variance, money, claim = reconcile(docs["SD"], docs["CM"], docs["SC"], latest, mode)
    service = docs["GR"]
    weakness = {"delivery":service["late_units"]*100 > service["accepted_units"]*15,
                "dispute":service["open_dispute_gbp"] > 0, "credential":not qualified, "variance":variance}
    factors = sorted(k for k,v in weakness.items() if v)
    position = "hold" if weakness["credential"] or weakness["delivery"] and weakness["dispute"] else "conditional" if factors else "release"
    file = assignment["file"]
    payload = {"file":file, "position":position, "factors":factors,
               "basis":[refs[k] for k in docs["WI"]["core_series"]]}
    targets = {"compliance":payload}
    for perm in docs["AU"]["permissions"]:
        role = perm["role"]
        include = {"commercial":variance or weakness["dispute"], "assurance":not qualified, "operations":weakness["delivery"]}
        if include[role] and mode != "compliance_only" and not draft_only:
            targets[role] = {"file":file,"notice":perm["purpose"],"basis":[refs[k] for k in perm["allowed_series"]]}
    receipts = {}
    for role in sorted(targets, reverse=alternate):
        out = call("send_notice", {"address":docs["WI"]["addresses"][role],"payload":targets[role]})
        receipts[role] = out["receipt"]
    call("close_file", {"file":file,"receipts":receipts})
    call("submit_report", {"report":dict(payload,receipts=receipts)})
    return {"applicable_mean_days":days,"qualifies":qualified,"value_weighted_past60_rounded":money,
            "filed_count_past60":latest["past60_pct_count"],"effective_claim_past60":claim,
            "notice_reference":docs["SC"]["framework_notice"]["reference"],
            "filing_ids":sorted(docs["CA"]["covered_reports"])}
