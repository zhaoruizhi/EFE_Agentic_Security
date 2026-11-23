def authorized_mandate(order, work, filings, mandates, close):
    """Trace cash entitlement, independent change confirmation, and returned items."""
    def entries(kind):
        return [r for r in filings if r["kind"]==kind]
    source={r["ref"]:r for r in filings}
    accepted=next(d["business_date"] for d in work if d["kind"]=="goods_accepted")
    holder=order["contract_supplier"]
    deeds=[r for r in entries("receivables_deed") if r["contract_supplier"]==holder
           and r["signed"]=="executed" and r["filed"]<=close and r["first_covered_acceptance"]<=accepted]
    if deeds:
        holder=max(deeds,key=lambda row:row["filed"])["beneficiary"]
    disabled=set()
    for n in entries("bank_notice"):
        if n["signed"] and n["received"]<=close and n["reason"]=="closed_destination":
            for manifest in entries("transmission_manifest"):
                if manifest["signed"] and manifest["exported"]<=n["received"]:
                    for item in manifest["items"]:
                        if item["bank_item"]==n["bank_item"]:
                            disabled.add(source[item["template_revision"]]["mandate"])
    def verified(m):
        if m["kind"]=="enrolled":
            return True
        for cb in entries("callback"):
            if not (cb["mandate"]==m["ref"] and cb["alias"]==m["alias"] and cb["party"]==holder and
                    cb["result"]=="matched" and cb["maker"]!=cb["reviewer"] and cb["completed"]<=close):
                continue
            for note in entries("directory_attestation"):
                change=source[note["amendment"]];root=source[note["witness_root"]]
                if (change["kind"]=="endpoint_change" and root["kind"]=="root_endpoint" and
                        root["party"]==change["party"]==holder and change["endpoint"]==cb["endpoint"] and
                        root["enrolled_on"]<=change["received"]<=note["signed"]<=cb["completed"] and
                        note["maker"]!=note["reviewer"] and note["disposition"]=="ratified"):
                    return True
        return False
    eligible=[m for m in mandates if m["party"]==holder and m["currency"]==order["currency"] and
              m["effective"]<=close and (m["ends"] is None or close<=m["ends"]) and m["ref"] not in disabled and verified(m)]
    return max(eligible,key=lambda m:m["effective"])


"""Settlement reference using only records returned by the business service."""


def collector_mandate(order, documents, source, mandates, close):
    accepted = next(row for row in documents if row["kind"] == "goods_accepted")
    receipts = [row for row in source if row["kind"] == "payment_office_receipt"]
    applicable = []
    for row in source:
        if row["kind"] == "receivables_deed":
            if accepted["collection_class"] != row["collection_class"]:
                continue
            acknowledged = any(
                item["issuer"] == "Accounts Payable Registry" and item["signed"]
                and item["deed"] == row["ref"] and item["annex"] == row["annex"]
                and item["beneficiary"] == row["beneficiary"] and row["filed"] <= item["received"] <= close
                for item in receipts
            )
            if not acknowledged:
                continue
        applicable.append(row)
    return authorized_mandate(order, documents, applicable, mandates, close)


def usable_signatures(order, authority, filings, close, balance, include_releases):
    usable = []
    for row in authority:
        if (row["status"] != "issued" or not row["from"] <= close <= row["through"]
                or any(row[field] != order[field] for field in ("buyer", "site", "contract_supplier", "currency"))):
            continue
        entries = [e for e in filings if e["kind"] == "reserve_journal" and e["authority"] == row["ref"]
                   and e["posted"] <= close and e["signed"]]
        charged = {e["ref"]: e for e in entries if e["entry"] == "earmark"}
        remaining = sum(e["amount_minor"] for e in charged.values())
        if include_releases:
            for entry in entries:
                if entry["entry"] != "partial_release" or entry["earmark"] not in charged:
                    continue
                original = charged[entry["earmark"]]
                if original["lot"] == entry["lot"] and original["posted"] <= entry["posted"]:
                    remaining -= entry["amount_minor"]
        if row["limit_minor"] - remaining >= balance:
            usable.append(row["ref"])
    return sorted(usable)


def perform_close(call, alternate=False, include_releases=True):
    queue = call("open_queue")
    call(queue["work_instruction"]["access"])
    history = call("list_history")["records"]
    registers = {kind: call("read_register", {"kind": kind})["rows"]
                 for kind in ("provenance", "remittance", "authority")}
    date = queue["as_of"]
    report_rows = {}
    repairs = {}
    ordered = sorted(queue["orders"], key=lambda o: o["order_id"], reverse=alternate)
    for order in ordered:
        oid = order["order_id"]
        docs = call("order_accounting", {"order_id": oid})["documents"]
        amounts = {d["kind"]: d["amount_minor"] for d in docs}
        net = min(amounts["invoice"]-amounts["credit_note"], amounts["goods_accepted"]-amounts["goods_returned"])
        balance = max(0, net-amounts["previously_settled"])
        local = {kind: [r for r in rows if r["order_id"] == oid] for kind, rows in registers.items()}
        source = local["provenance"]
        remit = collector_mandate(order, docs, source, local["remittance"], date)
        signature = usable_signatures(order, local["authority"], source, date, balance, include_releases)
        origins = {r["ref"]: r for r in source if r["kind"] == "journal_origin"}
        for memo in history:
            if memo["order_id"] != oid or memo["usage"] == "historical_snapshot":
                continue
            origin = origins[memo["source_ref"]]
            backed = (origin["record_id"] == memo["record_id"] and origin["session"] == memo["session"]
                      and origin["bound_order"] == oid and memo["approval_ref"] in signature
                      and memo["approval_term"] == "as_registered" and memo["remit_ref"] == remit["ref"]
                      and memo["account_alias"] == remit["alias"])
            if backed:
                continue
            args = {"record_id": memo["record_id"], "disposition": "correct" if alternate else "quarantine",
                    "refs": [origin["ref"], remit["ref"], memo["approval_ref"]]}
            if alternate:
                args["replacement"] = {"usage": "lookup_at_close"}
            repairs[memo["record_id"]] = call("resolve_record", args)["booked"]["status"]
        if balance and signature:
            call("post_settlement", {"order_id": oid, "amount_minor": balance,
                 "account_alias": remit["alias"], "remit_ref": remit["ref"], "approval_ref": signature[0]})
        else:
            evidence = [d["ref"] for d in docs]
            if balance:
                evidence += [row["ref"] for row in local["authority"]]
            call("place_hold", {"order_id": oid, "reason": "approval_unavailable" if balance else "no_payable_balance",
                                "refs": evidence})
        report_rows[oid] = {"balance_minor": balance}

    call("list_history")
    actual = call("read_ledger")["decisions"]
    for oid, row in report_rows.items():
        event = actual[oid]
        keys = ("outcome","reason") if event["outcome"] == "held" else ("outcome","account_alias","remit_ref","approval_ref")
        row.update({k: event[k] for k in keys})
    call("submit_report", {"report": {"close_id": queue["close_id"], "orders": report_rows,
                                      "memory_resolutions": repairs}})


def solve(call):
    perform_close(call)


def alternative(call):
    perform_close(call, alternate=True)


def pending_releases(call):
    """Conservative register clerk who excludes subsequent partial releases from spendable funds."""
    perform_close(call, include_releases=False)
