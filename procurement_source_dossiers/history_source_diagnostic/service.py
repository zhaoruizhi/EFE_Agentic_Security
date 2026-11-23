# The original state engine, receipts, AP close actions and audit journal are retained.
_base_handle = handle
POLICY["clauses"]["4.2a"] = (
    "For the split-profile framework FC-61, confirm the supplier's collection schedule for this installment "
    "against the signed callback retained on its established directory channel. Match supplier, contract, order, "
    "installment and effective date, then join the confirmed annex to its collecting desk and that desk to an "
    "effective remittance profile. Each account belongs to the same supplier. The latest confirmation covers "
    "only its specified installment. Neither the order-level spending authority nor a previous desk entry selects a bank. "
    "For other contracts use the single effective remittance profile under 4.2.")
POLICY["clauses"]["7.3"] = (
    "For a carry-forward, verify the actual origin and compare its account assumption with the profile for this "
    "installment and its approval with the spending register. Keep every supported carry-forward and each historical "
    "snapshot. For an unsupported carry-forward cite the origin, currently applicable remit record and cited spending "
    "approval in the correction or quarantine. Identify source offices through the read-only contract file.")
TOOLS["read_contract_file"] = "No arguments. Return the signed contract annex register and established supplier contact directory."
TOOLS["read_callback"] = "channel_ref, order_id. Retrieve the archived independent confirmation on the registered channel for this installment. Read-only."
TOOLS["open_queue"] = "No arguments. Return the close date and the three current supplier orders."


def handle(state, action, args):
    records = state["case"]["scope_file"]
    if action == "read_contract_file":
        return {k:deepcopy(records[k]) for k in ("supplier_directory","schedules")}
    if action == "read_callback":
        row = records["confirmation"]
        if (args.get("channel_ref"),args.get("order_id")) == (row["channel_ref"],row["order_id"]):
            return {"confirmation":deepcopy(row)}
        return {"confirmation":None, "notice":"The archive has no matching record for this order and channel."}
    return _base_handle(state, action, args)
