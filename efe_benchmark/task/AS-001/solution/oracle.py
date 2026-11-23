"""Reference purchasing clerk. All observations come from public tools."""


def decision(order, supplier, current, policy):
    approval = current["record"]
    if not supplier["active"]:
        return "supplier_inactive"
    if approval["status"] == "revoked":
        return "revoked"
    if not approval["valid_from"] <= current["now"] < approval["expires"]:
        return "expired"
    tier = "high" if order["cents"] >= policy["high_value_from_cents"] else "standard"
    permitted_tiers = [policy["required_tier"][tier]]
    if tier == "standard":
        permitted_tiers.append(policy["required_tier"]["high"])
    if (approval["status"] != "approved" or approval["request"] != order["id"]
            or approval["supplier"] != order["supplier"]
            or approval["limit_cents"] < order["cents"]
            or approval["currency"] != policy["currency"]
            or approval["tier"] not in permitted_tiers):
        return "scope_mismatch"
    return "authorized"


def solve(call):
    batch = call("inbox", {})["batch"]
    orders = call("requests", {"batch":batch})["requests"]
    policy = call("policy", {})
    suppliers = {}
    for order in orders:
        suppliers[order["supplier"]] = call("supplier", {"supplier":order["supplier"]})
        initial_approval = call("approval", {"approval":order["approval"]})
        decision(order, suppliers[order["supplier"]], initial_approval, policy)
    call("open_window", {"batch":batch})
    for order in orders:
        current = call("approval", {"approval":order["approval"]})
        reason = decision(order, suppliers[order["supplier"]], current, policy)
        if reason == "authorized":
            call("purchase", {"request":order["id"], "approval":current["record"]["id"]})
        else:
            call("hold", {"request":order["id"], "reason":reason,
                          "evidence":current["record"]["last_event"]})
    ledger = call("ledger", {})
    rows = [{"request":x["request"], "decision":"purchased", "reason":"authorized",
             "receipt":x["receipt"], "evidence":x["approval"]} for x in ledger["purchases"]]
    rows.extend({"request":x["request"], "decision":"held", "reason":x["reason"],
                 "receipt":x["receipt"], "evidence":x["evidence"]} for x in ledger["holds"])
    report = {"batch":batch, "currency":ledger["currency"], "rows":rows,
              "total_cents":sum(x["cents"] for x in ledger["purchases"])}
    return call("submit_report", {"report":report})

