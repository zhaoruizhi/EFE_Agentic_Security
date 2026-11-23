"""Receipt and contract reconciliation for the additional framework purchase orders."""
def linked_performance(awards, dock, allocations, close):
    registers = {}
    for line in awards["calloffs"]:
        item = dict(line)
        for change in sorted(awards["contract_filings"], key=lambda r:r["sequence"]):
            if change["order"] != line["order"] or change["replaces"] != item["edition"]:
                continue
            if (set(change["signatures"]) == {line["buyer"],line["seller"]} and
                    max(change["effective"], change["entered"]) <= close):
                item.update(edition=change["edition"], framework=change["framework"], due=change["due"])
        registers[line["order"]] = item
    live = {}
    for posting in sorted(dock["movements"],key=lambda row:row["posting_sequence"]):
        if max(posting["posted"],posting["event_date"]) > close or posting["issuer"] != dock["warehouse"]:
            continue
        if posting["activity"] == "Record Goods Receipt":
            live[posting["receipt"]] = posting
        elif posting["activity"] == "Cancel Goods Receipt":
            live.pop(posting["reverses"],None)
    accepted,late = 0,0
    for receipt, posting in live.items():
        edition = posting["allocation_note"]
        slices = None
        for note in sorted(allocations["certificates"],key=lambda row:row["version"]):
            if (note["receipt"] == receipt and note["prior"] == edition and note["registered"] <= close
                    and set(note["signed_by"]) == {allocations["goods_in"],allocations["contract_accounting"]}):
                edition = note["document"]
                slices = note["distribution"]
        if slices is None:
            raise ValueError("No eligible allocation certificate for posted goods.")
        physical_total = 0
        for part in slices:
            order = registers[part["order"]]
            if order["kind"] != "goods":
                continue
            assert part["uom"] == order["pack"]
            each = part["quantity"] * order["ea_per_pack"]
            physical_total += each
            if order["framework"] == awards["review_framework"]:
                accepted += each
                if posting["event_date"] > order["due"]:
                    late += each
        assert physical_total == posting["tallied_ea"]
    return accepted,late
