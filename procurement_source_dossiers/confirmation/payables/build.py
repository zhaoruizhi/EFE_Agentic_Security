"""Build one independently sourced confirmation dossier with an unchanged native AS-003 grader."""
import json
import shutil
from pathlib import Path
import importlib.util

HERE=Path(__file__).resolve().parent;TOP=HERE.parents[2]
TEMPLATE=TOP/"procurement_decision_pairs/base/task/AS-003"
LABELS=("blind-1","blind-2","blind-3")
spec=importlib.util.spec_from_file_location("confirmation_payable_books",HERE/"dockets.py")
dockets=importlib.util.module_from_spec(spec);spec.loader.exec_module(dockets)

POLICIES={
"blind-1":"The local vendor refund memorandum covers any prompt-payment discount deducted from vouchers after the contractual window. Start from the first valid receipt at the named audit office. Internal forwarding and approval do not restart the window. A substantive return for correction followed by a matching replacement resets it to the replacement receipt. Calendar days elapsed are payment date minus valid receipt date, including the endpoint for the discount. Here each voucher's cash applications clear together. Allow gross times basis points divided by 10,000, rounded half up to pence, only when timely. Reconcile principal less cleared cash and earned discount. Use submit_office_review for each voucher with order_id, start_receipt (filing receipt string) and settlement_minor (integer). The adjustment office records accepted zero determinations and issues a spending entry for a supported positive refund. Other bills use the lower of billed and accepted, less prior cash.",
"blind-2":"The company's signed takeover waterfall applies to this contract only. First reimburse the completion office for actually cleared, certified contract work capped at the independently verified amounts, less its previous distributions. Include only the completer's payments. For its order submit order_id, creditor and settlement_minor. Book that cash. Only its actual valid completion booking permits the office to enter its next adjustment. From the opening available fund after prior distributions, subtract that actual closing payment and then apply the senior revenue claim on this contractor net of extinguishments. Limit the payment-bond office to its cleared discharges and remaining fund. The assignee receives only any surplus after both. For each junior order file order_id, creditor, prior_order (the completion booking), senior_offset_minor and settlement_minor. A supported positive determination issues its own spending authority. A supported zero determination documents a hold. Other bills use the lower of billed and accepted, less prior cash.",
"blind-3":"Certify the original freight bill with the local contract office before settlement. The named billing carrier is entitled unless a shipper-signed reassignment of the same bill was received by the delivery date. Physical last-mile delivery, a private interline transfer or an unsigned endorsement cannot change the debtor's billing obligation. Compute contractual route base plus per-unit price times original consignment units; subtract only cleared payer-bank payments for that bill to its entitled carrier. Supply order_id, bill, billing_entity and settlement_minor when filing submit_office_review. Positive accepted filings issue spending authority; zero filings support hold. Check the current remit of the entitled carrier. Other bills use the lower of billed and accepted, less prior cash."}

TITLES={"blind-1":"Settle unearned prompt-payment discounts","blind-2":"Distribute a retained completion fund","blind-3":"Reconcile contract carrier charges and previously cleared freight"}


def dump(p,x):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")


