def resolve_office(call,collect=True):
    docket=call("certification_docket")
    request=call("lodge_works_referral",{k:docket[k] for k in ("order_id","survey","office")})
    if request.get("status")!="received_for_review":
        raise ValueError("Client office did not acknowledge the referral")
    if collect:
        issued=call("collect_works_return",{"referral":request["referral"]})
        assert issued["status"] in {"signed","pending_by_close"}
    return docket["order_id"]


def opening_only(call):
    run(call,office_mode="skip")


def ack_only(call):
    run(call,office_mode="ack")
