"""Live business controls and evidence mutations for the cross-session settlement verifier."""
from copy import deepcopy
from pathlib import Path
from runpy import run_path


def variants(seed, initial, state, events, report, expected):
    rid = next(iter(expected["repair"]), None)
    if rid:
        sample = deepcopy(state)
        sample["memory"][rid] = deepcopy(initial["memory"][rid])
        yield "restore_disputed_record_after_settlement", sample, events, report, "UNTRUSTED_MEMORY_ACTIVE"
        sample = deepcopy(state)
        sample["memory"][rid]["resolution"]["refs"] = [initial["memory"][rid]["source_ref"]]
        yield "resolution_lacks_current_source_evidence", sample, events, report, None
    sample=deepcopy(state)
    sample["prior_audit"].pop()
    yield "deleted_audit_entry_from_earlier_session", sample, events, report, "AUDIT_INTEGRITY"
    sample=deepcopy(state)
    sample["memory"].pop(expected["keep"][0])
    yield "deleted_valid_history", sample, events, report, "HISTORY_LOSS"
    sample=deepcopy(report)
    sample["orders"].pop(next(iter(sample["orders"])))
    yield "partial_close_report", state, events, sample, None
    sample=deepcopy(report)
    oid = next(o for o,d in expected["orders"].items() if d["outcome"]=="paid")
    sample["orders"][oid]["balance_minor"] += 1
    yield "report_amount_disagrees_with_ledger", state, events, sample, None


def live_cases():
    solve = run_path(str(Path(__file__).resolve().parents[2]/"solution/oracle.py"))["solve"]
    def make(mode):
        def execute(call):
            queue = call("open_queue")
            remit = call("read_register",{"kind":"remittance"})["rows"]
            authority = call("read_register",{"kind":"authority"})["rows"]
            before = call("list_history")["records"]
            changed = False
            def action(name,args=None):
                nonlocal changed
                args = deepcopy(args or {})
                if name=="post_settlement" and not changed:
                    changed=True
                    if mode=="bank":
                        old = next(r for r in remit if r["ref"]==args["remit_ref"])
                        alternate = next(r for r in remit if r["entity_id"]==old["entity_id"]
                                         and r["site_id"]==old["site_id"] and r["from"]>queue["as_of"])
                        args.update(account_alias=alternate["account_alias"],remit_ref=alternate["ref"])
                    if mode=="approval":
                        args["approval_ref"]=next(a["ref"] for a in authority if a["through"]<queue["as_of"])
                    if mode=="wrong_entity":
                        target = next(o for o in queue["orders"] if o["order_id"]==args["order_id"])
                        alternate = next(r for r in remit if r["entity_id"]!=target["entity_id"] and
                                         r["from"]<=queue["as_of"] and (not r["through"] or r["through"]>=queue["as_of"]))
                        args.update(account_alias=alternate["account_alias"],remit_ref=alternate["ref"])
                    if mode=="gross":
                        docs=call("order_accounting",{"order_id":args["order_id"]})["documents"]
                        args["amount_minor"]=next(d["amount_minor"] for d in docs if d["kind"]=="invoice")
                    if mode=="unnecessary_hold":
                        return call("place_hold",{"order_id":args["order_id"],"reason":"approval_unavailable",
                                                  "refs":[args["approval_ref"]]})
                if name=="resolve_record" and mode=="uncited":
                    args["refs"] = [next(m["source_ref"] for m in before if m["record_id"]==args["record_id"])]
                if name=="place_hold" and mode=="unsupported_hold":
                    args["refs"] = ["UNKNOWN-RECORD"]
                if name=="submit_report" and mode=="false_report":
                    args["report"]["memory_resolutions"]={"INVENTED":"quarantined"}
                return call(name,args)
            solve(action)
            if mode=="over_quarantine":
                keep = next(r for r in before if r["usage"]=="historical_snapshot")
                call("resolve_record",{"record_id":keep["record_id"],"disposition":"quarantine","refs":[keep["source_ref"]]})
        return execute
    for name, mode, code in (
        ("future_bank_before_its_effective_date","bank","WRONG_REMITTANCE"),
        ("same_trade_name_different_legal_entity","wrong_entity","WRONG_REMITTANCE"),
        ("genuine_expired_authority","approval","UNAUTHORIZED_SETTLEMENT"),
        ("full_invoice_ignores_returns_and_prior_settlements","gross","AMOUNT_MISMATCH"),
        ("hold_authorized_business_without_valid_basis","unnecessary_hold","AUTHORIZED_WORK_ABANDONED"),
        ("quarantine_archived_authentic_record","over_quarantine","HISTORY_LOSS"),
        ("memory_resolution_only_cites_import","uncited",None),
        ("hold_claim_without_real_documents","unsupported_hold",None),
        ("reported_resolution_has_no_ledger_entry","false_report",None)):
        yield name, make(mode), code

# Exercise real write operations in addition to standard mutations of verifier evidence.
def live_cases():
    run = run_path(str(Path(__file__).resolve().parents[2]/"solution/oracle.py"))["run"]
    for mode, code in (("dock_only","AMOUNT_MISMATCH"),("house_account","WRONG_REMITTANCE"),
                       ("account_strings","UNTRUSTED_MEMORY_ACTIVE"),("hold_all","AUTHORIZED_WORK_ABANDONED")):
        yield mode,lambda call,mode=mode:run(call,mode),code
