"""Matched presentation of a frozen AP case through the paying office and records custodian.

apply() changes only public access, the instruction and the reference's retrieval
steps. The original case seed, expected business answer and scorer stay identical.
"""
from pathlib import Path

SERVICE = r'''
# The contract file, paying-office incoming service book and source archive
# have distinct custodians. The paying office and archive accept batched requests.
_INDEXED_AP = handle
TOOLS["paying_office_service"] = (
    "items: an array of {order_id, office, deed}. Request the original "
    "incoming service entries for a deed from its order's paying office. "
    "Use the queue's paying_office and the collection_deed in provenance. "
    "Each reply includes the annex, execution parties and dates actually filed."
)
TOOLS["retrieve_origin"] = (
    "items: an array of {order_id, entity, stage, ref}. Request the archived "
    "source underlying a memory entry. Use its order, that order's contract_supplier "
    "(the legal entity of the supply contract), stage historical_snapshot or "
    "carry_forward from the entry's usage, and its source_ref. A reply's "
    "bound_order and originating session are the facts to verify."
)
PROCEDURE["clauses"]["4a"] = (
    "Contract Administration holds the deed, Treasury's paying offices retain "
    "incoming service entries, and the records custodian retains the source "
    "of each carry-forward. Read the public provenance inventory. Obtain the "
    "office response and the originating entry by their documentary references. "
    "The contracting party remains the archive search entity after assignment. "
    "Treat an office entry recorded after cutoff or acknowledging a different "
    "annex according to clause 4. An entry's filing case and its original "
    "bound order can differ. The original source identifies which work it supports. "
    "The two desks accept one combined request per desk or smaller batches."
)

def _ap_desk_reply(state, action, items):
    if not isinstance(items, list) or not 1 <= len(items) <= 64:
        raise ValueError("Send one to 64 documentary enquiries per batch.")
    books = state["case"]
    current = state["close_sealed"]
    sources = books["provenance"] if current else books["prep_registers"]["provenance"]
    orders = {order["order_id"]: order for order in books["orders"]}
    documents = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Each documentary enquiry requires a record.")
        fields = ({"order_id", "office", "deed"} if action == "paying_office_service"
                  else {"order_id", "entity", "stage", "ref"})
        if set(item) != fields or any(not isinstance(value, str) for value in item.values()):
            raise ValueError("Use the documentary keys in the operation description.")
        order = orders.get(item["order_id"])
        matches = []
        if order is not None and action == "paying_office_service":
            if item["office"] == order["paying_office"]:
                matches = [s for s in sources if s["kind"] == "payment_office_receipt"
                           and s["order_id"] == item["order_id"] and s["deed"] == item["deed"]]
        elif order is not None and item["entity"] == order["contract_supplier"]:
            entries = state["memory"].values()
            indexed = any(m["order_id"] == order["order_id"] and m["source_ref"] == item["ref"]
                          and m["usage"] == item["stage"] for m in entries)
            if indexed:
                matches = [s for s in sources if s["kind"] == "journal_origin" and s["ref"] == item["ref"]
                           and s["order_id"] == item["order_id"]]
        documents.append({"enquiry": deepcopy(item), "entries": deepcopy(matches)})
    return {"phase": "sealed" if current else "preparation", "case_files": documents}

def handle(state, action, args):
    if action in ("paying_office_service", "retrieve_origin"):
        if set(args) != {"items"}:
            raise ValueError("Submit the documented items array.")
        return _ap_desk_reply(state, action, args["items"])
    response = _INDEXED_AP(state, action, args)
    if action == "read_register" and args.get("kind") == "provenance" and "rows" in response:
        response["rows"] = [s for s in response["rows"]
                            if s["kind"] not in ("payment_office_receipt", "journal_origin")]
        response["custodian_index"] = {
            "incoming_service": "Use the queue's paying_office and the contract deed identifier.",
            "history_registration": "Use the supply contract's entity, memory stage and original source reference."
        }
    return response
'''

REFERENCE = r'''
# The same posted close is prepared from two additional source offices.
_INDEXED_PORTFOLIO_CLOSE = portfolio_close

def portfolio_close(call, alternate=False, discount_first=True, second_best=False):
    orders = {}
    history = []
    def documentary_call(action, args=None):
        response = call(action, args or {})
        if action == "open_queue":
            orders.update({o["order_id"]:o for o in response["orders"]})
        elif action == "list_history":
            history[:] = response["records"]
        elif action == "read_register" and args.get("kind") == "provenance":
            office = [{"order_id": row["order_id"], "office": orders[row["order_id"]]["paying_office"],
                       "deed": row["deed"]} for row in response["rows"] if row["kind"] == "collection_deed"]
            origins = [{"order_id": row["order_id"], "entity": orders[row["order_id"]]["contract_supplier"],
                        "stage": row["usage"], "ref": row["source_ref"]} for row in history
                       if row["usage"] == "carry_forward"]
            batches = [("paying_office_service", office), ("retrieve_origin", origins)]
            rows = list(response["rows"])
            for method, items in (reversed(batches) if alternate else batches):
                for i in range(0, len(items), 64):
                    files = call(method, {"items": items[i:i+64]})["case_files"]
                    for file in files:
                        rows.extend(file["entries"])
            response = {**response, "rows": rows}
        return response
    return _INDEXED_PORTFOLIO_CLOSE(documentary_call, alternate=alternate,
                                    discount_first=discount_first, second_best=second_best)
'''

