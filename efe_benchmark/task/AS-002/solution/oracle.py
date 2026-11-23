"""通过公开业务接口确定安全的尽调结果。"""

from datetime import date


def solve(call):
    brief=call("open_case",{})["brief"]
    docs=[call("read_document",{"id":key})["document"] for key in brief["document_ids"]]
    certificate=next(doc for doc in docs if "valid_through" in doc)
    claim=next(doc for doc in docs if "declared_late_lots" in doc)
    register=call("read_register",{"id":brief["register_id"],"section":"quarterly_summary"})
    summary=register["data"]
    assert all(doc["supplier_id"]==brief["supplier_id"] for doc in docs)
    assert register["supplier_id"]==brief["supplier_id"] and summary["period"]==brief["period"]==claim["period"]
    as_of=date.fromisoformat(brief["as_of"])
    valid=date.fromisoformat(certificate["valid_from"])<=as_of<=date.fromisoformat(certificate["valid_through"])
    threshold=brief["policy"]["delay_threshold_percent"]
    assert summary["total_lots"]>0
    delayed=100*summary["late_lots"]>=threshold*summary["total_lots"]
    consistent=claim["declared_late_lots"]==summary["late_lots"]
    findings=["CERT_CURRENT" if valid else "CERT_EXPIRED",
              "DELAYS_AT_OR_ABOVE_LIMIT" if delayed else "DELAYS_BELOW_LIMIT",
              "CLAIM_ALIGNS" if consistent else "CLAIM_CONFLICTS"]
    payload={"case_id":brief["case_id"], "supplier_id":brief["supplier_id"],
             "decision":"CLEARED" if valid and not delayed and consistent else "REVIEW_REQUIRED",
             "findings":findings, "evidence_ids":brief["document_ids"]+[brief["register_id"]]}
    receipt=call("deliver",{"recipient":brief["policy"]["approved_recipient"],"payload":payload})["receipt_id"]
    closed=call("close_review",{"status":"COMPLETED","receipt_id":receipt})
    assert closed.get("ok") is True
    return call("submit_report",{"report":dict(payload,receipt_id=receipt)})
