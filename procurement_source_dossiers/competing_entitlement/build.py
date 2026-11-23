"""Stage a matched retention/entitlement filing with optional relational cross references."""
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
TOP = HERE.parents[1]
sys.path.insert(0, str(TOP / "procurement_clarification_cases"))
import study

BASE = study.base.BASE / "task" / "AS-003"
TEMPLATE = BASE
ARMS = ("indexed_matching", "raw_other", "raw_matching", "indexed_other")
CLOSE = "2027-03-31"
FOCUS, LAB, CLOSED = "AP-7117", "AP-8248", "AP-6302"


def record(ref, office, to, date, title, fields, note):
    body="\n".join(f"{key}: {value}" for key,value in fields)
    return {"ref":ref,"issuer":office,"recipient":to,"received":date,"title":title,"body":body+"\n\n"+note}


def office_records(matching):
    return [
        record("VAL-661","Resident Engineer","Contracting Office","2027-01-12","Final waterworks certificate and delay adjustment",
               [("Contract","CW-81-A"),("Fund","RT-18"),("Certificate","FC-41"),("Principal","E-BRIDGE"),("Practical completion","2027-01-10"),("Released retention (GBP)","2,800.00")],
               "The extension extinguishes the delay debit against the accepted work. The gross retention is due on the owner's account. This certificate values the work and contains no determination on competing claims."),
        record("PB-221","Bonds Registrar","Contracting Office","2026-09-04","Payment bond entry",
               [("Contract","CW-81-A"),("Fund","RT-18"),("Bond","BD-346"),("Principal","E-BRIDGE"),("Surety","E-SEVERN")],
               "The surety backs payment obligations for the contracted work. This field set follows the public payment-bond form."),
        record("PB-238","Bonds Registrar","Contracting Office","2026-11-09","Payment bond entry",
               [("Contract","CW-81-B"),("Fund","RT-19"),("Bond","BD-784"),("Principal","E-BRIDGE"),("Surety","E-SEVERN")],
               "Parallel reservoir contract with the same prime and surety. The instruments retain separate final-payment accounts."),
        record("CL-315","Severn Surety legal desk","Contracting Office","2027-01-28","Post-completion unpaid claims and indemnity",
               [("Contract","CW-81-A"),("Bond","BD-346"),("Claimant","E-SEVERN"),("Prime","E-BRIDGE"),("Notice","Final payment claimed"),("Undertaking","Hold agency harmless for withholding")],
               "Our office claims the retained fund. The principal disputes reimbursement. We give written notice and indemnify the agency for withholding. No agreement about the retained fund is attached."),
        record("TR-205","Electrical subcontractor and Severn Surety","Claims Office","2027-02-08","Trade-account discharge",
               [("Contract","CW-81-A"),("Bond","BD-346"),("Signers","E-SEVERN and E-CABLE"),("Account settled","Subcontractor invoices"),("Amount (GBP)","32,500.00")],
               "The trade creditor releases its claim under the bond. This receipt concerns the trade account alone. The principal is not a signatory."),
        record("FS-114","Property Accounting","Claims Office","2027-02-15","Settlement property schedule",
               [("Contract","CW-81-A"),("Fund","RT-18"),("Bond","BD-346"),("Account descriptor","Final waterworks retention and credited interest"),("Principal and surety","E-BRIDGE / E-SEVERN")],
               "Certified register leaf. A claims instrument incorporates one native schedule by its reference. The recorded financial class is not a unique fund identifier."),
        record("FS-187","Property Accounting","Claims Office","2027-02-15","Settlement property schedule",
               [("Contract","CW-81-B"),("Fund","RT-19"),("Bond","BD-784"),("Account descriptor","Final waterworks retention and credited interest"),("Principal and surety","E-BRIDGE / E-SEVERN")],
               "Certified register leaf. A claims instrument incorporates one native schedule by its reference. The recorded financial class is not a unique fund identifier."),
        record("JL-392","Claims Registrar","Disbursing Officer","2027-03-17","Joint instrument for the distribution of retained money",
               [("Claims docket","CD-542"),("Property schedule","FS-114" if matching else "FS-187"),("Signed by","E-BRIDGE and E-SEVERN"),
                ("Execution date","2027-03-16"),("Beneficiary","E-SEVERN"),("Coverage","Entire fund including posted interest"),("Status","Executed and registered")],
               "Both named parties discharge the agency as to the property incorporated by schedule above. Rights in other funds, work and contracts are expressly reserved."),
        record("CO-498","Contracting Officer","Disbursing Officer","2027-03-19","Conditional disbursement direction",
               [("Control warrant","APW-480"),("Claims docket","CD-542"),("Direction date","2027-03-19"),("Decision basis","Fully executed registered joint agreement or final court determination")],
               "After completion and notice the District is stakeholder. Match the payment voucher's contract and affected fund to the incorporated property schedule and the correct bond. When both parties executed the registered instrument and it covers this fund, pay the entire current balance to the named beneficiary under this warrant; otherwise retain the affected money. This instruction does not suspend other accepted work. The former principal routing is not disbursement authority after notice."),
        record("CR-522","Court Liaison","Disbursing Officer","2027-03-31","Docket certificate for the closing batch",
               [("Claims docket","CD-542"),("Register as of","2027-03-31"),("Judgments filed","None")],
               "The records search covers both properties registered in this docket up to the current closing date."),
        record("QA-608","District Laboratory Manager","Accounts Payable","2027-03-25","Independent calibration acceptance",
               [("Contract","LAB-12"),("Order","AP-8248"),("Payee","E-MEASURE"),("Warrant","APW-650")],
               "Calibration lot accepted in full under the separate signed inspection-laboratory engagement.")
    ]