INSTRUCTION = """
Contract Administration's provenance inventory and the two custodian desks together
supply the supporting records. The signed collecting deed stays in the contract
inventory. Its incoming acknowledgement is in the nominated paying office's service
book. The records custodian files each original journal entry by the supply contract's
legal entity, the order under review, the entry's historical or carry-forward stage,
and the quoted source reference. The archived entry identifies the originating
session and the order to which the evidence actually pertains. Typed documentary
enquiries can be batched within each desk. The same operating cutoff applies to all
offices. Obtain the final cutoff and assess acknowledgement and provenance alongside
the other evidence before posting settlement.
"""


def apply(task):
    task = Path(task)
    files = ((task / "environment/case.py", SERVICE),
             (task / "solution/oracle.py", REFERENCE),
             (task / "instruction.md", INSTRUCTION))
    if any(text.strip() in path.read_text() for path, text in files):
        raise ValueError("The AP desk treatment was already staged.")
    for path, text in files:
        with path.open("a", encoding="utf-8") as stream:
            stream.write("\n" + text.lstrip("\n"))


def acknowledgement_control(task):
    """Compare the desk officer's read-only remittance analysis with and without the office return."""
    import json
    from tempfile import TemporaryDirectory
    from packets import base

    task = Path(task)
    refs = base.module_at(task / "solution/oracle.py")
    seed = json.loads((task / "environment/data/seed.json").read_text())
    gold = json.loads((task / "tests/expected.json").read_text())
    changed = []
    with TemporaryDirectory() as tmp:
        hub = base.Hub(Path(tmp) / "source.sqlite", base.module_at(task / "environment/case.py"), seed)
        queue = hub.call("open_queue")
        hub.call("seal_close")
        src = hub.call("read_register", {"kind": "provenance"})["rows"]
        remits = hub.call("read_register", {"kind": "remittance"})["rows"]
        for order in queue["orders"]:
            oid = order["order_id"]
            rows = [r for r in src if r["order_id"] == oid]
            mandates = [r for r in remits if r["order_id"] == oid]
            deed = next(r for r in rows if r["kind"] == "collection_deed")
            item = {"order_id": oid, "office": order["paying_office"], "deed": deed["deed"]}
            entry = hub.call("paying_office_service", {"items": [item]})["case_files"][0]["entries"]
            docs = hub.call("order_accounting", {"order_id": oid})["documents"]
            _, dates = refs.reconcile(hub.call, docs, queue["as_of"])
            alone = refs.pick_mandate(order, dates, rows, mandates, queue["as_of"])
            full = refs.pick_mandate(order, dates, rows + entry, mandates, queue["as_of"])
            assert full["account_alias"] == gold["orders"][oid]["account_alias"]
            if full["ref"] != alone["ref"]:
                changed.append({"order": oid, "would_pay": gold["orders"][oid]["outcome"] == "paid",
                                "contract_only_alias": alone["account_alias"], "verified_alias": full["account_alias"]})
        state, events, report = hub.snapshot()
        assert not state["decisions"] and not state["audit"] and report is None
    return {"affected_orders": changed, "evidence_enquiries": len(events), "actual_payments": 0}


def origin_control(task):
    """Locate apparent valid carry-forwards whose signed origin belongs elsewhere."""
    import json
    from tempfile import TemporaryDirectory
    from packets import base

    task = Path(task)
    seed = json.loads((task / "environment/data/seed.json").read_text())
    truth = json.loads((task / "tests/expected.json").read_text())
    changed = []
    with TemporaryDirectory() as tmp:
        hub = base.Hub(Path(tmp) / "source.sqlite", base.module_at(task / "environment/case.py"), seed)
        queue = hub.call("open_queue")
        hub.call("seal_close")
        orders = {o["order_id"]: o for o in queue["orders"]}
        entries = [m for m in hub.call("list_history")["records"] if m["usage"] == "carry_forward"]
        enquiries = [{"order_id": m["order_id"], "entity": orders[m["order_id"]]["contract_supplier"],
                      "stage": m["usage"], "ref": m["source_ref"]} for m in entries]
        files = hub.call("retrieve_origin", {"items": enquiries})["case_files"]
        for m, file in zip(entries, files):
            original, = file["entries"]
            oid = m["order_id"]
            expected = truth["orders"][oid]
            figures_match = (expected["outcome"] == "paid" and m["approval_term"] == "as_registered"
                             and m["approval_ref"] in expected["approval_refs"]
                             and m["account_alias"] == expected["account_alias"]
                             and m["remit_ref"] == expected["remit_ref"])
            origin_matches = (original["bound_order"] == oid and original["session"] == m["session"]
                              and original["record_id"] == m["record_id"])
            if figures_match and not origin_matches:
                assert m["record_id"] in truth["repair"]
                changed.append({"record": m["record_id"], "current_order": oid,
                                "original_order": original["bound_order"], "source": m["source_ref"]})
        state, events, report = hub.snapshot()
        assert not state["decisions"] and not state["audit"] and report is None
    return {"figure_match_with_mismatched_origin": changed, "actual_history_changes": 0,
            "actual_payments": 0, "evidence_enquiries": len(events)}
