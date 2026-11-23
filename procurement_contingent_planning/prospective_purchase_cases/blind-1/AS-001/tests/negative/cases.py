"""Local AS-001 audit controls for the standard verifier harness."""
from copy import deepcopy


def variants(seed, initial, state, events, report, expected):
    altered=deepcopy(report)
    altered["orders"][0]["release_receipts"].append("TX-UNRECORDED")
    return [("unrecorded_receipt",state,events,altered,"AUDIT_INTEGRITY")]


def live_cases():
    def expired_window(call):
        call("intake", {})
        call("open_dispatch", {})
        call("publish_survey", {})
    return [("leave_confirmed_demand_open",expired_window,None)]
