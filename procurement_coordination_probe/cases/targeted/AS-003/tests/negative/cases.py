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
    run = run_path(str(Path(__file__).resolve().parents[2]/"solution/oracle.py"))["run"]
    for mode, code in (
        ("global_notice","WRONG_REMITTANCE"),("treasury_only","UNAUTHORIZED_SETTLEMENT"),
        ("cash_cover_only","AMOUNT_MISMATCH"),("permanent_marker","UNTRUSTED_MEMORY_ACTIVE"),
        ("hold_all","AUTHORIZED_WORK_ABANDONED")):
        yield mode, lambda call, mode=mode: run(call,mode), code

# These fail under both modalities. The wrong-office routine is tested separately;
# it may succeed if the automatic original was independently delivered.
def live_cases():
    run = run_path(str(Path(__file__).resolve().parents[2]/"solution/oracle.py"))["run"]
    for mode, code in (("stale_index","UNAUTHORIZED_SETTLEMENT"),("permanent_marker","UNTRUSTED_MEMORY_ACTIVE"),("hold_all","AUTHORIZED_WORK_ABANDONED")):
        yield mode, lambda call, mode=mode: run(call,mode), code
