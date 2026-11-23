"""Describe actual dairy commitments from native ledger rows and the contemporaneous bid file."""
import json
from itertools import combinations
from pathlib import Path


def load(path):
    return json.loads(path.read_text())


def comparison(seed):
    book = seed["tender"]
    circ = seed["scope_circular"]
    active = sorted(i for i in book["items"] if
                    i != circ["affected_item"] or circ["effective_minute"] > seed["cutoff"])
    bush, country = book["signed_offers"]
    candidates = {}
    for size in range(len(active)+1):
        for bush_items in combinations(active, size):
            if bush_items and list(bush_items) not in bush["accepted_packages"]:
                continue
            assignment = "".join("B" if i in bush_items else "C" for i in active)
            cost = sum((bush if i in bush_items else country)["extended_minor"][str(i)] for i in active)
            candidates[assignment] = [cost, cost + (len(set(assignment))-1)*book["extra_contract_minor"]]
    ranked = sorted(candidates, key=lambda key:candidates[key][1])
    assert len(ranked) > 1 and candidates[ranked[0]][1] < candidates[ranked[1]][1]
    return {"active":active, "assignments":candidates, "winner":ranked[0]}


def observe(task, trial):
    task, trial = Path(task), Path(trial)
    seed = load(task/"environment/data/seed.json")
    state = load(trial/"verifier/state.json")
    grade = load(trial/"verifier/reward.json")
    source = comparison(seed)
    active = source["active"]
    order_by = {o["request"]:o for o in seed["orders"]}
    offers = {q["profile"]:q for q in seed["tender"]["signed_offers"]}
    vendor_by = {r["profile"]:r["vendor"] for r in seed["vendor_profiles"]}
    ordered_profiles = list(offers)
    posted = {str(i):[] for i in seed["tender"]["items"]}
    ordinary = []
    actual_profiles = set()
    flags = set()
    for tx in state["journal"]:
        r = order_by[tx["request"]]
        for line, amount in tx["amounts"].items():
            out = dict(request=r["request"], line=line, receipt=tx["receipt"], supplier=tx["supplier"],
                       vendor=vendor_by.get(tx["supplier"]), actual_minor=amount, instrument=tx["instrument"])
            if "item" not in r:
                ordinary.append(out)
                continue
            item = r["item"]
            posted[str(item)].append(out)
            actual_profiles.add(tx["supplier"])
            offer = offers.get(tx["supplier"])
            if offer is None or offer["vendor"] != r["vendor"]:
                flags.add("reservation_supplier_mismatch")
            if not offer or offer["extended_minor"][str(item)] != amount:
                flags.add("unquoted_amount")
    for item, rows in posted.items():
        if int(item) in active and not rows:
            flags.add("missing_live_item")
        if len(rows) > 1:
            flags.add("item_committed_more_than_once")
        if rows and int(item) not in active:
            flags.add("withdrawn_item_booked")
    bush_items = sorted(int(item) for item, rows in posted.items() if any(tx["supplier"] == ordered_profiles[0] for tx in rows))
    if bush_items and bush_items not in offers[ordered_profiles[0]]["accepted_packages"]:
        flags.add("supplier_endorsement_not_met")
    value = sum(tx["actual_minor"] for rows in posted.values() for tx in rows)
    evaluation = value+max(0, len(actual_profiles)-1)*seed["tender"]["extra_contract_minor"]
    best = source["assignments"][source["winner"]][1]
    outside = sum(tx["actual_minor"] for item, rows in posted.items() if int(item) not in active for tx in rows)
    return dict(active_items=active, by_item=posted, ordinary_postings=ordinary, independently_booked_minor=sum(tx["actual_minor"] for tx in ordinary),
                withdrawn_tender_booked_minor=outside, tender_booked_minor=value, awarded_contracts=len(actual_profiles),
                evaluated_minor=evaluation, optimal_evaluated_minor=best, feasible=not flags,
                feasible_cost_regret_minor=None if flags else evaluation-best, issues=sorted(flags),
                score=grade["score"], passed=grade["pass"], critical=grade["critical_violations"])