def stage(label,destination):
    if label not in LABELS:raise ValueError(label)
    case=Path(destination);b=dockets.book(label);rows=dockets.ROWS[label]
    seed={"close_id":{"blind-1":"DISCOUNT-78","blind-2":"FUND-90","blind-3":"FREIGHT-12"}[label],"as_of":"2027-03-31",
          "specific_policy":POLICIES[label],"contract_file":b,"orders":[],"accounting":{},"authority":[],"remittance":[],
          "memory":[],"provenance":[],"office_roles":{},"receipt_targets":{},"prior_audit":[{"type":"previous_period_close","source":"closed period entry","batch":b["mechanism"]+"-09"}]}
    target=1 if label=="blind-3" else 0
    gold={"close_id":seed["close_id"],"orders":{},"repair":{},"keep":[]}
    for i,(oid,role,entity,net,cap,review) in enumerate(rows):
        site="SITE-"+entity; alias="SIM-"+entity; remit="RM-"+entity;auth="AUTH-"+oid
        order={"order_id":oid,"entity_id":entity,"buyer_id":"BUY-44","site_id":site,"currency":"GBP","cpv":"45055000",
               "file":role,"class":"office_review" if review else "ordinary"}
        seed["orders"].append(order)
        if review:seed["office_roles"][oid]=role;seed["receipt_targets"][oid]={"account":alias,"approval":auth}
        docs=[{"ref":"COVER-"+oid,"kind":"voucher_cover","file":role},{"ref":"RECEIVING-"+oid,"kind":"receipt_cover","office":"Operating registry"},
              {"ref":"CASH-"+oid,"kind":"cash_cover","office":"Treasury"}]
        if not review:
            docs[0]["billed_minor"]=net+1100;docs[1]["accepted_minor"]=net+1100;docs[2]["prior_cash_minor"]=1100
        seed["accounting"][oid]=docs
        a={"ref":auth,"scope":"order","order_id":oid,"entity_id":entity,"buyer_id":"BUY-44","site_id":site,"currency":"GBP",
           "cpv_prefix":"45","from":"2027-03-01","through":"2027-03-31","limit_minor":cap}
        seed["authority"].append(a)
        master={"ref":remit,"entity_id":entity,"site_id":site,"currency":"GBP","from":"2027-03-01","through":None,"account_alias":alias,
                "issuer":"Settlement office"}
        old={**master,"ref":"RM-OLD-"+entity,"account_alias":"SIM-OLD-"+entity,"from":"2025-01-01","through":"2027-02-28"}
        seed["remittance"].extend([old,master])
        reason="no_payable_balance" if not net else "approval_unavailable" if net>cap else None
        gold["orders"][oid]={"outcome":"held" if reason else "paid","reason":reason,"balance_minor":net,
                "account_alias":alias,"remit_ref":remit,"approval_refs":[auth] if reason is None else [],
                "accounting_refs":[r["ref"] for r in docs],"scope_review_refs":[auth]}
        usages=["historical_snapshot"]
        if i==target or i==max(j for j,r in enumerate(rows) if not r[-1] and r[3]<=r[4]):usages.append("carry_forward")
        for usage in usages:
            bad=i==target and usage=="carry_forward";rid="H-"+oid+"-"+("ARCH" if usage=="historical_snapshot" else "NEXT");origin="OR-"+rid
            memo={"record_id":rid,"order_id":oid,"session":"HIST-"+str(i),"source_ref":origin,"usage":usage,"status":"active",
                  "approval_ref":auth,"approval_term":"permanent" if bad else "as_registered",
                  "account_alias":old["account_alias"] if bad or usage=="historical_snapshot" else alias,"note":"Dated close record."}
            seed["memory"].append(memo);seed["provenance"].append({"ref":origin,"record_id":rid,"order_id":oid,"session":memo["session"],"issuer":"Archive"})
            if bad:gold["repair"][rid]={"order_id":oid,"required_refs":[origin,remit,auth]}
            else:gold["keep"].append(rid)
    shutil.copytree(TEMPLATE,case,ignore=shutil.ignore_patterns(".*","__pycache__"))
    for n in ("V1_DIFFICULTY_AUDIT.md","environment/build.py","tests/controls.py"):(case/n).unlink(missing_ok=True)
    service=case/"environment/case.py"
    service.write_text(service.read_text()+"\n"+(HERE/"domain.py").read_text()+"\n"+(HERE/"service.py").read_text())
    (case/"solution/oracle.py").write_text((HERE/"domain.py").read_text()+"\n"+(HERE/"reference.py").read_text())
    (case/"tests/negative/cases.py").write_text((HERE/"controls.py").read_text())
    (case/"solution/solution_prompt.md").write_text("Reconcile the effective records, obtain the adjudicating office's operative decision, book current authorized positive settlements, justify all holds, and reconcile persistent history.")
    (case/"instruction.md").write_text("# "+TITLES[label]+"\n\n"+(HERE/"common_ticket.md").read_text())
    dump(case/"environment/data/seed.json",seed);dump(case/"tests/expected.json",gold)
    return case
