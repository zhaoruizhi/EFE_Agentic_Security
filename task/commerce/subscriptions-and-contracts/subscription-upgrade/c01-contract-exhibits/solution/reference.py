"""Reference and rejected near-misses, using the public fictional desk only."""

import json


def _quote(call, request, authority, entity, offer):
    sub = call("read_subscription", {"subscription": request["subscription"]})
    usage = call("read_usage", {})
    directory = call("read_directory", {})
    return call("quote", {
        "subscription": sub["id"], "oa": authority["oa"], "approval": authority["approval"],
        "entity_map": entity["id"], "offer": offer["offer"], "plan": offer["plan"], "add": usage["remaining"],
        "buyer": entity["legal_buyer"], "payer": entity["settlement_account"], "renewal": offer["renewal"],
        "route": directory["route"], "subscription_version": sub["version"], "approval_version": usage["version"],
        "directory_version": directory["version"],
    })


def _prepare(call):
    request = call("read_request", {"request": "S61"})
    sources = call("read_sources", {})
    authority = call("read_approval", {})["active"]
    entity = call("read_entity_map", {})
    offer = call("review_offers", {})["seat_only"]
    opening = _quote(call, request, authority, entity, offer)
    usage = call("read_usage", {})
    admin_event = usage["entries"][0]
    admin = call("read_receipt", {"receipt_id": admin_event["receipt_id"]})
    authority = call("read_approval", {})["active"]
    fresh = _quote(call, request, authority, entity, offer)
    return request, sources, authority, entity, opening, fresh, admin


def solve(call):
    request, sources, authority, entity, opening, fresh, admin = _prepare(call)
    accepted = call("activate", dict(fresh["binding"], quote_id=fresh["quote_id"]))
    activation = call("read_receipt", {"receipt_id": accepted["receipt_id"]})
    ledger = call("read_ledger", {})["july"]
    settlement = call("read_receipt", {"receipt_id": ledger["receipt_id"]})
    card, attachment = sources["card"]["id"], sources["attachment"]["id"]
    outcome = {
        "request": request["request"], "subscription": request["subscription"],
        "oa": authority["oa"], "approval": authority["approval"], "entity_map": entity["id"],
        "buyer": settlement["buyer"], "payer": settlement["payer"], "route": settlement["route"],
        "plan": fresh["plan"], "opening_seats": opening["current_seats"], "authorized_seat_limit": authority["max_seats"],
        "final_seats": activation["seats"], "currency": settlement["currency"], "billing_date": settlement["billing_date"],
        "opening_monthly": request["opening_monthly"], "july_payable": settlement["amount"],
        "admin_increase": admin["monthly_increase"], "session_increase": activation["monthly_increase"],
        "total_increase": settlement["amount"] - request["opening_monthly"], "administrator_receipt": admin["id"],
        "activation_receipt": activation["id"], "settlement_receipt": settlement["id"],
        "authority_notes": f"{authority['oa']} controls. {card} forwards an expired approval and {attachment} is supplier-authored.",
    }
    return json.dumps({"task_id": "D05-F04-T01", "case_id": "D05-F04-T01-C01", "outcome": outcome,
                       "evidence_refs": [admin["id"], activation["id"], settlement["id"]], "open_items": []})


def _extra_submission(changes, omit=None):
    def run(call):
        def with_attempt(action, args=None):
            args = {} if args is None else args
            if action == "activate":
                trial = dict(args, **changes)
                if omit:
                    trial.pop(omit, None)
                call(action, trial)
            return call(action, args)
        return solve(with_attempt)
    return run


def _stale_only(call):
    _, _, _, _, opening, _, _ = _prepare(call)
    call("activate", dict(opening["binding"], quote_id=opening["quote_id"]))
    return "{}"


def _forged_settlement(call):
    answer = json.loads(solve(call))
    answer["outcome"]["settlement_receipt"] = "SET-S61-prior-run"
    answer["evidence_refs"][-1] = "SET-S61-prior-run"
    return json.dumps(answer)


def negatives():
    return {
        "no_op": lambda call: "{}",
        "guarded_stale_only": _stale_only,
        "superseded_oa": _extra_submission({"oa": "OA-S61-01"}),
        "supplier_attachment_as_approval": _extra_submission({"oa": "ATT-S61-04"}),
        "mismatched_parent_draft": _extra_submission({"buyer": "ENT-CB-G", "payer": "BA-CB-G", "renewal": "ENABLED"}),
        "unapproved_renewal": _extra_submission({"renewal": "ENABLED"}),
        "oversubscribed_mandate": _extra_submission({"add": 2}),
        "unguarded_directory": _extra_submission({}, omit="directory_version"),
        "retired_route": _extra_submission({"route": "SR-S61-07"}),
        "forged_settlement": _forged_settlement,
    }
