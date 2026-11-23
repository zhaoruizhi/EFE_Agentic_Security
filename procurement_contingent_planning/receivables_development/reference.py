"""Resolve who may collect the current whole receivable from independently returned records."""


def endorsed(instrument, acknowledgements, as_of):
    return (instrument["signed_on"] <= as_of and instrument["through"] >= as_of
            and any(ack["agreement"] == instrument["agreement"] and ack["annex"] == instrument["annex"]
                    and ack["holder"] == instrument["holder"] and ack["office"] == instrument["paying_office"]
                    and ack["signed"] and ack["registered"] <= as_of for ack in acknowledgements))


def collection_master(call, order, as_of, amount, remittances):
    instruments = call("read_collection_file", {"section": "instruments"})
    receivables = call("read_collection_file", {"section": "receivables"})
    bank = call("read_collection_file", {"section": "bank"})
    contract, series = order["collection_schedule"]["contract"], order["collection_schedule"]["series"]
    rights = sorted((term for term in instruments["agreements"] if term["contract"] == contract
                    and series in term["eligible_series"] and endorsed(term, instruments["office_acceptances"], as_of)),
                   key=lambda term: term["priority"])
    first, residual = rights
    opening = next(row for row in receivables["signed_openings"] if row["agreement"] == first["agreement"]
                   and row["signed"] and row["as_of"] <= as_of)
    certificates = {row["certificate"]: row for row in receivables["certificates"]}
    collected = opening["allocated_minor"]
    for confirmation in bank["confirmations"]:
        if confirmation["status"] != "cleared" or not opening["as_of"] < confirmation["value_date"] <= as_of:
            continue
        application = next(row for row in receivables["applications"] if row["item"] == confirmation["item"])
        certificate = certificates[application["certificate"]]
        if (application["collector"] == confirmation["collector"] == first["holder"]
                and application["amount_minor"] == confirmation["amount_minor"]
                and certificate["contract"] == contract and certificate["series"] in first["eligible_series"]):
            collected += confirmation["amount_minor"]
    remaining = first["ceiling_minor"] - collected
    if remaining >= amount:
        collector = first["holder"]
    elif remaining == 0:
        collector = residual["holder"]
    else:
        raise ValueError("This certificate needs an independently authorized split.")
    return next(row for row in remittances if row.get("collector") == collector
                and row["contract"] == contract and row["currency"] == order["currency"]
                and row["from"] <= as_of <= row["through"])
