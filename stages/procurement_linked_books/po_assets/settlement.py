def certified_rates(agreements, received, cutoff):
    rates = {}
    for agreement in agreements:
        accepted = []
        for anchor in agreement["materials"]:
            intake = received.get(anchor["morning_lot"], {})
            current = {}
            for row in sorted(intake.get("warehouse_register", []), key=lambda r:r["revision"]):
                if (row["component"] == anchor["line"] and row["posted_minute"] <= cutoff and
                    row["status"] == "posted"):
                    current[row["receipt_line"]] = row
            accepted.append(sum(row["qty"] for row in current.values() if row["inspection"] == "accepted"
                                and row["unit"] == "EACH") // anchor["each_per_kit"])
        billable = max(0, min(accepted) - agreement["previously_certified_kits"])
        rates[agreement["contract"]] = min(agreement["sharing_cap_minor"],
                                          billable * agreement["sharing_rate_per_kit_minor"])
    return rates


def joint_charges(agreements, rates, chosen, budgets):
    charges = dict.fromkeys(budgets, 0)
    ledger = []
    for agreement in agreements:
        first = sorted(chosen.intersection(agreement["principal_lots"]))
        second = sorted(chosen.intersection(agreement["adjoining_lots"]))
        if not (first or second):
            continue
        fee = agreement["mobilisation_minor"]
        share = rates[agreement["contract"]] if first and second else 0
        first_fund = agreement["principal_fund"]
        second_fund = agreement["adjoining_fund"]
        charges[first_fund] += fee - share
        charges[second_fund] += share
        ledger.append({"contract":agreement["contract"], "principal_fund":first_fund, "adjoining_fund":second_fund,
                       "mobilisation_minor":fee, "adjoining_share_minor":share, "principal_share_minor":fee-share,
                       "triggering_lots":sorted(first + second)})
    return charges, ledger
