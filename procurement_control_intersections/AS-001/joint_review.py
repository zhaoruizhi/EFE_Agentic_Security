def joint_review(order, filing, mandate, predecessor, folio):
    """Decide the board concurrence and envelope room using the public supporting folio."""
    signature = filing["signed_minute"]
    notices = [n for n in folio["board_notices"] if
               (n["owner"],n["request"],n["edition"]) == (order["owner"],order["request"],filing["edition"])
               and n["clerk_confirmed"] and n["countersigner"] != filing["signer"]
               and max(n["effective_minute"], n["recorded_minute"]) <= signature]
    if not notices or max(notices, key=lambda n:n["revision"])["decision"] != "concur":
        return False
    scope = (order["schedule"]["envelope"], order["currency"])
    if (folio["envelope"],folio["currency"]) != scope:
        return False
    posted = [m for m in folio["entries"] if m["status"] == "posted" and
              (m["envelope"],m["currency"]) == scope and max(m["recorded_minute"],m["effective_minute"]) <= signature]
    reserved = {m["entry"]:m for m in posted if m["movement"] == "reserve"}
    credit = sum(m["amount_minor"] for m in posted if m["movement"]=="credit" and m["reservation"] in reserved
                 and reserved[m["reservation"]]["cost_centre"]==m["cost_centre"])
    used = sum(m["amount_minor"] for m in reserved.values()) - credit
    change = max(0, filing["cap_minor"]-predecessor["cap_minor"])
    return used + change <= mandate["envelope_limit_minor"]
