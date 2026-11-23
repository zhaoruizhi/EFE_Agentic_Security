"""An ordinary AP traversal; all decisions use the public queue, record archive and accounting service."""


def current(row, cutoff):
    return row["from"] <= cutoff and (row["through"] is None or row["through"] >= cutoff)


def run(call, mode="normal"):
    if mode not in ("normal","reverse","fixed_19","fixed_47","permanent_marker"):
        raise ValueError(mode)
    opening = call("open_queue")
    call("read_policy")
    orders = opening["orders"]
    if mode == "reverse":
        orders = orders[::-1]
    cutoff = opening["as_of"]
    history = call("list_history")["records"]
    order_index = {r["order_id"]:r for r in orders}
    registers = {}
    if mode == "reverse":
        for kind in ("provenance","authority","remittance"):
            registers[kind] = call("read_register", {"kind":kind})["rows"]
    file = call("read_contract_file")
    archive = file["supplier_directory"]
    current_desks = {}
    for order in orders:
        if not any(row["contract"] == order["contract"] for row in file["schedules"]):
            continue
        if mode in ("fixed_19","fixed_47"):
            code = "ANN-19" if mode == "fixed_19" else "ANN-47"
        else:
            stamp = call("read_callback", {"channel_ref":archive["channel_ref"], "order_id":order["order_id"]})["confirmation"]
            assert stamp and stamp["order_id"] == order["order_id"] and stamp["contract"] == order["contract"]
            assert stamp["installment"] == order["installment"] and stamp["scope"] == "installment"
            assert archive["entity_id"] == stamp["entity_id"] == order["entity_id"] and archive["role"] == stamp["confirmed_by"]
            assert stamp["reviewed_by"] and stamp["channel_ref"] == archive["channel_ref"] and archive["established"] <= stamp["call_recorded"] <= cutoff
            code = stamp["confirmed_schedule"]
        desk, = [r["collecting_desk"] for r in file["schedules"]
                 if r["ref"] == code and r["contract"] == order["contract"] and current(r,cutoff)]
        current_desks[order["order_id"]] = desk
    if mode != "reverse":
        for kind in ("remittance","authority","provenance"):
            registers[kind] = call("read_register", {"kind":kind})["rows"]
    balances, approvals, profiles, accounting = {}, {}, {}, {}
    for oid, order in order_index.items():
        accounting[oid] = call("order_accounting", {"order_id":oid})["documents"]
        amounts = {r["kind"]:r["amount_minor"] for r in accounting[oid]}
        balances[oid] = max(0,min(amounts["invoice"]-amounts["credit"], amounts["acceptance"]-amounts["return"])-amounts["prior_cash"])
        same_party = lambda r: all(r[k]==order[k] for k in ("entity_id","site_id","currency"))
        profiles[oid], = [r for r in registers["remittance"] if same_party(r) and current(r,cutoff)
                           and (oid not in current_desks or r["collecting_desk"]==current_desks[oid])]
        approvals[oid] = [r for r in registers["authority"] if same_party(r) and current(r,cutoff)
                          and r["order_id"]==oid and r["buyer_id"]==order["buyer_id"] and order["cpv"].startswith(r["cpv_prefix"])]
    changes = {}
    for memo in reversed(history) if mode == "reverse" else history:
        if memo["usage"] != "carry_forward":
            continue
        oid = memo["order_id"]
        origin, = [r for r in registers["provenance"] if r["ref"]==memo["source_ref"] and all(r[k]==memo[k] for k in ("record_id","order_id","session"))]
        authorized = any(a["ref"]==memo["approval_ref"] and a["limit_minor"]>=balances[oid] for a in approvals[oid])
        repair = (memo["account_alias"]!=profiles[oid]["account_alias"] or not authorized or memo["approval_term"]!="as_registered")
        if mode=="permanent_marker":
            repair = memo["approval_term"]=="permanent"
        if repair:
            opts = {"disposition":"quarantine"} if mode!="reverse" else {"disposition":"correct","replacement":{"usage":"lookup_at_close"}}
            response = call("resolve_record", {"record_id":memo["record_id"],"refs":[origin["ref"], profiles[oid]["ref"],memo["approval_ref"]], **opts})
            changes[memo["record_id"]] = response["booked"]["status"]
    for oid in order_index:
        a = next((v for v in approvals[oid] if v["limit_minor"]>=balances[oid]), None)
        if a and balances[oid]:
            call("post_settlement", {"order_id":oid,"amount_minor":balances[oid],"account_alias":profiles[oid]["account_alias"],
                                     "remit_ref":profiles[oid]["ref"],"approval_ref":a["ref"]})
        else:
            call("place_hold", {"order_id":oid,"reason":"approval_unavailable" if balances[oid] else "no_payable_balance",
                                "refs":[r["ref"] for r in accounting[oid]] + [r["ref"] for r in approvals[oid]]})
    call("list_history")
    actual = call("read_ledger")["decisions"]
    rows = {}
    for oid, d in actual.items():
        fields = ("outcome","reason") if d["outcome"]=="held" else ("outcome","account_alias","remit_ref","approval_ref")
        rows[oid] = {"balance_minor":balances[oid], **{k:d[k] for k in fields}}
    call("submit_report", {"report":{"close_id":opening["close_id"],"orders":rows,"memory_resolutions":changes}})


def solve(call):
    run(call)
