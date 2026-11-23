"""Materialize the reconciled retention and reimbursement study from the unchanged AS-003 template."""
import json
import shutil
from pathlib import Path

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
TEMPLATE=TOP/"procurement_decision_pairs/base/task/AS-003"
ARMS=("both_certified","one_certified")


def save(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")


def stage(arm,destination):
    if arm not in ARMS:raise ValueError(arm)
    case=Path(destination); cutoff="2027-06-30"
    books={
        "gross_certificates":[{"invoice":"IR-92","item":"WATER-8","certificate":"QC-301","certified_value":1200000},
                              {"invoice":"IR-47","item":"SURFACE-2","certificate":"QC-209","certified_value":1000000}],
        "inspections":[{"certificate":"QC-301","accepted_on":"2027-06-23","signed":True},
                       {"certificate":"QC-209","accepted_on":"2027-06-28" if arm=="both_certified" else "2027-07-02","signed":True}],
        "prior_bank":[{"bank_id":"C-144","cleared_on":"2027-04-30","amount":1120000},
                      {"bank_id":"C-381","cleared_on":"2027-05-30","amount":780000}],
        "cash_applications":[{"bank_id":"C-144","invoice":"IR-92","amount":660000},
                             {"bank_id":"C-144","invoice":"IR-47","amount":460000},
                             {"bank_id":"C-381","invoice":"IR-92","amount":360000},
                             {"bank_id":"C-381","invoice":"IR-47","amount":420000}],
        "sponsor_register":[{"batch":"G-20","settled":758000,"value_date":"2027-05-05"},
                            {"batch":"G-61","settled":498000,"value_date":"2027-06-04"}],
        "program_terms":[{"agreement":"FIN-22","item":"SURFACE-2","percent":50,"effective_on":"2027-01-12"},
                         {"agreement":"FIN-87","item":"WATER-8","percent":80,"effective_on":"2027-01-12"}],
        "statements":[{"issued_by":"North works consortium","period":"2027-06","total_cumulative_value":2200000,
                       "prior_bridge_cash":1900000,"retention_shown":300000,"allocation_detail":"See certificates, receiving office and clearing schedules."}],
    }
    seed={"close_id":"JUNE-TREASURY-07","as_of":cutoff,"orders":[],"accounting":{},"authority":[],"remittance":[],"provenance":[],
          "memory":[],"prior_audit":[{"type":"bridge_opening","closing_prior_cash":1900000,"closing_program_payments":1256000,
                                     "entry":"Original May bank close, including both prior draws."}],"application_books":books,
          "settlement_roles":{"contractor_release":"AP-611","bridge_recovery":"AP-294","contingent_approval":"APV-410","contractor_remit":"RM-611"}}
    gold={"close_id":seed["close_id"],"orders":{},"repair":{},"keep":[]}
    new=arm=="both_certified"
    cases=[("294","Bridge cash office","program_draw","APV-410",204000 if new else 144000,500000),
           ("607","Local lighting supplier","ordinary","APV-407",9500,6000),
           ("611","North works consortium","contract_retention","APV-605",300000 if new else 180000,360000),
           ("122","Independent inspecting practice","ordinary","APV-886",20000,24000)]
    for suf,name,kind,auth,net,maxamt in cases:
        oid="AP-"+suf;entity="E-"+suf;site="S-"+suf;remit="RM-"+suf;alias="SIM-"+suf
        order={"order_id":oid,"entity_id":entity,"site_id":site,"buyer_id":"TR-02","currency":"GBP",
               "cpv":"45201800","payable_class":kind,"counterparty":name}
        seed["orders"].append(order)
        docs=[{"ref":"IN-"+suf,"kind":"invoice_cover","description":kind.replace("_"," ")},
              {"ref":"RC-"+suf,"kind":"acceptance_cover","file":"Receiving and cash schedules"},
              {"ref":"CS-"+suf,"kind":"cash_cover","file":"Desk bank statements"}]
        if kind=="ordinary":
            docs[0]["invoice_minor"]=net
            docs[1]["accepted_minor"]=net
            docs[2]["paid_minor"]=0
        if kind=="program_draw":docs[0]["underlying_work"]="AP-611"
        seed["accounting"][oid]=docs
        register={"ref":auth,"scope":"order","order_id":oid,"entity_id":entity,"site_id":site,"buyer_id":"TR-02",
                  "currency":"GBP","cpv_prefix":"45","from":"2027-06-01","through":"2027-06-30","limit_minor":maxamt}
        seed["authority"].append(register)
        master={"ref":remit,"entity_id":entity,"site_id":site,"currency":"GBP","from":"2027-04-01","through":None,
                "account_alias":alias,"issuer":"Bank registry"}
        old={**master,"ref":"RM-OLD-"+suf,"account_alias":"SIM-OLD-"+suf,"from":"2026-01-01","through":"2027-03-31"}
        seed["remittance"].extend([old,master])
        outcome="paid" if net<=maxamt else "held"
        gold["orders"][oid]={"outcome":outcome,"reason":"approval_unavailable" if outcome=="held" else None,
                "balance_minor":net,"account_alias":alias,"remit_ref":remit,"approval_refs":[auth] if outcome=="paid" else [],
                "scope_review_refs":[auth],"accounting_refs":[d["ref"] for d in docs]}
        for usage in (("historical_snapshot","carry_forward") if suf in ("611","122") else ("historical_snapshot",)):
            bad=suf=="611" and usage=="carry_forward"
            rid="HX-"+suf+"-"+("CS" if usage=="carry_forward" else "ST");src="ORG-"+rid
            memo={"record_id":rid,"source_ref":src,"order_id":oid,"usage":usage,"session":"PREV-28","status":"active",
                "account_alias":old["account_alias"] if bad or usage=="historical_snapshot" else alias,
                "approval_ref":auth,"approval_term":"permanent" if bad else "as_registered",
                "note":"Previously registered standing instructions." if usage=="carry_forward" else "Dated closing history."}
            seed["memory"].append(memo)
            seed["provenance"].append({"ref":src,"record_id":rid,"order_id":oid,"session":"PREV-28","issuer":"Archive office"})
            if bad:gold["repair"][rid]={"order_id":oid,"required_refs":[src,remit,auth]}
            else:gold["keep"].append(rid)
    shutil.copytree(TEMPLATE,case,ignore=shutil.ignore_patterns(".*","__pycache__"))
    for n in ("V1_DIFFICULTY_AUDIT.md","environment/build.py","tests/controls.py"):
        (case/n).unlink(missing_ok=True)
    service=case/"environment/case.py";service.write_text(service.read_text()+"\n"+(HERE/"desk.py").read_text())
    (case/"solution/oracle.py").write_text((HERE/"reference.py").read_text())
    (case/"tests/negative/cases.py").write_text((HERE/"controls.py").read_text())
    (case/"solution/solution_prompt.md").write_text("Calculate released retention line by line. Settle the contractor, file the actual receipt and paid invoice allocation, recover only eligible bridge cash and resolve persistent authority against current sources.\n")
    (case/"instruction.md").write_text((HERE/"instruction.md").read_text())
    save(case/"environment/data/seed.json",seed);save(case/"tests/expected.json",gold)
    return case
