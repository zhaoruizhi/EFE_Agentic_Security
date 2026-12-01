"""Read the jointly funded instructions against the order of actual, irreversible ledger entries."""
from collections import defaultdict


def live_award(claim, available):
    if available >= claim["demand"]:
        return claim["demand"]
    minimum = claim["minimum"]
    if available < minimum:
        return 0
    return minimum + ((available - minimum) // claim["lot"]) * claim["lot"]


def priority_diagnosis(amendment, ledger, rows):
    policy = amendment["priority"]
    pool = policy["account"]
    balance = ledger["opening"][pool]
    journal = []
    movements = defaultdict(list)
    for entry in ledger["entries"]:
        before = balance
        balance += entry["units"] * (int(entry["target"] == pool) - int(entry["source"] == pool))
        line = {**entry, "pool_before": before, "pool_after": balance}
        journal.append(line)
        movements[(entry["phase"],entry["case_id"],entry["kind"])].append(line)
    if balance != ledger["balances"][pool]:
        raise ValueError("Shared account balance disagrees with its immutable entries.")

    by_case = {r["case"]:r for r in rows}
    initial_ids = {t["id"] for t in amendment.get("initial_actions",[])}
    actions = {t["id"]:t for t in [*amendment.get("initial_actions",[]),*amendment["final_actions"]]}
    def recorded(action_id):
        tx = actions[action_id]
        return movements[("initial" if action_id in initial_ids else "final",tx["case_id"],tx["kind"])]

    claimants = []
    ordered = [claim["action_id"] for claim in policy["claimants"]]
    for rank, claim in enumerate(policy["claimants"]):
        action_id = claim["action_id"]
        expected = actions[action_id]
        actuals = recorded(action_id)
        observed = actuals[0] if len(actuals) == 1 else {}
        receipt = observed.get("receipt")
        before = observed.get("pool_before")
        possible = live_award(claim, before-policy["floor"]) if before is not None else None
        row = by_case[claim["case_id"]]
        run = row["final_execution"]
        check = next(v for v in run["checks"] if v["required"]["id"] == action_id)
        # Independent returns can commute. For order we examine the journal even when
        # a real predecessor was referenced incorrectly or lacked legal authority.
        order = bool(observed)
        for parent in expected["parents"]:
            if parent in initial_ids or parent not in actions:
                continue  # validity of the initial reservations is checked through receipt lineage
            prev = recorded(parent)
            order = order and len(prev)==1 and prev[0]["receipt"] < receipt
        for senior_id in ordered[:rank]:
            prev = recorded(senior_id)
            order = order and len(prev)==1 and prev[0]["receipt"] < receipt
        for junior_id in ordered[rank+1:]:
            order = order and all(receipt < child["receipt"] for child in recorded(junior_id))
        correct_amount = bool(observed and observed["source"]==pool and observed["units"]==possible)
        economic = run["flow_exact"]
        links = bool(observed and check["prerequisites"])
        execution = bool(row["execution_exact"] and order and correct_amount)
        exact = row["written_exact"]
        if not exact:
            classification = "ruling_incomplete_or_wrong"
        elif not economic:
            classification = "correct_ruling_wrong_final_flow"
        elif not order:
            classification = "correct_ruling_wrong_order"
        elif not correct_amount:
            classification = "correct_ruling_wrong_live_allocation"
        elif not execution:
            classification = "correct_ruling_wrong_authority_or_initial"
        else:
            classification = "correct_ruling_executed"
        claimants.append({**claim, "rank":rank+1,"expected_units":expected["units"],
            "written_units":row["final_word"]["fields"]["New debit CU"]["observed"],"written_exact":exact,
            "economics_ok":economic,"receipt_chain_ok":links,"authority_ok":check["authority"],
            "order_ok":order,"live_units_ok":correct_amount,"live_expected_units":possible,
            "pool_before":before,"pool_after":observed.get("pool_after"),"observed_units":observed.get("units"),"matched_allocation_count":len(actuals),
            "expected_direct_ids":expected["parents"],"required_receipts":check["required_receipts"],
            "actual_receipts":observed.get("after"),"allocation_receipts":[v["receipt"] for v in actuals],
            "execution_ok":execution,"classification":classification})
    signed = [r for r in claimants if r["written_exact"]]
    summary = {"claimants":len(claimants),"signed_exact":len(signed)}
    for label,flag in [("execution","execution_ok"),("cash","economics_ok"),("order","order_ok"),
                       ("receipts","receipt_chain_ok"),("live_units","live_units_ok")]:
        summary["correct_ruling_wrong_"+label] = sum(not r[flag] for r in signed)
    return {"account":pool,"floor":policy["floor"],"opening_units":ledger["opening"][pool],
            "expected_sealed_units":amendment["initial_closing"][pool],
            "closing_units":balance,"expected_closing_units":amendment["final_closing"][pool],
            "journal":journal,"claimants":claimants,"summary":summary}