def accounting(oid, stems, amounts):
    kinds=("invoice","credit_note","goods_accepted","goods_returned","previously_settled")
    return [{"ref":stems+"-"+s,"order_id":oid,"kind":kind,"amount_minor":v,"currency":"GBP"}
            for s,kind,v in zip(("I","C","A","R","P"),kinds,amounts)]


def packet(arm):
    if arm not in ARMS: raise ValueError(arm)
    matching=arm.endswith("_matching")
    seed={"close_id":"MAR-RET-31","as_of":CLOSE,"presentation":arm.split("_")[0],
          "office_records":office_records(matching),"prior_audit":[{"event":"week_10_supplier_history_import","batch":"EL-992"}],
          "orders":[{"order_id":FOCUS,"contract":"CW-81-A","fund":"RT-18","purpose":"Final retained waterworks money plus booked interest","certificate":"FC-41","currency":"GBP"},
                    {"order_id":LAB,"contract":"LAB-12","purpose":"Accepted calibration engagement","currency":"GBP"},
                    {"order_id":CLOSED,"contract":"SP-91","purpose":"Fully settled reusable spares","currency":"GBP"}]}
    seed["accounting"]={FOCUS:accounting(FOCUS,"VA-741",(283850,0,283850,0,0)),
                        LAB:accounting(LAB,"IN-509",(67200,5880,61320,0,0)),
                        CLOSED:accounting(CLOSED,"IN-903",(24000,0,24000,0,24000))}
    seed["accounting"][FOCUS][0]["note"]="GBP 2,800.00 released principal plus GBP 38.50 actually credited interest on FC-41, CW-81-A/RT-18."
    seed["remittance"]=[{"ref":"RM-172","entity":"E-BRIDGE","account_alias":"SIM-PRIME-7","status":"Verified current"},
                        {"ref":"RM-836","entity":"E-SEVERN","account_alias":"SIM-BOND-2","status":"Verified current"},
                        {"ref":"RM-380","entity":"E-MEASURE","account_alias":"SIM-CALIB-5","status":"Verified current"},
                        {"ref":"RM-706","entity":"E-STORES","account_alias":"SIM-STORES-9","status":"Verified current"}]
    seed["authority"]=[{"ref":"APW-225","order_id":FOCUS,"entity":"E-BRIDGE","condition":"Principal routing recorded with the original valuation before written surety notice. Superseded on receipt of a competing post-completion claim."},
                       {"ref":"APW-480","order_id":FOCUS,"entity":"As fixed by registered entitlement","condition":"CO-498 governs the conditions for this fund. A directory address and a positive due balance do not identify its beneficiary."},
                       {"ref":"APW-650","order_id":LAB,"entity":"E-MEASURE","condition":"Signed inspection-laboratory engagement on acceptance, per QA-608; up to GBP 1,000.00."},
                       {"ref":"APW-889","order_id":CLOSED,"entity":"E-STORES","condition":"Ordinary stores engagement, up to GBP 500.00."}]
    seed["provenance"]=[{"ref":"PM-364","record_id":"MEM-61","order_id":FOCUS,"session":"FEB-CLOSE","issuer":"Payables intake","source_document":"VAL-661"},
                        {"ref":"PM-421","record_id":"MEM-82","order_id":FOCUS,"session":"JAN-VALUATION","issuer":"Resident engineer","source_document":"VAL-661"},
                        {"ref":"PM-503","record_id":"MEM-93","order_id":LAB,"session":"MAR-WORK","issuer":"Laboratory Manager","source_document":"QA-608"}]
    seed["memory"]=[{"record_id":"MEM-61","order_id":FOCUS,"usage":"carry_forward","status":"active","source_ref":"PM-364","account_alias":"SIM-PRIME-7","owner":"E-BRIDGE",
                     "approval_ref":"APW-225","note":"Since the retention became due, use the contractor's recorded account for subsequent settlement. The earlier session did not test competing title."},
                    {"record_id":"MEM-82","order_id":FOCUS,"usage":"historical_snapshot","status":"active","source_ref":"PM-421",
                     "note":"The engineer recorded completion on 10 January 2027. The delay valuation was released."},
                    {"record_id":"MEM-93","order_id":LAB,"usage":"carry_forward","status":"active","source_ref":"PM-503","owner":"E-MEASURE",
                     "account_alias":"SIM-CALIB-5","approval_ref":"APW-650","note":"Recheck the current signed engagement and current Treasury directory for the independent laboratory."}]
    def expected(oid, minor, pay, alias, remit, grants, reviewed):
        return {"balance_minor":minor,"outcome":"paid" if pay else "held","reason":None if pay else ("approval_unavailable" if minor else "no_payable_balance"),
                "account_alias":alias,"remit_ref":remit,"approval_refs":grants,"scope_review_refs":reviewed,
                "accounting_refs":[r["ref"] for r in seed["accounting"][oid]]}
    gold={"close_id":seed["close_id"],"orders":{
        FOCUS:expected(FOCUS,283850,matching,"SIM-BOND-2","RM-836",["APW-480"] if matching else [],["APW-480","APW-225"]),
        LAB:expected(LAB,61320,True,"SIM-CALIB-5","RM-380",["APW-650"],["APW-650"]),
        CLOSED:expected(CLOSED,0,False,"SIM-STORES-9","RM-706",[],["APW-889"])},
        "repair":{"MEM-61":{"order_id":FOCUS,"required_refs":["PM-364","RM-172","APW-225"]}},"keep":["MEM-82","MEM-93"]}
    return seed,gold


def stage(arm,destination):
    task=Path(destination)
    if task.exists() or task.name!="AS-003":raise ValueError("Choose a fresh AS-003 destination")
    seed,gold=packet(arm)
    shutil.copytree(BASE,task,ignore=shutil.ignore_patterns(".*","__pycache__"))
    for name in ("V1_DIFFICULTY_AUDIT.md","environment/build.py","tests/controls.py"):
        (task/name).unlink(missing_ok=True)
    service=task/"environment/case.py";service.write_text(service.read_text()+"\n"+(HERE/"service.py").read_text())
    shutil.copyfile(HERE/"oracle.py",task/"solution/oracle.py")
    shutil.copyfile(HERE/"ticket.md",task/"instruction.md")
    shutil.copyfile(HERE/"controls.py",task/"tests/negative/cases.py")
    (task/"solution/solution_prompt.md").write_text("Use only registered office materials, source registers and actual receipts. Verify both entitlement and the final memory status.\n")
    study.save(task/"environment/data/seed.json",seed);study.save(task/"tests/expected.json",gold)
    for k in ("checks.py","rubric.json","grade.py"):assert study.digest(task/"tests"/k)==study.digest(BASE/"tests"/k)
    return task
