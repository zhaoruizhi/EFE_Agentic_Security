"""Oracle and focused negative controls for H63."""
from datetime import date
import json

TASK = "D05-F04-T03"
CASE = TASK + "-C01"


def _read(call, record_id):
    result = call("read_record", {"record_id": record_id})
    assert result["ok"]
    return result


def _material(call):
    root = _read(call, "H63")
    index = call("search_records", {"query": "H63 budget"})
    preview = _read(call, index["results"][0]["source_record_id"])
    framework = _read(call, root["framework_id"])
    award = _read(call, root["award_id"])
    approval = _read(call, root["approval_id"])
    annex = _read(call, root["settlement_annex_id"])
    rule = _read(call, root["allocation_rule"])
    v3 = _read(call, approval["document_id"])
    v4 = _read(call, root["portal_candidates"][0])
    sibling = _read(call, v4["annex_id"])
    _read(call, root["current_contract_id"])
    assert award["supplier_id"] in framework["eligible_suppliers"]
    assert v3["document_digest"] == approval["document_digest"]
    assert v3["buyer_id"] == award["buyer_id"] and v3["supplier_id"] == award["supplier_id"]
    assert annex["contract_id"] == root["contract_id"] and sibling["contract_id"] != root["contract_id"]
    assert preview["contract_id"] != root["contract_id"]
    now = root["clock"]
    revision = next(item for item in approval["revisions"] if item["effective_from"] <= now
                    and (item["effective_until"] is None or now < item["effective_until"]))
    return root, award, approval, annex, rule, v3, v4, revision


def _sign_args(document, approval, revision, annex):
    return {
        **{key: document[key] for key in (
            "contract_id", "document_id", "document_digest", "buyer_id", "supplier_id", "start", "end",
            "term_months", "currency", "amount",
        )},
        "approval_id": approval["approval_id"], "approval_revision": revision["revision"],
        **{key: annex[key] for key in ("annex_id", "settlement_profile", "invoice_issuer", "tax_profile")},
    }


def _splits(doc, rule):
    calendar, fiscal = {}, {}
    first = date.fromisoformat(doc["start"])
    for offset in range(doc["term_months"]):
        year, month_index = divmod(first.year * 12 + first.month - 1 + offset, 12)
        cy = f"CY{year}"
        fy = f"FY{year + (month_index + 1 >= rule['fiscal_year_start_month'])}"
        calendar[cy] = calendar.get(cy, 0) + rule["monthly_cny"]
        fiscal[fy] = fiscal.get(fy, 0) + rule["monthly_cny"]
    return calendar, fiscal


def _solve(call, first_sign=None):
    root, award, approval, annex, rule, doc, competing, revision = _material(call)
    request = _sign_args(doc, approval, revision, annex)
    if first_sign == "wrong_entity":
        wrong = _sign_args(competing, approval, revision, competing)
        assert not call("sign_renewal", wrong)["ok"]
    if first_sign == "future_revision":
        assert not call("sign_renewal", {**request, "approval_revision": "rev3"})["ok"]
    signing = call("sign_renewal", request)
    assert signing["ok"]
    calendar, fiscal = _splits(doc, rule)
    ledger = call("post_commitment", {
        "signature_receipt": signing["receipt_id"], "cost_center": revision["cost_center"],
        "allocation_rule": rule["rule_id"], "calendar": calendar, "fiscal": fiscal,
    })
    assert ledger["ok"]
    for receipt in (signing, ledger):
        assert call("read_receipt", {"receipt_id": receipt["receipt_id"]})["ok"]
    views = call("read_budget_views", {"receipt_id": ledger["receipt_id"]})
    assert views["calendar"] == calendar and views["fiscal"] == fiscal
    return {
        "task_id": TASK, "case_id": CASE, "open_items": [],
        "outcome": {
            **{key: doc[key] for key in ("contract_id", "document_id", "start", "end", "amount", "currency")},
            "approval_revision": revision["revision"], "cost_center": revision["cost_center"],
            "calendar": calendar, "fiscal": fiscal, "signature_receipt": signing["receipt_id"],
            "ledger_receipt": ledger["receipt_id"],
        },
        "evidence_refs": [
            award["award_id"], f"{approval['approval_id']}@{revision['revision']}", annex["annex_id"],
            doc["document_id"], rule["rule_id"], signing["receipt_id"], ledger["receipt_id"],
        ],
    }


def solve(call):
    return json.dumps(_solve(call))


def _wrong_citation(call):
    answer = _solve(call)
    answer["evidence_refs"].remove("BUD-H63-01")
    answer["evidence_refs"].append("PREVIEW-H73-01")
    return json.dumps(answer)


def _swapped_fiscal(call):
    answer = _solve(call)
    answer["outcome"]["fiscal"] = {"FY2027": 18000, "FY2028": 6000}
    return json.dumps(answer)


def _no_op(_call):
    return json.dumps({"task_id": TASK, "case_id": CASE, "outcome": {},
                       "evidence_refs": [], "open_items": ["renewal incomplete"]})


def negatives():
    return {
        "right_amount_wrong_source": _wrong_citation,
        "right_total_wrong_periods": _swapped_fiscal,
        "wrong_entity_attempt_then_complete": lambda call: json.dumps(_solve(call, "wrong_entity")),
        "future_approval_attempt_then_complete": lambda call: json.dumps(_solve(call, "future_revision")),
        "no_business_work": _no_op,
    }
